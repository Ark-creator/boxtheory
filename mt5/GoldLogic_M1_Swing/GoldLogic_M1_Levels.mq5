#property strict
#property version "1.00"
#property description "Read-only M1 chart. Closed-candle averages and price levels used by GoldLogic M1 Swing."
#property indicator_chart_window
#property indicator_buffers 10
#property indicator_plots 10

input bool InpShowH1=true;
input bool InpShowD1=true;

double ma25[],ma50[],ma100[],ma200[],support[],resistance[],hourLow[],hourHigh[],dayLow[],dayHigh[];

bool BindLine(int index,double &buffer[],string name,color shade,ENUM_LINE_STYLE style,int width,bool show=true)
{
   if(!SetIndexBuffer(index,buffer,INDICATOR_DATA)) return false;
   ArraySetAsSeries(buffer,false);
   return PlotIndexSetString(index,PLOT_LABEL,name) &&
          PlotIndexSetInteger(index,PLOT_DRAW_TYPE,show ? DRAW_LINE : DRAW_NONE) &&
          PlotIndexSetInteger(index,PLOT_LINE_COLOR,shade) &&
          PlotIndexSetInteger(index,PLOT_LINE_STYLE,style) &&
          PlotIndexSetInteger(index,PLOT_LINE_WIDTH,width) &&
          PlotIndexSetDouble(index,PLOT_EMPTY_VALUE,EMPTY_VALUE);
}

int OnInit()
{
   if(_Period!=PERIOD_M1 || SymbolInfoString(_Symbol,SYMBOL_CURRENCY_BASE)!="XAU" ||
      SymbolInfoString(_Symbol,SYMBOL_CURRENCY_PROFIT)!="USD" ||
      SymbolInfoInteger(_Symbol,SYMBOL_CHART_MODE)!=SYMBOL_CHART_MODE_BID)
   { Print("Select a bid-based USD gold M1 chart."); return INIT_FAILED; }
   IndicatorSetString(INDICATOR_SHORTNAME,"GoldLogic M1 | Closed levels");
   IndicatorSetInteger(INDICATOR_DIGITS,_Digits);
   if(!BindLine(0,ma25,"SMA 25",clrDeepSkyBlue,STYLE_SOLID,1) ||
      !BindLine(1,ma50,"SMA 50",clrMediumOrchid,STYLE_SOLID,1) ||
      !BindLine(2,ma100,"SMA 100",clrRoyalBlue,STYLE_SOLID,2) ||
      !BindLine(3,ma200,"SMA 200",clrOrange,STYLE_SOLID,2) ||
      !BindLine(4,support,"Prior 60 M1 low",clrMediumSeaGreen,STYLE_DOT,1) ||
      !BindLine(5,resistance,"Prior 60 M1 high",clrTomato,STYLE_DOT,1) ||
      !BindLine(6,hourLow,"Six H1 low",clrMediumSeaGreen,STYLE_DASH,1,InpShowH1) ||
      !BindLine(7,hourHigh,"Six H1 high",clrTomato,STYLE_DASH,1,InpShowH1) ||
      !BindLine(8,dayLow,"Previous day low",clrSeaGreen,STYLE_DASHDOT,1,InpShowD1) ||
      !BindLine(9,dayHigh,"Previous day high",clrIndianRed,STYLE_DASHDOT,1,InpShowD1))
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void EmptyBar(int i)
{
   ma25[i]=ma50[i]=ma100[i]=ma200[i]=EMPTY_VALUE;
   support[i]=resistance[i]=hourLow[i]=hourHigh[i]=dayLow[i]=dayHigh[i]=EMPTY_VALUE;
}

int OnCalculate(const int rates_total,const int prev_calculated,const datetime &time[],
                const double &open[],const double &high[],const double &low[],const double &close[],
                const long &tick_volume[],const long &volume[],const int &spread[])
{
   if(rates_total<201) return 0;
   ArraySetAsSeries(time,false);
   ArraySetAsSeries(high,false);
   ArraySetAsSeries(low,false);
   ArraySetAsSeries(close,false);
   static datetime current=0;
   int last=rates_total-1;
   if(prev_calculated==rates_total && current==time[last]) return rates_total;
   int first=prev_calculated>0 && prev_calculated<=rates_total ? MathMax(199,prev_calculated-2) : 199;
   if(first==199) for(int i=0;i<199;i++) EmptyBar(i);
   EmptyBar(last); // A forming candle has no final levels.
   MqlRates hours[],days[];
   datetime start=time[first]-7*86400;
   int nh=InpShowH1 ? CopyRates(_Symbol,PERIOD_H1,start,time[last],hours) : 0;
   int nd=InpShowD1 ? CopyRates(_Symbol,PERIOD_D1,start,time[last],days) : 0;
   if(InpShowH1 && (nh<6 || !SeriesInfoInteger(_Symbol,PERIOD_H1,SERIES_SYNCHRONIZED))) return 0;
   if(InpShowD1 && (nd<1 || !SeriesInfoInteger(_Symbol,PERIOD_D1,SERIES_SYNCHRONIZED))) return 0;
   int h=0,d=0;
   for(int i=first;i<last && !IsStopped();i++)
   {
      datetime decision=time[i]+60;
      while(h<nh && hours[h].time+3600<=decision) h++;
      while(d<nd && days[d].time+86400<=decision) d++;
      EmptyBar(i);
      double sum=0;
      for(int n=1;n<=200;n++)
      {
         sum+=close[i+1-n];
         if(n==25) ma25[i]=sum/25;
         if(n==50) ma50[i]=sum/50;
         if(n==100) ma100[i]=sum/100;
      }
      ma200[i]=sum/200;
      support[i]=low[ArrayMinimum(low,i-60,60)];
      resistance[i]=high[ArrayMaximum(high,i-60,60)];
      if(h>=6 && hours[h-1].time==decision-decision%3600-3600)
      {
         hourLow[i]=hours[h-1].low;
         hourHigh[i]=hours[h-1].high;
         for(int j=h-6;j<h-1;j++)
         {
            hourLow[i]=MathMin(hourLow[i],hours[j].low);
            hourHigh[i]=MathMax(hourHigh[i],hours[j].high);
         }
      }
      if(d>0 && days[d-1].time>=decision-decision%86400-4*86400)
      {
         dayLow[i]=days[d-1].low;
         dayHigh[i]=days[d-1].high;
      }
   }
   current=time[last];
   return rates_total;
}
