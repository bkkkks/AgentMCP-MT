//+------------------------------------------------------------------+
//|                                         UltimateTradeLogger.mq4  |
//|                     COMPLETE Market Data Logger - Records EVERYTHING |
//|                                                                    |
//|  يسجل كل شي:                                                      |
//|  - كل المؤشرات (RSI, MA, MACD, Stoch, BB, ATR, ADX, CCI...)      |
//|  - كل الفريمات (M1, M5, M15, M30, H1, H4, D1)                    |
//|  - حركة السعر (الشموع السابقة)                                   |
//|  - السبريد والفوليوم                                              |
//|  - الوقت (ساعة، يوم، جلسة)                                       |
//|  - المسافات (من السعر للـ SL/TP)                                  |
//+------------------------------------------------------------------+
#property copyright "Ultimate Reverse Engineer"
#property version   "2.00"
#property strict

//--- Input Parameters
input string   LogFileName = "ultimate_trade_log.csv";
input int      CheckInterval = 100;           // فترة الفحص (ميلي ثانية)
input bool     LogOnEveryTick = false;        // تسجيل على كل تيك (بيانات ضخمة!)
input int      MaxHistoryBars = 10;           // عدد الشموع السابقة للتسجيل

//--- Global Variables
int fileHandle = INVALID_HANDLE;
string logPath = "";

// لتتبع حالة الصفقات
struct TradeState {
    int ticket;
    int type;
    double lots;
    double openPrice;
    double sl;
    double tp;
    double profit;
    datetime openTime;
    double lastBid;
    double lastAsk;
};

TradeState trackedTrades[];
int trackedCount = 0;

// آخر حالة سوق مسجلة (لتجنب التكرار)
datetime lastLogTime = 0;
double lastLogPrice = 0;

