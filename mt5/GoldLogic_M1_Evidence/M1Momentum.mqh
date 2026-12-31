#ifndef GOLDLOGIC_M1_MOMENTUM_MQH
#define GOLDLOGIC_M1_MOMENTUM_MQH

// M1Evidence already validated the completed bars, oldest first. Modes 5
// and 6 require a separate check of open positions at execution time.
void M1Momentum(const MqlRates &m[],const MqlRates &h[],const MqlRates &four[],
                const MqlRates &day[],M1Setup &out,const int mode)
{
   ZeroMemory(out);
   if(mode<1 || mode>6) return;

   double fast=M1MeanClose(h,25),slow=M1MeanClose(h,50),trend=M1MeanClose(four,25);
   int s=0;
   if(h[50].close>fast && fast>slow && four[25].close>trend) s=1;
   if(h[50].close<fast && fast<slow && four[25].close<trend) s=-1;
   if(s==0) return;

   // Exclude the breakout itself and, in mode 4, the follow-through bar.
   int bar=mode==4 ? 199 : 200;
   int first=bar-(mode==6 ? 10 : 30);
   double edge=s==1 ? m[first].high : m[first].low;
   for(int i=first+1;i<bar;i++)
      edge=s==1 ? MathMax(edge,m[i].high) : MathMin(edge,m[i].low);
   double close=m[200].close;
   if(mode==4 && (s*(close-m[200].open)<=0 ||
      s*(close-(s==1 ? m[199].high : m[199].low))<=0)) return;
   if(mode==3)
   {
      datetime decision=m[200].time+60;
      int elapsed=(int)(decision%300);
      int last=200-elapsed/60;
      if(m[last-4].time!=decision-elapsed-300 || m[last].time+60!=decision-elapsed ||
         s*(m[last].close-m[last-4].open)<=0 || !M1ClosedBodyAgrees(m,15,s)) return;
   }

   MqlRates current[200];
   for(int i=0;i<200;i++) current[i]=m[i+1];
   double atr=M1TrueRangeMean(current);
   double width=m[200].high-m[200].low;
   if(atr<=0 || width<=0 || width>2.5*atr) return;
   // M1TrueRangeMean reads indices 186..199. On m this ends one minute
   // before the current close, so the follow-through cannot alter the test.
   double breakoutATR=mode==4 ? M1TrueRangeMean(m) : atr;
   double range=m[bar].high-m[bar].low;
   double tail=s==1 ? m[bar].high-m[bar].close : m[bar].close-m[bar].low;
   if(breakoutATR<=0 || range<=0 || range>2.5*breakoutATR || tail>0.25*range+1e-9 ||
      s*(m[bar].close-edge)+1e-9<0.10*breakoutATR ||
      s*(m[bar].close-m[bar].open)+1e-9<0.75*breakoutATR) return;

   // Use the most recently completed candle for the actual stop and barriers.
   out.side=s;
   out.period=1;
   out.level=edge;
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
}

#endif
