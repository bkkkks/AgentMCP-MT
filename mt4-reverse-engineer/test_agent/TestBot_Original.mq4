//+------------------------------------------------------------------+
//|                                            TestBot_Original.mq4  |
//|                    Advanced Multi-Strategy Bot for Agent Testing |
//|                         SMC + Indicators + MTF + Grid Recovery   |
//+------------------------------------------------------------------+
#property copyright "Advanced Test Bot v3.0"
#property version   "3.00"
#property strict

//=== ENUMS ===
enum ENUM_ENTRY_MODE { MODE_INDICATOR=0, MODE_SMC=1, MODE_COMBINED=2 };
enum ENUM_SL_TYPE { SL_FIXED=0, SL_ATR=1, SL_SWING=2 };
enum ENUM_TRAIL_TYPE { TRAIL_NONE=0, TRAIL_FIXED=1, TRAIL_ATR=2, TRAIL_PSAR=3 };

//--- Entry Mode
input ENUM_ENTRY_MODE EntryMode = MODE_COMBINED;
input bool   UseMTFConfirm = true;
input int    HTF_Period = PERIOD_H4;

//--- SMC Settings
input bool   UseOrderBlocks = true;
input bool   UseFVG = true;
input bool   UseLiquiditySweep = true;
input int    OB_Lookback = 50;
input int    FVG_MinPips = 10;

//--- Indicator Settings
input double BaseLot = 0.1;
input double MaxLot = 1.0;
input int    RSI_Period = 7;
input int    RSI_Oversold = 25;
input int    RSI_Overbought = 75;
input int    Stoch_K = 14;
input int    Stoch_D = 3;
input int    Stoch_Slow = 3;
input int    BB_Period = 20;
input double BB_Deviation = 2.0;
input int    MACD_Fast = 12;
input int    MACD_Slow = 26;
input int    MACD_Signal = 9;
input int    ATR_Period = 14;
input ENUM_SL_TYPE SL_Type = SL_ATR;
input double ATR_SL_Mult = 1.5;
input double ATR_TP_Mult = 2.5;
input int    SL_SwingBars = 10;
input int    EMA_Fast = 8;
input int    EMA_Mid = 21;
input int    EMA_Slow = 55;
input int    EMA_Trend = 200;
input int    ADX_Period = 14;
input int    ADX_Min = 20;

//--- Trailing Settings
input ENUM_TRAIL_TYPE TrailType = TRAIL_ATR;
input int    TrailStartPips = 30;
input double TrailingATR_Mult = 1.0;

//--- Breakeven & Partial
input int    BreakevenPips = 25;
input int    BreakevenLockPips = 8;
input int    PartialClosePips = 40;
input double PartialClosePercent = 50;
input int    Partial2Pips = 70;
input double Partial2Percent = 30;

//--- Grid Recovery (Optional)
input bool   UseGridRecovery = false;
input int    GridMaxLevels = 4;
input int    GridPipStep = 40;
input double GridMultiplier = 1.5;

//--- Session & Risk
input int    StartHour = 7;
input int    EndHour = 23;
input int    FridayEndHour = 18;
input bool   TradeAsian = false;
input bool   TradeLondon = true;
input bool   TradeNewYork = true;
input int    MaxSpread = 25;
input int    MaxDailyTrades = 33;
input int    MaxDailyLoss = 2000;
input double RiskPercent = 2.0;
input int    MagicNumber = 77889;

//--- Global Variables
double g_atr;
double g_point;
int g_digits;
int g_dailyTrades;
double g_dailyPL;
datetime g_lastDay;
datetime g_lastTradeBar;

//--- Trade State Arrays
bool g_partialClosed[];
bool g_partial2Closed[];
bool g_breakevenDone[];
int g_gridLevel[];
double g_entryPrice[];

//--- SMC Structures
struct OrderBlock { double high; double low; int type; bool valid; };
struct FVGZone { double high; double low; int type; bool filled; };
OrderBlock g_orderBlocks[];
FVGZone g_fvgZones[];

