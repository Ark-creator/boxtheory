#property strict
#property version "1.10"
#property description "GoldLogic M1 Evidence. Independent trades on hedging accounts. Strategy Tester only."

enum EvidenceModel
{
   Baseline19=0,      // Round 19
   LocalRange15=1,    // Round 19 plus 15-minute failed breaks
   Study9=2           // Round 9 morning range and afternoon shock
};
enum EntryPolicy
{
   Classic19=0,        // Original same-side rules
   Independent=1,      // New signals, either direction
   Covered=2,          // Same-side adds must cover costs
   SwingOverlap=3,     // Independent plus opposite swings while open
   Selective=4,        // Covered adds and a hedge at +0.5R or higher
   SingleHedge=5,      // Covered adds and a hedge at any open P&L
   LossHedge=6,        // Covered adds and a hedge at -0.5R or lower
   StrongAdd=7         // Require +0.5R for both adds and hedges
};
input EvidenceModel InpModel=Baseline19;    // Entry comparison
input EntryPolicy InpPolicy=SwingOverlap;   // Entries while trades are open
input double InpTargetR=3.0;                 // Target cap (2R, 3R, 4R or 5R)
input double InpGroupR=0.0;                  // Group net exit (0 off, 0.25, 0.50 or 1R)
input int    InpMinutes=30;                  // Time limit (30, 60 or 90 minutes)
input int    InpEntryFilter=0;               // Add flags 1 body, 2 M5, 4 SMA, 8 costs, 16 room
input int    InpMomentum=0;                  // 0 off, 1 only, 2 extra, 3 M5/M15, 4 follow, 5/6 add
input double InpAddR=0.0;                    // Add threshold (0, 0.5, 1R or 0.25R for study 21 only)
input int    InpExecutionStudy=0;            // 0 unchanged, 6 adaptive, 9 later, 21 adaptive with 0.25R adds
input int    InpMaxTickets=10;               // Concurrent positions (1 to 10)
input double InpRiskPercent=0.50;             // Planned risk per trade (%) up to 2
input double InpFeeUSDPerOz=0.07;            // Round-trip fee reserve for sizing
input uint   InpDeviationPoints=10;
const ulong  InpMagic=2612261;

bool g_halted=false;
datetime g_processed=0;

#include "M1Confirm.mqh"
#include "M1Activity.mqh"
#include "M1Evidence.mqh"
#include "M1Momentum.mqh"
#include "M1Execution.mqh"
#include "M1Group.mqh"

