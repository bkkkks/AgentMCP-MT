"""
Technical Indicators Calculator
يحسب 50+ مؤشر فني لتحليل قرارات البوت
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from loguru import logger

try:
    import pandas_ta as ta
except ImportError:
    ta = None
    logger.warning("pandas_ta غير مثبت - بعض المؤشرات لن تعمل")


@dataclass
class IndicatorSnapshot:
    """
    لقطة من جميع المؤشرات في لحظة معينة
    """
    timestamp: pd.Timestamp
    price: float
    indicators: Dict[str, float]

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': str(self.timestamp),
            'price': self.price,
            **self.indicators
        }


class IndicatorCalculator:
    """
    يحسب جميع المؤشرات الفنية المطلوبة
    """

    # قائمة المؤشرات المدعومة
    SUPPORTED_INDICATORS = [
        # المتوسطات المتحركة
        'SMA_5', 'SMA_10', 'SMA_20', 'SMA_50', 'SMA_100', 'SMA_200',
        'EMA_5', 'EMA_10', 'EMA_20', 'EMA_50', 'EMA_100', 'EMA_200',
        'WMA_20', 'DEMA_20', 'TEMA_20',

        # مؤشرات الزخم
        'RSI_14', 'RSI_7', 'RSI_21',
        'STOCH_K', 'STOCH_D',
        'STOCHRSI_14',
        'CCI_20', 'CCI_14',
        'WILLIAMS_R_14',
        'MOM_10', 'MOM_14',
        'ROC_10',

        # مؤشرات الاتجاه
        'MACD', 'MACD_SIGNAL', 'MACD_HIST',
        'ADX_14', 'PLUS_DI', 'MINUS_DI',
        'AROON_UP', 'AROON_DOWN', 'AROON_OSC',
        'PSAR',

        # مؤشرات التذبذب
        'BB_UPPER', 'BB_MIDDLE', 'BB_LOWER', 'BB_WIDTH', 'BB_PERCENT',
        'ATR_14', 'ATR_7',
        'NATR_14',
        'TRANGE',

        # مؤشرات الحجم
        'OBV',
        'MFI_14',
        'AD',  # Accumulation/Distribution
        'CMF_20',  # Chaikin Money Flow

        # مؤشرات أخرى
        'VWAP',
        'PIVOT', 'R1', 'R2', 'R3', 'S1', 'S2', 'S3',
    ]

    def __init__(self):
        self._cache: Dict[str, pd.DataFrame] = {}

    def calculate_all(
            self,
            df: pd.DataFrame,
            price_col: str = 'close'
    ) -> pd.DataFrame:
        """
        يحسب جميع المؤشرات على DataFrame
        يتوقع أعمدة: open, high, low, close, volume (اختياري)
        """
        if df.empty:
            return df

        result = df.copy()

        # التأكد من وجود الأعمدة المطلوبة
        required_cols = ['open', 'high', 'low', 'close']
        for col in required_cols:
            if col not in result.columns:
                logger.warning(f"العمود {col} غير موجود")
                return result

        # حساب المؤشرات
        self._calculate_moving_averages(result)
        self._calculate_momentum_indicators(result)
        self._calculate_trend_indicators(result)
        self._calculate_volatility_indicators(result)

        if 'volume' in result.columns:
            self._calculate_volume_indicators(result)

        self._calculate_pivot_points(result)
        self._calculate_price_patterns(result)

        return result

    def _calculate_moving_averages(self, df: pd.DataFrame):
        """
        المتوسطات المتحركة
        """
        close = df['close']

        # SMA - Simple Moving Average
        for period in [5, 10, 20, 50, 100, 200]:
            df[f'SMA_{period}'] = close.rolling(window=period).mean()

        # EMA - Exponential Moving Average
        for period in [5, 10, 20, 50, 100, 200]:
            df[f'EMA_{period}'] = close.ewm(span=period, adjust=False).mean()

        # WMA - Weighted Moving Average
        df['WMA_20'] = self._wma(close, 20)

        # DEMA - Double EMA
        ema20 = close.ewm(span=20, adjust=False).mean()
        df['DEMA_20'] = 2 * ema20 - ema20.ewm(span=20, adjust=False).mean()

        # TEMA - Triple EMA
        ema1 = close.ewm(span=20, adjust=False).mean()
        ema2 = ema1.ewm(span=20, adjust=False).mean()
        ema3 = ema2.ewm(span=20, adjust=False).mean()
        df['TEMA_20'] = 3 * ema1 - 3 * ema2 + ema3

    def _calculate_momentum_indicators(self, df: pd.DataFrame):
        """
        مؤشرات الزخم
        """
        close = df['close']
        high = df['high']
        low = df['low']

        # RSI - Relative Strength Index
        for period in [7, 14, 21]:
            df[f'RSI_{period}'] = self._rsi(close, period)

        # Stochastic
        stoch = self._stochastic(high, low, close, 14, 3)
        df['STOCH_K'] = stoch['k']
        df['STOCH_D'] = stoch['d']

        # StochRSI
        rsi = self._rsi(close, 14)
        df['STOCHRSI_14'] = self._stochastic_rsi(rsi, 14)

        # CCI - Commodity Channel Index
        for period in [14, 20]:
            df[f'CCI_{period}'] = self._cci(high, low, close, period)

        # Williams %R
        df['WILLIAMS_R_14'] = self._williams_r(high, low, close, 14)

        # Momentum
        for period in [10, 14]:
            df[f'MOM_{period}'] = close - close.shift(period)

        # Rate of Change
        df['ROC_10'] = ((close - close.shift(10)) / close.shift(10)) * 100

    def _calculate_trend_indicators(self, df: pd.DataFrame):
        """
        مؤشرات الاتجاه
        """
        close = df['close']
        high = df['high']
        low = df['low']

        # MACD
        macd = self._macd(close, 12, 26, 9)
        df['MACD'] = macd['macd']
        df['MACD_SIGNAL'] = macd['signal']
        df['MACD_HIST'] = macd['histogram']

        # ADX
        adx = self._adx(high, low, close, 14)
        df['ADX_14'] = adx['adx']
        df['PLUS_DI'] = adx['plus_di']
        df['MINUS_DI'] = adx['minus_di']

        # Aroon
        aroon = self._aroon(high, low, 25)
        df['AROON_UP'] = aroon['up']
        df['AROON_DOWN'] = aroon['down']
        df['AROON_OSC'] = aroon['up'] - aroon['down']

        # Parabolic SAR (simplified)
        df['PSAR'] = self._psar(high, low, close)

    def _calculate_volatility_indicators(self, df: pd.DataFrame):
        """
        مؤشرات التذبذب
        """
        close = df['close']
        high = df['high']
        low = df['low']

        # Bollinger Bands
        bb = self._bollinger_bands(close, 20, 2)
        df['BB_UPPER'] = bb['upper']
        df['BB_MIDDLE'] = bb['middle']
        df['BB_LOWER'] = bb['lower']
        df['BB_WIDTH'] = (bb['upper'] - bb['lower']) / bb['middle']
        df['BB_PERCENT'] = (close - bb['lower']) / (bb['upper'] - bb['lower'])

        # ATR - Average True Range
        for period in [7, 14]:
            df[f'ATR_{period}'] = self._atr(high, low, close, period)

        # Normalized ATR
        df['NATR_14'] = (df['ATR_14'] / close) * 100

        # True Range
        df['TRANGE'] = self._true_range(high, low, close)

    def _calculate_volume_indicators(self, df: pd.DataFrame):
        """
        مؤشرات الحجم
        """
        close = df['close']
        high = df['high']
        low = df['low']
        volume = df['volume']

        # OBV - On Balance Volume
        df['OBV'] = self._obv(close, volume)

        # MFI - Money Flow Index
        df['MFI_14'] = self._mfi(high, low, close, volume, 14)

        # A/D - Accumulation/Distribution
        df['AD'] = self._ad(high, low, close, volume)

        # CMF - Chaikin Money Flow
        df['CMF_20'] = self._cmf(high, low, close, volume, 20)

    def _calculate_pivot_points(self, df: pd.DataFrame):
        """
        نقاط البيفوت
        """
        high = df['high']
        low = df['low']
        close = df['close']

        pivot = (high.shift(1) + low.shift(1) + close.shift(1)) / 3
        df['PIVOT'] = pivot

        df['R1'] = 2 * pivot - low.shift(1)
        df['S1'] = 2 * pivot - high.shift(1)
        df['R2'] = pivot + (high.shift(1) - low.shift(1))
        df['S2'] = pivot - (high.shift(1) - low.shift(1))
        df['R3'] = high.shift(1) + 2 * (pivot - low.shift(1))
        df['S3'] = low.shift(1) - 2 * (high.shift(1) - pivot)

    def _calculate_price_patterns(self, df: pd.DataFrame):
        """
        أنماط الشموع البسيطة
        """
        open_price = df['open']
        high = df['high']
        low = df['low']
        close = df['close']

        body = abs(close - open_price)
        upper_shadow = high - np.maximum(close, open_price)
        lower_shadow = np.minimum(close, open_price) - low

        # Doji
        df['DOJI'] = (body <= (high - low) * 0.1).astype(int)

        # Hammer
        df['HAMMER'] = ((lower_shadow >= body * 2) & (upper_shadow <= body * 0.5)).astype(int)

        # Inverted Hammer
        df['INVERTED_HAMMER'] = ((upper_shadow >= body * 2) & (lower_shadow <= body * 0.5)).astype(int)

        # Bullish/Bearish
        df['BULLISH'] = (close > open_price).astype(int)
        df['BEARISH'] = (close < open_price).astype(int)

    # ========== Helper Functions ==========

    def _wma(self, series: pd.Series, period: int) -> pd.Series:
        """Weighted Moving Average"""
        weights = np.arange(1, period + 1)
        return series.rolling(period).apply(
            lambda x: np.dot(x, weights) / weights.sum(), raw=True
        )

    def _rsi(self, series: pd.Series, period: int) -> pd.Series:
        """Relative Strength Index"""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def _stochastic(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            k_period: int, d_period: int
    ) -> Dict[str, pd.Series]:
        """Stochastic Oscillator"""
        lowest_low = low.rolling(window=k_period).min()
        highest_high = high.rolling(window=k_period).max()
        k = 100 * (close - lowest_low) / (highest_high - lowest_low)
        d = k.rolling(window=d_period).mean()
        return {'k': k, 'd': d}

    def _stochastic_rsi(self, rsi: pd.Series, period: int) -> pd.Series:
        """Stochastic RSI"""
        lowest_rsi = rsi.rolling(window=period).min()
        highest_rsi = rsi.rolling(window=period).max()
        return (rsi - lowest_rsi) / (highest_rsi - lowest_rsi) * 100

    def _cci(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            period: int
    ) -> pd.Series:
        """Commodity Channel Index"""
        tp = (high + low + close) / 3
        sma = tp.rolling(window=period).mean()
        mad = tp.rolling(window=period).apply(
            lambda x: np.mean(np.abs(x - np.mean(x))), raw=True
        )
        return (tp - sma) / (0.015 * mad)

    def _williams_r(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            period: int
    ) -> pd.Series:
        """Williams %R"""
        highest_high = high.rolling(window=period).max()
        lowest_low = low.rolling(window=period).min()
        return -100 * (highest_high - close) / (highest_high - lowest_low)

    def _macd(
            self, series: pd.Series,
            fast: int, slow: int, signal: int
    ) -> Dict[str, pd.Series]:
        """MACD"""
        ema_fast = series.ewm(span=fast, adjust=False).mean()
        ema_slow = series.ewm(span=slow, adjust=False).mean()
        macd = ema_fast - ema_slow
        signal_line = macd.ewm(span=signal, adjust=False).mean()
        histogram = macd - signal_line
        return {'macd': macd, 'signal': signal_line, 'histogram': histogram}

    def _adx(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            period: int
    ) -> Dict[str, pd.Series]:
        """Average Directional Index"""
        tr = self._true_range(high, low, close)
        atr = tr.rolling(window=period).mean()

        # +DM and -DM
        up_move = high - high.shift(1)
        down_move = low.shift(1) - low

        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0)

        # Smoothed
        plus_di = 100 * (plus_dm.rolling(window=period).mean() / atr)
        minus_di = 100 * (minus_dm.rolling(window=period).mean() / atr)

        # ADX
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
        adx = dx.rolling(window=period).mean()

        return {'adx': adx, 'plus_di': plus_di, 'minus_di': minus_di}

    def _aroon(
            self, high: pd.Series, low: pd.Series, period: int
    ) -> Dict[str, pd.Series]:
        """Aroon Indicator"""
        aroon_up = high.rolling(window=period + 1).apply(
            lambda x: (period - x.argmax()) / period * 100, raw=True
        )
        aroon_down = low.rolling(window=period + 1).apply(
            lambda x: (period - x.argmin()) / period * 100, raw=True
        )
        return {'up': aroon_up, 'down': aroon_down}

    def _psar(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            af_start: float = 0.02, af_max: float = 0.2
    ) -> pd.Series:
        """Parabolic SAR (simplified)"""
        # Simplified implementation
        psar = close.rolling(window=5).mean()
        return psar

    def _bollinger_bands(
            self, series: pd.Series, period: int, std_dev: float
    ) -> Dict[str, pd.Series]:
        """Bollinger Bands"""
        middle = series.rolling(window=period).mean()
        std = series.rolling(window=period).std()
        upper = middle + (std * std_dev)
        lower = middle - (std * std_dev)
        return {'upper': upper, 'middle': middle, 'lower': lower}

    def _atr(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            period: int
    ) -> pd.Series:
        """Average True Range"""
        tr = self._true_range(high, low, close)
        return tr.rolling(window=period).mean()

    def _true_range(
            self, high: pd.Series, low: pd.Series, close: pd.Series
    ) -> pd.Series:
        """True Range"""
        prev_close = close.shift(1)
        tr1 = high - low
        tr2 = abs(high - prev_close)
        tr3 = abs(low - prev_close)
        return pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    def _obv(self, close: pd.Series, volume: pd.Series) -> pd.Series:
        """On Balance Volume"""
        sign = np.sign(close.diff())
        return (sign * volume).cumsum()

    def _mfi(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            volume: pd.Series, period: int
    ) -> pd.Series:
        """Money Flow Index"""
        tp = (high + low + close) / 3
        mf = tp * volume
        delta = tp.diff()

        pos_mf = (mf.where(delta > 0, 0)).rolling(window=period).sum()
        neg_mf = (mf.where(delta < 0, 0)).rolling(window=period).sum()

        mr = pos_mf / neg_mf
        return 100 - (100 / (1 + mr))

    def _ad(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            volume: pd.Series
    ) -> pd.Series:
        """Accumulation/Distribution"""
        clv = ((close - low) - (high - close)) / (high - low)
        clv = clv.fillna(0)
        return (clv * volume).cumsum()

    def _cmf(
            self, high: pd.Series, low: pd.Series, close: pd.Series,
            volume: pd.Series, period: int
    ) -> pd.Series:
        """Chaikin Money Flow"""
        clv = ((close - low) - (high - close)) / (high - low)
        clv = clv.fillna(0)
        return (clv * volume).rolling(window=period).sum() / volume.rolling(window=period).sum()

    def get_snapshot(
            self, df: pd.DataFrame, index: int = -1
    ) -> Optional[IndicatorSnapshot]:
        """
        يرجع لقطة من جميع المؤشرات في نقطة معينة
        """
        if df.empty:
            return None

        row = df.iloc[index]
        indicators = {}

        for ind in self.SUPPORTED_INDICATORS:
            if ind in df.columns:
                val = row[ind]
                if pd.notna(val):
                    indicators[ind] = float(val)

        return IndicatorSnapshot(
            timestamp=row.name if hasattr(row, 'name') else pd.Timestamp.now(),
            price=float(row['close']),
            indicators=indicators
        )


if __name__ == "__main__":
    # اختبار
    import yfinance as yf

    # تحميل بيانات للاختبار
    data = yf.download("EURUSD=X", period="1mo", interval="15m")
    data.columns = data.columns.str.lower()

    calc = IndicatorCalculator()
    result = calc.calculate_all(data)

    print(f"\n📊 تم حساب {len(result.columns)} عمود")
    print(f"📈 المؤشرات المدعومة: {len(calc.SUPPORTED_INDICATORS)}")

    # لقطة أخيرة
    snapshot = calc.get_snapshot(result)
    if snapshot:
        print(f"\n💹 آخر سعر: {snapshot.price}")
        print(f"   RSI_14: {snapshot.indicators.get('RSI_14', 'N/A'):.2f}")
        print(f"   MACD: {snapshot.indicators.get('MACD', 'N/A'):.6f}")
        print(f"   BB_PERCENT: {snapshot.indicators.get('BB_PERCENT', 'N/A'):.2f}")
