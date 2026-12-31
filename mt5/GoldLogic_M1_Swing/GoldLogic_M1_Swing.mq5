#property strict
#property version "1.00"
#property description "GoldLogic M1 Swing. Experimental tester/demo build. Later validation lost money."

input bool   InpAllowDemoOrders=false;       // Off by default. Ignored in Strategy Tester.
input bool   InpSlowLevels=true;             // SMA100/200 or horizontal bounce
input double InpTargetR=2.0;                 // Maximum target before opposing level
input int    InpMinutes=15;                  // From opening minute
input int    InpMaxTickets=2;
input double InpRiskPercent=0.10;            // Per ticket
input double InpCommissionPerLotRoundTurn=0.0;  // Sizing reserve in account currency
input uint   InpDeviationPoints=10;
input ulong  InpMagic=2612161;

bool g_halted=false;
datetime g_processed=0;
string g_key="";

#include "M1Signal.mqh"
#include "M1Execution.mqh"

bool M1Testing() { return (bool)MQLInfoInteger(MQL_TESTER); }

int OnInit()
{
   if(!M1Allowed() || (!M1Testing() && !InpAllowDemoOrders))
   {
      Print("Requires Strategy Tester or explicitly opted-in demo. Only non-FIFO hedging is supported.");
      return INIT_FAILED;
   }
   if(_Period!=PERIOD_M1 || SymbolInfoString(_Symbol,SYMBOL_CURRENCY_BASE)!="XAU" ||
      SymbolInfoString(_Symbol,SYMBOL_CURRENCY_PROFIT)!="USD" ||
      SymbolInfoInteger(_Symbol,SYMBOL_CHART_MODE)!=SYMBOL_CHART_MODE_BID ||
      SymbolInfoInteger(_Symbol,SYMBOL_SUBSCRIPTION_DELAY))
   { Print("Attach to a non-delayed, bid-based USD gold M1 chart."); return INIT_FAILED; }
   if((InpTargetR!=1.5 && InpTargetR!=2.0) || (InpMinutes!=15 && InpMinutes!=30) ||
      InpMaxTickets<1 || InpMaxTickets>2 || !MathIsValidNumber(InpRiskPercent) ||
      InpRiskPercent<=0 || InpRiskPercent>0.25 || !MathIsValidNumber(InpCommissionPerLotRoundTurn) ||
      InpCommissionPerLotRoundTurn<0)
      return INIT_PARAMETERS_INCORRECT;
   if(!M1Testing())
   {
      string identity=AccountInfoString(ACCOUNT_SERVER)+":"+_Symbol+":"+(string)InpMagic;
      uint hash=2166136261;
      for(int i=0;i<StringLen(identity);i++) hash=(hash^(uint)StringGetCharacter(identity,i))*16777619;
      g_key="GLM1."+(string)AccountInfoInteger(ACCOUNT_LOGIN)+"."+(string)hash;
      if(!GlobalVariableCheck(g_key) && GlobalVariableSet(g_key,0)==0) return INIT_FAILED;
   }
   Print("GoldLogic M1 research only. Uses broker time 09:00-19:00. Later validation was negative.");
   return INIT_SUCCEEDED;
}

bool M1Claim(const datetime minute)
{
   if(M1Testing()) return true;
   double previous=0;
   if(!GlobalVariableGet(g_key,previous) || previous>=(double)minute ||
      !GlobalVariableSetOnCondition(g_key,(double)minute,previous)) return false;
   GlobalVariablesFlush();
   return true;
}

// Keep managing both tickets even when new entries are blocked or halted.
bool M1Manage(const datetime minute)
{
   bool available=true;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong ticket=PositionGetTicket(i);
      if(ticket==0) { available=false; continue; }
      if(!M1ExecOwn(ticket)) continue;
      datetime opened=(datetime)PositionGetInteger(POSITION_TIME);
      bool intact=M1Protected(ticket);
      if(!intact) M1ExecHalt("Protection missing or changed. Requesting close.");
      if(!intact || opened<=0 || minute/60-opened/60>=InpMinutes || minute%86400>=19*3600+1800)
      {
         available=false;
         if(!M1Close(ticket)) PrintFormat("M1 close not confirmed for %I64u. Will recheck.",ticket);
      }
   }
   return available;
}

bool M1CanAdd(const int side,const MqlTick &tick)
{
   for(int i=OrdersTotal()-1;i>=0;i--)
      if(!OrderGetTicket(i) || OrderGetString(ORDER_SYMBOL)==_Symbol) return false;
   int count=0;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong ticket=PositionGetTicket(i);
      if(!ticket) return false;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol) continue;
      if(!M1Protected(ticket) || ++count>=InpMaxTickets) return false;
      if((PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)!=(side==1)) return false;
      double entry=PositionGetDouble(POSITION_PRICE_OPEN),stop=PositionGetDouble(POSITION_SL);
      double mark=side==1 ? tick.bid : tick.ask;
      if(side*(mark-entry)+1e-9<0.25*MathAbs(entry-stop)) return false;
   }
   return true;
}