int OnInit()
{
   if(!M1Allowed())
   {
      Print("Strategy Tester only. Requires non-FIFO hedging.");
      return INIT_FAILED;
   }
   if(_Period!=PERIOD_M1 || SymbolInfoString(_Symbol,SYMBOL_CURRENCY_BASE)!="XAU" ||
      SymbolInfoString(_Symbol,SYMBOL_CURRENCY_PROFIT)!="USD" ||
      SymbolInfoInteger(_Symbol,SYMBOL_CHART_MODE)!=SYMBOL_CHART_MODE_BID ||
      SymbolInfoInteger(_Symbol,SYMBOL_SUBSCRIPTION_DELAY))
   { Print("Attach to a non-delayed, bid-based USD gold M1 chart."); return INIT_FAILED; }
   if(!MathIsValidNumber(InpRiskPercent) || InpRiskPercent<=0 || InpRiskPercent>2.00 ||
      InpMaxTickets<1 || InpMaxTickets>10 ||
      InpPolicy<Classic19 || InpPolicy>StrongAdd ||
      (InpTargetR!=2.0 && InpTargetR!=3.0 && InpTargetR!=4.0 && InpTargetR!=5.0) ||
      (InpMinutes!=30 && InpMinutes!=60 && InpMinutes!=90) || InpEntryFilter<0 || InpEntryFilter>31 ||
      InpMomentum<0 || InpMomentum>6 ||
      (InpExecutionStudy==0 && InpAddR!=0.0 && InpAddR!=0.5 && InpAddR!=1.0) ||
      (InpExecutionStudy!=0 && InpExecutionStudy!=6 && InpExecutionStudy!=9 && InpExecutionStudy!=21) ||
      (InpExecutionStudy!=0 && (InpMomentum!=3 || InpAddR!=(InpExecutionStudy==21 ? 0.25 : 0.5) || InpGroupR!=0.0 ||
       InpMinutes!=60 || InpTargetR!=4.0 || InpEntryFilter!=0 || InpRiskPercent!=0.5 || InpMaxTickets!=10)) ||
      ((InpMomentum!=0 || InpAddR!=0.0 || InpMinutes==90 || InpTargetR==5.0) &&
       (InpModel!=Baseline19 || InpPolicy!=Covered)) ||
      (InpGroupR!=0.0 && InpGroupR!=0.25 && InpGroupR!=0.50 && InpGroupR!=1.0) ||
      !MathIsValidNumber(InpFeeUSDPerOz) || InpFeeUSDPerOz<0 ||
      (InpModel!=Baseline19 && InpModel!=Study9 && InpModel!=LocalRange15))
      return INIT_PARAMETERS_INCORRECT;
   if(AccountInfoInteger(ACCOUNT_LEVERAGE)!=500)
      Print("Use 1:500 leverage for this study. OrderCheck uses actual tester margin.");
   if(InpPolicy!=Classic19 && !AccountInfoInteger(ACCOUNT_HEDGE_ALLOWED))
      Print("Opposite positions disabled by tester account. Only same-side entries will be allowed.");
   Print("M1 Evidence test ",EnumToString(InpModel),", ",EnumToString(InpPolicy),". Risk per ticket ",InpRiskPercent,
         "%. Target cap ",InpTargetR,"R. Group exit ",InpGroupR,"R. Slots ",InpMaxTickets,". Daily entries ",
         (InpMaxTickets>8 ? InpMaxTickets : 8),". Entry filter ",InpEntryFilter,". Time limit ",InpMinutes,
         " minutes. Momentum ",InpMomentum,". Add threshold ",InpAddR,
         "R. Execution study ",InpExecutionStudy,". Broker entries ",
         (InpExecutionStudy==9 ? "14:00" : "09:00"),"-19:00. Flat by 19:30.");
   return INIT_SUCCEEDED;
}

// Keep managing all tickets even when new entries are blocked or halted.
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
      bool pending=M1GroupPending(ticket);
      if(!intact) M1ExecHalt("Protection missing or changed. Requesting close.");
      if(pending || !intact || opened<=0 || minute/60-opened/60>=InpMinutes || minute%86400>=19*3600+1800)
      {
         available=false;
         if(pending) g_groupBlocked=minute;
         if(!M1Close(ticket)) PrintFormat("M1 close not confirmed for %I64u. Will recheck.",ticket);
      }
   }
   return available;
}