//+------------------------------------------------------------------+
//| Expert initialization function                                     |
//+------------------------------------------------------------------+
int OnInit()
{
    // إنشاء اسم ملف فريد بالتاريخ
    string timestamp = TimeToString(TimeCurrent(), TIME_DATE);
    StringReplace(timestamp, ".", "_");
    string fullFileName = StringSubstr(LogFileName, 0, StringLen(LogFileName)-4) +
                          "_" + timestamp + ".csv";

    fileHandle = FileOpen(fullFileName, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');

    if(fileHandle == INVALID_HANDLE)
    {
        Print("❌ Failed to open log file: ", GetLastError());
        return(INIT_FAILED);
    }

    // كتابة الهيدر الشامل
    WriteHeader();

    Print("✅ UltimateTradeLogger V2.0 initialized");
    Print("📁 Log file: ", fullFileName);

    EventSetMillisecondTimer(CheckInterval);

    return(INIT_SUCCEEDED);
}

//+------------------------------------------------------------------+
//| كتابة الهيدر الشامل                                               |
//+------------------------------------------------------------------+
void WriteHeader()
{
    string header = "";

    // === معلومات أساسية ===
    header += "Timestamp,Event,Ticket,Symbol,TradeType,Lots,";
    header += "OpenPrice,CurrentPrice,ClosePrice,";
    header += "SL,TP,OldSL,OldTP,";
    header += "Profit,ProfitPips,";

    // === أسعار السوق ===
    header += "Bid,Ask,Spread,";
    header += "DistanceToSL_Pips,DistanceToTP_Pips,";
    header += "PipsFromOpen,";

    // === الوقت ===
    header += "Hour,DayOfWeek,DayOfMonth,Month,";
    header += "IsAsianSession,IsLondonSession,IsNYSession,";
    header += "MinutesSinceOpen,";

    // === RSI - فترات مختلفة ===
    header += "RSI_5_M1,RSI_7_M1,RSI_14_M1,RSI_21_M1,";
    header += "RSI_5_M5,RSI_7_M5,RSI_14_M5,RSI_21_M5,";
    header += "RSI_5_M15,RSI_7_M15,RSI_14_M15,RSI_21_M15,";
    header += "RSI_5_M30,RSI_7_M30,RSI_14_M30,RSI_21_M30,";
    header += "RSI_5_H1,RSI_7_H1,RSI_14_H1,RSI_21_H1,";
    header += "RSI_5_H4,RSI_7_H4,RSI_14_H4,RSI_21_H4,";
    header += "RSI_5_D1,RSI_7_D1,RSI_14_D1,RSI_21_D1,";

    // === Moving Averages ===
    header += "SMA_5_M1,SMA_10_M1,SMA_20_M1,SMA_50_M1,SMA_100_M1,SMA_200_M1,";
    header += "EMA_5_M1,EMA_10_M1,EMA_20_M1,EMA_50_M1,EMA_100_M1,EMA_200_M1,";
    header += "SMA_5_M5,SMA_10_M5,SMA_20_M5,SMA_50_M5,SMA_100_M5,SMA_200_M5,";
    header += "EMA_5_M5,EMA_10_M5,EMA_20_M5,EMA_50_M5,EMA_100_M5,EMA_200_M5,";
    header += "SMA_5_M15,SMA_10_M15,SMA_20_M15,SMA_50_M15,SMA_100_M15,SMA_200_M15,";
    header += "EMA_5_M15,EMA_10_M15,EMA_20_M15,EMA_50_M15,EMA_100_M15,EMA_200_M15,";
    header += "SMA_5_H1,SMA_10_H1,SMA_20_H1,SMA_50_H1,SMA_100_H1,SMA_200_H1,";
    header += "EMA_5_H1,EMA_10_H1,EMA_20_H1,EMA_50_H1,EMA_100_H1,EMA_200_H1,";
    header += "SMA_5_H4,SMA_10_H4,SMA_20_H4,SMA_50_H4,SMA_100_H4,SMA_200_H4,";
    header += "EMA_5_H4,EMA_10_H4,EMA_20_H4,EMA_50_H4,EMA_100_H4,EMA_200_H4,";
    header += "SMA_5_D1,SMA_10_D1,SMA_20_D1,SMA_50_D1,SMA_100_D1,SMA_200_D1,";
    header += "EMA_5_D1,EMA_10_D1,EMA_20_D1,EMA_50_D1,EMA_100_D1,EMA_200_D1,";

    // === Price vs MA ===
    header += "Price_Above_SMA20_M1,Price_Above_SMA50_M1,Price_Above_SMA200_M1,";
    header += "Price_Above_EMA20_M1,Price_Above_EMA50_M1,Price_Above_EMA200_M1,";
    header += "Price_Above_SMA20_H1,Price_Above_SMA50_H1,Price_Above_SMA200_H1,";
    header += "Price_Above_EMA20_H1,Price_Above_EMA50_H1,Price_Above_EMA200_H1,";

    // === MACD ===
    header += "MACD_Main_M1,MACD_Signal_M1,MACD_Hist_M1,";
    header += "MACD_Main_M5,MACD_Signal_M5,MACD_Hist_M5,";
    header += "MACD_Main_M15,MACD_Signal_M15,MACD_Hist_M15,";
    header += "MACD_Main_M30,MACD_Signal_M30,MACD_Hist_M30,";
    header += "MACD_Main_H1,MACD_Signal_H1,MACD_Hist_H1,";
    header += "MACD_Main_H4,MACD_Signal_H4,MACD_Hist_H4,";
    header += "MACD_Main_D1,MACD_Signal_D1,MACD_Hist_D1,";

    // === Stochastic ===
    header += "Stoch_K_M1,Stoch_D_M1,Stoch_K_M5,Stoch_D_M5,";
    header += "Stoch_K_M15,Stoch_D_M15,Stoch_K_M30,Stoch_D_M30,";
    header += "Stoch_K_H1,Stoch_D_H1,Stoch_K_H4,Stoch_D_H4,";
    header += "Stoch_K_D1,Stoch_D_D1,";

    // === Bollinger Bands ===
    header += "BB_Upper_M1,BB_Middle_M1,BB_Lower_M1,BB_Width_M1,BB_Percent_M1,";
    header += "BB_Upper_M5,BB_Middle_M5,BB_Lower_M5,BB_Width_M5,BB_Percent_M5,";
    header += "BB_Upper_M15,BB_Middle_M15,BB_Lower_M15,BB_Width_M15,BB_Percent_M15,";
    header += "BB_Upper_H1,BB_Middle_H1,BB_Lower_H1,BB_Width_H1,BB_Percent_H1,";
    header += "BB_Upper_H4,BB_Middle_H4,BB_Lower_H4,BB_Width_H4,BB_Percent_H4,";
    header += "BB_Upper_D1,BB_Middle_D1,BB_Lower_D1,BB_Width_D1,BB_Percent_D1,";

    // === ATR ===
    header += "ATR_7_M1,ATR_14_M1,ATR_21_M1,";
    header += "ATR_7_M5,ATR_14_M5,ATR_21_M5,";
    header += "ATR_7_M15,ATR_14_M15,ATR_21_M15,";
    header += "ATR_7_H1,ATR_14_H1,ATR_21_H1,";
    header += "ATR_7_H4,ATR_14_H4,ATR_21_H4,";
    header += "ATR_7_D1,ATR_14_D1,ATR_21_D1,";

    // === ADX ===
    header += "ADX_M1,ADX_PlusDI_M1,ADX_MinusDI_M1,";
    header += "ADX_M5,ADX_PlusDI_M5,ADX_MinusDI_M5,";
    header += "ADX_M15,ADX_PlusDI_M15,ADX_MinusDI_M15,";
    header += "ADX_H1,ADX_PlusDI_H1,ADX_MinusDI_H1,";
    header += "ADX_H4,ADX_PlusDI_H4,ADX_MinusDI_H4,";
    header += "ADX_D1,ADX_PlusDI_D1,ADX_MinusDI_D1,";

    // === CCI ===
    header += "CCI_14_M1,CCI_14_M5,CCI_14_M15,CCI_14_M30,";
    header += "CCI_14_H1,CCI_14_H4,CCI_14_D1,";
    header += "CCI_20_M1,CCI_20_M5,CCI_20_M15,CCI_20_M30,";
    header += "CCI_20_H1,CCI_20_H4,CCI_20_D1,";

    // === Williams %R ===
    header += "WPR_14_M1,WPR_14_M5,WPR_14_M15,WPR_14_H1,WPR_14_H4,WPR_14_D1,";

    // === Momentum ===
    header += "Momentum_10_M1,Momentum_10_M5,Momentum_10_M15,";
    header += "Momentum_10_H1,Momentum_10_H4,Momentum_10_D1,";

    // === Volume ===
    header += "Volume_M1,Volume_M5,Volume_M15,Volume_H1,Volume_H4,Volume_D1,";
    header += "Volume_Avg_20_M1,Volume_Avg_20_H1,";
    header += "Volume_Ratio_M1,Volume_Ratio_H1,";

    // === Price Action - Current Candle ===
    header += "Candle_Open_M1,Candle_High_M1,Candle_Low_M1,Candle_Close_M1,";
    header += "Candle_Body_M1,Candle_UpperWick_M1,Candle_LowerWick_M1,";
    header += "Candle_IsBullish_M1,Candle_IsDoji_M1,";
    header += "Candle_Open_M5,Candle_High_M5,Candle_Low_M5,Candle_Close_M5,";
    header += "Candle_Body_M5,Candle_IsBullish_M5,";
    header += "Candle_Open_M15,Candle_High_M15,Candle_Low_M15,Candle_Close_M15,";
    header += "Candle_Body_M15,Candle_IsBullish_M15,";
    header += "Candle_Open_H1,Candle_High_H1,Candle_Low_H1,Candle_Close_H1,";
    header += "Candle_Body_H1,Candle_IsBullish_H1,";
    header += "Candle_Open_H4,Candle_High_H4,Candle_Low_H4,Candle_Close_H4,";
    header += "Candle_Body_H4,Candle_IsBullish_H4,";
    header += "Candle_Open_D1,Candle_High_D1,Candle_Low_D1,Candle_Close_D1,";
    header += "Candle_Body_D1,Candle_IsBullish_D1,";

    // === Previous Candles (للأنماط) ===
    header += "Prev1_High_M1,Prev1_Low_M1,Prev1_Close_M1,Prev1_IsBullish_M1,";
    header += "Prev2_High_M1,Prev2_Low_M1,Prev2_Close_M1,Prev2_IsBullish_M1,";
    header += "Prev3_High_M1,Prev3_Low_M1,Prev3_Close_M1,Prev3_IsBullish_M1,";
    header += "Prev1_High_H1,Prev1_Low_H1,Prev1_Close_H1,Prev1_IsBullish_H1,";
    header += "Prev2_High_H1,Prev2_Low_H1,Prev2_Close_H1,Prev2_IsBullish_H1,";
    header += "Prev3_High_H1,Prev3_Low_H1,Prev3_Close_H1,Prev3_IsBullish_H1,";

    // === Support/Resistance Levels ===
    header += "Highest_High_20_M1,Lowest_Low_20_M1,";
    header += "Highest_High_50_M1,Lowest_Low_50_M1,";
    header += "Highest_High_20_H1,Lowest_Low_20_H1,";
    header += "Highest_High_50_H1,Lowest_Low_50_H1,";
    header += "Highest_High_20_D1,Lowest_Low_20_D1,";

    // === Daily Levels ===
    header += "Daily_Open,Daily_High,Daily_Low,Daily_Close_Prev,";
    header += "Weekly_Open,Weekly_High,Weekly_Low,Weekly_Close_Prev,";
    header += "Monthly_Open,Monthly_High,Monthly_Low,Monthly_Close_Prev,";

    // === Pivot Points ===
    header += "Pivot_Point,Pivot_R1,Pivot_R2,Pivot_R3,";
    header += "Pivot_S1,Pivot_S2,Pivot_S3,";

    // === Fibonacci (من أعلى/أدنى اليوم) ===
    header += "Fib_236,Fib_382,Fib_500,Fib_618,Fib_786,";

    // === Ichimoku ===
    header += "Ichimoku_Tenkan_H1,Ichimoku_Kijun_H1,";
    header += "Ichimoku_SpanA_H1,Ichimoku_SpanB_H1,";
    header += "Ichimoku_Chikou_H1,";
    header += "Price_Above_Cloud_H1,Price_In_Cloud_H1,";

    // === Parabolic SAR ===
    header += "SAR_M1,SAR_M5,SAR_M15,SAR_H1,SAR_H4,SAR_D1,";
    header += "Price_Above_SAR_M1,Price_Above_SAR_H1,";

    // === Standard Deviation ===
    header += "StdDev_20_M1,StdDev_20_M5,StdDev_20_H1,";

    // === Force Index ===
    header += "Force_13_M1,Force_13_H1,";

    // === Money Flow Index ===
    header += "MFI_14_M1,MFI_14_M5,MFI_14_H1,";

    // === On Balance Volume direction ===
    header += "OBV_Rising_M1,OBV_Rising_H1,";

    // === Recent Price Changes ===
    header += "PriceChange_1bar_M1,PriceChange_5bar_M1,PriceChange_10bar_M1,";
    header += "PriceChange_1bar_H1,PriceChange_5bar_H1,PriceChange_10bar_H1,";

    // === Volatility ===
    header += "Volatility_Ratio,ATR_Percent,";

    // === Trade Specific ===
    header += "TradeAge_Minutes,TradeAge_Bars_M1,TradeAge_Bars_H1,";
    header += "Max_Profit_Pips,Max_Loss_Pips,";
    header += "SL_Distance_ATR,TP_Distance_ATR,";
    header += "RiskRewardRatio,";

    // === Pattern Detection Hints ===
    header += "Consecutive_Up_M1,Consecutive_Down_M1,";
    header += "Consecutive_Up_H1,Consecutive_Down_H1,";
    header += "Higher_Highs_M1,Lower_Lows_M1,";
    header += "Higher_Highs_H1,Lower_Lows_H1,";

    // === Order Comment ===
    header += "Comment,";

    // ============================================================
    // === EXTRA INDICATORS (Bill Williams, etc.) ===
    // ============================================================

    // === Accelerator Oscillator (AC) ===
    header += "AC_M1,AC_M5,AC_M15,AC_H1,AC_H4,AC_D1,";

    // === Awesome Oscillator (AO) ===
    header += "AO_M1,AO_M5,AO_M15,AO_H1,AO_H4,AO_D1,";

    // === Alligator ===
    header += "Alligator_Jaw_H1,Alligator_Teeth_H1,Alligator_Lips_H1,";
    header += "Alligator_Jaw_H4,Alligator_Teeth_H4,Alligator_Lips_H4,";
    header += "Alligator_Jaw_D1,Alligator_Teeth_D1,Alligator_Lips_D1,";

    // === Bears/Bulls Power ===
    header += "BearsPower_M1,BearsPower_M5,BearsPower_H1,BearsPower_H4,BearsPower_D1,";
    header += "BullsPower_M1,BullsPower_M5,BullsPower_H1,BullsPower_H4,BullsPower_D1,";

    // === DeMarker ===
    header += "DeMarker_M1,DeMarker_M5,DeMarker_M15,DeMarker_H1,DeMarker_H4,DeMarker_D1,";

    // === Envelopes ===
    header += "Envelopes_Upper_H1,Envelopes_Lower_H1,Price_In_Envelopes_H1,";
    header += "Envelopes_Upper_H4,Envelopes_Lower_H4,Price_In_Envelopes_H4,";

    // === Gator Oscillator ===
    header += "Gator_Upper_H1,Gator_Lower_H1,";
    header += "Gator_Upper_H4,Gator_Lower_H4,";

    // === Bill Williams MFI ===
    header += "BWMFI_M1,BWMFI_M5,BWMFI_H1,BWMFI_H4,";

    // === Relative Vigor Index (RVI) ===
    header += "RVI_Main_M1,RVI_Signal_M1,";
    header += "RVI_Main_H1,RVI_Signal_H1,";
    header += "RVI_Main_H4,RVI_Signal_H4,";

    // === OsMA (MACD Histogram) ===
    header += "OsMA_M1,OsMA_M5,OsMA_M15,OsMA_H1,OsMA_H4,OsMA_D1,";

    // === Accumulation/Distribution ===
    header += "AD_M1,AD_H1,AD_Rising_M1,AD_Rising_H1,";

    // === Fractals ===
    header += "Fractal_Up_M15,Fractal_Down_M15,";
    header += "Fractal_Up_H1,Fractal_Down_H1,";
    header += "Fractal_Up_H4,Fractal_Down_H4,";
    header += "Near_Fractal_Up_H1,Near_Fractal_Down_H1,";

    // ============================================================
    // === CANDLESTICK PATTERNS ===
    // ============================================================
    header += "Pattern_Engulfing_Bull_M15,Pattern_Engulfing_Bear_M15,";
    header += "Pattern_Engulfing_Bull_H1,Pattern_Engulfing_Bear_H1,";
    header += "Pattern_Engulfing_Bull_H4,Pattern_Engulfing_Bear_H4,";
    header += "Pattern_PinBar_Bull_M15,Pattern_PinBar_Bear_M15,";
    header += "Pattern_PinBar_Bull_H1,Pattern_PinBar_Bear_H1,";
    header += "Pattern_Doji_M15,Pattern_Doji_H1,Pattern_Doji_H4,";
    header += "Pattern_Hammer_H1,Pattern_ShootingStar_H1,";
    header += "Pattern_MorningStar_H1,Pattern_EveningStar_H1,";
    header += "Pattern_ThreeWhiteSoldiers_H1,Pattern_ThreeBlackCrows_H1,";

    // ============================================================
    // === SMART MONEY CONCEPTS ===
    // ============================================================

    // === Order Blocks ===
    header += "OB_Bull_Nearest_H1,OB_Bear_Nearest_H1,";
    header += "OB_Bull_Nearest_H4,OB_Bear_Nearest_H4,";
    header += "Dist_To_OB_Bull_H1,Dist_To_OB_Bear_H1,";

    // === Fair Value Gaps (FVG/Imbalance) ===
    header += "FVG_Bull_Exists_H1,FVG_Bear_Exists_H1,";
    header += "FVG_Bull_Nearest_H1,FVG_Bear_Nearest_H1,";
    header += "In_FVG_Zone_H1,";

    // === Liquidity Zones ===
    header += "Liquidity_High_H1,Liquidity_Low_H1,";
    header += "Liquidity_High_H4,Liquidity_Low_H4,";
    header += "Dist_To_Liquidity_High,Dist_To_Liquidity_Low,";

    // === Structure (BOS/CHOCH) ===
    header += "Last_BOS_Bull_H1,Last_BOS_Bear_H1,";
    header += "Last_CHOCH_H1,";
    header += "Swing_High_H1,Swing_Low_H1,";
    header += "Swing_High_H4,Swing_Low_H4,";
    header += "Trend_H1,Trend_H4,Trend_D1,";

    // ============================================================
    // === MARKET STRUCTURE ===
    // ============================================================
    header += "HH_Count_H1,HL_Count_H1,LH_Count_H1,LL_Count_H1,";
    header += "HH_Count_H4,HL_Count_H4,LH_Count_H4,LL_Count_H4,";
    header += "Last_Swing_Type_H1,Last_Swing_Type_H4,";
    header += "Bars_Since_Swing_High_H1,Bars_Since_Swing_Low_H1,";

    // ============================================================
    // === PRICE LEVELS & ZONES ===
    // ============================================================
    header += "Round_Number_Nearest,Dist_To_Round_Number,";
    header += "Asian_High,Asian_Low,In_Asian_Range,";
    header += "London_High,London_Low,";
    header += "NY_High,NY_Low,";
    header += "PDH,PDL,PWH,PWL,";
    header += "Dist_To_PDH,Dist_To_PDL,";

    // ============================================================
    // === EXTRA TIME CONTEXT ===
    // ============================================================
    header += "Minutes_To_Candle_Close_M15,Minutes_To_Candle_Close_H1,";
    header += "Is_News_Time,Is_High_Impact_News,";
    header += "Is_Monday,Is_Friday,Is_First_Week,Is_Last_Week,";
    header += "Quarter_Of_Year,";

    // ============================================================
    // === MULTI-PAIR CORRELATION ===
    // ============================================================
    header += "DXY_Trend,";
    header += "EURUSD_RSI14,GBPUSD_RSI14,USDJPY_RSI14,";
    header += "Gold_Trend,Oil_Trend";

    FileWriteString(fileHandle, header + "\n");
    FileFlush(fileHandle);

    Print("📝 Header written with 400+ columns");
}

//+------------------------------------------------------------------+
//| Expert deinitialization function                                   |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
    EventKillTimer();

    if(fileHandle != INVALID_HANDLE)
    {
        FileClose(fileHandle);
        Print("📁 Log file closed. Total records: ", trackedCount);
    }
}