// Rebuild today's limits by broker day. Closing deals include commissions
// paid on the corresponding opening deal. Reject unknown or partial histories.
bool M1WithinLimits(const datetime now)
{
   if(!HistorySelect(now-now%86400,now)) return false;
   int entries=0,losses=0;
   long ids[8]={};
   double openingCosts[8]={},volumes[8]={};
   for(int i=0;i<HistoryDealsTotal();i++)
   {
      ulong deal=HistoryDealGetTicket(i);
      if(!deal) return false;
      if(HistoryDealGetString(deal,DEAL_SYMBOL)!=_Symbol) continue;
      long type=HistoryDealGetInteger(deal,DEAL_TYPE);
      if(type!=DEAL_TYPE_BUY && type!=DEAL_TYPE_SELL) continue;
      long id=HistoryDealGetInteger(deal,DEAL_POSITION_ID);
      long kind=HistoryDealGetInteger(deal,DEAL_ENTRY);
      // Match the opening position ID even if a manual close has another magic.
      int j=0;
      while(j<entries && ids[j]!=id) j++;
      if(j==entries && (ulong)HistoryDealGetInteger(deal,DEAL_MAGIC)!=InpMagic) continue;
      long stamp=HistoryDealGetInteger(deal,DEAL_TIME);
      double volume=HistoryDealGetDouble(deal,DEAL_VOLUME);
      if(id<=0 || stamp<=0 || stamp/60>=now/60 || !MathIsValidNumber(volume) || volume<=0) return false;
      double costs=HistoryDealGetDouble(deal,DEAL_COMMISSION)+HistoryDealGetDouble(deal,DEAL_FEE);
      if(kind==DEAL_ENTRY_IN)
      {
         if(now/60-stamp/60<3 || entries>=8 || j!=entries) return false;
         ids[entries]=id;
         volumes[entries]=volume;
         openingCosts[entries++]=costs;
      }
      else if(kind==DEAL_ENTRY_OUT)
      {
         if(j==entries || MathAbs(volumes[j]-volume)>1e-9) return false;
         double net=HistoryDealGetDouble(deal,DEAL_PROFIT)+HistoryDealGetDouble(deal,DEAL_SWAP)
                    +costs+openingCosts[j];
         ids[j]=0;
         if(!MathIsValidNumber(net) || (net<0 && ++losses>=3)) return false;
      }
      else return false;
   }
   if(entries>=8) return false;
   // An entry or exit may still be synchronizing. Defer until the current
   // tickets agree with today's deals in both directions.
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong ticket=PositionGetTicket(i);
      if(!ticket) return false;
      if(!M1ExecOwn(ticket)) continue;
      long id=PositionGetInteger(POSITION_IDENTIFIER);
      int j=0;
      while(j<entries && ids[j]!=id) j++;
      if(id<=0 || j==entries || MathAbs(volumes[j]-PositionGetDouble(POSITION_VOLUME))>1e-9) return false;
      ids[j]=0;
   }
   for(int i=0;i<entries;i++) if(ids[i]!=0) return false;
   return true;
}

double M1Grid(const double value,const int side,const double grid)
{
   return NormalizeDouble(side*MathFloor(side*value/grid+1e-9)*grid,_Digits);
}

bool M1Prices(const M1Setup &plan,const double close,const MqlTick &tick,double &sl,double &tp)
{
   int side=plan.side;
   double grid=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   if(grid<=0 || MathAbs(tick.bid-close)>0.25*plan.atr+1e-9) return false;
   double entry=side==1 ? tick.ask : tick.bid;
   sl=M1Grid(plan.stop,side,grid);
   double risk=side*(entry-sl);
   if(risk<=0 || risk>3*plan.atr+1e-9 || tick.ask-tick.bid>0.12*risk+1e-9) return false;
   double room=InpTargetR*risk;
   if(plan.obstacle>0) room=MathMin(room,side*(plan.obstacle-entry)-0.05*plan.atr);
   tp=M1Grid(entry+side*room,side,grid);
   return side*(tp-entry)+1e-9>=risk;
}

bool M1Load(const datetime minute,M1Setup &plan,double &close)
{
   MqlRates m[200],h[50],four[25],day[1];
   if(CopyRates(_Symbol,PERIOD_M1,1,200,m)!=200 ||
      CopyRates(_Symbol,PERIOD_H1,1,50,h)!=50 ||
      CopyRates(_Symbol,PERIOD_H4,1,25,four)!=25 ||
      CopyRates(_Symbol,PERIOD_D1,1,1,day)!=1) return false;
   if(m[199].time!=minute-60 || m[0].time!=minute-12000 ||
      h[49].time!=minute-minute%3600-3600 || four[24].time!=minute-minute%14400-14400 ||
      day[0].time<minute-minute%86400-4*86400) return false;
   close=m[199].close;
   return M1Evaluate(m,h,four,day,plan);
}

void OnTick()
{
   if(!M1Allowed() || (!M1Testing() && !InpAllowDemoOrders)) return;
   MqlTick tick={};
   if(!SymbolInfoTick(_Symbol,tick) || tick.time<=0) return;
   datetime minute=tick.time-tick.time%60;
   if(!M1Manage(minute) || g_halted || minute<=g_processed) return;
   MqlDateTime parts={};
   if(!TimeToStruct(minute,parts) || parts.day_of_week==0 || parts.day_of_week==6 ||
      parts.hour<9 || parts.hour>=19 || tick.time-minute>=10) return;
   M1Setup plan={};
   double close=0;
   if(!M1Load(minute,plan,close)) return;
   g_processed=minute;
   if(plan.side==0 || (InpSlowLevels && plan.period<100 && plan.confluence==0)) return;
   if(!M1Claim(minute) || !M1WithinLimits(tick.time)) return;
   if(!SymbolInfoTick(_Symbol,tick) || tick.time<minute || tick.time-minute>=10 ||
      !M1CanAdd(plan.side,tick)) return;
   double sl=0,tp=0;
   if(!M1Prices(plan,close,tick,sl,tp)) return;
   PrintFormat("M1 %s SMA%d horizontal=%d level=%.3f ATR=%.3f SL=%.3f TP=%.3f",
               plan.side==1?"BUY":"SELL",plan.period,plan.confluence,plan.level,plan.atr,sl,tp);
   M1Open(plan.side,tick,sl,tp);
}
