"""
Market Data Engine
يجمع بيانات السوق من مصادر متعددة
"""

import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass, field
from pathlib import Path
import json

import pandas as pd
from loguru import logger

from .indicators import IndicatorCalculator, IndicatorSnapshot


@dataclass
class MarketDataPoint:
    """نقطة بيانات سوق واحدة"""
    timestamp: datetime
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0
    indicators: Dict[str, float] = field(default_factory=dict)


class MarketDataEngine:
    """
    محرك بيانات السوق
    يجمع البيانات ويحسب المؤشرات
    """

    def __init__(
            self,
            symbol: str = "EURUSD",
            timeframe: str = "M15",
            data_source: str = "yfinance"
    ):
        self.symbol = symbol
        self.timeframe = timeframe
        self.data_source = data_source

        self._indicator_calc = IndicatorCalculator()
        self._data_cache: Dict[str, pd.DataFrame] = {}
        self._last_update: Optional[datetime] = None

        # تحويل timeframe لـ interval
        self._interval_map = {
            'M1': '1m',
            'M5': '5m',
            'M15': '15m',
            'M30': '30m',
            'H1': '1h',
            'H4': '4h',
            'D1': '1d',
        }

    async def fetch_data(
            self,
            symbol: Optional[str] = None,
            period: str = "7d"
    ) -> Optional[pd.DataFrame]:
        """
        يجلب بيانات السوق
        """
        symbol = symbol or self.symbol

        if self.data_source == "yfinance":
            return await self._fetch_from_yfinance(symbol, period)
        elif self.data_source == "mt5":
            return await self._fetch_from_mt5(symbol)
        else:
            logger.error(f"مصدر البيانات غير مدعوم: {self.data_source}")
            return None

    async def _fetch_from_yfinance(
            self, symbol: str, period: str
    ) -> Optional[pd.DataFrame]:
        """
        يجلب البيانات من Yahoo Finance
        """
        try:
            import yfinance as yf

            # تحويل اسم الزوج لصيغة Yahoo
            yahoo_symbol = self._convert_symbol_to_yahoo(symbol)
            interval = self._interval_map.get(self.timeframe, '15m')

            logger.info(f"📥 جلب بيانات {yahoo_symbol} من Yahoo Finance...")

            # الجلب في thread منفصل
            loop = asyncio.get_event_loop()
            data = await loop.run_in_executor(
                None,
                lambda: yf.download(
                    yahoo_symbol,
                    period=period,
                    interval=interval,
                    progress=False
                )
            )

            if data.empty:
                logger.warning(f"لا توجد بيانات لـ {yahoo_symbol}")
                return None

            # تنظيف الأعمدة
            data.columns = data.columns.str.lower()

            # حذف الأعمدة المتعددة المستوى إذا وجدت
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)

            # حساب المؤشرات
            data = self._indicator_calc.calculate_all(data)

            # حفظ في الـ cache
            self._data_cache[symbol] = data
            self._last_update = datetime.now()

            logger.info(f"✅ تم جلب {len(data)} شمعة")
            return data

        except Exception as e:
            logger.error(f"❌ خطأ في جلب البيانات: {e}")
            return None

    async def _fetch_from_mt5(self, symbol: str) -> Optional[pd.DataFrame]:
        """
        يجلب البيانات من MetaTrader 5
        """
        try:
            import MetaTrader5 as mt5

            if not mt5.initialize():
                logger.error("فشل في تهيئة MT5")
                return None

            # تحويل timeframe
            tf_map = {
                'M1': mt5.TIMEFRAME_M1,
                'M5': mt5.TIMEFRAME_M5,
                'M15': mt5.TIMEFRAME_M15,
                'M30': mt5.TIMEFRAME_M30,
                'H1': mt5.TIMEFRAME_H1,
                'H4': mt5.TIMEFRAME_H4,
                'D1': mt5.TIMEFRAME_D1,
            }

            timeframe = tf_map.get(self.timeframe, mt5.TIMEFRAME_M15)

            # جلب البيانات
            rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, 1000)

            if rates is None:
                logger.error(f"لا توجد بيانات لـ {symbol}")
                return None

            # تحويل لـ DataFrame
            data = pd.DataFrame(rates)
            data['time'] = pd.to_datetime(data['time'], unit='s')
            data.set_index('time', inplace=True)
            data.columns = ['open', 'high', 'low', 'close', 'tick_volume', 'spread', 'real_volume']
            data['volume'] = data['tick_volume']

            # حساب المؤشرات
            data = self._indicator_calc.calculate_all(data)

            self._data_cache[symbol] = data
            self._last_update = datetime.now()

            return data

        except ImportError:
            logger.error("MetaTrader5 غير مثبت")
            return None
        except Exception as e:
            logger.error(f"❌ خطأ في جلب بيانات MT5: {e}")
            return None

    def _convert_symbol_to_yahoo(self, symbol: str) -> str:
        """
        يحول اسم الزوج لصيغة Yahoo Finance
        """
        # Forex
        forex_pairs = ['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'AUDUSD', 'USDCAD', 'NZDUSD']
        if symbol.upper() in forex_pairs:
            return f"{symbol.upper()}=X"

        # إذا كان يحتوي على / نزيله
        if '/' in symbol:
            symbol = symbol.replace('/', '')

        return f"{symbol.upper()}=X"

    def get_indicators_at_time(
            self,
            timestamp: datetime,
            symbol: Optional[str] = None
    ) -> Optional[IndicatorSnapshot]:
        """
        يرجع المؤشرات في وقت معين
        """
        symbol = symbol or self.symbol

        if symbol not in self._data_cache:
            logger.warning(f"لا توجد بيانات مُخزنة لـ {symbol}")
            return None

        df = self._data_cache[symbol]

        # البحث عن أقرب نقطة زمنية
        if timestamp.tzinfo:
            timestamp = timestamp.replace(tzinfo=None)

        # تحويل index لـ timezone naive
        df_index = df.index
        if hasattr(df_index, 'tz') and df_index.tz is not None:
            df_index = df_index.tz_localize(None)

        # البحث عن أقرب نقطة
        try:
            idx = df_index.get_indexer([timestamp], method='nearest')[0]
            return self._indicator_calc.get_snapshot(df, idx)
        except Exception as e:
            logger.error(f"خطأ في البحث عن الوقت: {e}")
            return None

    def get_latest_indicators(
            self, symbol: Optional[str] = None
    ) -> Optional[IndicatorSnapshot]:
        """
        يرجع أحدث المؤشرات
        """
        symbol = symbol or self.symbol

        if symbol not in self._data_cache:
            return None

        return self._indicator_calc.get_snapshot(self._data_cache[symbol])

    def get_indicator_history(
            self,
            indicator_name: str,
            n_periods: int = 100,
            symbol: Optional[str] = None
    ) -> Optional[pd.Series]:
        """
        يرجع تاريخ مؤشر معين
        """
        symbol = symbol or self.symbol

        if symbol not in self._data_cache:
            return None

        df = self._data_cache[symbol]

        if indicator_name not in df.columns:
            logger.warning(f"المؤشر {indicator_name} غير موجود")
            return None

        return df[indicator_name].tail(n_periods)

    def save_data(self, filepath: str, symbol: Optional[str] = None):
        """
        يحفظ البيانات لملف
        """
        symbol = symbol or self.symbol

        if symbol not in self._data_cache:
            logger.warning(f"لا توجد بيانات لحفظها")
            return

        df = self._data_cache[symbol]
        filepath = Path(filepath)

        if filepath.suffix == '.csv':
            df.to_csv(filepath)
        elif filepath.suffix == '.parquet':
            df.to_parquet(filepath)
        elif filepath.suffix == '.json':
            df.to_json(filepath, orient='records', date_format='iso')
        else:
            df.to_csv(filepath)

        logger.info(f"💾 تم حفظ البيانات: {filepath}")

    def load_data(self, filepath: str, symbol: Optional[str] = None) -> bool:
        """
        يحمل البيانات من ملف
        """
        symbol = symbol or self.symbol
        filepath = Path(filepath)

        if not filepath.exists():
            logger.error(f"الملف غير موجود: {filepath}")
            return False

        try:
            if filepath.suffix == '.csv':
                df = pd.read_csv(filepath, index_col=0, parse_dates=True)
            elif filepath.suffix == '.parquet':
                df = pd.read_parquet(filepath)
            elif filepath.suffix == '.json':
                df = pd.read_json(filepath)
            else:
                df = pd.read_csv(filepath, index_col=0, parse_dates=True)

            self._data_cache[symbol] = df
            logger.info(f"📂 تم تحميل البيانات: {len(df)} صف")
            return True

        except Exception as e:
            logger.error(f"خطأ في تحميل البيانات: {e}")
            return False


class RealTimeDataEngine(MarketDataEngine):
    """
    محرك بيانات في الوقت الفعلي
    يُحدث البيانات باستمرار
    """

    def __init__(self, *args, update_interval: float = 60.0, **kwargs):
        super().__init__(*args, **kwargs)
        self.update_interval = update_interval
        self._running = False
        self._callbacks: List[callable] = []

    def on_update(self, callback: callable):
        """
        يضيف callback يُستدعى عند كل تحديث
        """
        self._callbacks.append(callback)

    async def start(self):
        """
        يبدأ التحديث المستمر
        """
        logger.info(f"🔄 بدء التحديث المستمر كل {self.update_interval} ثانية")
        self._running = True

        while self._running:
            try:
                # جلب البيانات
                await self.fetch_data()

                # استدعاء callbacks
                snapshot = self.get_latest_indicators()
                if snapshot:
                    for cb in self._callbacks:
                        try:
                            if asyncio.iscoroutinefunction(cb):
                                await cb(snapshot)
                            else:
                                cb(snapshot)
                        except Exception as e:
                            logger.error(f"خطأ في callback: {e}")

                await asyncio.sleep(self.update_interval)

            except Exception as e:
                logger.error(f"خطأ في التحديث: {e}")
                await asyncio.sleep(10)

    def stop(self):
        """
        يوقف التحديث
        """
        self._running = False
        logger.info("⏹️ تم إيقاف التحديث")


if __name__ == "__main__":
    # اختبار
    import sys

    logger.remove()
    logger.add(sys.stderr, level="DEBUG")

    async def test():
        engine = MarketDataEngine(symbol="EURUSD", timeframe="M15")

        # جلب البيانات
        data = await engine.fetch_data(period="5d")

        if data is not None:
            print(f"\n📊 تم جلب {len(data)} شمعة")

            # أحدث المؤشرات
            snapshot = engine.get_latest_indicators()
            if snapshot:
                print(f"\n💹 السعر: {snapshot.price}")
                print(f"   RSI_14: {snapshot.indicators.get('RSI_14', 'N/A'):.2f}")
                print(f"   MACD: {snapshot.indicators.get('MACD', 'N/A'):.6f}")
                print(f"   ADX_14: {snapshot.indicators.get('ADX_14', 'N/A'):.2f}")

            # حفظ البيانات
            engine.save_data("./test_data.csv")

    asyncio.run(test())
