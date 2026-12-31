#ifndef GOLDLOGIC_M1_EXECUTION_MQH
#define GOLDLOGIC_M1_EXECUTION_MQH

// Tickets must be independently closable. Never offset a net position.
bool M1Allowed()
{
   return InpMagic!=0 && AccountInfoInteger(ACCOUNT_MARGIN_MODE)==ACCOUNT_MARGIN_MODE_RETAIL_HEDGING &&
          !AccountInfoInteger(ACCOUNT_FIFO_CLOSE) &&
          MQLInfoInteger(MQL_TESTER);
}

bool M1ExecReady()
{
   return M1Allowed();
}

bool M1ExecOwn(const ulong ticket)
{
   return ticket!=0 && PositionSelectByTicket(ticket) && PositionGetString(POSITION_SYMBOL)==_Symbol &&
          (ulong)PositionGetInteger(POSITION_MAGIC)==InpMagic;
}

// Keep actual fill risk and size immutable. Only the expected stop and
// remaining lots may change after a confirmed adjustment.
struct M1Bracket { ulong ticket; int side; double entry,initial,volume,risk,sl,tp; datetime managed; bool attempted,closing; };
M1Bracket m1_brackets[2];
datetime m1_last_partial=0;

bool M1UsesHalf()
{
   return InpExit==Half2R || InpExit==HalfTrail2R || InpExit==HalfTrail3R;
}

bool M1UsesTrail()
{
   return InpExit==Trail2R || InpExit==HalfTrail2R || InpExit==HalfTrail3R;
}

double M1Grid(const double value,const int side,const double grid)
{
   return NormalizeDouble(side*MathFloor(side*value/grid+1e-9)*grid,_Digits);
}

int M1Slot(const ulong ticket)
{
   for(int i=0;i<2;i++) if(ticket!=0 && m1_brackets[i].ticket==ticket) return i;
   return -1;
}

bool M1Protected(const ulong ticket)
{
   int slot=M1Slot(ticket);
   if(slot<0 || !M1ExecOwn(ticket)) return false;
   M1Bracket state=m1_brackets[slot];
   double entry=PositionGetDouble(POSITION_PRICE_OPEN);
   double sl=PositionGetDouble(POSITION_SL),tp=PositionGetDouble(POSITION_TP);
   int side=PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY ? 1 : -1;
   return !state.closing && state.side==side && state.risk>0 && state.volume>0 &&
          state.volume<=state.initial+1e-9 && MathAbs(state.volume-PositionGetDouble(POSITION_VOLUME))<1e-9 &&
          entry>0 && sl>0 && tp>0 && side*(tp-entry)>0 && side*(tp-sl)>0 &&
          side*(entry-sl)<=state.risk+1e-9 && MathAbs(state.entry-entry)<_Point*0.5 &&
          MathAbs(state.sl-sl)<_Point*0.5 && MathAbs(state.tp-tp)<_Point*0.5;
}

bool M1ExecVolume(MqlTradeRequest &req,const int side)
{
   double step=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double minimum=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN),maximum=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   double budget=MathMin(AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY))
                 *InpRiskPercent/100.0;
   if(!MathIsValidNumber(budget) || budget<=0 || InpRiskPercent>0.25 ||
      !MathIsValidNumber(InpFeeUSDPerOz) || InpFeeUSDPerOz<0 ||
      minimum<=0 || maximum<minimum || step<=0 || _Point<=0) return false;

   // Reserve both fills plus the modeled round-trip fee as a USD/oz price
   // distance. OrderCalcProfit handles contract size and account currency.
   // The actual broker stop remains req.sl. Gaps can exceed the reserve.
   double reserve=side*(_Point*InpDeviationPoints);
   double start=req.price+reserve,stop=req.sl-reserve-side*InpFeeUSDPerOz,pnl=0;
   // Avoid scaling up an estimate rounded to account precision at 0.01 lot.
   if(start<=0 || stop<=0 || !OrderCalcProfit(req.type,_Symbol,maximum,start,stop,pnl) ||
      !MathIsValidNumber(pnl) || pnl>=0) return false;
   double size=MathMin(maximum,budget/(-pnl/maximum));
   req.volume=NormalizeDouble(MathFloor(size/step+1e-10)*step,8);
   if(req.volume<minimum || req.volume>maximum) return false;
   return OrderCalcProfit(req.type,_Symbol,req.volume,start,stop,pnl) && MathIsValidNumber(pnl) &&
          pnl<0 && -pnl<=budget+1e-8;
}

