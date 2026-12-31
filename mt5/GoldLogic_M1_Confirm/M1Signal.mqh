#ifndef GOLDLOGIC_M1_SIGNAL_MQH
#define GOLDLOGIC_M1_SIGNAL_MQH

// Prices and opening times are broker bid candles, oldest to newest.
// The caller enforces freshness, market sessions, gaps and M1 closure.
struct M1Setup
{
   int side;
   double atr;
   double stop;
   double obstacle;
   double level;
   int period;       // SMA length, or 0 for a horizontal level
   int confluence;   // 1 when the same candle also rejects a horizontal level
};

bool M1ValidBars(const MqlRates &bars[],int count,int seconds)
{
   if(ArraySize(bars)!=count || ArrayGetAsSeries(bars)) return false;
   for(int i=0;i<count;i++)
   {
      if(bars[i].time<=0 || (long)bars[i].time%seconds!=0 ||
         (i>0 && bars[i].time<=bars[i-1].time)) return false;
      if(!MathIsValidNumber(bars[i].open) || !MathIsValidNumber(bars[i].close) ||
         !MathIsValidNumber(bars[i].high) || !MathIsValidNumber(bars[i].low) ||
         bars[i].low<=0 || bars[i].low>MathMin(bars[i].open,bars[i].close) ||
         bars[i].high<MathMax(bars[i].open,bars[i].close)) return false;
   }
   return true;
}

double M1MeanClose(const MqlRates &bars[],int count)
{
   int size=ArraySize(bars);
   double sum=0.0;
   for(int i=size-count;i<size;i++) sum+=bars[i].close;
   return MathRound(sum/count*1e8)/1e8;
}

double M1TrueRangeMean(const MqlRates &m[])
{
   double sum=0.0;
   for(int i=186;i<200;i++)
      sum+=MathMax(m[i].high,m[i-1].close)-MathMin(m[i].low,m[i-1].close);
   return MathRound(sum/14.0*1e8)/1e8;
}

bool M1Rejects(const MqlRates &m[],int side,double level,double atr)
{
   double touch=side==1 ? m[199].low : m[199].high;
   double distance=side*(touch-level);
   return side*(m[198].close-level)>=0 && side*(m[199].close-level)>0 &&
          distance>=-0.50*atr && distance<=0.20*atr;
}

// Inspect each horizon independently. A broken high/low no longer obstructs
// the target. The first qualifying level keeps priority over later levels.
void M1Horizontal(const MqlRates &m[],const MqlRates &bars[],int first,int last,M1Setup &out)
{
   double low=bars[first].low,high=bars[first].high;
   for(int i=first+1;i<=last;i++)
   {
      low=MathMin(low,bars[i].low);
      high=MathMax(high,bars[i].high);
   }
   double level=out.side==1 ? low : high;
   double obstacle=out.side==1 ? high : low;
   if(M1Rejects(m,out.side,level,out.atr))
   {
      out.confluence=1;
      if(out.level==0) out.level=level;
   }
   if(out.side*(obstacle-m[199].close)>0 &&
      (out.obstacle==0 || out.side*(out.obstacle-obstacle)>0))
      out.obstacle=obstacle;
}

// False means unusable inputs. True with side=0 is a valid HOLD.
bool M1Evaluate(const MqlRates &m[],const MqlRates &h[],const MqlRates &four[],
                const MqlRates &day[],M1Setup &out)
{
   ZeroMemory(out);
   if(!M1ValidBars(m,200,60) || !M1ValidBars(h,50,3600) ||
      !M1ValidBars(four,25,14400) || !M1ValidBars(day,1,86400)) return false;
   datetime decision=m[199].time+60;
   if(h[49].time+3600>decision || four[24].time+14400>decision ||
      day[0].time+86400>decision) return false;

   double fast=M1MeanClose(h,25),slow=M1MeanClose(h,50),trend=M1MeanClose(four,25);
   int side=0;
   if(h[49].close>fast && fast>slow && four[24].close>trend) side=1;
   if(h[49].close<fast && fast<slow && four[24].close<trend) side=-1;
   if(side==0) return true;

   double atr=M1TrueRangeMean(m);
   double range=m[199].high-m[199].low;
   double close=m[199].close;
   double tail=side==1 ? m[199].high-close : close-m[199].low;
   if(atr<=0 || range<=0 || range>2.5*atr ||
      side*(close-m[199].open)<=0 || tail>0.35*range) return true;

   out.side=side;
   out.atr=atr;
   for(int period=200;period>=25;period/=2)
   {
      double level=M1MeanClose(m,period);
      if(!M1Rejects(m,side,level,atr)) continue;
      out.level=level;
      out.period=period;
      break;
   }
   M1Horizontal(m,m,139,198,out);
   M1Horizontal(m,h,44,49,out);
   M1Horizontal(m,day,0,0,out);
   if(out.level==0)
   {
      ZeroMemory(out);
      return true;
   }
   double swing=side==1 ? m[195].low : m[195].high;
   for(int i=196;i<200;i++)
      swing=side==1 ? MathMin(swing,m[i].low) : MathMax(swing,m[i].high);
   out.stop=side==1 ? MathMin(close-1.2*atr,swing-0.25*atr)
                    : MathMax(close+1.2*atr,swing+0.25*atr);
   return true;
}

#endif
