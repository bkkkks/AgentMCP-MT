"""
Comprehensive Log Analyzer - يقرأ كل الـ 700+ field
يحول البيانات لـ DataFrame جاهز للـ ML
"""

import os
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict

from loguru import logger


# ============================================
# تعريف كل الأعمدة المتوقعة من UltimateTradeLogger
# ============================================

# === Basic Info ===
BASIC_COLUMNS = [
    'Timestamp', 'Event', 'Ticket', 'Symbol', 'TradeType', 'Lots',
    'OpenPrice', 'CurrentPrice', 'ClosePrice',
    'SL', 'TP', 'OldSL', 'OldTP',
    'Profit', 'ProfitPips',
]

# === Market Prices ===
MARKET_COLUMNS = [
    'Bid', 'Ask', 'Spread',
    'DistanceToSL_Pips', 'DistanceToTP_Pips',
    'PipsFromOpen',
]

# === Time Context ===
TIME_COLUMNS = [
    'Hour', 'DayOfWeek', 'DayOfMonth', 'Month',
    'IsAsianSession', 'IsLondonSession', 'IsNYSession',
    'MinutesSinceOpen',
]

# === RSI - All Periods & Timeframes ===
RSI_COLUMNS = []
for period in [5, 7, 14, 21]:
    for tf in ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']:
        RSI_COLUMNS.append(f'RSI_{period}_{tf}')

# === Moving Averages ===
MA_COLUMNS = []
for ma_type in ['SMA', 'EMA']:
    for period in [5, 10, 20, 50, 100, 200]:
        for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
            MA_COLUMNS.append(f'{ma_type}_{period}_{tf}')

# === Price vs MA ===
PRICE_VS_MA_COLUMNS = []
for ma_type in ['SMA', 'EMA']:
    for period in [20, 50, 200]:
        for tf in ['M1', 'H1']:
            PRICE_VS_MA_COLUMNS.append(f'Price_Above_{ma_type}{period}_{tf}')

# === MACD ===
MACD_COLUMNS = []
for component in ['Main', 'Signal', 'Hist']:
    for tf in ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']:
        MACD_COLUMNS.append(f'MACD_{component}_{tf}')

# === Stochastic ===
STOCH_COLUMNS = []
for component in ['K', 'D']:
    for tf in ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']:
        STOCH_COLUMNS.append(f'Stoch_{component}_{tf}')

# === Bollinger Bands ===
BB_COLUMNS = []
for component in ['Upper', 'Middle', 'Lower', 'Width', 'Percent']:
    for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
        BB_COLUMNS.append(f'BB_{component}_{tf}')

# === ATR ===
ATR_COLUMNS = []
for period in [7, 14, 21]:
    for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
        ATR_COLUMNS.append(f'ATR_{period}_{tf}')

# === ADX ===
ADX_COLUMNS = []
for component in ['', '_PlusDI', '_MinusDI']:
    for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
        ADX_COLUMNS.append(f'ADX{component}_{tf}')

# === CCI ===
CCI_COLUMNS = []
for period in [14, 20]:
    for tf in ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']:
        CCI_COLUMNS.append(f'CCI_{period}_{tf}')

