//+------------------------------------------------------------------+
//|                                               TradeLogger.mq4     |
//|                        Trade Activity Logger for Reverse Engineer |
//|                                                                    |
//|  هذا الـ EA يسجل كل نشاط التداول في ملف CSV                       |
//|  يعمل بالتوازي مع أي بوت آخر                                      |
//+------------------------------------------------------------------+
#property copyright "MT4 Reverse Engineer"
#property link      ""
#property version   "1.00"
#property strict

//--- Input Parameters
input string LogFileName = "trade_log.csv";    // اسم ملف اللوج
input int    CheckInterval = 100;              // فترة الفحص (ميلي ثانية)
input bool   LogModifications = true;          // تسجيل التعديلات
input bool   LogIndicators = true;             // تسجيل المؤشرات

//--- Global Variables
int fileHandle = INVALID_HANDLE;
datetime lastCheck = 0;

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
};

TradeState trackedTrades[];
int trackedCount = 0;

//+------------------------------------------------------------------+
//| Expert initialization function                                     |
//+------------------------------------------------------------------+
int OnInit()
{
    // فتح ملف اللوج
    string fullPath = TerminalInfoString(TERMINAL_DATA_PATH) +
                      "\\MQL4\\Files\\" + LogFileName;

    fileHandle = FileOpen(LogFileName, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');

    if(fileHandle == INVALID_HANDLE)
    {
        Print("❌ فشل في فتح ملف اللوج: ", GetLastError());
        return(INIT_FAILED);
    }

    // كتابة الهيدر
    FileWrite(fileHandle,
        "Timestamp",
        "Event",
        "Ticket",
        "Symbol",
        "Type",
        "Lots",
        "OpenPrice",
        "CurrentPrice",
        "SL",
        "TP",
        "OldSL",
        "OldTP",
        "Profit",
        "RSI_14",
        "MACD",
        "ATR_14",
        "BB_Percent",
        "Comment"
    );

    Print("✅ TradeLogger initialized - File: ", LogFileName);

    // تعيين المؤقت
    EventSetMillisecondTimer(CheckInterval);

    return(INIT_SUCCEEDED);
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
        Print("📁 Log file closed");
    }
}

//+------------------------------------------------------------------+
//| Timer function - يفحص كل فترة                                    |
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
    // يمكن تفعيله للفحص على كل tick
    // CheckAllTrades();
}

//+------------------------------------------------------------------+
//| فحص جميع الصفقات                                                  |
//+------------------------------------------------------------------+
void CheckAllTrades()
{
    int totalOrders = OrdersTotal();

    // فحص الصفقات الحالية
    for(int i = 0; i < totalOrders; i++)
    {
        if(OrderSelect(i, SELECT_BY_POS, MODE_TRADES))
        {
            ProcessOrder();
        }
    }

    // فحص الصفقات المُغلقة
    CheckClosedTrades();
}

//+------------------------------------------------------------------+
//| معالجة صفقة واحدة                                                 |
//+------------------------------------------------------------------+
void ProcessOrder()
{
    int ticket = OrderTicket();

    // البحث في الصفقات المتتبعة
    int idx = FindTrackedTrade(ticket);

    if(idx == -1)
    {
        // صفقة جديدة
        LogNewTrade();
        AddToTracked();
    }
    else
    {
        // صفقة موجودة - فحص التعديلات
        if(LogModifications)
        {
            CheckModifications(idx);
        }
    }
}

//+------------------------------------------------------------------+
//| تسجيل صفقة جديدة                                                  |
//+------------------------------------------------------------------+
void LogNewTrade()
{
    string eventType = "OPEN";
    string tradeType = (OrderType() == OP_BUY) ? "BUY" : "SELL";

    // حساب المؤشرات
    double rsi = 0, macd = 0, atr = 0, bbPercent = 0;

    if(LogIndicators)
    {
        rsi = iRSI(OrderSymbol(), 0, 14, PRICE_CLOSE, 0);
        macd = iMACD(OrderSymbol(), 0, 12, 26, 9, PRICE_CLOSE, MODE_MAIN, 0);
        atr = iATR(OrderSymbol(), 0, 14, 0);

        double bbUpper = iBands(OrderSymbol(), 0, 20, 2, 0, PRICE_CLOSE, MODE_UPPER, 0);
        double bbLower = iBands(OrderSymbol(), 0, 20, 2, 0, PRICE_CLOSE, MODE_LOWER, 0);
        double price = (OrderType() == OP_BUY) ? Ask : Bid;
        bbPercent = (price - bbLower) / (bbUpper - bbLower);
    }

    // الكتابة للملف
    FileWrite(fileHandle,
        TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS),
        eventType,
        OrderTicket(),
        OrderSymbol(),
        tradeType,
        DoubleToString(OrderLots(), 2),
        DoubleToString(OrderOpenPrice(), 5),
        DoubleToString((OrderType() == OP_BUY) ? Bid : Ask, 5),
        DoubleToString(OrderStopLoss(), 5),
        DoubleToString(OrderTakeProfit(), 5),
        "",  // OldSL
        "",  // OldTP
        DoubleToString(OrderProfit(), 2),
        DoubleToString(rsi, 2),
        DoubleToString(macd, 6),
        DoubleToString(atr, 5),
        DoubleToString(bbPercent, 3),
        OrderComment()
    );

    FileFlush(fileHandle);

    Print("📝 NEW: #", OrderTicket(), " ", tradeType, " ", OrderSymbol(),
          " @ ", OrderOpenPrice(), " SL:", OrderStopLoss(), " TP:", OrderTakeProfit());
}