//+------------------------------------------------------------------+
int OnInit()
{
    g_point = Point;
    g_digits = Digits;
    if(g_digits == 3 || g_digits == 5)
        g_point = Point * 10;

    ArrayResize(g_partialClosed, 1000);
    ArrayResize(g_partial2Closed, 1000);
    ArrayResize(g_breakevenDone, 1000);
    ArrayResize(g_gridLevel, 1000);
    ArrayResize(g_entryPrice, 1000);
    ArrayResize(g_orderBlocks, 0);
    ArrayResize(g_fvgZones, 0);

    ArrayInitialize(g_partialClosed, false);
    ArrayInitialize(g_partial2Closed, false);
    ArrayInitialize(g_breakevenDone, false);
    ArrayInitialize(g_gridLevel, 0);
    ArrayInitialize(g_entryPrice, 0);

    g_dailyTrades = 0;
    g_dailyPL = 0;
    g_lastDay = 0;
    g_lastTradeBar = 0;

    Print("AdvancedBot v3.0 | Mode: ", EnumToString(EntryMode), " | SMC: ", UseOrderBlocks || UseFVG);
    return(INIT_SUCCEEDED);
}

//+------------------------------------------------------------------+
void OnTick()
{
    // Reset daily counters
    if(TimeDay(TimeCurrent()) != TimeDay(g_lastDay))
    {
        g_dailyTrades = 0;
        g_dailyPL = CalculateDailyPL();
        g_lastDay = TimeCurrent();
    }

    // Update ATR
    g_atr = iATR(Symbol(), PERIOD_H1, ATR_Period, 0);

    // Detect SMC structures
    if(UseOrderBlocks) DetectOrderBlocks();
    if(UseFVG) DetectFVG();

    // Manage existing trades
    ManageTrades();

    // Grid recovery check
    if(UseGridRecovery) CheckGridRecovery();

    // Check filters
    if(!PassFilters())
        return;

    // One trade per bar
    if(iTime(Symbol(), 0, 0) == g_lastTradeBar)
        return;

    // Get combined signal
    int signal = GetCombinedSignal();

    if(signal != 0 && CountMyOrders() == 0)
    {
        double lot = CalculateLotSize();
        if(OpenOrder(signal, lot))
            g_lastTradeBar = iTime(Symbol(), 0, 0);
    }
}

//+------------------------------------------------------------------+
void DetectOrderBlocks()
{
    ArrayResize(g_orderBlocks, 0);

    for(int i = 2; i < OB_Lookback; i++)
    {
        double o1 = iOpen(Symbol(), 0, i);
        double c1 = iClose(Symbol(), 0, i);
        double h1 = iHigh(Symbol(), 0, i);
        double l1 = iLow(Symbol(), 0, i);

        double o0 = iOpen(Symbol(), 0, i-1);
        double c0 = iClose(Symbol(), 0, i-1);

        double body1 = MathAbs(c1 - o1);
        double body0 = MathAbs(c0 - o0);

        // Bullish OB: bearish candle → strong bullish
        if(c1 < o1 && c0 > o0 && body0 > body1 * 2)
        {
            int size = ArraySize(g_orderBlocks);
            ArrayResize(g_orderBlocks, size + 1);
            g_orderBlocks[size].high = h1;
            g_orderBlocks[size].low = l1;
            g_orderBlocks[size].type = 1;
            g_orderBlocks[size].valid = (iLow(Symbol(), 0, 0) >= l1);
        }

        // Bearish OB: bullish candle → strong bearish
        if(c1 > o1 && c0 < o0 && body0 > body1 * 2)
        {
            int size = ArraySize(g_orderBlocks);
            ArrayResize(g_orderBlocks, size + 1);
            g_orderBlocks[size].high = h1;
            g_orderBlocks[size].low = l1;
            g_orderBlocks[size].type = -1;
            g_orderBlocks[size].valid = (iHigh(Symbol(), 0, 0) <= h1);
        }
    }
}