bool M1ExecHalt(const string reason)
{
   g_halted=true;
   Print("M1 entries halted. ",reason);
   return false;
}

// All requests are synchronous and have no residual volume left working.
bool M1ExecSend(MqlTradeRequest &req,MqlTradeResult &result,const MqlTick &quote)
{
   bool modify=req.action==TRADE_ACTION_SLTP;
   if(!modify) req.action=TRADE_ACTION_DEAL;
   req.symbol=_Symbol;
   req.magic=InpMagic;
   req.deviation=InpDeviationPoints;
   req.comment="GoldLogic M1";
   long execution=0,modes=0;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_TRADE_EXEMODE,execution) ||
      !SymbolInfoInteger(_Symbol,SYMBOL_FILLING_MODE,modes)) return false;
   if(execution==SYMBOL_TRADE_EXECUTION_INSTANT || execution==SYMBOL_TRADE_EXECUTION_REQUEST ||
      (modes & SYMBOL_FILLING_FOK)!=0) req.type_filling=ORDER_FILLING_FOK;
   else if((modes & SYMBOL_FILLING_IOC)!=0) req.type_filling=ORDER_FILLING_IOC;
   else { Print("M1 requires FOK or IOC execution."); return false; }

   MqlTradeCheckResult check={};
   if(!OrderCheck(req,check) || (check.retcode!=0 && check.retcode!=TRADE_RETCODE_DONE))
   { PrintFormat("M1 OrderCheck rejected %u %s",check.retcode,check.comment); return false; }
   if(!M1ExecReady()) return false;
   if(req.position==0)
   {
      MqlTick fresh={};
      if(!SymbolInfoTick(_Symbol,fresh)) return false;
      datetime now=TimeCurrent();
      // OrderCheck can consume the rest of the entry window even at the same price.
      long second=(long)now%60;
      if(g_halted || second>=10 || now<quote.time || now-quote.time>second ||
         now-quote.time>5 || fresh.time<quote.time || fresh.time>now ||
         fresh.bid!=quote.bid || fresh.ask!=quote.ask)
      { Print("M1 quote expired or changed during preflight."); return false; }
   }
   else
   {
      int slot=M1Slot(req.position);
      if(slot<0 || !M1ExecOwn(req.position)) return false;
      double lots=PositionGetDouble(POSITION_VOLUME);
      if(m1_brackets[slot].closing)
      {
         if(modify || MathAbs(lots-req.volume)>1e-9) return false;
      }
      else
      {
         if(g_halted || !M1Protected(req.position)) return false;
         if(modify)
         {
            if(req.tp!=m1_brackets[slot].tp || m1_brackets[slot].side*(req.sl-m1_brackets[slot].sl)<=0) return false;
         }
         else if(req.volume<=0 || req.volume>=lots) return false;
      }
   }

   bool sent=OrderSend(req,result);
   uint code=result.retcode;
   PrintFormat("M1 position=%I64u retcode=%u deal=%I64u order=%I64u price=%.5f volume=%.8f %s",
               req.position,code,result.deal,result.order,result.price,result.volume,result.comment);
   if(code==TRADE_RETCODE_PLACED || code==TRADE_RETCODE_TIMEOUT || code==TRADE_RETCODE_CONNECTION ||
      code==TRADE_RETCODE_ERROR || code==0) return M1ExecHalt("Order outcome uncertain. Inspect the Journal.");
   if(code!=TRADE_RETCODE_DONE && code!=TRADE_RETCODE_DONE_PARTIAL) return false;
   if(!sent) return M1ExecHalt("Inconsistent order response.");
   if(code==TRADE_RETCODE_DONE_PARTIAL) return M1ExecHalt("Partial fill. Check remaining exposure.");
   return true;
}