//+------------------------------------------------------------------+
//| فحص التعديلات على صفقة                                           |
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

        // حساب المؤشرات
        double rsi = 0, macd = 0, atr = 0, bbPercent = 0;

        if(LogIndicators)
        {
            rsi = iRSI(OrderSymbol(), 0, 14, PRICE_CLOSE, 0);
            macd = iMACD(OrderSymbol(), 0, 12, 26, 9, PRICE_CLOSE, MODE_MAIN, 0);
            atr = iATR(OrderSymbol(), 0, 14, 0);

            double bbUpper = iBands(OrderSymbol(), 0, 20, 2, 0, PRICE_CLOSE, MODE_UPPER, 0);
            double bbLower = iBands(OrderSymbol(), 0, 20, 2, 0, PRICE_CLOSE, MODE_LOWER, 0);
            double price = (OrderType() == OP_BUY) ? Bid : Ask;
            bbPercent = (price - bbLower) / (bbUpper - bbLower);
        }

        // الكتابة للملف
        FileWrite(fileHandle,
            TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS),
            eventType,
            OrderTicket(),
            OrderSymbol(),
            (OrderType() == OP_BUY) ? "BUY" : "SELL",
            DoubleToString(OrderLots(), 2),
            DoubleToString(OrderOpenPrice(), 5),
            DoubleToString((OrderType() == OP_BUY) ? Bid : Ask, 5),
            DoubleToString(currentSL, 5),
            DoubleToString(currentTP, 5),
            DoubleToString(oldSL, 5),
            DoubleToString(oldTP, 5),
            DoubleToString(OrderProfit(), 2),
            DoubleToString(rsi, 2),
            DoubleToString(macd, 6),
            DoubleToString(atr, 5),
            DoubleToString(bbPercent, 3),
            ""
        );

        FileFlush(fileHandle);

        // تحديث البيانات المتتبعة
        trackedTrades[idx].sl = currentSL;
        trackedTrades[idx].tp = currentTP;
        trackedTrades[idx].profit = OrderProfit();

        Print("🔄 ", eventType, ": #", OrderTicket(),
              " SL: ", oldSL, "→", currentSL,
              " TP: ", oldTP, "→", currentTP);
    }
}

//+------------------------------------------------------------------+
//| فحص الصفقات المُغلقة                                              |
//+------------------------------------------------------------------+
void CheckClosedTrades()
{
    for(int i = trackedCount - 1; i >= 0; i--)
    {
        int ticket = trackedTrades[i].ticket;

        // التحقق من أن الصفقة لا تزال مفتوحة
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
            // الصفقة أُغلقت - البحث في التاريخ
            if(OrderSelect(ticket, SELECT_BY_TICKET, MODE_HISTORY))
            {
                LogClosedTrade(i);
            }

            // إزالة من التتبع
            RemoveFromTracked(i);
        }
    }
}

//+------------------------------------------------------------------+
//| تسجيل صفقة مُغلقة                                                 |
//+------------------------------------------------------------------+
void LogClosedTrade(int idx)
{
    string closeReason = "CLOSE";

    // تحديد سبب الإغلاق
    double closePrice = OrderClosePrice();
    double sl = trackedTrades[idx].sl;
    double tp = trackedTrades[idx].tp;

    if(sl > 0 && MathAbs(closePrice - sl) < Point * 10)
        closeReason = "CLOSE_SL";
    else if(tp > 0 && MathAbs(closePrice - tp) < Point * 10)
        closeReason = "CLOSE_TP";

    // الكتابة للملف
    FileWrite(fileHandle,
        TimeToString(OrderCloseTime(), TIME_DATE|TIME_SECONDS),
        closeReason,
        OrderTicket(),
        OrderSymbol(),
        (OrderType() == OP_BUY) ? "BUY" : "SELL",
        DoubleToString(OrderLots(), 2),
        DoubleToString(OrderOpenPrice(), 5),
        DoubleToString(OrderClosePrice(), 5),
        DoubleToString(OrderStopLoss(), 5),
        DoubleToString(OrderTakeProfit(), 5),
        "",
        "",
        DoubleToString(OrderProfit(), 2),
        "",
        "",
        "",
        "",
        OrderComment()
    );

    FileFlush(fileHandle);

    Print("🔴 ", closeReason, ": #", OrderTicket(),
          " Profit: ", OrderProfit());
}

//+------------------------------------------------------------------+
//| البحث عن صفقة في المتتبعة                                        |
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

//+------------------------------------------------------------------+
//| إضافة صفقة للتتبع                                                 |
//+------------------------------------------------------------------+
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
}

//+------------------------------------------------------------------+
//| إزالة صفقة من التتبع                                              |
//+------------------------------------------------------------------+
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