//+------------------------------------------------------------------+
void DetectFVG()
{
    ArrayResize(g_fvgZones, 0);

    for(int i = 2; i < OB_Lookback; i++)
    {
        double h2 = iHigh(Symbol(), 0, i);
        double l2 = iLow(Symbol(), 0, i);
        double h0 = iHigh(Symbol(), 0, i-2);
        double l0 = iLow(Symbol(), 0, i-2);

        // Bullish FVG
        if(l0 > h2)
        {
            double gap = (l0 - h2) / g_point;
            if(gap >= FVG_MinPips)
            {
                int size = ArraySize(g_fvgZones);
                ArrayResize(g_fvgZones, size + 1);
                g_fvgZones[size].high = l0;
                g_fvgZones[size].low = h2;
                g_fvgZones[size].type = 1;
                g_fvgZones[size].filled = (Bid < l0 && Bid > h2);
            }
        }

        // Bearish FVG
        if(h0 < l2)
        {
            double gap = (l2 - h0) / g_point;
            if(gap >= FVG_MinPips)
            {
                int size = ArraySize(g_fvgZones);
                ArrayResize(g_fvgZones, size + 1);
                g_fvgZones[size].high = l2;
                g_fvgZones[size].low = h0;
                g_fvgZones[size].type = -1;
                g_fvgZones[size].filled = (Bid > h0 && Bid < l2);
            }
        }
    }
}

//+------------------------------------------------------------------+
int GetSMCSignal()
{
    double price = Bid;

    // Check Order Blocks
    if(UseOrderBlocks)
    {
        for(int i = 0; i < ArraySize(g_orderBlocks); i++)
        {
            if(!g_orderBlocks[i].valid) continue;

            // Bullish OB touch
            if(g_orderBlocks[i].type == 1)
            {
                if(price >= g_orderBlocks[i].low && price <= g_orderBlocks[i].high)
                {
                    if(iClose(Symbol(), 0, 0) > iOpen(Symbol(), 0, 0))
                        return 1;
                }
            }

            // Bearish OB touch
            if(g_orderBlocks[i].type == -1)
            {
                if(price >= g_orderBlocks[i].low && price <= g_orderBlocks[i].high)
                {
                    if(iClose(Symbol(), 0, 0) < iOpen(Symbol(), 0, 0))
                        return -1;
                }
            }
        }
    }

    // Check FVG
    if(UseFVG)
    {
        for(int i = 0; i < ArraySize(g_fvgZones); i++)
        {
            if(g_fvgZones[i].filled) continue;

            if(g_fvgZones[i].type == 1 && price <= g_fvgZones[i].high && price >= g_fvgZones[i].low)
            {
                if(iClose(Symbol(), 0, 0) > iOpen(Symbol(), 0, 0))
                    return 1;
            }

            if(g_fvgZones[i].type == -1 && price >= g_fvgZones[i].low && price <= g_fvgZones[i].high)
            {
                if(iClose(Symbol(), 0, 0) < iOpen(Symbol(), 0, 0))
                    return -1;
            }
        }
    }

    // Check Liquidity Sweep
    if(UseLiquiditySweep)
    {
        double swingHigh = iHigh(Symbol(), 0, iHighest(Symbol(), 0, MODE_HIGH, 20, 1));
        double swingLow = iLow(Symbol(), 0, iLowest(Symbol(), 0, MODE_LOW, 20, 1));

        double currHigh = iHigh(Symbol(), 0, 0);
        double currLow = iLow(Symbol(), 0, 0);
        double currClose = iClose(Symbol(), 0, 0);
        double currOpen = iOpen(Symbol(), 0, 0);

        // Bullish sweep (SFP)
        if(currLow < swingLow && currClose > swingLow && currClose > currOpen)
            return 1;

        // Bearish sweep
        if(currHigh > swingHigh && currClose < swingHigh && currClose < currOpen)
            return -1;
    }

    return 0;
}

//+------------------------------------------------------------------+
int GetHTFTrend()
{
    double ema50_htf = iMA(Symbol(), HTF_Period, 50, 0, MODE_EMA, PRICE_CLOSE, 0);
    double ema200_htf = iMA(Symbol(), HTF_Period, 200, 0, MODE_EMA, PRICE_CLOSE, 0);
    double price_htf = iClose(Symbol(), HTF_Period, 0);

    if(price_htf > ema50_htf && ema50_htf > ema200_htf) return 1;
    if(price_htf < ema50_htf && ema50_htf < ema200_htf) return -1;
    return 0;
}

