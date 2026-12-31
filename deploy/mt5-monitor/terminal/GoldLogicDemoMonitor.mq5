#property strict
#property version "1.00"
#property description "Read-only XAUUSD-STDc demo monitor. Sends a snapshot every ten seconds."

input long   InpLogin=0;
input string InpServer="";
input string InpOrigin="";
input string InpPublishToken="";

const string MonitorSymbol="XAUUSD-STDc";
int lastStatus=0;

bool Letter(const ushort c)
{
   return (c>='a' && c<='z') || (c>='A' && c<='Z');
}

bool AlphaNumeric(const ushort c)
{
   return Letter(c) || (c>='0' && c<='9');
}

bool SafeText(const string value,const int minimum,const int maximum)
{
   const int n=StringLen(value);
   if(n<minimum || n>maximum) return false;
   for(int i=0;i<n;i++)
      if(!AlphaNumeric(StringGetCharacter(value,i))) return false;
   return true;
}

// Only HTTPS to a DNS hostname at the default port. No path, userinfo or IP.
bool SafeOrigin(const string origin)
{
   if(StringFind(origin,"https://")!=0) return false;
   const string host=StringSubstr(origin,8);
   const int n=StringLen(host);
   if(n<4 || n>253) return false;
   int start=0;
   for(int i=0;i<=n;i++)
   {
      if(i==n || StringGetCharacter(host,i)=='.')
      {
         if(i-start<1 || i-start>63 || StringGetCharacter(host,start)=='-' ||
            StringGetCharacter(host,i-1)=='-') return false;
         if(i==n)
         {
            if(start==0 || i-start<2) return false;
            for(int j=start;j<i;j++)
               if(!Letter(StringGetCharacter(host,j))) return false;
         }
         start=i+1;
      }
      else if(!AlphaNumeric(StringGetCharacter(host,i)) && StringGetCharacter(host,i)!='-')
         return false;
   }
   return true;
}

bool PinnedDemo()
{
   // A failed mode lookup may also return zero, the value of the demo enum.
   ResetLastError();
   return !IsStopped() && _Symbol==MonitorSymbol && TerminalInfoInteger(TERMINAL_CONNECTED)!=0 &&
          AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_DEMO &&
          AccountInfoInteger(ACCOUNT_LOGIN)==InpLogin &&
          AccountInfoString(ACCOUNT_SERVER)==InpServer && GetLastError()==0;
}

string BrokerLabel(const datetime t,const bool seconds)
{
   string label=TimeToString(t,seconds ? (TIME_DATE|TIME_SECONDS) : (TIME_DATE|TIME_MINUTES));
   StringReplace(label,".","-");
   return label;
}

bool ValidNumber(const double value)
{
   return MathIsValidNumber(value) && MathAbs(value)<1.0e12;
}

string Numeric(const double value)
{
   return DoubleToString(value,8);
}

bool ReadBars(const datetime tickTime,string &json)
{
   // Shift 1 excludes the forming candle. CopyRates stores oldest first.
   MqlRates rates[];
   const int n=CopyRates(MonitorSymbol,PERIOD_M1,1,90,rates);
   if(n<10 || n>90 || !SeriesInfoInteger(MonitorSymbol,PERIOD_M1,SERIES_SYNCHRONIZED))
      return false;
   const datetime current=iTime(MonitorSymbol,PERIOD_M1,0);
   if(current<=0 || tickTime<current || tickTime>=current+60) return false;

   json="[";
   for(int i=0;i<n;i++)
   {
      MqlRates bar=rates[i];
      if(bar.time<=0 || bar.time%60!=0 || bar.time+60>current ||
         (i>0 && bar.time<=rates[i-1].time) ||
         !ValidNumber(bar.open) || !ValidNumber(bar.high) ||
         !ValidNumber(bar.low) || !ValidNumber(bar.close) ||
         bar.low<=0 || bar.low>MathMin(bar.open,bar.close) ||
         bar.high<MathMax(bar.open,bar.close)) return false;

      if(i>0) json+=",";
      json+="[\""+BrokerLabel(bar.time,false)+"\","+Numeric(bar.open)+","+
            Numeric(bar.high)+","+Numeric(bar.low)+","+Numeric(bar.close)+"]";
   }
   json+="]";
   return true;
}