//+------------------------------------------------------------------+
//| Timer function                                                     |
//+------------------------------------------------------------------+
void OnTimer()
{
    CheckAllTrades();
}

//+------------------------------------------------------------------+
//| Tick function                                                      |
//+------------------------------------------------------------------+
void OnTick()
{
    if(LogOnEveryTick)
    {
        CheckAllTrades();
    }
}

//+------------------------------------------------------------------+
//| فحص جميع الصفقات                                                  |
//+------------------------------------------------------------------+
void CheckAllTrades()
{
    int totalOrders = OrdersTotal();

    for(int i = 0; i < totalOrders; i++)
    {
        if(OrderSelect(i, SELECT_BY_POS, MODE_TRADES))
        {
            ProcessOrder();
        }
    }

    CheckClosedTrades();
}

//+------------------------------------------------------------------+
//| معالجة صفقة                                                       |
//+------------------------------------------------------------------+
void ProcessOrder()
{
    int ticket = OrderTicket();
    int idx = FindTrackedTrade(ticket);

    if(idx == -1)
    {
        // صفقة جديدة
        LogEvent("OPEN", ticket, 0, 0);
        AddToTracked();
    }
    else
    {
        // فحص التعديلات
        CheckModifications(idx);
    }
}

//+------------------------------------------------------------------+
//| تسجيل حدث مع كل البيانات                                          |
//+------------------------------------------------------------------+
void LogEvent(string eventType, int ticket, double oldSL, double oldTP)
{
    string sym = OrderSymbol();
    int digits = (int)MarketInfo(sym, MODE_DIGITS);
    double point = MarketInfo(sym, MODE_POINT);
    double pipValue = point * 10;
    if(digits == 3 || digits == 5) pipValue = point * 10;
    else pipValue = point;

    string line = "";

    // === Basic Info ===
    line += TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS) + ",";
    line += eventType + ",";
    line += IntegerToString(ticket) + ",";
    line += sym + ",";
    line += (OrderType() == OP_BUY ? "BUY" : "SELL") + ",";
    line += DoubleToString(OrderLots(), 2) + ",";
    line += DoubleToString(OrderOpenPrice(), digits) + ",";

    double currentPrice = (OrderType() == OP_BUY) ? MarketInfo(sym, MODE_BID) : MarketInfo(sym, MODE_ASK);
    line += DoubleToString(currentPrice, digits) + ",";
    line += (eventType == "CLOSE" || eventType == "CLOSE_SL" || eventType == "CLOSE_TP" ?
             DoubleToString(OrderClosePrice(), digits) : "") + ",";

    line += DoubleToString(OrderStopLoss(), digits) + ",";
    line += DoubleToString(OrderTakeProfit(), digits) + ",";
    line += (oldSL > 0 ? DoubleToString(oldSL, digits) : "") + ",";
    line += (oldTP > 0 ? DoubleToString(oldTP, digits) : "") + ",";

    double profit = OrderProfit();
    double profitPips = (currentPrice - OrderOpenPrice()) / pipValue;
    if(OrderType() == OP_SELL) profitPips = -profitPips;

    line += DoubleToString(profit, 2) + ",";
    line += DoubleToString(profitPips, 1) + ",";

    // === Market Prices ===
    double bid = MarketInfo(sym, MODE_BID);
    double ask = MarketInfo(sym, MODE_ASK);
    double spread = (ask - bid) / pipValue;

    line += DoubleToString(bid, digits) + ",";
    line += DoubleToString(ask, digits) + ",";
    line += DoubleToString(spread, 1) + ",";

    // Distance to SL/TP
    double distToSL = 0, distToTP = 0;
    if(OrderStopLoss() > 0)
        distToSL = MathAbs(currentPrice - OrderStopLoss()) / pipValue;
    if(OrderTakeProfit() > 0)
        distToTP = MathAbs(OrderTakeProfit() - currentPrice) / pipValue;

    line += DoubleToString(distToSL, 1) + ",";
    line += DoubleToString(distToTP, 1) + ",";
    line += DoubleToString(profitPips, 1) + ",";

    // === Time Info ===
    datetime now = TimeCurrent();
    int hour = TimeHour(now);
    int dayOfWeek = TimeDayOfWeek(now);
    int dayOfMonth = TimeDay(now);
    int month = TimeMonth(now);

    line += IntegerToString(hour) + ",";
    line += IntegerToString(dayOfWeek) + ",";
    line += IntegerToString(dayOfMonth) + ",";
    line += IntegerToString(month) + ",";

    // Sessions (تقريبي)
    bool isAsian = (hour >= 0 && hour < 8);
    bool isLondon = (hour >= 8 && hour < 16);
    bool isNY = (hour >= 13 && hour < 22);

    line += (isAsian ? "1" : "0") + ",";
    line += (isLondon ? "1" : "0") + ",";
    line += (isNY ? "1" : "0") + ",";

    // Minutes since trade open
    int minSinceOpen = (int)((now - OrderOpenTime()) / 60);
    line += IntegerToString(minSinceOpen) + ",";

    // === RSI - All timeframes and periods ===
    int rsiPeriods[] = {5, 7, 14, 21};
    int timeframes[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_M30, PERIOD_H1, PERIOD_H4, PERIOD_D1};

    for(int tf = 0; tf < ArraySize(timeframes); tf++)
    {
        for(int p = 0; p < ArraySize(rsiPeriods); p++)
        {
            double rsi = iRSI(sym, timeframes[tf], rsiPeriods[p], PRICE_CLOSE, 0);
            line += DoubleToString(rsi, 2) + ",";
        }
    }

    // === Moving Averages ===
    int maPeriods[] = {5, 10, 20, 50, 100, 200};
    int maTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};

    for(int tf = 0; tf < ArraySize(maTFs); tf++)
    {
        // SMA
        for(int p = 0; p < ArraySize(maPeriods); p++)
        {
            double sma = iMA(sym, maTFs[tf], maPeriods[p], 0, MODE_SMA, PRICE_CLOSE, 0);
            line += DoubleToString(sma, digits) + ",";
        }
        // EMA
        for(int p = 0; p < ArraySize(maPeriods); p++)
        {
            double ema = iMA(sym, maTFs[tf], maPeriods[p], 0, MODE_EMA, PRICE_CLOSE, 0);
            line += DoubleToString(ema, digits) + ",";
        }
    }

    // === Price vs MA (for M1 and H1) ===
    double price = MarketInfo(sym, MODE_BID);

    // M1
    line += (price > iMA(sym, PERIOD_M1, 20, 0, MODE_SMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_M1, 50, 0, MODE_SMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_M1, 200, 0, MODE_SMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_M1, 20, 0, MODE_EMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_M1, 50, 0, MODE_EMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_M1, 200, 0, MODE_EMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";

    // H1
    line += (price > iMA(sym, PERIOD_H1, 20, 0, MODE_SMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_H1, 50, 0, MODE_SMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_H1, 200, 0, MODE_SMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_H1, 20, 0, MODE_EMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";
    line += (price > iMA(sym, PERIOD_H1, 200, 0, MODE_EMA, PRICE_CLOSE, 0) ? "1" : "0") + ",";

    // === MACD ===
    int macdTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_M30, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(macdTFs); tf++)
    {
        double macdMain = iMACD(sym, macdTFs[tf], 12, 26, 9, PRICE_CLOSE, MODE_MAIN, 0);
        double macdSignal = iMACD(sym, macdTFs[tf], 12, 26, 9, PRICE_CLOSE, MODE_SIGNAL, 0);
        double macdHist = macdMain - macdSignal;

        line += DoubleToString(macdMain, 6) + ",";
        line += DoubleToString(macdSignal, 6) + ",";
        line += DoubleToString(macdHist, 6) + ",";
    }

    // === Stochastic ===
    int stochTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_M30, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(stochTFs); tf++)
    {
        double stochK = iStochastic(sym, stochTFs[tf], 14, 3, 3, MODE_SMA, 0, MODE_MAIN, 0);
        double stochD = iStochastic(sym, stochTFs[tf], 14, 3, 3, MODE_SMA, 0, MODE_SIGNAL, 0);

        line += DoubleToString(stochK, 2) + ",";
        line += DoubleToString(stochD, 2) + ",";
    }

    // === Bollinger Bands ===
    int bbTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(bbTFs); tf++)
    {
        double bbUpper = iBands(sym, bbTFs[tf], 20, 2, 0, PRICE_CLOSE, MODE_UPPER, 0);
        double bbMiddle = iBands(sym, bbTFs[tf], 20, 2, 0, PRICE_CLOSE, MODE_MAIN, 0);
        double bbLower = iBands(sym, bbTFs[tf], 20, 2, 0, PRICE_CLOSE, MODE_LOWER, 0);
        double bbWidth = (bbUpper - bbLower) / bbMiddle * 100;
        double bbPercent = (bbUpper - bbLower) > 0 ? (price - bbLower) / (bbUpper - bbLower) : 0.5;

        line += DoubleToString(bbUpper, digits) + ",";
        line += DoubleToString(bbMiddle, digits) + ",";
        line += DoubleToString(bbLower, digits) + ",";
        line += DoubleToString(bbWidth, 3) + ",";
        line += DoubleToString(bbPercent, 3) + ",";
    }

    // === ATR ===
    int atrPeriods[] = {7, 14, 21};
    int atrTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(atrTFs); tf++)
    {
        for(int p = 0; p < ArraySize(atrPeriods); p++)
        {
            double atr = iATR(sym, atrTFs[tf], atrPeriods[p], 0);
            line += DoubleToString(atr, digits) + ",";
        }
    }

    // === ADX ===
    int adxTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(adxTFs); tf++)
    {
        double adx = iADX(sym, adxTFs[tf], 14, PRICE_CLOSE, MODE_MAIN, 0);
        double plusDI = iADX(sym, adxTFs[tf], 14, PRICE_CLOSE, MODE_PLUSDI, 0);
        double minusDI = iADX(sym, adxTFs[tf], 14, PRICE_CLOSE, MODE_MINUSDI, 0);

        line += DoubleToString(adx, 2) + ",";
        line += DoubleToString(plusDI, 2) + ",";
        line += DoubleToString(minusDI, 2) + ",";
    }

    // === CCI ===
    int cciTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_M30, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    // CCI 14
    for(int tf = 0; tf < ArraySize(cciTFs); tf++)
    {
        double cci = iCCI(sym, cciTFs[tf], 14, PRICE_TYPICAL, 0);
        line += DoubleToString(cci, 2) + ",";
    }
    // CCI 20
    for(int tf = 0; tf < ArraySize(cciTFs); tf++)
    {
        double cci = iCCI(sym, cciTFs[tf], 20, PRICE_TYPICAL, 0);
        line += DoubleToString(cci, 2) + ",";
    }

    // === Williams %R ===
    int wprTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(wprTFs); tf++)
    {
        double wpr = iWPR(sym, wprTFs[tf], 14, 0);
        line += DoubleToString(wpr, 2) + ",";
    }

    // === Momentum ===
    int momTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(momTFs); tf++)
    {
        double mom = iMomentum(sym, momTFs[tf], 10, PRICE_CLOSE, 0);
        line += DoubleToString(mom, 4) + ",";
    }

    // === Volume ===
    int volTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(volTFs); tf++)
    {
        long vol = iVolume(sym, volTFs[tf], 0);
        line += IntegerToString(vol) + ",";
    }

    // Volume Average and Ratio
    double volAvg20_M1 = 0, volAvg20_H1 = 0;
    for(int i = 0; i < 20; i++)
    {
        volAvg20_M1 += (double)iVolume(sym, PERIOD_M1, i);
        volAvg20_H1 += (double)iVolume(sym, PERIOD_H1, i);
    }
    volAvg20_M1 /= 20;
    volAvg20_H1 /= 20;

    line += DoubleToString(volAvg20_M1, 0) + ",";
    line += DoubleToString(volAvg20_H1, 0) + ",";

    double volRatio_M1 = volAvg20_M1 > 0 ? iVolume(sym, PERIOD_M1, 0) / volAvg20_M1 : 1;
    double volRatio_H1 = volAvg20_H1 > 0 ? iVolume(sym, PERIOD_H1, 0) / volAvg20_H1 : 1;
    line += DoubleToString(volRatio_M1, 2) + ",";
    line += DoubleToString(volRatio_H1, 2) + ",";

    // === Candle Data ===
    int candleTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(candleTFs); tf++)
    {
        double o = iOpen(sym, candleTFs[tf], 0);
        double h = iHigh(sym, candleTFs[tf], 0);
        double l = iLow(sym, candleTFs[tf], 0);
        double c = iClose(sym, candleTFs[tf], 0);
        double body = MathAbs(c - o);
        double upperWick = h - MathMax(o, c);
        double lowerWick = MathMin(o, c) - l;
        bool isBullish = c > o;
        bool isDoji = body < (h - l) * 0.1;

        line += DoubleToString(o, digits) + ",";
        line += DoubleToString(h, digits) + ",";
        line += DoubleToString(l, digits) + ",";
        line += DoubleToString(c, digits) + ",";
        line += DoubleToString(body / point, 1) + ",";

        if(tf == 0) // M1 only - full details
        {
            line += DoubleToString(upperWick / point, 1) + ",";
            line += DoubleToString(lowerWick / point, 1) + ",";
            line += (isBullish ? "1" : "0") + ",";
            line += (isDoji ? "1" : "0") + ",";
        }
        else
        {
            line += (isBullish ? "1" : "0") + ",";
        }
    }

    // === Previous Candles (M1) ===
    for(int i = 1; i <= 3; i++)
    {
        double h = iHigh(sym, PERIOD_M1, i);
        double l = iLow(sym, PERIOD_M1, i);
        double c = iClose(sym, PERIOD_M1, i);
        double o = iOpen(sym, PERIOD_M1, i);

        line += DoubleToString(h, digits) + ",";
        line += DoubleToString(l, digits) + ",";
        line += DoubleToString(c, digits) + ",";
        line += (c > o ? "1" : "0") + ",";
    }

    // === Previous Candles (H1) ===
    for(int i = 1; i <= 3; i++)
    {
        double h = iHigh(sym, PERIOD_H1, i);
        double l = iLow(sym, PERIOD_H1, i);
        double c = iClose(sym, PERIOD_H1, i);
        double o = iOpen(sym, PERIOD_H1, i);

        line += DoubleToString(h, digits) + ",";
        line += DoubleToString(l, digits) + ",";
        line += DoubleToString(c, digits) + ",";
        line += (c > o ? "1" : "0") + ",";
    }

    // === Support/Resistance (Highest/Lowest) ===
    line += DoubleToString(iHigh(sym, PERIOD_M1, iHighest(sym, PERIOD_M1, MODE_HIGH, 20, 0)), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_M1, iLowest(sym, PERIOD_M1, MODE_LOW, 20, 0)), digits) + ",";
    line += DoubleToString(iHigh(sym, PERIOD_M1, iHighest(sym, PERIOD_M1, MODE_HIGH, 50, 0)), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_M1, iLowest(sym, PERIOD_M1, MODE_LOW, 50, 0)), digits) + ",";
    line += DoubleToString(iHigh(sym, PERIOD_H1, iHighest(sym, PERIOD_H1, MODE_HIGH, 20, 0)), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_H1, iLowest(sym, PERIOD_H1, MODE_LOW, 20, 0)), digits) + ",";
    line += DoubleToString(iHigh(sym, PERIOD_H1, iHighest(sym, PERIOD_H1, MODE_HIGH, 50, 0)), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_H1, iLowest(sym, PERIOD_H1, MODE_LOW, 50, 0)), digits) + ",";
    line += DoubleToString(iHigh(sym, PERIOD_D1, iHighest(sym, PERIOD_D1, MODE_HIGH, 20, 0)), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_D1, iLowest(sym, PERIOD_D1, MODE_LOW, 20, 0)), digits) + ",";

    // === Daily/Weekly/Monthly Levels ===
    line += DoubleToString(iOpen(sym, PERIOD_D1, 0), digits) + ",";
    line += DoubleToString(iHigh(sym, PERIOD_D1, 0), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_D1, 0), digits) + ",";
    line += DoubleToString(iClose(sym, PERIOD_D1, 1), digits) + ",";

    line += DoubleToString(iOpen(sym, PERIOD_W1, 0), digits) + ",";
    line += DoubleToString(iHigh(sym, PERIOD_W1, 0), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_W1, 0), digits) + ",";
    line += DoubleToString(iClose(sym, PERIOD_W1, 1), digits) + ",";

    line += DoubleToString(iOpen(sym, PERIOD_MN1, 0), digits) + ",";
    line += DoubleToString(iHigh(sym, PERIOD_MN1, 0), digits) + ",";
    line += DoubleToString(iLow(sym, PERIOD_MN1, 0), digits) + ",";
    line += DoubleToString(iClose(sym, PERIOD_MN1, 1), digits) + ",";

    // === Pivot Points (من اليوم السابق) ===
    double prevHigh = iHigh(sym, PERIOD_D1, 1);
    double prevLow = iLow(sym, PERIOD_D1, 1);
    double prevClose = iClose(sym, PERIOD_D1, 1);
    double pivot = (prevHigh + prevLow + prevClose) / 3;

    double r1 = 2 * pivot - prevLow;
    double r2 = pivot + (prevHigh - prevLow);
    double r3 = prevHigh + 2 * (pivot - prevLow);
    double s1 = 2 * pivot - prevHigh;
    double s2 = pivot - (prevHigh - prevLow);
    double s3 = prevLow - 2 * (prevHigh - pivot);

    line += DoubleToString(pivot, digits) + ",";
    line += DoubleToString(r1, digits) + ",";
    line += DoubleToString(r2, digits) + ",";
    line += DoubleToString(r3, digits) + ",";
    line += DoubleToString(s1, digits) + ",";
    line += DoubleToString(s2, digits) + ",";
    line += DoubleToString(s3, digits) + ",";

    // === Fibonacci Levels ===
    double dayHigh = iHigh(sym, PERIOD_D1, 0);
    double dayLow = iLow(sym, PERIOD_D1, 0);
    double dayRange = dayHigh - dayLow;

    line += DoubleToString(dayHigh - dayRange * 0.236, digits) + ",";
    line += DoubleToString(dayHigh - dayRange * 0.382, digits) + ",";
    line += DoubleToString(dayHigh - dayRange * 0.500, digits) + ",";
    line += DoubleToString(dayHigh - dayRange * 0.618, digits) + ",";
    line += DoubleToString(dayHigh - dayRange * 0.786, digits) + ",";

    // === Ichimoku (H1) ===
    double tenkan = iIchimoku(sym, PERIOD_H1, 9, 26, 52, MODE_TENKANSEN, 0);
    double kijun = iIchimoku(sym, PERIOD_H1, 9, 26, 52, MODE_KIJUNSEN, 0);
    double spanA = iIchimoku(sym, PERIOD_H1, 9, 26, 52, MODE_SENKOUSPANA, 0);
    double spanB = iIchimoku(sym, PERIOD_H1, 9, 26, 52, MODE_SENKOUSPANB, 0);
    double chikou = iIchimoku(sym, PERIOD_H1, 9, 26, 52, MODE_CHIKOUSPAN, 26);

    line += DoubleToString(tenkan, digits) + ",";
    line += DoubleToString(kijun, digits) + ",";
    line += DoubleToString(spanA, digits) + ",";
    line += DoubleToString(spanB, digits) + ",";
    line += DoubleToString(chikou, digits) + ",";

    bool aboveCloud = price > MathMax(spanA, spanB);
    bool inCloud = price > MathMin(spanA, spanB) && price < MathMax(spanA, spanB);
    line += (aboveCloud ? "1" : "0") + ",";
    line += (inCloud ? "1" : "0") + ",";

    // === Parabolic SAR ===
    int sarTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(sarTFs); tf++)
    {
        double sar = iSAR(sym, sarTFs[tf], 0.02, 0.2, 0);
        line += DoubleToString(sar, digits) + ",";
    }
    line += (price > iSAR(sym, PERIOD_M1, 0.02, 0.2, 0) ? "1" : "0") + ",";
    line += (price > iSAR(sym, PERIOD_H1, 0.02, 0.2, 0) ? "1" : "0") + ",";

    // === Standard Deviation ===
    line += DoubleToString(iStdDev(sym, PERIOD_M1, 20, 0, MODE_SMA, PRICE_CLOSE, 0), digits) + ",";
    line += DoubleToString(iStdDev(sym, PERIOD_M5, 20, 0, MODE_SMA, PRICE_CLOSE, 0), digits) + ",";
    line += DoubleToString(iStdDev(sym, PERIOD_H1, 20, 0, MODE_SMA, PRICE_CLOSE, 0), digits) + ",";

    // === Force Index ===
    line += DoubleToString(iForce(sym, PERIOD_M1, 13, MODE_SMA, PRICE_CLOSE, 0), 6) + ",";
    line += DoubleToString(iForce(sym, PERIOD_H1, 13, MODE_SMA, PRICE_CLOSE, 0), 6) + ",";

    // === Money Flow Index ===
    line += DoubleToString(iMFI(sym, PERIOD_M1, 14, 0), 2) + ",";
    line += DoubleToString(iMFI(sym, PERIOD_M5, 14, 0), 2) + ",";
    line += DoubleToString(iMFI(sym, PERIOD_H1, 14, 0), 2) + ",";

    // === OBV Direction ===
    double obv0_M1 = iOBV(sym, PERIOD_M1, PRICE_CLOSE, 0);
    double obv1_M1 = iOBV(sym, PERIOD_M1, PRICE_CLOSE, 1);
    double obv0_H1 = iOBV(sym, PERIOD_H1, PRICE_CLOSE, 0);
    double obv1_H1 = iOBV(sym, PERIOD_H1, PRICE_CLOSE, 1);
    line += (obv0_M1 > obv1_M1 ? "1" : "0") + ",";
    line += (obv0_H1 > obv1_H1 ? "1" : "0") + ",";

    // === Price Changes ===
    double close0_M1 = iClose(sym, PERIOD_M1, 0);
    line += DoubleToString((close0_M1 - iClose(sym, PERIOD_M1, 1)) / pipValue, 1) + ",";
    line += DoubleToString((close0_M1 - iClose(sym, PERIOD_M1, 5)) / pipValue, 1) + ",";
    line += DoubleToString((close0_M1 - iClose(sym, PERIOD_M1, 10)) / pipValue, 1) + ",";

    double close0_H1 = iClose(sym, PERIOD_H1, 0);
    line += DoubleToString((close0_H1 - iClose(sym, PERIOD_H1, 1)) / pipValue, 1) + ",";
    line += DoubleToString((close0_H1 - iClose(sym, PERIOD_H1, 5)) / pipValue, 1) + ",";
    line += DoubleToString((close0_H1 - iClose(sym, PERIOD_H1, 10)) / pipValue, 1) + ",";

    // === Volatility ===
    double atr14_H1 = iATR(sym, PERIOD_H1, 14, 0);
    double atr14_D1 = iATR(sym, PERIOD_D1, 14, 0);
    double volRatio = atr14_D1 > 0 ? atr14_H1 / atr14_D1 : 1;
    double atrPercent = price > 0 ? (atr14_H1 / price) * 100 : 0;
    line += DoubleToString(volRatio, 3) + ",";
    line += DoubleToString(atrPercent, 4) + ",";

    // === Trade Specific ===
    int tradeAgeMin = (int)((TimeCurrent() - OrderOpenTime()) / 60);
    int tradeAgeBarsM1 = iBarShift(sym, PERIOD_M1, OrderOpenTime(), false);
    int tradeAgeBarsH1 = iBarShift(sym, PERIOD_H1, OrderOpenTime(), false);

    line += IntegerToString(tradeAgeMin) + ",";
    line += IntegerToString(tradeAgeBarsM1) + ",";
    line += IntegerToString(tradeAgeBarsH1) + ",";

    // Max profit/loss (يحتاج tracking - placeholder)
    line += "0,0,"; // سنحتاج تتبع هذا

    // SL/TP Distance in ATR
    double slDistATR = 0, tpDistATR = 0;
    if(atr14_H1 > 0)
    {
        if(OrderStopLoss() > 0)
            slDistATR = MathAbs(currentPrice - OrderStopLoss()) / atr14_H1;
        if(OrderTakeProfit() > 0)
            tpDistATR = MathAbs(OrderTakeProfit() - currentPrice) / atr14_H1;
    }
    line += DoubleToString(slDistATR, 2) + ",";
    line += DoubleToString(tpDistATR, 2) + ",";

    // Risk/Reward
    double rr = 0;
    if(OrderStopLoss() > 0 && OrderTakeProfit() > 0)
    {
        double risk = MathAbs(OrderOpenPrice() - OrderStopLoss());
        double reward = MathAbs(OrderTakeProfit() - OrderOpenPrice());
        if(risk > 0) rr = reward / risk;
    }
    line += DoubleToString(rr, 2) + ",";

    // === Pattern Detection ===
    // Consecutive Up/Down bars
    int consUp_M1 = 0, consDown_M1 = 0;
    for(int i = 0; i < 10; i++)
    {
        if(iClose(sym, PERIOD_M1, i) > iOpen(sym, PERIOD_M1, i)) consUp_M1++;
        else break;
    }
    for(int i = 0; i < 10; i++)
    {
        if(iClose(sym, PERIOD_M1, i) < iOpen(sym, PERIOD_M1, i)) consDown_M1++;
        else break;
    }

    int consUp_H1 = 0, consDown_H1 = 0;
    for(int i = 0; i < 10; i++)
    {
        if(iClose(sym, PERIOD_H1, i) > iOpen(sym, PERIOD_H1, i)) consUp_H1++;
        else break;
    }
    for(int i = 0; i < 10; i++)
    {
        if(iClose(sym, PERIOD_H1, i) < iOpen(sym, PERIOD_H1, i)) consDown_H1++;
        else break;
    }

    line += IntegerToString(consUp_M1) + ",";
    line += IntegerToString(consDown_M1) + ",";
    line += IntegerToString(consUp_H1) + ",";
    line += IntegerToString(consDown_H1) + ",";

    // Higher Highs / Lower Lows
    int hh_M1 = 0, ll_M1 = 0;
    for(int i = 1; i < 5; i++)
    {
        if(iHigh(sym, PERIOD_M1, i-1) > iHigh(sym, PERIOD_M1, i)) hh_M1++;
        if(iLow(sym, PERIOD_M1, i-1) < iLow(sym, PERIOD_M1, i)) ll_M1++;
    }

    int hh_H1 = 0, ll_H1 = 0;
    for(int i = 1; i < 5; i++)
    {
        if(iHigh(sym, PERIOD_H1, i-1) > iHigh(sym, PERIOD_H1, i)) hh_H1++;
        if(iLow(sym, PERIOD_H1, i-1) < iLow(sym, PERIOD_H1, i)) ll_H1++;
    }

    line += IntegerToString(hh_M1) + ",";
    line += IntegerToString(ll_M1) + ",";
    line += IntegerToString(hh_H1) + ",";
    line += IntegerToString(ll_H1) + ",";

    // === Comment ===
    line += "\"" + OrderComment() + "\",";

    // ============================================================
    // === EXTRA INDICATORS ===
    // ============================================================

    // === Accelerator Oscillator (AC) ===
    int acTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(acTFs); tf++)
    {
        line += DoubleToString(iAC(sym, acTFs[tf], 0), 6) + ",";
    }

    // === Awesome Oscillator (AO) ===
    for(int tf = 0; tf < ArraySize(acTFs); tf++)
    {
        line += DoubleToString(iAO(sym, acTFs[tf], 0), 6) + ",";
    }

    // === Alligator (H1, H4, D1) ===
    int alligatorTFs[] = {PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(alligatorTFs); tf++)
    {
        line += DoubleToString(iAlligator(sym, alligatorTFs[tf], 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_GATORJAW, 0), digits) + ",";
        line += DoubleToString(iAlligator(sym, alligatorTFs[tf], 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_GATORTEETH, 0), digits) + ",";
        line += DoubleToString(iAlligator(sym, alligatorTFs[tf], 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_GATORLIPS, 0), digits) + ",";
    }

    // === Bears Power ===
    int bpTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(bpTFs); tf++)
    {
        line += DoubleToString(iBearsPower(sym, bpTFs[tf], 13, PRICE_CLOSE, 0), 6) + ",";
    }

    // === Bulls Power ===
    for(int tf = 0; tf < ArraySize(bpTFs); tf++)
    {
        line += DoubleToString(iBullsPower(sym, bpTFs[tf], 13, PRICE_CLOSE, 0), 6) + ",";
    }

    // === DeMarker ===
    int demTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(demTFs); tf++)
    {
        line += DoubleToString(iDeMarker(sym, demTFs[tf], 14, 0), 4) + ",";
    }

    // === Envelopes (H1, H4) ===
    double envUpper_H1 = iEnvelopes(sym, PERIOD_H1, 20, MODE_SMA, 0, PRICE_CLOSE, 0.1, MODE_UPPER, 0);
    double envLower_H1 = iEnvelopes(sym, PERIOD_H1, 20, MODE_SMA, 0, PRICE_CLOSE, 0.1, MODE_LOWER, 0);
    line += DoubleToString(envUpper_H1, digits) + ",";
    line += DoubleToString(envLower_H1, digits) + ",";
    line += (price < envUpper_H1 && price > envLower_H1 ? "1" : "0") + ",";

    double envUpper_H4 = iEnvelopes(sym, PERIOD_H4, 20, MODE_SMA, 0, PRICE_CLOSE, 0.1, MODE_UPPER, 0);
    double envLower_H4 = iEnvelopes(sym, PERIOD_H4, 20, MODE_SMA, 0, PRICE_CLOSE, 0.1, MODE_LOWER, 0);
    line += DoubleToString(envUpper_H4, digits) + ",";
    line += DoubleToString(envLower_H4, digits) + ",";
    line += (price < envUpper_H4 && price > envLower_H4 ? "1" : "0") + ",";

    // === Gator Oscillator (H1, H4) ===
    line += DoubleToString(iGator(sym, PERIOD_H1, 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_UPPER, 0), 6) + ",";
    line += DoubleToString(iGator(sym, PERIOD_H1, 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_LOWER, 0), 6) + ",";
    line += DoubleToString(iGator(sym, PERIOD_H4, 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_UPPER, 0), 6) + ",";
    line += DoubleToString(iGator(sym, PERIOD_H4, 13, 8, 8, 5, 5, 3, MODE_SMA, PRICE_MEDIAN, MODE_LOWER, 0), 6) + ",";

    // === Bill Williams MFI ===
    int bwmfiTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_H1, PERIOD_H4};
    for(int tf = 0; tf < ArraySize(bwmfiTFs); tf++)
    {
        line += DoubleToString(iBWMFI(sym, bwmfiTFs[tf], 0), 6) + ",";
    }

    // === RVI (Relative Vigor Index) ===
    int rviTFs[] = {PERIOD_M1, PERIOD_H1, PERIOD_H4};
    for(int tf = 0; tf < ArraySize(rviTFs); tf++)
    {
        line += DoubleToString(iRVI(sym, rviTFs[tf], 10, MODE_MAIN, 0), 4) + ",";
        line += DoubleToString(iRVI(sym, rviTFs[tf], 10, MODE_SIGNAL, 0), 4) + ",";
    }

    // === OsMA ===
    int osmaTFs[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
    for(int tf = 0; tf < ArraySize(osmaTFs); tf++)
    {
        line += DoubleToString(iOsMA(sym, osmaTFs[tf], 12, 26, 9, PRICE_CLOSE, 0), 6) + ",";
    }

    // === Accumulation/Distribution ===
    double ad_M1_0 = iAD(sym, PERIOD_M1, 0);
    double ad_M1_1 = iAD(sym, PERIOD_M1, 1);
    double ad_H1_0 = iAD(sym, PERIOD_H1, 0);
    double ad_H1_1 = iAD(sym, PERIOD_H1, 1);
    line += DoubleToString(ad_M1_0, 0) + ",";
    line += DoubleToString(ad_H1_0, 0) + ",";
    line += (ad_M1_0 > ad_M1_1 ? "1" : "0") + ",";
    line += (ad_H1_0 > ad_H1_1 ? "1" : "0") + ",";

    // === Fractals ===
    line += DoubleToString(iFractals(sym, PERIOD_M15, MODE_UPPER, 3), digits) + ",";
    line += DoubleToString(iFractals(sym, PERIOD_M15, MODE_LOWER, 3), digits) + ",";
    line += DoubleToString(iFractals(sym, PERIOD_H1, MODE_UPPER, 3), digits) + ",";
    line += DoubleToString(iFractals(sym, PERIOD_H1, MODE_LOWER, 3), digits) + ",";
    line += DoubleToString(iFractals(sym, PERIOD_H4, MODE_UPPER, 3), digits) + ",";
    line += DoubleToString(iFractals(sym, PERIOD_H4, MODE_LOWER, 3), digits) + ",";

    // Near Fractal detection
    double fracUp_H1 = FindNearestFractal(sym, PERIOD_H1, MODE_UPPER, 50);
    double fracDown_H1 = FindNearestFractal(sym, PERIOD_H1, MODE_LOWER, 50);
    line += DoubleToString(fracUp_H1, digits) + ",";
    line += DoubleToString(fracDown_H1, digits) + ",";

    // ============================================================
    // === CANDLESTICK PATTERNS ===
    // ============================================================
    line += LogCandlePatterns(sym);

    // ============================================================
    // === SMART MONEY CONCEPTS ===
    // ============================================================
    line += LogSmartMoneyConcepts(sym, price, digits, pipValue);

    // ============================================================
    // === MARKET STRUCTURE ===
    // ============================================================
    line += LogMarketStructure(sym, digits);

    // ============================================================
    // === PRICE LEVELS & ZONES ===
    // ============================================================
    line += LogPriceLevels(sym, price, digits, pipValue);

    // ============================================================
    // === EXTRA TIME CONTEXT ===
    // ============================================================
    line += LogTimeContext(now);

    // ============================================================
    // === MULTI-PAIR CORRELATION ===
    // ============================================================
    line += LogMultiPairData();

    // Write to file
    FileWriteString(fileHandle, line + "\n");
    FileFlush(fileHandle);

    Print("📝 ", eventType, " #", ticket, " - 400+ data points logged");
}

