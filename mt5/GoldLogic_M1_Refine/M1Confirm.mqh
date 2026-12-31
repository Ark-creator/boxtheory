#ifndef GOLDLOGIC_M1_REFINE_MQH
#define GOLDLOGIC_M1_REFINE_MQH

#include "M1Signal.mqh"

// Reconstruct the rejection decision one minute earlier. At an H1 or H4
// boundary the final higher bar was still forming when the rejection closed.
bool M1PreviousRejection(const MqlRates &m[],const MqlRates &h[],const MqlRates &four[],
                         const MqlRates &day[],M1Setup &prior)
{
   ZeroMemory(prior);
   datetime previous=m[200].time;
   if(previous%86400<9*3600 || previous-m[0].time!=200*60) return true;
   int hourly=h[50].time+3600<=previous ? 1 : 0;
   int higher=four[25].time+14400<=previous ? 1 : 0;
   if(h[hourly+49].time!=previous-previous%3600-3600 ||
      four[higher+24].time!=previous-previous%14400-14400) return true;
   MqlRates pm[200];
   MqlRates ph[50];
   MqlRates pf[25];
   for(int i=0;i<200;i++) pm[i]=m[i];
   for(int i=0;i<50;i++) ph[i]=h[hourly+i];
   for(int i=0;i<25;i++) pf[i]=four[higher+i];
   return M1Evaluate(pm,ph,pf,day,prior);
}

// m[1..200] are consecutive closed minutes. Strip the unfinished portion
// of the current broker bucket before comparing its predecessor's endpoints.
bool M1ClosedBodyAgrees(const MqlRates &m[],int minutes,int side)
{
   if(minutes!=15 && minutes!=30) return false;
   datetime decision=m[200].time+60;
   int span=minutes*60;
   int elapsed=(int)(decision%span);
   int last=200-elapsed/60;
   int first=last+1-minutes;
   if(m[first].time!=decision-elapsed-span || m[last].time+60!=decision-elapsed) return false;
   return side*(m[last].close-m[first].open)>0;
}

// Closed broker bars, oldest first. The caller enforces the weekday session
// (09:00 to before 19:00) and checks the latest bar against the live quote.
// Invalid history returns false. A valid HOLD leaves every output field zero.
bool M1Confirm(const MqlRates &m[],const MqlRates &h[],const MqlRates &four[],
               const MqlRates &day[],M1Setup &out)
{
   ZeroMemory(out);
   if(!M1ValidBars(m,201,60) || !M1ValidBars(h,51,3600) ||
      !M1ValidBars(four,26,14400) || !M1ValidBars(day,1,86400)) return false;
   datetime decision=m[200].time+60;
   if(decision-m[1].time!=200*60 || h[50].time+3600>decision ||
      four[25].time+14400>decision || day[0].time+86400>decision) return false;

   double fast=M1MeanClose(h,25),slow=M1MeanClose(h,50),trend=M1MeanClose(four,25);
   int s=0;
   if(h[50].close>fast && fast>slow && four[25].close>trend) s=1;
   if(h[50].close<fast && fast<slow && four[25].close<trend) s=-1;
   if(s==0) return true;

   MqlRates current[200];
   for(int i=0;i<200;i++) current[i]=m[i+1];
   double atr=M1TrueRangeMean(current);
   double width=m[200].high-m[200].low;
   double close=m[200].close;
   if(atr<=0 || width<=0 || width>2.5*atr) return true;

   if(atr<2.0)
   {
      // Require the next directional close beyond the rejection candle.
      double wick=s==1 ? m[199].high : m[199].low;
      if(s*(close-m[200].open)<=0 || s*(close-wick)<=0) return true;
      M1Setup prior={};
      if(!M1PreviousRejection(m,h,four,day,prior)) return false;
      if(prior.side!=s || prior.period<100) return true;
      out.side=s;
      out.level=prior.level;
      out.period=prior.period;
   }
   else
   {
      // Fade a failed breakout of the 30 bars BEFORE the last two candles.
      if(decision%86400<14*3600) return true;
      double edge=s==1 ? m[169].high : m[169].low;
      for(int i=170;i<=198;i++)
         edge=s==1 ? MathMax(edge,m[i].high) : MathMin(edge,m[i].low);
      if(s*(m[199].close-edge)<=0 || s*(m[199].close-m[199].open)<=0 ||
         s*(close-m[200].open)>=0 || s*(close-edge)>=0) return true;
      // Both completed bodies must agree with the breakout, opposite the fade.
      if(!M1ClosedBodyAgrees(m,15,s) || !M1ClosedBodyAgrees(m,30,s)) return true;
      out.side=-s;
      out.level=edge;
   }

   // Recompute opposing barriers and stops as of the confirmation close.
   // A horizontal touch never substitutes for a slow SMA in this version.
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