bool ReadPositions(string &json)
{
   ResetLastError();
   const int total=PositionsTotal();
   if(total<0 || GetLastError()!=0) return false;
   ulong tickets[];
   if(ArrayResize(tickets,total)!=total) return false;
   int count=0;
   json="[";
   for(int i=0;i<total;i++)
   {
      tickets[i]=PositionGetTicket(i);
      string symbol;
      if(tickets[i]==0 || !PositionSelectByTicket(tickets[i]) ||
         !PositionGetString(POSITION_SYMBOL,symbol)) return false;
      if(symbol!=MonitorSymbol) continue;
      if(count>=50) return false;

      long side,opened;
      double lots,entry,sl,tp,pnl;
      if(!PositionGetInteger(POSITION_TYPE,side) || !PositionGetInteger(POSITION_TIME,opened) ||
         !PositionGetDouble(POSITION_VOLUME,lots) || !PositionGetDouble(POSITION_PRICE_OPEN,entry) ||
         !PositionGetDouble(POSITION_SL,sl) || !PositionGetDouble(POSITION_TP,tp) ||
         !PositionGetDouble(POSITION_PROFIT,pnl)) return false;
      if((side!=POSITION_TYPE_BUY && side!=POSITION_TYPE_SELL) || opened<=0 ||
         !ValidNumber(lots) || lots<=0 || !ValidNumber(entry) || entry<=0 ||
         !ValidNumber(sl) || sl<0 || !ValidNumber(tp) || tp<0 || !ValidNumber(pnl)) return false;

      if(count>0) json+=",";
      const string label=side==POSITION_TYPE_BUY ? "buy" : "sell";
      json+="{\"side\":\""+label+"\",\"lots\":"+Numeric(lots)+",\"entry\":"+Numeric(entry)+
            ",\"sl\":"+Numeric(sl)+",\"tp\":"+Numeric(tp)+",\"pnl\":"+Numeric(pnl)+
            ",\"opened\":\""+BrokerLabel((datetime)opened,true)+"\"}";
      count++;
   }
   if(total!=PositionsTotal()) return false;
   for(int i=0;i<total;i++)
      if(PositionGetTicket(i)!=tickets[i]) return false;
   json+="]";
   return GetLastError()==0;
}

bool Snapshot(string &json)
{
   if(!PinnedDemo() || !SymbolIsSynchronized(MonitorSymbol)) return false;
   const datetime captured=TimeGMT();
   MqlTick tick;
   if(captured<=0 || !SymbolInfoTick(MonitorSymbol,tick) || tick.time<=0 ||
      !ValidNumber(tick.bid) || !ValidNumber(tick.ask) ||
      tick.bid<=0 || tick.ask<tick.bid) return false;
   string bars,positions;
   if(!ReadBars(tick.time,bars) || !ReadPositions(positions)) return false;

   ResetLastError();
   const string currency=AccountInfoString(ACCOUNT_CURRENCY);
   const double balance=AccountInfoDouble(ACCOUNT_BALANCE);
   const double equity=AccountInfoDouble(ACCOUNT_EQUITY);
   if(GetLastError()!=0 || !ValidNumber(balance) || !ValidNumber(equity) ||
      !SafeText(currency,1,10) || !PinnedDemo()) return false;

   // All strings are fixed, ASCII-validated or calendar labels. No account identifiers.
   json="{\"mode\":\"demo\",\"symbol\":\"XAUUSD-STDc\",\"currency\":\""+currency+
        "\",\"capturedAt\":"+IntegerToString((long)captured)+
        ",\"quoteTime\":\""+BrokerLabel(tick.time,true)+"\",\"balance\":"+Numeric(balance)+
        ",\"equity\":"+Numeric(equity)+",\"bid\":"+Numeric(tick.bid)+",\"ask\":"+Numeric(tick.ask)+
        ",\"positions\":"+positions+",\"bars\":"+bars+"}";
   return true;
}

// Only log changes. Never print inputs, request contents or server responses.
void ReportStatus(const int status)
{
   if(status==lastStatus) return;
   lastStatus=status;
   if(status==1) Print("Demo monitor published a snapshot.");
   else if(status==2) Print("Demo monitor paused. Check demo identity, connection, quotes and M1 data.");
   else Print("Demo monitor delivery failed. Check HTTPS, allowed URL, publisher access and dashboard status.");
}

int OnInit()
{
   if(MQLInfoInteger(MQL_TESTER) || _Symbol!=MonitorSymbol || InpLogin<=0 ||
      StringLen(InpServer)==0 || !SafeOrigin(InpOrigin) || !SafeText(InpPublishToken,32,128))
   {
      Print("Demo monitor requires the gold demo chart, account pins, HTTPS origin and publisher token.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(TerminalInfoInteger(TERMINAL_CONNECTED) && !PinnedDemo())
   {
      Print("Demo monitor requires the exact connected demo account.");
      return INIT_FAILED;
   }
   if(!EventSetTimer(10)) return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void OnTimer()
{
   const ulong started=GetTickCount64();
   string json;
   if(!Snapshot(json))
   {
      ReportStatus(2);
      return;
   }

   uchar utf8[];
   char body[],response[];
   const int size=StringToCharArray(json,utf8,0,WHOLE_ARRAY,CP_UTF8)-1;
   if(size<=0 || utf8[size]!=0 || ArrayCopy(body,utf8,0,0,size)!=size ||
      ArraySize(body)!=size || GetTickCount64()-started>5000 || !PinnedDemo())
   {
      ReportStatus(2);
      return;
   }

   const string headers="Content-Type: application/json\r\nAuthorization: Bearer "+InpPublishToken+"\r\n";
   string responseHeaders;
   const int status=WebRequest("POST",InpOrigin+"/ingest",headers,4000,body,response,responseHeaders);
   ReportStatus(status>=200 && status<300 ? 1 : 3);
}

void OnDeinit(const int reason)
{
   EventKillTimer();
}