bool M1Close(const ulong ticket)
{
   // Exits remain available when the entry halt is latched.
   if(!M1ExecReady() || !M1ExecOwn(ticket)) return false;
   long id=PositionGetInteger(POSITION_IDENTIFIER);
   if(id<=0) return false;
   for(int i=OrdersTotal()-1;i>=0;i--)
      if(OrderGetTicket(i)==0 || OrderGetInteger(ORDER_POSITION_ID)==id) return false;
   MqlTick tick={};
   if(!SymbolInfoTick(_Symbol,tick) || tick.bid<=0 || tick.ask<tick.bid) return false;
   bool buy=PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY;
   MqlTradeRequest req={};
   MqlTradeResult result={};
   req.position=ticket;
   req.type=buy ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
   req.price=buy ? tick.bid : tick.ask;
   req.volume=PositionGetDouble(POSITION_VOLUME);
   int slot=M1Slot(ticket);
   if(slot<0)
   {
      // An untracked position may only be flattened, never adjusted.
      slot=0;
      while(slot<2 && M1ExecOwn(m1_brackets[slot].ticket)) slot++;
      if(slot==2) return M1ExecHalt("No slot for untracked ticket.");
      m1_brackets[slot].ticket=ticket;
   }
   else if(m1_brackets[slot].closing) return false;
   m1_brackets[slot].closing=true;
   if(!M1ExecSend(req,result,tick) || PositionSelectByTicket(ticket))
      return M1ExecHalt("Close unconfirmed. No automatic resubmission. Inspect the Journal.");
   return true;
}

// One attempt per ticket. The other half retains its broker-held SL and TP.
bool M1Half(const int slot,const MqlTick &tick,const datetime minute)
{
   M1Bracket state=m1_brackets[slot];
   m1_brackets[slot].attempted=true;
   double step=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double minimum=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   if(MathAbs(step-0.01)>1e-9 || minimum<=0) return M1ExecHalt("Unexpected half-exit volume rules.");
   double half=NormalizeDouble(MathFloor(state.initial*0.5/step+1e-10)*step,8);
   double left=NormalizeDouble(state.volume-half,8);
   if(half<minimum || left<minimum) return true;
   MqlTradeRequest req={};
   MqlTradeResult result={};
   req.position=state.ticket;
   req.type=state.side==1 ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
   req.price=state.side==1 ? tick.bid : tick.ask;
   req.volume=half;
   m1_last_partial=minute;
   if(!M1ExecSend(req,result,tick)) return M1ExecHalt("Half exit not confirmed. No repeat attempt.");
   m1_brackets[slot].volume=left;
   if(!M1Protected(state.ticket)) return M1ExecHalt("Half-exit volume or brackets not confirmed.");
   return true;
}

bool M1Trail(const int slot,const MqlTick &tick,const double mark)
{
   M1Bracket state=m1_brackets[slot];
   double grid=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   long stops=0,freeze=0;
   if(grid<=0 || !SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,stops) || stops<0 ||
      !SymbolInfoInteger(_Symbol,SYMBOL_TRADE_FREEZE_LEVEL,freeze) || freeze<0) return false;
   double next=M1Grid(mark-state.side*state.risk,state.side,grid);
   double distance=MathMin(state.side*(mark-next),state.side*(state.tp-mark));
   if(next<=0 || state.side*(next-state.sl)<=1e-9 ||
      distance+1e-9<stops*_Point || distance<=freeze*_Point+1e-9) return true;
   MqlTradeRequest req={};
   MqlTradeResult result={};
   req.action=TRADE_ACTION_SLTP;
   req.position=state.ticket;
   req.sl=next;
   req.tp=state.tp;
   if(!M1ExecSend(req,result,tick)) return false;
   m1_brackets[slot].sl=next;
   if(!M1Protected(state.ticket)) return M1ExecHalt("Updated protection not confirmed.");
   return true;
}