//+------------------------------------------------------------------+
int GetCombinedSignal()
{
    int smcSignal = 0;
    int indSignal = GetSignal();
    int htfTrend = GetHTFTrend();

    if(EntryMode == MODE_SMC || EntryMode == MODE_COMBINED)
        smcSignal = GetSMCSignal();

    int finalSignal = 0;

    if(EntryMode == MODE_INDICATOR)
        finalSignal = indSignal;
    else if(EntryMode == MODE_SMC)
        finalSignal = smcSignal;
    else // MODE_COMBINED
        finalSignal = (smcSignal != 0 && indSignal != 0 && smcSignal == indSignal) ? smcSignal : 0;

    // HTF Confirmation
    if(UseMTFConfirm && finalSignal != 0 && finalSignal != htfTrend)
        finalSignal = 0;

    return finalSignal;
}

//+------------------------------------------------------------------+
bool PassFilters()
{
    // Spread filter
    double spread = (Ask - Bid) / g_point;
    if(spread > MaxSpread)
        return false;

    // Time filter
    int hour = TimeHour(TimeCurrent());
    int dow = TimeDayOfWeek(TimeCurrent());

    // Weekend
    if(dow == 0 || dow == 6)
        return false;

    // Friday early close
    if(dow == 5 && hour >= FridayEndHour)
        return false;

    // Session filter
    bool inAsian = (hour >= 0 && hour < 8);
    bool inLondon = (hour >= 8 && hour < 16);
    bool inNY = (hour >= 13 && hour < 22);

    bool sessionOK = false;
    if(TradeAsian && inAsian) sessionOK = true;
    if(TradeLondon && inLondon) sessionOK = true;
    if(TradeNewYork && inNY) sessionOK = true;

    // Fallback to simple hours if no session selected
    if(!TradeAsian && !TradeLondon && !TradeNewYork)
        sessionOK = (hour >= StartHour && hour < EndHour);

    if(!sessionOK)
        return false;

    // Daily limits
    if(g_dailyTrades >= MaxDailyTrades)
        return false;

    if(g_dailyPL <= -MaxDailyLoss)
        return false;

    // ADX filter - need trend
    double adx = iADX(Symbol(), 0, ADX_Period, PRICE_CLOSE, MODE_MAIN, 0);
    if(adx < ADX_Min)
        return false;

    return true;
}

