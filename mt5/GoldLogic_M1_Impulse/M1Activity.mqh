#ifndef GOLDLOGIC_M1_ACTIVITY_MQH
#define GOLDLOGIC_M1_ACTIVITY_MQH

// Include after M1Confirm.mqh. Mode 0 keeps round 19, mode 1 adds an M5
// sweep and reclaim, and mode 2 adds a local failed breakout. An existing
// round 19 signal always wins, including if a later execution check rejects it.
bool M1Activity(const MqlRates &m[],const MqlRates &h[],const MqlRates &four[],
                const MqlRates &day[],M1Setup &out,const int mode)
{
   if(!M1Confirm(m,h,four,day,out)) return false;
   if(mode<0 || mode>2) { ZeroMemory(out); return false; }
   if(mode==0 || out.side!=0) return true;

   MqlRates current[200];
   for(int i=0;i<200;i++) current[i]=m[i+1];
   double atr=M1TrueRangeMean(current);
   double width=m[200].high-m[200].low;
   double close=m[200].close;
   if(atr<2.0 || width<=0 || width>2.5*atr) return true;

   int s=0;
   if(mode==1)
   {
      double fast=M1MeanClose(h,25),slow=M1MeanClose(h,50),trend=M1MeanClose(four,25);
      if(h[50].close>fast && fast>slow && four[25].close>trend) s=1;
      if(h[50].close<fast && fast<slow && four[25].close<trend) s=-1;
      if(s==0) return true;

      // The latest aligned M5 that closed before the first setup candle
      // opened. Neither setup minute may contribute to this level.
      int end=199-(int)(m[199].time%300)/60;
      double level=s==1 ? m[end-5].low : m[end-5].high;
      for(int i=end-4;i<end;i++)
         level=s==1 ? MathMin(level,m[i].low) : MathMax(level,m[i].high);
      double touch=s==1 ? m[199].low : m[199].high;
      double wick=s==1 ? m[199].high : m[199].low;
      if(s*(touch-level)>=0 || s*(m[199].close-level)<=0 ||
         s*(m[199].close-m[199].open)<=0 || s*(close-m[200].open)<=0 ||
         s*(close-wick)<=0) return true;
      out.side=s;
      out.level=level;
   }
   else
   {
      // Use the last closed M15 and M30 bodies, regardless of H1/H4 trend.
      if(M1ClosedBodyAgrees(m,15,1)) s=1;
      if(M1ClosedBodyAgrees(m,15,-1)) s=-1;
      if(s==0 || !M1ClosedBodyAgrees(m,30,s)) return true;
      double edge=s==1 ? m[184].high : m[184].low;
      for(int i=185;i<=198;i++)
         edge=s==1 ? MathMax(edge,m[i].high) : MathMin(edge,m[i].low);
      if(s*(m[199].close-edge)<=0 || s*(m[199].close-m[199].open)<=0 ||
         s*(close-m[200].open)>=0 || s*(close-edge)>=0) return true;
      out.side=-s;
      out.level=edge;
   }

   out.atr=atr;
   M1Horizontal(current,current,139,198,out);
   M1Horizontal(current,h,45,50,out);
   M1Horizontal(current,day,0,0,out);
   out.confluence=0;
   double swing=out.side==1 ? m[196].low : m[196].high;
   for(int i=197;i<=200;i++)
      swing=out.side==1 ? MathMin(swing,m[i].low) : MathMax(swing,m[i].high);
   out.stop=out.side==1 ? MathMin(close-1.2*atr,swing-0.25*atr)
                        : MathMax(close+1.2*atr,swing+0.25*atr);
   return true;
}

#endif