bool M1CanAdd(const int side,const MqlTick &tick,const bool swing=false,const bool momentum=false)
{
   bool filtered=InpPolicy>=Selective;
   bool addOnly=momentum && InpMomentum>=5;
   if((momentum && (InpMomentum==0 || swing)) || (!momentum && InpMomentum==1)) return false;
   if((filtered || momentum || InpAddR>0) && (!MathIsValidNumber(tick.bid) || !MathIsValidNumber(tick.ask) ||
      tick.bid<=0 || tick.ask<tick.bid)) return false;
   for(int i=OrdersTotal()-1;i>=0;i--)
      if(!OrderGetTicket(i) || OrderGetString(ORDER_SYMBOL)==_Symbol) return false;
   int count=0;
   bool opposite=false,same=false;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong ticket=PositionGetTicket(i);
      if(!ticket) return false;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol) continue;
      if(!M1Protected(ticket) || ++count>=InpMaxTickets) return false;
      if((PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)!=(side==1))
      {
         if(addOnly || InpAddR>0 || InpPolicy==Classic19 || !AccountInfoInteger(ACCOUNT_HEDGE_ALLOWED)) return false;
         if(filtered)
         {
            // Value the existing ticket at its executable exit price.
            double fill=PositionGetDouble(POSITION_PRICE_OPEN),sl=PositionGetDouble(POSITION_SL);
            double reserve=_Point*InpDeviationPoints+InpFeeUSDPerOz;
            double quote=side==1 ? tick.ask : tick.bid;
            double net=-side*(quote-fill)-reserve;
            double halfRisk=0.5*(MathAbs(fill-sl)+reserve);
            if(same || !MathIsValidNumber(net) || !MathIsValidNumber(halfRisk)) return false;
            if(InpPolicy==LossHedge)
            {
               if(net> -halfRisk+1e-9) return false;
            }
            else if(InpPolicy!=SingleHedge && net+1e-9<halfRisk) return false;
         }
         opposite=true;
         continue;
      }
      if(InpPolicy==Independent || InpPolicy==SwingOverlap) continue;
      if(filtered && (opposite || swing)) return false;
      same=true;
      double entry=PositionGetDouble(POSITION_PRICE_OPEN),stop=PositionGetDouble(POSITION_SL);
      double mark=side==1 ? tick.bid : tick.ask;
      double minimum=InpPolicy==Classic19 ? 0.25*MathAbs(entry-stop) : _Point*InpDeviationPoints+InpFeeUSDPerOz;
      if(InpPolicy==StrongAdd) minimum+=0.5*(MathAbs(entry-stop)+minimum);
      // Covered entries reserve exit slippage and fees. Each existing trade
      // must individually clear the chosen fraction of its original risk.
      if(InpAddR>0) minimum+=InpAddR*(MathAbs(entry-stop)+minimum);
      if(!MathIsValidNumber(minimum) || side*(mark-entry)+1e-9<minimum) return false;
   }
   if(addOnly && !same) return false;
   return !swing || (InpPolicy>=SwingOverlap && opposite);
}