//+------------------------------------------------------------------+
//| فحص التعديلات                                                    |
//+------------------------------------------------------------------+
void CheckModifications(int idx)
{
    double currentSL = OrderStopLoss();
    double currentTP = OrderTakeProfit();
    double oldSL = trackedTrades[idx].sl;
    double oldTP = trackedTrades[idx].tp;

    bool slChanged = MathAbs(currentSL - oldSL) > Point;
    bool tpChanged = MathAbs(currentTP - oldTP) > Point;

    if(slChanged || tpChanged)
    {
        string eventType = "";
        if(slChanged && tpChanged) eventType = "MODIFY_BOTH";
        else if(slChanged) eventType = "MODIFY_SL";
        else eventType = "MODIFY_TP";

        LogEvent(eventType, OrderTicket(), oldSL, oldTP);

        // Update tracked
        trackedTrades[idx].sl = currentSL;
        trackedTrades[idx].tp = currentTP;
        trackedTrades[idx].profit = OrderProfit();
    }
}

//+------------------------------------------------------------------+
//| فحص الصفقات المغلقة                                               |
//+------------------------------------------------------------------+
void CheckClosedTrades()
{
    for(int i = trackedCount - 1; i >= 0; i--)
    {
        int ticket = trackedTrades[i].ticket;
        bool stillOpen = false;

        for(int j = 0; j < OrdersTotal(); j++)
        {
            if(OrderSelect(j, SELECT_BY_POS, MODE_TRADES))
            {
                if(OrderTicket() == ticket)
                {
                    stillOpen = true;
                    break;
                }
            }
        }

        if(!stillOpen)
        {
            if(OrderSelect(ticket, SELECT_BY_TICKET, MODE_HISTORY))
            {
                string closeReason = "CLOSE";
                double closePrice = OrderClosePrice();
                double sl = trackedTrades[i].sl;
                double tp = trackedTrades[i].tp;

                if(sl > 0 && MathAbs(closePrice - sl) < Point * 10)
                    closeReason = "CLOSE_SL";
                else if(tp > 0 && MathAbs(closePrice - tp) < Point * 10)
                    closeReason = "CLOSE_TP";

                LogEvent(closeReason, ticket, 0, 0);
            }

            RemoveFromTracked(i);
        }
    }
}