//+------------------------------------------------------------------+
int GetSignal()
{
    // === All Indicators ===
    double rsi = iRSI(Symbol(), 0, RSI_Period, PRICE_CLOSE, 0);
    double rsi_prev = iRSI(Symbol(), 0, RSI_Period, PRICE_CLOSE, 1);

    double stoch_k = iStochastic(Symbol(), 0, Stoch_K, Stoch_D, Stoch_Slow, MODE_SMA, 0, MODE_MAIN, 0);
    double stoch_d = iStochastic(Symbol(), 0, Stoch_K, Stoch_D, Stoch_Slow, MODE_SMA, 0, MODE_SIGNAL, 0);
    double stoch_k_prev = iStochastic(Symbol(), 0, Stoch_K, Stoch_D, Stoch_Slow, MODE_SMA, 0, MODE_MAIN, 1);

    double bb_upper = iBands(Symbol(), 0, BB_Period, BB_Deviation, 0, PRICE_CLOSE, MODE_UPPER, 0);
    double bb_lower = iBands(Symbol(), 0, BB_Period, BB_Deviation, 0, PRICE_CLOSE, MODE_LOWER, 0);

    double macd_main = iMACD(Symbol(), 0, MACD_Fast, MACD_Slow, MACD_Signal, PRICE_CLOSE, MODE_MAIN, 0);
    double macd_sig = iMACD(Symbol(), 0, MACD_Fast, MACD_Slow, MACD_Signal, PRICE_CLOSE, MODE_SIGNAL, 0);
    double macd_main_prev = iMACD(Symbol(), 0, MACD_Fast, MACD_Slow, MACD_Signal, PRICE_CLOSE, MODE_MAIN, 1);
    double macd_sig_prev = iMACD(Symbol(), 0, MACD_Fast, MACD_Slow, MACD_Signal, PRICE_CLOSE, MODE_SIGNAL, 1);

    double ema_fast = iMA(Symbol(), 0, EMA_Fast, 0, MODE_EMA, PRICE_CLOSE, 0);
    double ema_mid = iMA(Symbol(), 0, EMA_Mid, 0, MODE_EMA, PRICE_CLOSE, 0);
    double ema_slow = iMA(Symbol(), 0, EMA_Slow, 0, MODE_EMA, PRICE_CLOSE, 0);
    double ema_trend = iMA(Symbol(), 0, EMA_Trend, 0, MODE_EMA, PRICE_CLOSE, 0);

    double adx_plus = iADX(Symbol(), 0, ADX_Period, PRICE_CLOSE, MODE_PLUSDI, 0);
    double adx_minus = iADX(Symbol(), 0, ADX_Period, PRICE_CLOSE, MODE_MINUSDI, 0);

    double price = iClose(Symbol(), 0, 0);

    // === BUY CONDITIONS ===
    bool rsi_buy = (rsi_prev < RSI_Oversold && rsi >= RSI_Oversold);
    bool stoch_buy = (stoch_k > stoch_d && stoch_k_prev <= stoch_d && stoch_k < 30);
    bool bb_buy = (Close[1] <= bb_lower && Close[0] > bb_lower);
    bool macd_buy = (macd_main > macd_sig && macd_main_prev <= macd_sig_prev && macd_main < 0);

    bool ema_buy = (ema_fast > ema_mid && ema_mid > ema_slow);
    bool trend_buy = (price > ema_trend);
    bool adx_buy = (adx_plus > adx_minus);

    // Score based: need 2+ signals + confirmations
    int buyScore = 0;
    if(rsi_buy) buyScore++;
    if(stoch_buy) buyScore++;
    if(bb_buy) buyScore++;
    if(macd_buy) buyScore++;

    if(buyScore >= 2 && ema_buy && trend_buy && adx_buy)
        return 1;

    // === SELL CONDITIONS ===
    bool rsi_sell = (rsi_prev > RSI_Overbought && rsi <= RSI_Overbought);
    bool stoch_sell = (stoch_k < stoch_d && stoch_k_prev >= stoch_d && stoch_k > 70);
    bool bb_sell = (Close[1] >= bb_upper && Close[0] < bb_upper);
    bool macd_sell = (macd_main < macd_sig && macd_main_prev >= macd_sig_prev && macd_main > 0);

    bool ema_sell = (ema_fast < ema_mid && ema_mid < ema_slow);
    bool trend_sell = (price < ema_trend);
    bool adx_sell = (adx_minus > adx_plus);

    int sellScore = 0;
    if(rsi_sell) sellScore++;
    if(stoch_sell) sellScore++;
    if(bb_sell) sellScore++;
    if(macd_sell) sellScore++;

    if(sellScore >= 2 && ema_sell && trend_sell && adx_sell)
        return -1;

    return 0;
}

//+------------------------------------------------------------------+
double CalculateSL(int type, double entryPrice)
{
    double sl = 0;

    switch(SL_Type)
    {
        case SL_FIXED:
            sl = (type == OP_BUY) ? entryPrice - 50 * g_point
                                  : entryPrice + 50 * g_point;
            break;

        case SL_ATR:
            sl = (type == OP_BUY) ? entryPrice - g_atr * ATR_SL_Mult
                                  : entryPrice + g_atr * ATR_SL_Mult;
            break;

        case SL_SWING:
            if(type == OP_BUY)
                sl = iLow(Symbol(), 0, iLowest(Symbol(), 0, MODE_LOW, SL_SwingBars, 1)) - 5 * g_point;
            else
                sl = iHigh(Symbol(), 0, iHighest(Symbol(), 0, MODE_HIGH, SL_SwingBars, 1)) + 5 * g_point;
            break;
    }

    return NormalizeDouble(sl, g_digits);
}

//+------------------------------------------------------------------+
double CalculateLotSize()
{
    double risk_pips = g_atr / g_point * ATR_SL_Mult;
    if(risk_pips < 10) risk_pips = 50;

    double risk_amount = AccountBalance() * RiskPercent / 100;
    double tick_value = MarketInfo(Symbol(), MODE_TICKVALUE);
    if(tick_value == 0) tick_value = 10;

    double lot = risk_amount / (risk_pips * tick_value);

    // Normalize
    lot = MathMax(BaseLot, lot);
    lot = MathMin(MaxLot, lot);

    double minlot = MarketInfo(Symbol(), MODE_MINLOT);
    double maxlot = MarketInfo(Symbol(), MODE_MAXLOT);
    double lotstep = MarketInfo(Symbol(), MODE_LOTSTEP);

    lot = MathMax(minlot, lot);
    lot = MathMin(maxlot, lot);
    lot = NormalizeDouble(MathFloor(lot / lotstep) * lotstep, 2);

    return lot;
}