# === Williams %R ===
WPR_COLUMNS = [f'WPR_14_{tf}' for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']]

# === Momentum ===
MOMENTUM_COLUMNS = [f'Momentum_10_{tf}' for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']]

# === Volume ===
VOLUME_COLUMNS = [
    'Volume_M1', 'Volume_M5', 'Volume_M15', 'Volume_H1', 'Volume_H4', 'Volume_D1',
    'Volume_Avg_20_M1', 'Volume_Avg_20_H1',
    'Volume_Ratio_M1', 'Volume_Ratio_H1',
]

# === Candle Data ===
CANDLE_COLUMNS = []
for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
    CANDLE_COLUMNS.extend([
        f'Candle_Open_{tf}', f'Candle_High_{tf}', f'Candle_Low_{tf}', f'Candle_Close_{tf}',
        f'Candle_Body_{tf}', f'Candle_IsBullish_{tf}'
    ])
    if tf == 'M1':
        CANDLE_COLUMNS.extend([f'Candle_UpperWick_M1', f'Candle_LowerWick_M1', f'Candle_IsDoji_M1'])

# === Previous Candles ===
PREV_CANDLE_COLUMNS = []
for prev in [1, 2, 3]:
    for tf in ['M1', 'H1']:
        for component in ['High', 'Low', 'Close', 'IsBullish']:
            PREV_CANDLE_COLUMNS.append(f'Prev{prev}_{component}_{tf}')

# === Support/Resistance ===
SR_COLUMNS = []
for period in [20, 50]:
    for tf in ['M1', 'H1', 'D1']:
        SR_COLUMNS.extend([f'Highest_High_{period}_{tf}', f'Lowest_Low_{period}_{tf}'])

# === Daily/Weekly/Monthly Levels ===
LEVEL_COLUMNS = [
    'Daily_Open', 'Daily_High', 'Daily_Low', 'Daily_Close_Prev',
    'Weekly_Open', 'Weekly_High', 'Weekly_Low', 'Weekly_Close_Prev',
    'Monthly_Open', 'Monthly_High', 'Monthly_Low', 'Monthly_Close_Prev',
]

# === Pivot Points ===
PIVOT_COLUMNS = [
    'Pivot_Point', 'Pivot_R1', 'Pivot_R2', 'Pivot_R3',
    'Pivot_S1', 'Pivot_S2', 'Pivot_S3',
]

# === Fibonacci ===
FIB_COLUMNS = ['Fib_236', 'Fib_382', 'Fib_500', 'Fib_618', 'Fib_786']

# === Ichimoku ===
ICHIMOKU_COLUMNS = [
    'Ichimoku_Tenkan_H1', 'Ichimoku_Kijun_H1',
    'Ichimoku_SpanA_H1', 'Ichimoku_SpanB_H1',
    'Ichimoku_Chikou_H1',
    'Price_Above_Cloud_H1', 'Price_In_Cloud_H1',
]

# === Parabolic SAR ===
SAR_COLUMNS = [f'SAR_{tf}' for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']]
SAR_COLUMNS.extend(['Price_Above_SAR_M1', 'Price_Above_SAR_H1'])

# === Other Indicators ===
OTHER_INDICATOR_COLUMNS = [
    'StdDev_20_M1', 'StdDev_20_M5', 'StdDev_20_H1',
    'Force_13_M1', 'Force_13_H1',
    'MFI_14_M1', 'MFI_14_M5', 'MFI_14_H1',
    'OBV_Rising_M1', 'OBV_Rising_H1',
]

# === Price Changes ===
PRICE_CHANGE_COLUMNS = []
for bars in [1, 5, 10]:
    for tf in ['M1', 'H1']:
        PRICE_CHANGE_COLUMNS.append(f'PriceChange_{bars}bar_{tf}')

# === Volatility ===
VOLATILITY_COLUMNS = ['Volatility_Ratio', 'ATR_Percent']

# === Trade Specific ===
TRADE_SPECIFIC_COLUMNS = [
    'TradeAge_Minutes', 'TradeAge_Bars_M1', 'TradeAge_Bars_H1',
    'Max_Profit_Pips', 'Max_Loss_Pips',
    'SL_Distance_ATR', 'TP_Distance_ATR',
    'RiskRewardRatio',
]

# === Pattern Detection ===
PATTERN_HINT_COLUMNS = [
    'Consecutive_Up_M1', 'Consecutive_Down_M1',
    'Consecutive_Up_H1', 'Consecutive_Down_H1',
    'Higher_Highs_M1', 'Lower_Lows_M1',
    'Higher_Highs_H1', 'Lower_Lows_H1',
]

# === Bill Williams Indicators ===
BILL_WILLIAMS_COLUMNS = []
# AC
for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
    BILL_WILLIAMS_COLUMNS.append(f'AC_{tf}')
# AO
for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
    BILL_WILLIAMS_COLUMNS.append(f'AO_{tf}')
# Alligator
for tf in ['H1', 'H4', 'D1']:
    for part in ['Jaw', 'Teeth', 'Lips']:
        BILL_WILLIAMS_COLUMNS.append(f'Alligator_{part}_{tf}')
# Bears/Bulls Power
for power in ['BearsPower', 'BullsPower']:
    for tf in ['M1', 'M5', 'H1', 'H4', 'D1']:
        BILL_WILLIAMS_COLUMNS.append(f'{power}_{tf}')
# DeMarker
for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
    BILL_WILLIAMS_COLUMNS.append(f'DeMarker_{tf}')
# Envelopes
for tf in ['H1', 'H4']:
    BILL_WILLIAMS_COLUMNS.extend([f'Envelopes_Upper_{tf}', f'Envelopes_Lower_{tf}', f'Price_In_Envelopes_{tf}'])
# Gator
for tf in ['H1', 'H4']:
    BILL_WILLIAMS_COLUMNS.extend([f'Gator_Upper_{tf}', f'Gator_Lower_{tf}'])
# BWMFI
for tf in ['M1', 'M5', 'H1', 'H4']:
    BILL_WILLIAMS_COLUMNS.append(f'BWMFI_{tf}')
# RVI
for tf in ['M1', 'H1', 'H4']:
    BILL_WILLIAMS_COLUMNS.extend([f'RVI_Main_{tf}', f'RVI_Signal_{tf}'])
# OsMA
for tf in ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']:
    BILL_WILLIAMS_COLUMNS.append(f'OsMA_{tf}')
# AD
BILL_WILLIAMS_COLUMNS.extend(['AD_M1', 'AD_H1', 'AD_Rising_M1', 'AD_Rising_H1'])
# Fractals
for tf in ['M15', 'H1', 'H4']:
    BILL_WILLIAMS_COLUMNS.extend([f'Fractal_Up_{tf}', f'Fractal_Down_{tf}'])
BILL_WILLIAMS_COLUMNS.extend(['Near_Fractal_Up_H1', 'Near_Fractal_Down_H1'])

# === Candlestick Patterns ===
CANDLE_PATTERN_COLUMNS = []
for pattern in ['Engulfing_Bull', 'Engulfing_Bear']:
    for tf in ['M15', 'H1', 'H4']:
        CANDLE_PATTERN_COLUMNS.append(f'Pattern_{pattern}_{tf}')
for pattern in ['PinBar_Bull', 'PinBar_Bear']:
    for tf in ['M15', 'H1']:
        CANDLE_PATTERN_COLUMNS.append(f'Pattern_{pattern}_{tf}')
for tf in ['M15', 'H1', 'H4']:
    CANDLE_PATTERN_COLUMNS.append(f'Pattern_Doji_{tf}')
CANDLE_PATTERN_COLUMNS.extend([
    'Pattern_Hammer_H1', 'Pattern_ShootingStar_H1',
    'Pattern_MorningStar_H1', 'Pattern_EveningStar_H1',
    'Pattern_ThreeWhiteSoldiers_H1', 'Pattern_ThreeBlackCrows_H1',
])

# === Smart Money Concepts ===
SMC_COLUMNS = [
    # Order Blocks
    'OB_Bull_Nearest_H1', 'OB_Bear_Nearest_H1',
    'OB_Bull_Nearest_H4', 'OB_Bear_Nearest_H4',
    'Dist_To_OB_Bull_H1', 'Dist_To_OB_Bear_H1',
    # FVG
    'FVG_Bull_Exists_H1', 'FVG_Bear_Exists_H1',
    'FVG_Bull_Nearest_H1', 'FVG_Bear_Nearest_H1',
    'In_FVG_Zone_H1',
    # Liquidity
    'Liquidity_High_H1', 'Liquidity_Low_H1',
    'Liquidity_High_H4', 'Liquidity_Low_H4',
    'Dist_To_Liquidity_High', 'Dist_To_Liquidity_Low',
    # Structure
    'Last_BOS_Bull_H1', 'Last_BOS_Bear_H1',
    'Last_CHOCH_H1',
    'Swing_High_H1', 'Swing_Low_H1',
    'Swing_High_H4', 'Swing_Low_H4',
    'Trend_H1', 'Trend_H4', 'Trend_D1',
]

# === Market Structure ===
MARKET_STRUCTURE_COLUMNS = [
    'HH_Count_H1', 'HL_Count_H1', 'LH_Count_H1', 'LL_Count_H1',
    'HH_Count_H4', 'HL_Count_H4', 'LH_Count_H4', 'LL_Count_H4',
    'Last_Swing_Type_H1', 'Last_Swing_Type_H4',
    'Bars_Since_Swing_High_H1', 'Bars_Since_Swing_Low_H1',
]

# === Price Levels ===
PRICE_LEVEL_COLUMNS = [
    'Round_Number_Nearest', 'Dist_To_Round_Number',
    'Asian_High', 'Asian_Low', 'In_Asian_Range',
    'London_High', 'London_Low',
    'NY_High', 'NY_Low',
    'PDH', 'PDL', 'PWH', 'PWL',
    'Dist_To_PDH', 'Dist_To_PDL',
]

# === Extra Time Context ===
EXTRA_TIME_COLUMNS = [
    'Minutes_To_Candle_Close_M15', 'Minutes_To_Candle_Close_H1',
    'Is_News_Time', 'Is_High_Impact_News',
    'Is_Monday', 'Is_Friday', 'Is_First_Week', 'Is_Last_Week',
    'Quarter_Of_Year',
]

# === Multi-Pair Correlation ===
MULTI_PAIR_COLUMNS = [
    'DXY_Trend',
    'EURUSD_RSI14', 'GBPUSD_RSI14', 'USDJPY_RSI14',
    'Gold_Trend', 'Oil_Trend',
]

# === Comment ===
COMMENT_COLUMNS = ['Comment']

# ============================================
# جمع كل الأعمدة
# ============================================
ALL_COLUMNS = (
    BASIC_COLUMNS +
    MARKET_COLUMNS +
    TIME_COLUMNS +
    RSI_COLUMNS +
    MA_COLUMNS +
    PRICE_VS_MA_COLUMNS +
    MACD_COLUMNS +
    STOCH_COLUMNS +
    BB_COLUMNS +
    ATR_COLUMNS +
    ADX_COLUMNS +
    CCI_COLUMNS +
    WPR_COLUMNS +
    MOMENTUM_COLUMNS +
    VOLUME_COLUMNS +
    CANDLE_COLUMNS +
    PREV_CANDLE_COLUMNS +
    SR_COLUMNS +
    LEVEL_COLUMNS +
    PIVOT_COLUMNS +
    FIB_COLUMNS +
    ICHIMOKU_COLUMNS +
    SAR_COLUMNS +
    OTHER_INDICATOR_COLUMNS +
    PRICE_CHANGE_COLUMNS +
    VOLATILITY_COLUMNS +
    TRADE_SPECIFIC_COLUMNS +
    PATTERN_HINT_COLUMNS +
    BILL_WILLIAMS_COLUMNS +
    CANDLE_PATTERN_COLUMNS +
    SMC_COLUMNS +
    MARKET_STRUCTURE_COLUMNS +
    PRICE_LEVEL_COLUMNS +
    EXTRA_TIME_COLUMNS +
    MULTI_PAIR_COLUMNS +
    COMMENT_COLUMNS
)

# Column categories for feature grouping
COLUMN_CATEGORIES = {
    'basic': BASIC_COLUMNS,
    'market': MARKET_COLUMNS,
    'time': TIME_COLUMNS,
    'rsi': RSI_COLUMNS,
    'ma': MA_COLUMNS,
    'price_vs_ma': PRICE_VS_MA_COLUMNS,
    'macd': MACD_COLUMNS,
    'stochastic': STOCH_COLUMNS,
    'bollinger': BB_COLUMNS,
    'atr': ATR_COLUMNS,
    'adx': ADX_COLUMNS,
    'cci': CCI_COLUMNS,
    'wpr': WPR_COLUMNS,
    'momentum': MOMENTUM_COLUMNS,
    'volume': VOLUME_COLUMNS,
    'candle': CANDLE_COLUMNS,
    'prev_candle': PREV_CANDLE_COLUMNS,
    'support_resistance': SR_COLUMNS,
    'levels': LEVEL_COLUMNS,
    'pivot': PIVOT_COLUMNS,
    'fibonacci': FIB_COLUMNS,
    'ichimoku': ICHIMOKU_COLUMNS,
    'sar': SAR_COLUMNS,
    'other_indicators': OTHER_INDICATOR_COLUMNS,
    'price_change': PRICE_CHANGE_COLUMNS,
    'volatility': VOLATILITY_COLUMNS,
    'trade_specific': TRADE_SPECIFIC_COLUMNS,
    'pattern_hints': PATTERN_HINT_COLUMNS,
    'bill_williams': BILL_WILLIAMS_COLUMNS,
    'candle_patterns': CANDLE_PATTERN_COLUMNS,
    'smc': SMC_COLUMNS,
    'market_structure': MARKET_STRUCTURE_COLUMNS,
    'price_levels': PRICE_LEVEL_COLUMNS,
    'extra_time': EXTRA_TIME_COLUMNS,
    'multi_pair': MULTI_PAIR_COLUMNS,
}


# ============================================
# Comprehensive Log Analyzer
# ============================================

class ComprehensiveLogAnalyzer:
    """
    يقرأ ملف اللوج بالكامل ويحوله لـ DataFrame
    جاهز للـ Machine Learning
    """

    def __init__(self):
        self.df: Optional[pd.DataFrame] = None
        self.raw_df: Optional[pd.DataFrame] = None
        self.log_path: Optional[str] = None

        # Statistics
        self.total_rows = 0
        self.total_columns = 0
        self.events_count: Dict[str, int] = {}

        logger.info(f"ComprehensiveLogAnalyzer initialized")
        logger.info(f"Expected columns: {len(ALL_COLUMNS)}")

    def find_log_file(self) -> Optional[str]:
        """البحث عن ملف اللوج"""
        search_paths = [
            # Project data folder
            Path(__file__).parent.parent / "data" / "trade_log.csv",
            # MT4 Common Files
            Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal/Common/Files/trade_log.csv",
            # Current directory
            Path("./trade_log.csv"),
            Path("./data/trade_log.csv"),
        ]

        # Search in MT4 terminal folders
        appdata = Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal"
        if appdata.exists():
            for folder in appdata.iterdir():
                if folder.is_dir():
                    # Check MQL4/Files
                    mql4_files = folder / "MQL4" / "Files"
                    if mql4_files.exists():
                        for f in mql4_files.glob("*trade_log*.csv"):
                            search_paths.append(f)

        for path in search_paths:
            if path.exists():
                logger.info(f"Found log file: {path}")
                return str(path)

        logger.warning("No log file found")
        return None

    def load(self, path: Optional[str] = None) -> bool:
        """تحميل ملف اللوج"""
        path = path or self.find_log_file()

        if not path or not os.path.exists(path):
            logger.error(f"Log file not found: {path}")
            return False

        self.log_path = path

        try:
            # Read CSV with all columns
            self.raw_df = pd.read_csv(
                path,
                low_memory=False,
                na_values=['', 'NA', 'N/A', 'null', 'NULL', 'None']
            )

            self.total_rows = len(self.raw_df)
            self.total_columns = len(self.raw_df.columns)

            logger.info(f"Loaded {self.total_rows} rows, {self.total_columns} columns")

            # Process the data
            self._process_data()

            return True

        except Exception as e:
            logger.exception(f"Error loading log: {e}")
            return False

    def _process_data(self):
        """معالجة البيانات"""
        self.df = self.raw_df.copy()

        # Convert timestamp
        if 'Timestamp' in self.df.columns:
            self.df['Timestamp'] = pd.to_datetime(self.df['Timestamp'], errors='coerce')

        # Convert numeric columns
        numeric_cols = self.df.columns.difference(['Timestamp', 'Event', 'Symbol', 'TradeType', 'Comment'])
        for col in numeric_cols:
            if col in self.df.columns:
                self.df[col] = pd.to_numeric(self.df[col], errors='coerce')

        # Count events
        if 'Event' in self.df.columns:
            self.events_count = self.df['Event'].value_counts().to_dict()

        logger.info(f"Processed data. Events: {self.events_count}")

    def get_events_by_type(self, event_type: str) -> pd.DataFrame:
        """الحصول على أحداث من نوع معين"""
        if self.df is None:
            return pd.DataFrame()

        return self.df[self.df['Event'] == event_type].copy()

    def get_entries(self) -> pd.DataFrame:
        """الحصول على صفقات الفتح فقط"""
        return self.get_events_by_type('OPEN')

    def get_sl_modifications(self) -> pd.DataFrame:
        """الحصول على تغييرات SL"""
        if self.df is None:
            return pd.DataFrame()

        mask = self.df['Event'].str.contains('MODIFY_SL|MODIFY_BOTH', case=False, na=False)
        return self.df[mask].copy()

    def get_tp_modifications(self) -> pd.DataFrame:
        """الحصول على تغييرات TP"""
        if self.df is None:
            return pd.DataFrame()

        mask = self.df['Event'].str.contains('MODIFY_TP|MODIFY_BOTH', case=False, na=False)
        return self.df[mask].copy()

    def get_exits(self) -> pd.DataFrame:
        """الحصول على الإغلاقات"""
        if self.df is None:
            return pd.DataFrame()

        mask = self.df['Event'].str.contains('CLOSE', case=False, na=False)
        return self.df[mask].copy()

    def get_buy_entries(self) -> pd.DataFrame:
        """الحصول على صفقات BUY فقط"""
        entries = self.get_entries()
        return entries[entries['TradeType'] == 'BUY'].copy()

    def get_sell_entries(self) -> pd.DataFrame:
        """الحصول على صفقات SELL فقط"""
        entries = self.get_entries()
        return entries[entries['TradeType'] == 'SELL'].copy()

    def get_features_for_ml(self,
                           event_type: str = 'OPEN',
                           categories: Optional[List[str]] = None) -> Tuple[pd.DataFrame, pd.Series]:
        """
        الحصول على Features و Labels للـ ML

        Args:
            event_type: نوع الحدث (OPEN, MODIFY_SL, etc.)
            categories: فئات الأعمدة المطلوبة (None = الكل)

        Returns:
            X: Features DataFrame
            y: Labels Series (BUY/SELL for entries, direction of change for modifications)
        """
        if self.df is None:
            return pd.DataFrame(), pd.Series()

        # Get events
        if event_type == 'OPEN':
            data = self.get_entries()
            y = (data['TradeType'] == 'BUY').astype(int)  # 1 = BUY, 0 = SELL
        elif 'MODIFY_SL' in event_type:
            data = self.get_sl_modifications()
            # Label: 1 = SL moved in profit direction, 0 = otherwise
            y = self._get_sl_modification_labels(data)
        elif 'MODIFY_TP' in event_type:
            data = self.get_tp_modifications()
            y = self._get_tp_modification_labels(data)
        else:
            data = self.get_events_by_type(event_type)
            y = pd.Series([1] * len(data))

        # Select feature columns
        if categories is None:
            feature_cols = [col for cat in COLUMN_CATEGORIES.values() for col in cat]
        else:
            feature_cols = []
            for cat in categories:
                if cat in COLUMN_CATEGORIES:
                    feature_cols.extend(COLUMN_CATEGORIES[cat])

        # Remove non-feature columns
        exclude_cols = ['Timestamp', 'Event', 'Ticket', 'Symbol', 'TradeType', 'Comment',
                       'OldSL', 'OldTP', 'SL', 'TP', 'Profit', 'ProfitPips']
        feature_cols = [col for col in feature_cols if col not in exclude_cols and col in data.columns]

        X = data[feature_cols].copy()

        # Fill NaN with 0 or median
        X = X.fillna(0)

        return X, y

    def _get_sl_modification_labels(self, data: pd.DataFrame) -> pd.Series:
        """حساب Labels لتغييرات SL"""
        labels = []

        for _, row in data.iterrows():
            old_sl = row.get('OldSL', 0)
            new_sl = row.get('SL', 0)
            trade_type = row.get('TradeType', '')

            if old_sl and new_sl and trade_type:
                if trade_type == 'BUY':
                    # BUY: SL up = profit protection (1)
                    labels.append(1 if new_sl > old_sl else 0)
                else:
                    # SELL: SL down = profit protection (1)
                    labels.append(1 if new_sl < old_sl else 0)
            else:
                labels.append(0)

        return pd.Series(labels, index=data.index)

    def _get_tp_modification_labels(self, data: pd.DataFrame) -> pd.Series:
        """حساب Labels لتغييرات TP"""
        labels = []

        for _, row in data.iterrows():
            old_tp = row.get('OldTP', 0)
            new_tp = row.get('TP', 0)
            trade_type = row.get('TradeType', '')

            if old_tp and new_tp and trade_type:
                if trade_type == 'BUY':
                    # BUY: TP up = extend profit (1)
                    labels.append(1 if new_tp > old_tp else 0)
                else:
                    # SELL: TP down = extend profit (1)
                    labels.append(1 if new_tp < old_tp else 0)
            else:
                labels.append(0)

        return pd.Series(labels, index=data.index)

    def get_summary(self) -> Dict[str, Any]:
        """ملخص البيانات"""
        if self.df is None:
            return {}

        return {
            'total_rows': self.total_rows,
            'total_columns': self.total_columns,
            'events': self.events_count,
            'symbols': self.df['Symbol'].unique().tolist() if 'Symbol' in self.df.columns else [],
            'date_range': {
                'start': str(self.df['Timestamp'].min()) if 'Timestamp' in self.df.columns else None,
                'end': str(self.df['Timestamp'].max()) if 'Timestamp' in self.df.columns else None,
            },
            'buy_count': len(self.get_buy_entries()),
            'sell_count': len(self.get_sell_entries()),
            'sl_modifications': len(self.get_sl_modifications()),
            'tp_modifications': len(self.get_tp_modifications()),
        }

    def get_indicator_statistics(self, indicator_prefix: str) -> Dict[str, Dict[str, float]]:
        """
        إحصائيات مؤشر معين
        مثال: get_indicator_statistics('RSI') يعطي إحصائيات كل RSI columns
        """
        if self.df is None:
            return {}

        stats = {}
        indicator_cols = [col for col in self.df.columns if col.startswith(indicator_prefix)]

        for col in indicator_cols:
            if self.df[col].dtype in ['float64', 'int64']:
                stats[col] = {
                    'mean': self.df[col].mean(),
                    'std': self.df[col].std(),
                    'min': self.df[col].min(),
                    'max': self.df[col].max(),
                    'median': self.df[col].median(),
                }

        return stats

    def export_for_ml(self, output_path: str, event_type: str = 'OPEN'):
        """تصدير البيانات لملف CSV جاهز للـ ML"""
        X, y = self.get_features_for_ml(event_type)

        if X.empty:
            logger.warning("No data to export")
            return

        # Add label column
        X['Label'] = y.values

        X.to_csv(output_path, index=False)
        logger.info(f"Exported {len(X)} rows to {output_path}")


# ============================================
# Test
# ============================================

if __name__ == "__main__":
    analyzer = ComprehensiveLogAnalyzer()

    print(f"\n📊 Expected columns: {len(ALL_COLUMNS)}")
    print(f"\n📁 Column categories:")
    for cat, cols in COLUMN_CATEGORIES.items():
        print(f"   {cat}: {len(cols)} columns")

    # Try to load
    if analyzer.load():
        summary = analyzer.get_summary()
        print(f"\n✅ Loaded successfully!")
        print(f"   Rows: {summary['total_rows']}")
        print(f"   Columns: {summary['total_columns']}")
        print(f"   Events: {summary['events']}")
        print(f"   BUY entries: {summary['buy_count']}")
        print(f"   SELL entries: {summary['sell_count']}")
    else:
        print("\n❌ No log file found. Run UltimateTradeLogger first.")