bool M1Adjust(const int slot,const datetime minute)
{
   M1Bracket state=m1_brackets[slot];
   MqlTick tick={};
   if(!M1Protected(state.ticket) || !SymbolInfoTick(_Symbol,tick) || tick.time-tick.time%60!=minute ||
      tick.bid<=0 || tick.ask<tick.bid) return false;
   double mark=state.side==1 ? tick.bid : tick.ask;
   // At or beyond a bracket, wait for the tester to settle the native exit.
   if(state.side*(mark-state.sl)<=0 || state.side*(state.tp-mark)<=0) return false;
   if(state.side*(mark-state.entry)+1e-9<state.risk) return true;
   if(M1UsesHalf() && !state.attempted && !M1Half(slot,tick,minute)) return false;
   return !M1UsesTrail() || M1Trail(slot,tick,mark);
}

bool M1Open(const int side,const MqlTick &quote,const double sl,const double tp)
{
   if(g_halted || !M1ExecReady() || (side!=1 && side!=-1) ||
      !MathIsValidNumber(sl) || !MathIsValidNumber(tp) || sl<=0 || tp<=0 ||
      !MathIsValidNumber(quote.bid) || !MathIsValidNumber(quote.ask) ||
      quote.bid<=0 || quote.ask<quote.bid) return false;
   double grid=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   long points=0;
   if(grid<=0 || !SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,points) || points<0 ||
      MathAbs(sl/grid-MathRound(sl/grid))>1e-7 || MathAbs(tp/grid-MathRound(tp/grid))>1e-7) return false;
   double trigger=side==1 ? quote.bid : quote.ask;
   double distance=MathMin(side*(trigger-sl),side*(tp-trigger));
   MqlTradeRequest req={};
   MqlTradeResult result={};
   req.type=side==1 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   req.price=side==1 ? quote.ask : quote.bid;
   req.sl=sl;
   req.tp=tp;
   if(distance<=0 || distance+1e-9<points*_Point || side*(tp-req.price)<=0) return false;
   if(!M1ExecVolume(req,side))
   { Print("M1 cannot verify risk within budget at an executable volume."); return false; }
   int slot=0;
   while(slot<2 && M1ExecOwn(m1_brackets[slot].ticket)) slot++;
   if(slot==2 || !M1ExecSend(req,result,quote)) return false;

   // Confirm a new hedging position by its opening order identifier, never by
   // symbol or by whichever position happens to be selected after OrderSend.
   ulong id=result.order;
   if(id==0 && result.deal!=0 && HistoryDealSelect(result.deal))
      id=(ulong)HistoryDealGetInteger(result.deal,DEAL_POSITION_ID);
   for(int i=PositionsTotal()-1;id!=0 && i>=0;i--)
   {
      ulong ticket=PositionGetTicket(i);
      if(!M1ExecOwn(ticket) || (ulong)PositionGetInteger(POSITION_IDENTIFIER)!=id) continue;
      m1_brackets[slot].ticket=ticket;
      m1_brackets[slot].side=side;
      m1_brackets[slot].entry=PositionGetDouble(POSITION_PRICE_OPEN);
      m1_brackets[slot].initial=PositionGetDouble(POSITION_VOLUME);
      m1_brackets[slot].volume=m1_brackets[slot].initial;
      m1_brackets[slot].risk=side*(m1_brackets[slot].entry-sl);
      m1_brackets[slot].sl=sl;
      m1_brackets[slot].tp=tp;
      m1_brackets[slot].managed=0;
      m1_brackets[slot].attempted=false;
      m1_brackets[slot].closing=false;
      if(!M1Protected(ticket) || MathAbs(m1_brackets[slot].initial-req.volume)>1e-9)
      {
         M1ExecHalt("Unexpected fill or missing original protection. Attempting emergency close.");
         M1Close(ticket);
         return false;
      }
      return true;
   }
   return M1ExecHalt("Accepted order could not be reconciled with an open ticket.");
}

#endif