//+------------------------------------------------------------------+
bool OpenOrder(int signal, double lot)
{
    double price, sl, tp;
    int type;

    if(signal == 1)
    {
        type = OP_BUY;
        price = Ask;
        sl = CalculateSL(type, price);
        double riskDist = MathAbs(price - sl);
        tp = price + riskDist * (ATR_TP_Mult / ATR_SL_Mult);
    }
    else
    {
        type = OP_SELL;
        price = Bid;
        sl = CalculateSL(type, price);
        double riskDist = MathAbs(sl - price);
        tp = price - riskDist * (ATR_TP_Mult / ATR_SL_Mult);
    }

    int ticket = OrderSend(Symbol(), type, lot, price, 5, sl, tp,
                           "AdvBot_v3", MagicNumber, 0, type == OP_BUY ? clrGreen : clrRed);

    if(ticket > 0)
    {
        g_dailyTrades++;
        int idx = ticket % 1000;
        g_partialClosed[idx] = false;
        g_partial2Closed[idx] = false;
        g_breakevenDone[idx] = false;
        g_gridLevel[idx] = 0;
        g_entryPrice[idx] = price;
        Print("Opened ", type == OP_BUY ? "BUY" : "SELL", " #", ticket, " @ ", price);
        return true;
    }

    Print("Error opening order: ", GetLastError());
    return false;
}

//+------------------------------------------------------------------+
void ManageTrades()
{
    for(int i = OrdersTotal() - 1; i >= 0; i--)
    {
        if(!OrderSelect(i, SELECT_BY_POS, MODE_TRADES))
            continue;

        if(OrderMagicNumber() != MagicNumber || OrderSymbol() != Symbol())
            continue;

        int ticket = OrderTicket();
        int idx = ticket % 1000;
        int type = OrderType();

        double open = OrderOpenPrice();
        double lots = OrderLots();
        double currSL = OrderStopLoss();

        double pips;
        if(type == OP_BUY)
            pips = (Bid - open) / g_point;
        else
            pips = (open - Ask) / g_point;

        // === Partial Close 1 ===
        if(!g_partialClosed[idx] && pips >= PartialClosePips)
        {
            double closeLot = NormalizeDouble(lots * PartialClosePercent / 100, 2);
            double closePrice = (type == OP_BUY) ? Bid : Ask;
            if(closeLot >= MarketInfo(Symbol(), MODE_MINLOT))
            {
                if(OrderClose(ticket, closeLot, closePrice, 5, clrYellow))
                    g_partialClosed[idx] = true;
            }
        }

        // === Partial Close 2 ===
        if(!g_partial2Closed[idx] && pips >= Partial2Pips)
        {
            double closeLot = NormalizeDouble(lots * Partial2Percent / 100, 2);
            double closePrice = (type == OP_BUY) ? Bid : Ask;
            if(closeLot >= MarketInfo(Symbol(), MODE_MINLOT))
            {
                if(OrderClose(ticket, closeLot, closePrice, 5, clrOrange))
                    g_partial2Closed[idx] = true;
            }
        }

        // === Breakeven ===
        if(!g_breakevenDone[idx] && pips >= BreakevenPips)
        {
            double newSL;
            if(type == OP_BUY)
            {
                newSL = open + BreakevenLockPips * g_point;
                if(newSL > currSL)
                {
                    if(OrderModify(ticket, open, newSL, OrderTakeProfit(), 0, clrBlue))
                        g_breakevenDone[idx] = true;
                }
            }
            else
            {
                newSL = open - BreakevenLockPips * g_point;
                if(newSL < currSL || currSL == 0)
                {
                    if(OrderModify(ticket, open, newSL, OrderTakeProfit(), 0, clrBlue))
                        g_breakevenDone[idx] = true;
                }
            }
        }

        // === Trailing Stop ===
        if(TrailType != TRAIL_NONE && g_breakevenDone[idx] && pips >= TrailStartPips)
        {
            double newSL = CalculateTrailSL(type, currSL);

            if(type == OP_BUY && newSL > currSL + g_point)
                OrderModify(ticket, open, newSL, OrderTakeProfit(), 0, clrPurple);

            if(type == OP_SELL && (newSL < currSL - g_point || currSL == 0))
                OrderModify(ticket, open, newSL, OrderTakeProfit(), 0, clrPurple);
        }
    }
}