//+------------------------------------------------------------------+
//| Helper Functions                                                   |
//+------------------------------------------------------------------+
int FindTrackedTrade(int ticket)
{
    for(int i = 0; i < trackedCount; i++)
    {
        if(trackedTrades[i].ticket == ticket)
            return i;
    }
    return -1;
}

void AddToTracked()
{
    trackedCount++;
    ArrayResize(trackedTrades, trackedCount);

    int idx = trackedCount - 1;
    trackedTrades[idx].ticket = OrderTicket();
    trackedTrades[idx].type = OrderType();
    trackedTrades[idx].lots = OrderLots();
    trackedTrades[idx].openPrice = OrderOpenPrice();
    trackedTrades[idx].sl = OrderStopLoss();
    trackedTrades[idx].tp = OrderTakeProfit();
    trackedTrades[idx].profit = OrderProfit();
    trackedTrades[idx].openTime = OrderOpenTime();
    trackedTrades[idx].lastBid = MarketInfo(OrderSymbol(), MODE_BID);
    trackedTrades[idx].lastAsk = MarketInfo(OrderSymbol(), MODE_ASK);
}

void RemoveFromTracked(int idx)
{
    for(int i = idx; i < trackedCount - 1; i++)
    {
        trackedTrades[i] = trackedTrades[i + 1];
    }
    trackedCount--;
    ArrayResize(trackedTrades, trackedCount);
}