// Rebuild today's limits by broker day. Closing deals include commissions
// paid on the corresponding opening deal. Reject unknown or partial histories.
bool M1WithinLimits(const datetime now)
{
   if(!HistorySelect(now-now%86400,now)) return false;
   int entries=0,losses=0;
   // Keep earlier presets at eight daily entries. Allow nine or ten slots to fill.
   int dailyLimit=InpMaxTickets>8 ? InpMaxTickets : 8;
   long ids[10]={};
   double openingCosts[10]={},volumes[10]={};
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
         if((InpPolicy==Classic19 && now/60-stamp/60<3) || entries>=dailyLimit || j!=entries) return false;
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
   if(entries>=dailyLimit) return false;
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

bool M1Prices(const M1Setup &plan,const double close,const MqlTick &tick,double &sl,double &tp,const double width=0)
{
   int side=plan.side;
   double grid=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   if(grid<=0 || MathAbs(tick.bid-close)>0.25*plan.atr+1e-9) return false;
   double entry=side==1 ? tick.ask : tick.bid;
   bool adaptive=(InpExecutionStudy==6 || InpExecutionStudy==21) && width+1e-9>=1.5*plan.atr;
   sl=M1Grid(plan.stop-(adaptive ? side*0.15*plan.atr : 0.0),side,grid);
   double risk=side*(entry-sl);
   if(risk<=0 || risk>3*plan.atr+1e-9 || tick.ask-tick.bid>0.12*risk+1e-9) return false;
   double room=(adaptive ? 3.0 : InpTargetR)*risk;
   if(plan.obstacle>0) room=MathMin(room,side*(plan.obstacle-entry)-0.05*plan.atr);
   tp=M1Grid(entry+side*room,side,grid);
   // Test the final tradable bracket. Spread is already in the quote-to-stop
   // distance. Reserve both fills and the round-trip fee once per outcome.
   double reserve=2.0*_Point*InpDeviationPoints+InpFeeUSDPerOz;
   if((InpEntryFilter & 8)!=0 && tick.ask-tick.bid+reserve>0.12*(risk+reserve)+1e-9) return false;
   if((InpEntryFilter & 16)!=0 && side*(tp-entry)-reserve+1e-9<2.0*(risk+reserve)) return false;
   return side*(tp-entry)+1e-9>=risk;
}

// Use only the continuous, completed M1 bars already checked by M1Evidence.
bool M1EntryPasses(const MqlRates &m[],const M1Setup &plan)
{
   int side=plan.side;
   if((InpEntryFilter & 1)!=0)
   {
      double width=m[200].high-m[200].low;
      double tail=side==1 ? m[200].high-m[200].close : m[200].close-m[200].low;
      if(width<=0 || tail>0.25*width+1e-9 ||
         side*(m[200].close-m[200].open)+1e-9<0.5*plan.atr) return false;
   }
   if((InpEntryFilter & 2)!=0)
   {
      datetime decision=m[200].time+60;
      int elapsed=(int)(decision%300);
      int last=200-elapsed/60;
      int first=last-4;
      if(m[first].time!=decision-elapsed-300 || m[last].time+60!=decision-elapsed ||
         side*(m[last].close-m[first].open)<=0) return false;
   }
   if((InpEntryFilter & 4)!=0 && side*(M1MeanClose(m,25)-M1MeanClose(m,50))<=0) return false;
   return true;
}

bool M1Load(const datetime minute,M1Setup &plan,double &close,double &width)
{
   // A second closed candle can straddle an hourly boundary. Fetch one
   // additional completed bar per timeframe for the earlier rejection.
   MqlRates m[201],h[51],four[26],day[1];
   if(CopyRates(_Symbol,PERIOD_M1,1,201,m)!=201 ||
      CopyRates(_Symbol,PERIOD_H1,1,51,h)!=51 ||
      CopyRates(_Symbol,PERIOD_H4,1,26,four)!=26 ||
      CopyRates(_Symbol,PERIOD_D1,1,1,day)!=1) return false;
   if(m[200].time!=minute-60 || m[1].time!=minute-12000 ||
      h[50].time!=minute-minute%3600-3600 || four[25].time!=minute-minute%14400-14400 ||
      day[0].time<minute-minute%86400-4*86400) return false;
   close=m[200].close;
   width=m[200].high-m[200].low;
   if(!M1Evidence(m,h,four,day,plan,(int)InpModel)) return false;
   if(InpMomentum==1 || (InpMomentum>1 && plan.side==0))
      M1Momentum(m,h,four,day,plan,InpMomentum);
   if(plan.side==0 && InpPolicy>=SwingOverlap && PositionsTotal()>0)
      M1OppositeSwing(m,h,day,plan);
   // Filtering an existing regular signal must not trigger a swing fallback.
   if(plan.side!=0 && !M1EntryPasses(m,plan)) ZeroMemory(plan);
   return true;
}

void OnTick()
{
   if(!M1Allowed()) return;
   MqlTick tick={};
   if(!SymbolInfoTick(_Symbol,tick) || tick.time<=0) return;
   datetime minute=tick.time-tick.time%60;
   bool available=M1Manage(minute);
   if(!M1Group(minute,tick) || !available || g_halted || minute<=g_processed) return;
   MqlDateTime parts={};
   if(!TimeToStruct(minute,parts) || parts.day_of_week==0 || parts.day_of_week==6 ||
      parts.hour<9 || parts.hour>=19 || tick.time-minute>=10) return;
   if(InpExecutionStudy==9 && parts.hour<14) return;
   M1Setup plan={};
   double close=0,width=0;
   if(!M1Load(minute,plan,close,width)) return;
   g_processed=minute;
   if(plan.side==0) return;
   if(!M1WithinLimits(tick.time)) return;
   if(!SymbolInfoTick(_Symbol,tick) || tick.time<minute || tick.time-minute>=10 ||
      !M1CanAdd(plan.side,tick,plan.period<0,plan.period==1)) return;
   double sl=0,tp=0;
   if(!M1Prices(plan,close,tick,sl,tp,width)) return;
   string setup=plan.period<0 ? "opposite swing" :
                plan.period==1 ? "momentum breakout" :
                (plan.period==0 ? "range setup" : "confirmed SMA"+IntegerToString(plan.period)+" pullback");
   PrintFormat("M1 Evidence %s %s level=%.3f ATR=%.3f SL=%.3f TP=%.3f",
               plan.side==1?"BUY":"SELL",setup,plan.level,plan.atr,sl,tp);
   M1Open(plan.side,tick,sl,tp);
}
