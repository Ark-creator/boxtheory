#ifndef GOLDLOGIC_M1_GROUP_MQH
#define GOLDLOGIC_M1_GROUP_MQH

datetime g_groupMinute=0,g_groupBlocked=0;
ulong g_groupClosing[10]={};
int g_groupCount=0;

// Only these tickets can be retried by M1Manage after a group close.
bool M1GroupPending(const ulong ticket)
{
   for(int i=0;i<g_groupCount;i++)
      if(g_groupClosing[i]==ticket) return true;
   return false;
}

// Check one common quote per minute, after mandatory exits. A false result
// blocks entries. A previous close request stays in force even if P&L falls.
bool M1Group(const datetime minute,const MqlTick &tick)
{
   if(InpGroupR==0.0) return true;
   if(!M1Allowed()) return false;
   bool fresh=minute>g_groupMinute;
   if(fresh) g_groupMinute=minute;
   if(g_groupCount>0)
   {
      for(int i=0;i<g_groupCount;i++)
         if(M1ExecOwn(g_groupClosing[i])) return false;
      g_groupCount=0;
   }
   if(minute<=g_groupBlocked) return false;
   if(!fresh) return true;
   if(tick.time<minute || tick.time>=minute+60 || !MathIsValidNumber(tick.bid) ||
      !MathIsValidNumber(tick.ask) || tick.bid<=0 || tick.ask<tick.bid) return false;

   ulong tickets[10]={};
   int count=0;
   double net=0,risk=0,reserve=_Point*InpDeviationPoints+InpFeeUSDPerOz;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong ticket=PositionGetTicket(i);
      if(!ticket) return false;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol || (ulong)PositionGetInteger(POSITION_MAGIC)!=InpMagic) continue;
      if(count>=10 || !M1Protected(ticket)) return false;
      datetime opened=(datetime)PositionGetInteger(POSITION_TIME);
      if(opened<=0 || minute/60-opened/60>=InpMinutes || minute%86400>=19*3600+1800) return false;
      int side=PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY ? 1 : -1;
      double mark=side==1 ? tick.bid : tick.ask;
      double fill=PositionGetDouble(POSITION_PRICE_OPEN),lots=PositionGetDouble(POSITION_VOLUME);
      double sl=PositionGetDouble(POSITION_SL),tp=PositionGetDouble(POSITION_TP);
      // A crossed server bracket may still be settling. Leave it in charge.
      if(!MathIsValidNumber(lots) || lots<=0 || !MathIsValidNumber(fill) || fill<=0 ||
         !MathIsValidNumber(sl) || !MathIsValidNumber(tp) ||
         side*(mark-sl)<=0 || side*(tp-mark)<=0) return false;
      // The fill includes entry slippage. Reserve one exit and the full fee.
      // Contract size cancels when comparing amounts on the same symbol.
      net+=lots*(side*(mark-fill)-reserve);
      risk+=lots*(MathAbs(fill-sl)+reserve);
      tickets[count++]=ticket;
   }
   if(!MathIsValidNumber(net) || !MathIsValidNumber(risk)) return false;
   if(count<2 || risk<=0 || net+1e-9<InpGroupR*risk) return true;

   g_groupBlocked=minute;
   PrintFormat("M1 group exit for %d tickets. Estimated net %.3fR.",count,net/risk);
   for(int i=0;i<count;i++)
   {
      if(M1Close(tickets[i])) continue;
      g_groupClosing[g_groupCount++]=tickets[i];
      PrintFormat("M1 group close not confirmed for %I64u. Will recheck.",tickets[i]);
   }
   return false;
}

#endif