//+------------------------------------------------------------------+
//| Find Nearest Fractal                                               |
//+------------------------------------------------------------------+
double FindNearestFractal(string sym, int tf, int mode, int lookback)
{
    for(int i = 3; i < lookback; i++)
    {
        double frac = iFractals(sym, tf, mode, i);
        if(frac > 0) return frac;
    }
    return 0;
}

//+------------------------------------------------------------------+
//| Log Candlestick Patterns                                          |
//+------------------------------------------------------------------+
string LogCandlePatterns(string sym)
{
    string result = "";
    int tfs[] = {PERIOD_M15, PERIOD_H1, PERIOD_H4};

    for(int t = 0; t < ArraySize(tfs); t++)
    {
        int tf = tfs[t];

        // Current and previous candles
        double o0 = iOpen(sym, tf, 0), h0 = iHigh(sym, tf, 0), l0 = iLow(sym, tf, 0), c0 = iClose(sym, tf, 0);
        double o1 = iOpen(sym, tf, 1), h1 = iHigh(sym, tf, 1), l1 = iLow(sym, tf, 1), c1 = iClose(sym, tf, 1);
        double o2 = iOpen(sym, tf, 2), h2 = iHigh(sym, tf, 2), l2 = iLow(sym, tf, 2), c2 = iClose(sym, tf, 2);

        double body0 = MathAbs(c0 - o0);
        double body1 = MathAbs(c1 - o1);
        double range0 = h0 - l0;
        double range1 = h1 - l1;

        // Bullish Engulfing
        bool bullEngulf = (c1 < o1) && (c0 > o0) && (o0 <= c1) && (c0 >= o1) && (body0 > body1);
        // Bearish Engulfing
        bool bearEngulf = (c1 > o1) && (c0 < o0) && (o0 >= c1) && (c0 <= o1) && (body0 > body1);

        result += (bullEngulf ? "1" : "0") + ",";
        result += (bearEngulf ? "1" : "0") + ",";

        if(t < 2) continue; // Skip pin bar for M15 and H1 (already added engulfing)

        // For H1 only, add more patterns
        if(tf == PERIOD_H1)
        {
            // Pin Bar Bull (long lower wick)
            double lowerWick1 = MathMin(o1, c1) - l1;
            double upperWick1 = h1 - MathMax(o1, c1);
            bool pinBarBull = (lowerWick1 > body1 * 2) && (lowerWick1 > upperWick1 * 2);
            bool pinBarBear = (upperWick1 > body1 * 2) && (upperWick1 > lowerWick1 * 2);

            result += (pinBarBull ? "1" : "0") + ",";
            result += (pinBarBear ? "1" : "0") + ",";
        }
    }

    // Doji (M15, H1, H4)
    for(int t = 0; t < 3; t++)
    {
        int tf = (t == 0) ? PERIOD_M15 : (t == 1) ? PERIOD_H1 : PERIOD_H4;
        double body = MathAbs(iClose(sym, tf, 1) - iOpen(sym, tf, 1));
        double range = iHigh(sym, tf, 1) - iLow(sym, tf, 1);
        bool doji = (range > 0) && (body < range * 0.1);
        result += (doji ? "1" : "0") + ",";
    }

    // H1 specific patterns
    double o1 = iOpen(sym, PERIOD_H1, 1), c1 = iClose(sym, PERIOD_H1, 1);
    double h1 = iHigh(sym, PERIOD_H1, 1), l1 = iLow(sym, PERIOD_H1, 1);
    double body1 = MathAbs(c1 - o1);
    double lowerWick = MathMin(o1, c1) - l1;
    double upperWick = h1 - MathMax(o1, c1);

    // Hammer
    bool hammer = (c1 > o1) && (lowerWick > body1 * 2) && (upperWick < body1 * 0.5);
    result += (hammer ? "1" : "0") + ",";

    // Shooting Star
    bool shootingStar = (c1 < o1) && (upperWick > body1 * 2) && (lowerWick < body1 * 0.5);
    result += (shootingStar ? "1" : "0") + ",";

    // Morning Star (3 candles)
    double o2 = iOpen(sym, PERIOD_H1, 2), c2 = iClose(sym, PERIOD_H1, 2);
    double o3 = iOpen(sym, PERIOD_H1, 3), c3 = iClose(sym, PERIOD_H1, 3);
    double body2 = MathAbs(c2 - o2);
    double body3 = MathAbs(c3 - o3);

    bool morningStar = (c3 < o3) && (body2 < body3 * 0.3) && (c1 > o1) && (c1 > (o3 + c3) / 2);
    bool eveningStar = (c3 > o3) && (body2 < body3 * 0.3) && (c1 < o1) && (c1 < (o3 + c3) / 2);
    result += (morningStar ? "1" : "0") + ",";
    result += (eveningStar ? "1" : "0") + ",";

    // Three White Soldiers / Three Black Crows
    bool threeWhite = true, threeBlack = true;
    for(int i = 1; i <= 3; i++)
    {
        double o = iOpen(sym, PERIOD_H1, i);
        double c = iClose(sym, PERIOD_H1, i);
        if(c <= o) threeWhite = false;
        if(c >= o) threeBlack = false;
    }
    result += (threeWhite ? "1" : "0") + ",";
    result += (threeBlack ? "1" : "0") + ",";

    return result;
}

