#property strict
#property version "1.00"
#property description "GoldLogic M1 Impulse. Experimental entries and exits. Strategy Tester only."

enum ImpulseModel
{
   Baseline19=0,       // Round 19
   Local15=1,          // Local 15
   Breakout=2,         // Breakout
   Momentum=3,         // Momentum
   Both=4,             // Both
   Active=5            // Active
};
enum ImpulseExit
{
   Fixed2R=0,          // Fixed, 2R cap
   Trail2R=1,          // Trail, 2R cap
   Half2R=2,           // Half, 2R cap
   HalfTrail2R=3,      // Half and trail, 2R cap
   Fixed3R=4,          // Fixed, 3R cap
   HalfTrail3R=5       // Half and trail, 3R cap
};
input ImpulseModel InpModel=Baseline19;     // Entry comparison
input ImpulseExit InpExit=Fixed2R;          // Exit comparison
const int    InpMinutes=30;
const int    InpMaxTickets=2;
const double InpRiskPercent=0.10;
input double InpFeeUSDPerOz=0.07;            // Round-trip fee reserve for sizing
input uint   InpDeviationPoints=10;
const ulong  InpMagic=2612173;

bool g_halted=false;
datetime g_processed=0;

#include "M1Confirm.mqh"
#include "M1Activity.mqh"
#include "M1Impulse.mqh"
#include "M1Execution.mqh"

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
   if(!MathIsValidNumber(InpFeeUSDPerOz) || InpFeeUSDPerOz<0 ||
      InpModel<Baseline19 || InpModel>Active || InpExit<Fixed2R || InpExit>HalfTrail3R)
      return INIT_PARAMETERS_INCORRECT;
   if(M1UsesHalf() && MathAbs(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP)-0.01)>1e-9)
   { Print("Half exits require the study's 0.01 lot step."); return INIT_FAILED; }
   if(AccountInfoInteger(ACCOUNT_LEVERAGE)!=500)
      Print("Warning: use 1:500 leverage for comparison. OrderCheck uses actual tester margin.");
   Print("M1 Impulse test ",EnumToString(InpModel)," / ",EnumToString(InpExit),". Broker time 09:00-19:00.");
   return INIT_SUCCEEDED;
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
      int slot=M1Slot(ticket);
      if(slot>=0 && m1_brackets[slot].closing) { available=false; continue; }
      datetime opened=(datetime)PositionGetInteger(POSITION_TIME);
      bool intact=M1Protected(ticket);
      if(!intact) M1ExecHalt("Protection missing or changed. Requesting close.");
      if(!intact || opened<=0 || minute/60-opened/60>=InpMinutes || minute%86400>=19*3600+1800)
      {
         available=false;
         M1Close(ticket);
      }
   }
   // Server brackets and all time exits take priority over adjustments.
   if(!g_halted && (M1UsesHalf() || M1UsesTrail()))
   {
      for(int i=0;i<2;i++)
      {
         ulong ticket=m1_brackets[i].ticket;
         if(!M1ExecOwn(ticket) || m1_brackets[i].closing || m1_brackets[i].managed>=minute) continue;
         datetime opened=(datetime)PositionGetInteger(POSITION_TIME);
         if(opened<=0 || minute/60<=opened/60 || minute/60-opened/60>=InpMinutes ||
            minute%86400>=19*3600+1800) continue;
         m1_brackets[i].managed=minute;
         if(!M1Adjust(i,minute)) available=false;
         if(g_halted) return false;
      }
   }
   return available && minute!=m1_last_partial;
}

bool M1CanAdd(const int side,const MqlTick &tick)
{
   if(tick.time-tick.time%60==m1_last_partial) return false;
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
      int slot=M1Slot(ticket);
      if(slot<0) return false;
      double mark=side==1 ? tick.bid : tick.ask;
      if(side*(mark-m1_brackets[slot].entry)+1e-9<0.25*m1_brackets[slot].risk) return false;
   }
   return true;
}

// Sum realized proceeds and costs by position. A partial exit does not
// settle the daily loss count until the remaining volume reaches zero.
bool M1WithinLimits(const datetime now)
{
   if(!HistorySelect(now-now%86400,now)) return false;
   int entries=0,losses=0;
   long ids[8]={};
   double net[8]={},volumes[8]={};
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
      double value=HistoryDealGetDouble(deal,DEAL_COMMISSION)+HistoryDealGetDouble(deal,DEAL_FEE)
                   +HistoryDealGetDouble(deal,DEAL_PROFIT)+HistoryDealGetDouble(deal,DEAL_SWAP);
      if(!MathIsValidNumber(value)) return false;
      if(kind==DEAL_ENTRY_IN)
      {
         if(now/60-stamp/60<3 || entries>=8 || j!=entries) return false;
         ids[entries]=id;
         volumes[entries]=volume;
         net[entries++]=value;
      }
      else if(kind==DEAL_ENTRY_OUT)
      {
         if(j==entries || volume>volumes[j]+1e-9) return false;
         volumes[j]-=volume;
         net[j]+=value;
         if(volumes[j]<=1e-9)
         {
            ids[j]=0;
            if(net[j]<-1e-9 && ++losses>=3) return false;
         }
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

bool M1Prices(const M1Setup &plan,const double close,const MqlTick &tick,double &sl,double &tp)
{
   int side=plan.side;
   double grid=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   if(grid<=0 || MathAbs(tick.bid-close)>0.25*plan.atr+1e-9) return false;
   double entry=side==1 ? tick.ask : tick.bid;
   sl=M1Grid(plan.stop,side,grid);
   double risk=side*(entry-sl);
   if(risk<=0 || risk>3*plan.atr+1e-9 || tick.ask-tick.bid>0.12*risk+1e-9) return false;
   double room=(InpExit==Fixed3R || InpExit==HalfTrail3R ? 3.0 : 2.0)*risk;
   if(plan.obstacle>0) room=MathMin(room,side*(plan.obstacle-entry)-0.05*plan.atr);
   tp=M1Grid(entry+side*room,side,grid);
   return side*(tp-entry)+1e-9>=risk;
}

bool M1Load(const datetime minute,M1Setup &plan,double &close)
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
   return M1Impulse(m,h,four,day,plan,(int)InpModel);
}

void OnTick()
{
   if(!M1Allowed()) return;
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
   if(plan.side==0) return;
   if(!M1WithinLimits(tick.time)) return;
   if(!SymbolInfoTick(_Symbol,tick) || tick.time<minute || tick.time-minute>=10 ||
      !M1CanAdd(plan.side,tick)) return;
   double sl=0,tp=0;
   if(!M1Prices(plan,close,tick,sl,tp)) return;
   string setup=plan.period==0 ? "range setup" : "confirmed SMA"+IntegerToString(plan.period)+" pullback";
   PrintFormat("M1 Impulse %s %s level=%.3f ATR=%.3f SL=%.3f TP=%.3f",
               plan.side==1?"BUY":"SELL",setup,plan.level,plan.atr,sl,tp);
   M1Open(plan.side,tick,sl,tp);
}