//+------------------------------------------------------------------+
double CalculateTrailSL(int type, double currSL)
{
    double newSL = 0;

    switch(TrailType)
    {
        case TRAIL_FIXED:
            if(type == OP_BUY)
                newSL = Bid - TrailStartPips * g_point;
            else
                newSL = Ask + TrailStartPips * g_point;
            break;

        case TRAIL_ATR:
            if(type == OP_BUY)
                newSL = Bid - g_atr * TrailingATR_Mult;
            else
                newSL = Ask + g_atr * TrailingATR_Mult;
            break;

        case TRAIL_PSAR:
            double sar = iSAR(Symbol(), 0, 0.02, 0.2, 0);
            newSL = sar;
            break;

        default:
            newSL = currSL;
    }

    return NormalizeDouble(newSL, g_digits);
}

//+------------------------------------------------------------------+
void CheckGridRecovery()
{
    for(int i = OrdersTotal() - 1; i >= 0; i--)
    {
        if(!OrderSelect(i, SELECT_BY_POS, MODE_TRADES))
            continue;

        if(OrderMagicNumber() != MagicNumber || OrderSymbol() != Symbol())
            continue;

        int ticket = OrderTicket();
        int idx = ticket % 1000;
        int type = OrderType();

        if(g_gridLevel[idx] >= GridMaxLevels)
            continue;

        double entryPrice = g_entryPrice[idx];
        if(entryPrice == 0) entryPrice = OrderOpenPrice();

        double currPrice = (type == OP_BUY) ? Bid : Ask;

        double pipsDiff;
        if(type == OP_BUY)
            pipsDiff = (entryPrice - currPrice) / g_point;
        else
            pipsDiff = (currPrice - entryPrice) / g_point;

        int expectedLevel = (int)(pipsDiff / GridPipStep);

        if(expectedLevel > g_gridLevel[idx] && expectedLevel <= GridMaxLevels)
        {
            double newLot = OrderLots() * MathPow(GridMultiplier, expectedLevel);
            newLot = MathMin(newLot, MaxLot);

            double price = (type == OP_BUY) ? Ask : Bid;
            double sl = CalculateSL(type, price);
            double riskDist = MathAbs(price - sl);
            double tp = (type == OP_BUY) ? price + riskDist * 1.5 : price - riskDist * 1.5;

            int newTicket = OrderSend(Symbol(), type, newLot, price, 5, sl, tp,
                                      "Grid_L" + IntegerToString(expectedLevel), MagicNumber, 0, clrOrange);

            if(newTicket > 0)
            {
                g_gridLevel[idx] = expectedLevel;
                Print("Grid level ", expectedLevel, " opened. Lot: ", newLot);
            }
        }
    }
}

//+------------------------------------------------------------------+
int CountMyOrders()
{
    int count = 0;
    for(int i = 0; i < OrdersTotal(); i++)
    {
        if(OrderSelect(i, SELECT_BY_POS, MODE_TRADES))
        {
            if(OrderMagicNumber() == MagicNumber && OrderSymbol() == Symbol())
                count++;
        }
    }
    return count;
}

//+------------------------------------------------------------------+
double CalculateDailyPL()
{
    double pl = 0;
    datetime dayStart = StrToTime(TimeToString(TimeCurrent(), TIME_DATE));

    for(int i = OrdersHistoryTotal() - 1; i >= 0; i--)
    {
        if(OrderSelect(i, SELECT_BY_POS, MODE_HISTORY))
        {
            if(OrderMagicNumber() == MagicNumber && OrderSymbol() == Symbol())
            {
                if(OrderCloseTime() >= dayStart)
                {
                    pl += OrderProfit() + OrderSwap() + OrderCommission();
                }
            }
        }
    }
    return pl;
}
//+------------------------------------------------------------------+