//+------------------------------------------------------------------+
//| Log Smart Money Concepts                                          |
//+------------------------------------------------------------------+
string LogSmartMoneyConcepts(string sym, double price, int digits, double pipValue)
{
    string result = "";

    // === Order Blocks (simplified - last significant candle before impulse) ===
    double obBull_H1 = FindOrderBlock(sym, PERIOD_H1, true, 50);
    double obBear_H1 = FindOrderBlock(sym, PERIOD_H1, false, 50);
    double obBull_H4 = FindOrderBlock(sym, PERIOD_H4, true, 50);
    double obBear_H4 = FindOrderBlock(sym, PERIOD_H4, false, 50);

    result += DoubleToString(obBull_H1, digits) + ",";
    result += DoubleToString(obBear_H1, digits) + ",";
    result += DoubleToString(obBull_H4, digits) + ",";
    result += DoubleToString(obBear_H4, digits) + ",";

    // Distance to OB
    result += DoubleToString(obBull_H1 > 0 ? MathAbs(price - obBull_H1) / pipValue : 0, 1) + ",";
    result += DoubleToString(obBear_H1 > 0 ? MathAbs(price - obBear_H1) / pipValue : 0, 1) + ",";

    // === Fair Value Gaps (FVG) ===
    double fvgBull_H1 = 0, fvgBear_H1 = 0;
    bool fvgBullExists = false, fvgBearExists = false;

    for(int i = 2; i < 30; i++)
    {
        double h_prev = iHigh(sym, PERIOD_H1, i);
        double l_next = iLow(sym, PERIOD_H1, i - 2);

        // Bullish FVG (gap up)
        if(l_next > h_prev)
        {
            fvgBullExists = true;
            if(fvgBull_H1 == 0) fvgBull_H1 = (h_prev + l_next) / 2;
        }

        double l_prev = iLow(sym, PERIOD_H1, i);
        double h_next = iHigh(sym, PERIOD_H1, i - 2);

        // Bearish FVG (gap down)
        if(h_next < l_prev)
        {
            fvgBearExists = true;
            if(fvgBear_H1 == 0) fvgBear_H1 = (l_prev + h_next) / 2;
        }
    }

    result += (fvgBullExists ? "1" : "0") + ",";
    result += (fvgBearExists ? "1" : "0") + ",";
    result += DoubleToString(fvgBull_H1, digits) + ",";
    result += DoubleToString(fvgBear_H1, digits) + ",";

    // In FVG zone
    bool inFVG = (fvgBull_H1 > 0 && MathAbs(price - fvgBull_H1) < iATR(sym, PERIOD_H1, 14, 0)) ||
                 (fvgBear_H1 > 0 && MathAbs(price - fvgBear_H1) < iATR(sym, PERIOD_H1, 14, 0));
    result += (inFVG ? "1" : "0") + ",";

    // === Liquidity Zones (swing highs/lows with multiple touches) ===
    double liqHigh_H1 = iHigh(sym, PERIOD_H1, iHighest(sym, PERIOD_H1, MODE_HIGH, 50, 0));
    double liqLow_H1 = iLow(sym, PERIOD_H1, iLowest(sym, PERIOD_H1, MODE_LOW, 50, 0));
    double liqHigh_H4 = iHigh(sym, PERIOD_H4, iHighest(sym, PERIOD_H4, MODE_HIGH, 50, 0));
    double liqLow_H4 = iLow(sym, PERIOD_H4, iLowest(sym, PERIOD_H4, MODE_LOW, 50, 0));

    result += DoubleToString(liqHigh_H1, digits) + ",";
    result += DoubleToString(liqLow_H1, digits) + ",";
    result += DoubleToString(liqHigh_H4, digits) + ",";
    result += DoubleToString(liqLow_H4, digits) + ",";
    result += DoubleToString(MathAbs(price - liqHigh_H1) / pipValue, 1) + ",";
    result += DoubleToString(MathAbs(price - liqLow_H1) / pipValue, 1) + ",";

    // === BOS / CHOCH ===
    int lastBOS_Bull_H1 = FindBOS(sym, PERIOD_H1, true, 50);
    int lastBOS_Bear_H1 = FindBOS(sym, PERIOD_H1, false, 50);
    int lastCHOCH_H1 = FindCHOCH(sym, PERIOD_H1, 50);

    result += IntegerToString(lastBOS_Bull_H1) + ",";
    result += IntegerToString(lastBOS_Bear_H1) + ",";
    result += IntegerToString(lastCHOCH_H1) + ",";

    // Swing Points
    double swingHigh_H1 = FindSwingHigh(sym, PERIOD_H1, 5, 50);
    double swingLow_H1 = FindSwingLow(sym, PERIOD_H1, 5, 50);
    double swingHigh_H4 = FindSwingHigh(sym, PERIOD_H4, 5, 50);
    double swingLow_H4 = FindSwingLow(sym, PERIOD_H4, 5, 50);

    result += DoubleToString(swingHigh_H1, digits) + ",";
    result += DoubleToString(swingLow_H1, digits) + ",";
    result += DoubleToString(swingHigh_H4, digits) + ",";
    result += DoubleToString(swingLow_H4, digits) + ",";

    // Trend (1=Up, 0=Range, -1=Down)
    int trend_H1 = DetectTrend(sym, PERIOD_H1);
    int trend_H4 = DetectTrend(sym, PERIOD_H4);
    int trend_D1 = DetectTrend(sym, PERIOD_D1);

    result += IntegerToString(trend_H1) + ",";
    result += IntegerToString(trend_H4) + ",";
    result += IntegerToString(trend_D1) + ",";

    return result;
}

//+------------------------------------------------------------------+
//| Find Order Block                                                   |
//+------------------------------------------------------------------+
double FindOrderBlock(string sym, int tf, bool bullish, int lookback)
{
    for(int i = 2; i < lookback; i++)
    {
        double o = iOpen(sym, tf, i);
        double c = iClose(sym, tf, i);
        double o_next = iOpen(sym, tf, i - 1);
        double c_next = iClose(sym, tf, i - 1);

        if(bullish)
        {
            // Last bearish candle before bullish impulse
            if(c < o && c_next > o_next && (c_next - o_next) > MathAbs(c - o) * 2)
            {
                return (o + c) / 2;
            }
        }
        else
        {
            // Last bullish candle before bearish impulse
            if(c > o && c_next < o_next && (o_next - c_next) > MathAbs(c - o) * 2)
            {
                return (o + c) / 2;
            }
        }
    }
    return 0;
}

//+------------------------------------------------------------------+
//| Find BOS (Break of Structure)                                      |
//+------------------------------------------------------------------+
int FindBOS(string sym, int tf, bool bullish, int lookback)
{
    double lastSwing = 0;

    for(int i = 5; i < lookback; i++)
    {
        if(bullish)
        {
            double swingHigh = FindSwingHigh(sym, tf, 3, i);
            if(swingHigh > 0)
            {
                if(lastSwing == 0) lastSwing = swingHigh;
                else if(iClose(sym, tf, 0) > lastSwing) return i;
            }
        }
        else
        {
            double swingLow = FindSwingLow(sym, tf, 3, i);
            if(swingLow > 0)
            {
                if(lastSwing == 0) lastSwing = swingLow;
                else if(iClose(sym, tf, 0) < lastSwing) return i;
            }
        }
    }
    return 0;
}

//+------------------------------------------------------------------+
//| Find CHOCH (Change of Character)                                   |
//+------------------------------------------------------------------+
int FindCHOCH(string sym, int tf, int lookback)
{
    // Simplified: detect when trend changes
    int prevTrend = 0;
    for(int i = 5; i < lookback; i++)
    {
        double ma20 = iMA(sym, tf, 20, 0, MODE_SMA, PRICE_CLOSE, i);
        double ma50 = iMA(sym, tf, 50, 0, MODE_SMA, PRICE_CLOSE, i);

        int currTrend = (ma20 > ma50) ? 1 : -1;

        if(prevTrend != 0 && currTrend != prevTrend)
        {
            return i;
        }
        prevTrend = currTrend;
    }
    return 0;
}

//+------------------------------------------------------------------+
//| Find Swing High                                                    |
//+------------------------------------------------------------------+
double FindSwingHigh(string sym, int tf, int leftBars, int lookback)
{
    for(int i = leftBars; i < lookback - leftBars; i++)
    {
        double high = iHigh(sym, tf, i);
        bool isSwing = true;

        for(int j = 1; j <= leftBars; j++)
        {
            if(iHigh(sym, tf, i - j) >= high || iHigh(sym, tf, i + j) >= high)
            {
                isSwing = false;
                break;
            }
        }

        if(isSwing) return high;
    }
    return 0;
}

