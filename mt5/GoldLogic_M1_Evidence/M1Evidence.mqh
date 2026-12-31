#ifndef GOLDLOGIC_M1_EVIDENCE_MQH
#define GOLDLOGIC_M1_EVIDENCE_MQH

// Include after M1Activity.mqh. Mode 0 = round 19, mode 1 = Local 15,
// mode 2 = evidence study round 9. Existing round 19 plans always win.
bool M1Evidence(const MqlRates &m[],const MqlRates &h[],const MqlRates &four[],
                const MqlRates &day[],M1Setup &out,const int mode)
{
   if(!M1Confirm(m,h,four,day,out)) return false;
   if(mode<0 || mode>2) { ZeroMemory(out); return false; }
   if(mode==0 || out.side!=0) return true;
   if(mode==1) return M1Activity(m,h,four,day,out,2);

   double trend=M1MeanClose(m,100)-M1MeanClose(m,200);
   if(trend==0) return true;
   datetime decision=m[200].time+60;
   if(decision%86400<14*3600)
   {
      // Morning additions must reverse the 15-minute break back into
      // the direction of the slower M1 moving averages.
      if(!M1Activity(m,h,four,day,out,2)) return false;
      if(out.side*trend<=0) ZeroMemory(out);
      return true;
   }

   // The five-minute move runs from the close of m[194] to m[199].
   // Its reference ATR ends at m[194], excluding the entire move.
   double origin=m[194].close,previous=m[199].close,close=m[200].close;
   int s=trend>0 ? 1 : -1;
   double move=s*(origin-previous);
   if(move<=0 || s*(previous-m[199].open)>=0 || s*(close-m[200].open)<=0 ||
      s*(close-previous)+1e-9<0.25*move) return true;
   double sum=0;
   for(int i=181;i<=194;i++)
      sum+=MathMax(m[i].high,m[i-1].close)-MathMin(m[i].low,m[i-1].close);
   double before=MathRound(sum/14.0*1e8)/1e8;
   if(move+1e-9<2.5*before) return true;

   MqlRates current[200];
   for(int i=0;i<200;i++) current[i]=m[i+1];
   double atr=M1TrueRangeMean(current);
   double width=m[200].high-m[200].low;
   if(atr<=0 || atr+1e-9<0.0005*close || width<=0 || width>2.5*atr) return true;
   out.side=s;
   out.level=origin;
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

// Call only after the main signal has validated the history and returned flat.
// M1CanAdd must also find an opposite, protected ticket on this symbol.
void M1OppositeSwing(const MqlRates &m[],const MqlRates &h[],const MqlRates &day[],M1Setup &out)
{
   ZeroMemory(out);
   int s=m[200].close>m[200].open ? 1 : -1;
   double edge=s==1 ? m[199].high : m[199].low;
   if(s*(m[199].close-m[199].open)>=0 || s*(m[200].close-m[200].open)<=0 ||
      s*(m[200].close-edge)<=0) return;
   MqlRates current[200];
   for(int i=0;i<200;i++) current[i]=m[i+1];
   double atr=M1TrueRangeMean(current);
   double width=m[200].high-m[200].low;
   if(atr<=0 || width<=0 || width>2.5*atr) return;
   out.side=s;
   out.period=-1;
   out.atr=atr;
   out.level=edge;
   M1Horizontal(current,current,139,198,out);
   M1Horizontal(current,h,45,50,out);
   M1Horizontal(current,day,0,0,out);
   out.confluence=0;
   double swing=s==1 ? m[196].low : m[196].high;
   for(int i=197;i<=200;i++)
      swing=s==1 ? MathMin(swing,m[i].low) : MathMax(swing,m[i].high);
   out.stop=s==1 ? MathMin(m[200].close-1.2*atr,swing-0.25*atr)
                 : MathMax(m[200].close+1.2*atr,swing+0.25*atr);
}

#endif
