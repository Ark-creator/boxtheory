#ifndef GOLDLOGIC_M1_IMPULSE_MQH
#define GOLDLOGIC_M1_IMPULSE_MQH

// Include after M1Confirm and M1Activity. Models 0 and 1 are the existing
// round 19 and local15 plans. Models 2, 3 and 4 add breakout, momentum or
// both to round 19. Model 5 adds both to local15. Original plans win ties.
bool M1Impulse(const MqlRates &m[],const MqlRates &h[],const MqlRates &four[],
               const MqlRates &day[],M1Setup &out,const int mode)
{
   if(mode<0 || mode>5) { ZeroMemory(out); return false; }
   if(!M1Activity(m,h,four,day,out,(mode==1 || mode==5) ? 2 : 0)) return false;
   if(mode<2 || out.side!=0) return true;

   double fast=M1MeanClose(h,25),slow=M1MeanClose(h,50),trend=M1MeanClose(four,25);
   int s=0;
   if(h[50].close>fast && fast>slow && four[25].close>trend) s=1;
   if(h[50].close<fast && fast<slow && four[25].close<trend) s=-1;
   if(s==0) return true;

   MqlRates current[200];
   for(int i=0;i<200;i++) current[i]=m[i+1];
   double atr=M1TrueRangeMean(current);
   double close=m[200].close;
   double width=m[200].high-m[200].low;
   double body=s*(close-m[200].open);
   if(atr<=0 || width<=0 || width>2.5*atr || body<=0) return true;

   double prior=s*(m[199].close-m[199].open);
   if(mode!=3 && prior>0)
   {
      // Volatility and the 20-bar edge must both predate the breakout.
      double total=0.0;
      for(int i=185;i<=198;i++)
         total+=MathMax(m[i].high,m[i-1].close)-MathMin(m[i].low,m[i-1].close);
      double before=MathRound(total/14.0*1e8)/1e8;
      double range=m[199].high-m[199].low;
      double edge=s==1 ? m[179].high : m[179].low;
      for(int i=180;i<=198;i++)
         edge=s==1 ? MathMax(edge,m[i].high) : MathMin(edge,m[i].low);
      if(range+1e-9<1.5*before || prior+1e-9<0.60*range ||
         s*(m[199].close-edge)<=0 || s*(close-m[199].close)<=0) return true;
      out.level=edge;
   }
   else if(mode!=2 && prior<0)
   {
      // Only the latest fully closed broker M5 and M15 bodies qualify.
      datetime decision=m[200].time+60;
      int last=200-(int)(decision%300)/60;
      double wick=s==1 ? m[199].high : m[199].low;
      if(s*(m[last].close-m[last-4].open)<=0 || !M1ClosedBodyAgrees(m,15,s) ||
         s*(close-wick)<=0 || body+1e-9<0.5*atr) return true;
      out.level=wick;
   }
   else return true;

   out.side=s;
   out.atr=atr;
   M1Horizontal(current,current,139,198,out);
   M1Horizontal(current,h,45,50,out);
   M1Horizontal(current,day,0,0,out);
   out.confluence=0;
   double swing=s==1 ? m[196].low : m[196].high;
   for(int i=197;i<=200;i++)
      swing=s==1 ? MathMin(swing,m[i].low) : MathMax(swing,m[i].high);
   out.stop=s==1 ? MathMin(close-1.2*atr,swing-0.25*atr)
                 : MathMax(close+1.2*atr,swing+0.25*atr);
   return true;
}

#endif