//+------------------------------------------------------------------+
//| Find Swing Low                                                     |
//+------------------------------------------------------------------+
double FindSwingLow(string sym, int tf, int leftBars, int lookback)
{
    for(int i = leftBars; i < lookback - leftBars; i++)
    {
        double low = iLow(sym, tf, i);
        bool isSwing = true;

        for(int j = 1; j <= leftBars; j++)
        {
            if(iLow(sym, tf, i - j) <= low || iLow(sym, tf, i + j) <= low)
            {
                isSwing = false;
                break;
            }
        }

        if(isSwing) return low;
    }
    return 0;
}

//+------------------------------------------------------------------+
//| Detect Trend                                                       |
//+------------------------------------------------------------------+
int DetectTrend(string sym, int tf)
{
    double ma20 = iMA(sym, tf, 20, 0, MODE_EMA, PRICE_CLOSE, 0);
    double ma50 = iMA(sym, tf, 50, 0, MODE_EMA, PRICE_CLOSE, 0);
    double ma200 = iMA(sym, tf, 200, 0, MODE_EMA, PRICE_CLOSE, 0);
    double price = iClose(sym, tf, 0);

    if(price > ma20 && ma20 > ma50 && ma50 > ma200) return 1;  // Uptrend
    if(price < ma20 && ma20 < ma50 && ma50 < ma200) return -1; // Downtrend
    return 0; // Range
}

//+------------------------------------------------------------------+
//| Log Market Structure                                               |
//+------------------------------------------------------------------+
string LogMarketStructure(string sym, int digits)
{
    string result = "";

    // Count HH, HL, LH, LL for H1 and H4
    int tfs[] = {PERIOD_H1, PERIOD_H4};

    for(int t = 0; t < ArraySize(tfs); t++)
    {
        int tf = tfs[t];
        int hh = 0, hl = 0, lh = 0, ll = 0;

        double prevSwingHigh = 0, prevSwingLow = 0;

        for(int i = 5; i < 50; i++)
        {
            double swingH = FindSwingHigh(sym, tf, 3, i + 10);
            double swingL = FindSwingLow(sym, tf, 3, i + 10);

            if(swingH > 0 && prevSwingHigh > 0)
            {
                if(swingH > prevSwingHigh) hh++;
                else lh++;
            }
            if(swingL > 0 && prevSwingLow > 0)
            {
                if(swingL > prevSwingLow) hl++;
                else ll++;
            }

            if(swingH > 0) prevSwingHigh = swingH;
            if(swingL > 0) prevSwingLow = swingL;
        }

        result += IntegerToString(hh) + ",";
        result += IntegerToString(hl) + ",";
        result += IntegerToString(lh) + ",";
        result += IntegerToString(ll) + ",";
    }

    // Last swing type (1=high, -1=low, 0=none)
    int lastSwingType_H1 = 0, lastSwingType_H4 = 0;
    for(int i = 3; i < 20; i++)
    {
        if(FindSwingHigh(sym, PERIOD_H1, 2, i + 5) > 0 && lastSwingType_H1 == 0) lastSwingType_H1 = 1;
        if(FindSwingLow(sym, PERIOD_H1, 2, i + 5) > 0 && lastSwingType_H1 == 0) lastSwingType_H1 = -1;
    }
    for(int i = 3; i < 20; i++)
    {
        if(FindSwingHigh(sym, PERIOD_H4, 2, i + 5) > 0 && lastSwingType_H4 == 0) lastSwingType_H4 = 1;
        if(FindSwingLow(sym, PERIOD_H4, 2, i + 5) > 0 && lastSwingType_H4 == 0) lastSwingType_H4 = -1;
    }

    result += IntegerToString(lastSwingType_H1) + ",";
    result += IntegerToString(lastSwingType_H4) + ",";

    // Bars since last swing
    int barsSinceSwingHigh_H1 = 0, barsSinceSwingLow_H1 = 0;
    for(int i = 3; i < 100; i++)
    {
        if(FindSwingHigh(sym, PERIOD_H1, 2, i + 5) > 0 && barsSinceSwingHigh_H1 == 0) barsSinceSwingHigh_H1 = i;
        if(FindSwingLow(sym, PERIOD_H1, 2, i + 5) > 0 && barsSinceSwingLow_H1 == 0) barsSinceSwingLow_H1 = i;
        if(barsSinceSwingHigh_H1 > 0 && barsSinceSwingLow_H1 > 0) break;
    }

    result += IntegerToString(barsSinceSwingHigh_H1) + ",";
    result += IntegerToString(barsSinceSwingLow_H1) + ",";

    return result;
}

//+------------------------------------------------------------------+
//| Log Price Levels                                                   |
//+------------------------------------------------------------------+
string LogPriceLevels(string sym, double price, int digits, double pipValue)
{
    string result = "";

    // Round number (e.g., 1.1000, 1.1100)
    double roundNum = MathFloor(price * 100) / 100;
    double nextRound = roundNum + 0.01;
    double nearestRound = (MathAbs(price - roundNum) < MathAbs(price - nextRound)) ? roundNum : nextRound;

    result += DoubleToString(nearestRound, digits) + ",";
    result += DoubleToString(MathAbs(price - nearestRound) / pipValue, 1) + ",";

    // Session ranges (simplified - using fixed hours)
    datetime now = TimeCurrent();
    int hour = TimeHour(now);

    // Asian session (0:00 - 8:00 GMT)
    double asianHigh = 0, asianLow = 999999;
    double londonHigh = 0, londonLow = 999999;
    double nyHigh = 0, nyLow = 999999;

    for(int i = 0; i < 100; i++)
    {
        datetime barTime = iTime(sym, PERIOD_M15, i);
        int barHour = TimeHour(barTime);

        double h = iHigh(sym, PERIOD_M15, i);
        double l = iLow(sym, PERIOD_M15, i);

        if(barHour >= 0 && barHour < 8)
        {
            if(h > asianHigh) asianHigh = h;
            if(l < asianLow) asianLow = l;
        }
        else if(barHour >= 8 && barHour < 16)
        {
            if(h > londonHigh) londonHigh = h;
            if(l < londonLow) londonLow = l;
        }
        else if(barHour >= 13 && barHour < 22)
        {
            if(h > nyHigh) nyHigh = h;
            if(l < nyLow) nyLow = l;
        }
    }

    result += DoubleToString(asianHigh, digits) + ",";
    result += DoubleToString(asianLow, digits) + ",";
    result += (price > asianLow && price < asianHigh ? "1" : "0") + ",";
    result += DoubleToString(londonHigh, digits) + ",";
    result += DoubleToString(londonLow, digits) + ",";
    result += DoubleToString(nyHigh, digits) + ",";
    result += DoubleToString(nyLow, digits) + ",";

    // Previous Day High/Low, Previous Week High/Low
    double pdh = iHigh(sym, PERIOD_D1, 1);
    double pdl = iLow(sym, PERIOD_D1, 1);
    double pwh = iHigh(sym, PERIOD_W1, 1);
    double pwl = iLow(sym, PERIOD_W1, 1);

    result += DoubleToString(pdh, digits) + ",";
    result += DoubleToString(pdl, digits) + ",";
    result += DoubleToString(pwh, digits) + ",";
    result += DoubleToString(pwl, digits) + ",";

    // Distance to PDH/PDL
    result += DoubleToString(MathAbs(price - pdh) / pipValue, 1) + ",";
    result += DoubleToString(MathAbs(price - pdl) / pipValue, 1) + ",";

    return result;
}

//+------------------------------------------------------------------+
//| Log Time Context                                                   |
//+------------------------------------------------------------------+
string LogTimeContext(datetime now)
{
    string result = "";

    // Minutes to candle close
    int minToM15Close = 15 - (TimeMinute(now) % 15);
    int minToH1Close = 60 - TimeMinute(now);

    result += IntegerToString(minToM15Close) + ",";
    result += IntegerToString(minToH1Close) + ",";

    // News time (simplified - check if near common news hours)
    int hour = TimeHour(now);
    int minute = TimeMinute(now);
    bool isNewsTime = (hour == 8 && minute >= 25 && minute <= 35) ||
                      (hour == 12 && minute >= 25 && minute <= 35) ||
                      (hour == 14 && minute >= 25 && minute <= 35);
    bool isHighImpact = (hour == 14 && minute >= 25 && minute <= 35); // NFP time

    result += (isNewsTime ? "1" : "0") + ",";
    result += (isHighImpact ? "1" : "0") + ",";

    // Day of week flags
    int dow = TimeDayOfWeek(now);
    result += (dow == 1 ? "1" : "0") + ","; // Monday
    result += (dow == 5 ? "1" : "0") + ","; // Friday

    // Week of month
    int dom = TimeDay(now);
    result += (dom <= 7 ? "1" : "0") + ",";  // First week
    result += (dom >= 22 ? "1" : "0") + ","; // Last week

    // Quarter
    int month = TimeMonth(now);
    int quarter = ((month - 1) / 3) + 1;
    result += IntegerToString(quarter) + ",";

    return result;
}

//+------------------------------------------------------------------+
//| Log Multi-Pair Data                                                |
//+------------------------------------------------------------------+
string LogMultiPairData()
{
    string result = "";

    // DXY Trend (using USDX or EURUSD inverse as proxy)
    double eurusd_ma20 = iMA("EURUSD", PERIOD_H1, 20, 0, MODE_EMA, PRICE_CLOSE, 0);
    double eurusd_ma50 = iMA("EURUSD", PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE, 0);
    int dxyTrend = (eurusd_ma20 < eurusd_ma50) ? 1 : -1; // Inverse for USD

    result += IntegerToString(dxyTrend) + ",";

    // RSI of major pairs
    double eurusd_rsi = iRSI("EURUSD", PERIOD_H1, 14, PRICE_CLOSE, 0);
    double gbpusd_rsi = iRSI("GBPUSD", PERIOD_H1, 14, PRICE_CLOSE, 0);
    double usdjpy_rsi = iRSI("USDJPY", PERIOD_H1, 14, PRICE_CLOSE, 0);

    result += DoubleToString(eurusd_rsi, 2) + ",";
    result += DoubleToString(gbpusd_rsi, 2) + ",";
    result += DoubleToString(usdjpy_rsi, 2) + ",";

    // Gold & Oil trend
    double gold_ma20 = iMA("XAUUSD", PERIOD_H1, 20, 0, MODE_EMA, PRICE_CLOSE, 0);
    double gold_ma50 = iMA("XAUUSD", PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE, 0);
    int goldTrend = (gold_ma20 > gold_ma50) ? 1 : -1;

    // Oil might not be available on all brokers
    int oilTrend = 0;

    result += IntegerToString(goldTrend) + ",";
    result += IntegerToString(oilTrend);

    return result;
}

//+------------------------------------------------------------------+
