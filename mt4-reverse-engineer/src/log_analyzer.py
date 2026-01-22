"""
Trade Log Analyzer
يحلل ملف CSV من TradeLogger ويستخرج سلوك البوت
"""

import csv
import os
from datetime import datetime
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from pathlib import Path
from collections import defaultdict

import pandas as pd
from loguru import logger


@dataclass
class TradeEvent:
    """حدث تداول واحد"""
    timestamp: datetime
    event_type: str          # OPEN, MODIFY_SL, MODIFY_TP, MODIFY_BOTH, CLOSE, CLOSE_SL, CLOSE_TP
    ticket: int
    symbol: str
    trade_type: str          # BUY or SELL
    lots: float
    open_price: float
    current_price: float
    sl: float
    tp: float
    old_sl: Optional[float]
    old_tp: Optional[float]
    profit: float

    # المؤشرات وقت الحدث
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    atr_14: Optional[float] = None
    bb_percent: Optional[float] = None

    comment: str = ""


@dataclass
class TradeLifecycle:
    """دورة حياة صفقة كاملة"""
    ticket: int
    symbol: str
    trade_type: str

    # الأحداث
    open_event: Optional[TradeEvent] = None
    close_event: Optional[TradeEvent] = None
    modifications: List[TradeEvent] = field(default_factory=list)

    # إحصائيات
    sl_changes: int = 0
    tp_changes: int = 0
    total_modifications: int = 0

    # التغييرات
    sl_history: List[float] = field(default_factory=list)
    tp_history: List[float] = field(default_factory=list)

    def add_event(self, event: TradeEvent):
        if event.event_type == "OPEN":
            self.open_event = event
            if event.sl > 0:
                self.sl_history.append(event.sl)
            if event.tp > 0:
                self.tp_history.append(event.tp)

        elif event.event_type.startswith("CLOSE"):
            self.close_event = event

        elif event.event_type.startswith("MODIFY"):
            self.modifications.append(event)
            self.total_modifications += 1

            if "SL" in event.event_type or "BOTH" in event.event_type:
                self.sl_changes += 1
                self.sl_history.append(event.sl)

            if "TP" in event.event_type or "BOTH" in event.event_type:
                self.tp_changes += 1
                self.tp_history.append(event.tp)

    def get_summary(self) -> Dict[str, Any]:
        return {
            'ticket': self.ticket,
            'symbol': self.symbol,
            'type': self.trade_type,
            'sl_changes': self.sl_changes,
            'tp_changes': self.tp_changes,
            'total_modifications': self.total_modifications,
            'profit': self.close_event.profit if self.close_event else 0,
            'sl_history': self.sl_history,
            'tp_history': self.tp_history
        }


class LogAnalyzer:
    """
    يحلل ملف لوج الصفقات ويستخرج أنماط السلوك
    """

    def __init__(self, log_path: Optional[str] = None):
        self.log_path = log_path
        self.events: List[TradeEvent] = []
        self.trades: Dict[int, TradeLifecycle] = {}

        # إحصائيات عامة
        self.total_trades = 0
        self.total_modifications = 0
        self.total_sl_changes = 0
        self.total_tp_changes = 0

        # أنماط مكتشفة
        self.sl_patterns: List[Dict] = []
        self.tp_patterns: List[Dict] = []
        self.entry_patterns: List[Dict] = []

    def find_log_file(self) -> Optional[str]:
        """البحث عن ملف اللوج"""
        # المسارات الشائعة
        common_paths = [
            os.path.expanduser(r"~\AppData\Roaming\MetaQuotes\Terminal\Common\Files\trade_log.csv"),
            r"C:\Users\Public\Documents\trade_log.csv",
            "./data/trade_log.csv",
        ]

        # البحث في مجلدات MT4
        appdata = os.path.expanduser(r"~\AppData\Roaming\MetaQuotes\Terminal")
        if os.path.exists(appdata):
            for folder in os.listdir(appdata):
                path = os.path.join(appdata, folder, "MQL4", "Files", "trade_log.csv")
                common_paths.append(path)

        for path in common_paths:
            if os.path.exists(path):
                logger.info(f"✓ وجدت ملف اللوج: {path}")
                return path

        return None

    def load_log(self, path: Optional[str] = None) -> bool:
        """تحميل ملف اللوج"""
        path = path or self.log_path or self.find_log_file()

        if not path or not os.path.exists(path):
            logger.error("ملف اللوج غير موجود")
            return False

        self.log_path = path
        self.events.clear()
        self.trades.clear()

        try:
            with open(path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)

                for row in reader:
                    event = self._parse_row(row)
                    if event:
                        self.events.append(event)
                        self._process_event(event)

            logger.info(f"✓ تم تحميل {len(self.events)} حدث من {len(self.trades)} صفقة")
            self._calculate_statistics()
            return True

        except Exception as e:
            logger.error(f"خطأ في تحميل اللوج: {e}")
            return False

    def _parse_row(self, row: Dict[str, str]) -> Optional[TradeEvent]:
        """تحويل صف CSV لـ TradeEvent"""
        try:
            # تحويل التاريخ
            timestamp_str = row.get('Timestamp', '')
            timestamp = datetime.strptime(timestamp_str, '%Y.%m.%d %H:%M:%S') if timestamp_str else datetime.now()

            # تحويل القيم العددية
            def safe_float(val, default=0.0):
                try:
                    return float(val) if val else default
                except ValueError:
                    return default

            def safe_int(val, default=0):
                try:
                    return int(val) if val else default
                except ValueError:
                    return default

            return TradeEvent(
                timestamp=timestamp,
                event_type=row.get('Event', 'UNKNOWN'),
                ticket=safe_int(row.get('Ticket')),
                symbol=row.get('Symbol', ''),
                trade_type=row.get('Type', ''),
                lots=safe_float(row.get('Lots')),
                open_price=safe_float(row.get('OpenPrice')),
                current_price=safe_float(row.get('CurrentPrice')),
                sl=safe_float(row.get('SL')),
                tp=safe_float(row.get('TP')),
                old_sl=safe_float(row.get('OldSL')) if row.get('OldSL') else None,
                old_tp=safe_float(row.get('OldTP')) if row.get('OldTP') else None,
                profit=safe_float(row.get('Profit')),
                rsi_14=safe_float(row.get('RSI_14')) if row.get('RSI_14') else None,
                macd=safe_float(row.get('MACD')) if row.get('MACD') else None,
                atr_14=safe_float(row.get('ATR_14')) if row.get('ATR_14') else None,
                bb_percent=safe_float(row.get('BB_Percent')) if row.get('BB_Percent') else None,
                comment=row.get('Comment', '')
            )

        except Exception as e:
            logger.warning(f"خطأ في تحليل الصف: {e}")
            return None

    def _process_event(self, event: TradeEvent):
        """معالجة حدث وإضافته للصفقة المناسبة"""
        ticket = event.ticket

        if ticket not in self.trades:
            self.trades[ticket] = TradeLifecycle(
                ticket=ticket,
                symbol=event.symbol,
                trade_type=event.trade_type
            )

        self.trades[ticket].add_event(event)

    def _calculate_statistics(self):
        """حساب الإحصائيات العامة"""
        self.total_trades = len(self.trades)
        self.total_modifications = sum(t.total_modifications for t in self.trades.values())
        self.total_sl_changes = sum(t.sl_changes for t in self.trades.values())
        self.total_tp_changes = sum(t.tp_changes for t in self.trades.values())

    def analyze_sl_behavior(self) -> List[Dict]:
        """تحليل سلوك تغيير SL"""
        patterns = []

        for ticket, trade in self.trades.items():
            if trade.sl_changes == 0:
                continue

            for mod in trade.modifications:
                if "SL" not in mod.event_type and "BOTH" not in mod.event_type:
                    continue

                # حساب التغيير
                if mod.old_sl and mod.sl:
                    change = mod.sl - mod.old_sl
                    change_pips = change * 10000

                    pattern = {
                        'ticket': ticket,
                        'timestamp': mod.timestamp,
                        'trade_type': trade.trade_type,
                        'old_sl': mod.old_sl,
                        'new_sl': mod.sl,
                        'change_pips': change_pips,
                        'current_price': mod.current_price,
                        'profit_at_change': mod.profit,
                        # المؤشرات
                        'rsi': mod.rsi_14,
                        'macd': mod.macd,
                        'atr': mod.atr_14,
                        'bb_percent': mod.bb_percent
                    }
                    patterns.append(pattern)

        self.sl_patterns = patterns
        return patterns

    def analyze_tp_behavior(self) -> List[Dict]:
        """تحليل سلوك تغيير TP"""
        patterns = []

        for ticket, trade in self.trades.items():
            if trade.tp_changes == 0:
                continue

            for mod in trade.modifications:
                if "TP" not in mod.event_type and "BOTH" not in mod.event_type:
                    continue

                if mod.old_tp and mod.tp:
                    change = mod.tp - mod.old_tp
                    change_pips = change * 10000

                    pattern = {
                        'ticket': ticket,
                        'timestamp': mod.timestamp,
                        'trade_type': trade.trade_type,
                        'old_tp': mod.old_tp,
                        'new_tp': mod.tp,
                        'change_pips': change_pips,
                        'current_price': mod.current_price,
                        'profit_at_change': mod.profit,
                        'rsi': mod.rsi_14,
                        'macd': mod.macd,
                        'atr': mod.atr_14,
                        'bb_percent': mod.bb_percent
                    }
                    patterns.append(pattern)

        self.tp_patterns = patterns
        return patterns

    def analyze_entry_conditions(self) -> List[Dict]:
        """تحليل شروط الدخول"""
        patterns = []

        for ticket, trade in self.trades.items():
            if not trade.open_event:
                continue

            event = trade.open_event

            pattern = {
                'ticket': ticket,
                'timestamp': event.timestamp,
                'trade_type': trade.trade_type,
                'entry_price': event.open_price,
                'initial_sl': event.sl,
                'initial_tp': event.tp,
                'rsi': event.rsi_14,
                'macd': event.macd,
                'atr': event.atr_14,
                'bb_percent': event.bb_percent
            }
            patterns.append(pattern)

        self.entry_patterns = patterns
        return patterns

    def detect_trailing_stop(self) -> Dict[str, Any]:
        """اكتشاف Trailing Stop"""
        trailing_detected = False
        trailing_trades = 0
        avg_trail_distance = 0.0

        for trade in self.trades.values():
            if trade.sl_changes >= 2 and trade.trade_type:
                # فحص إذا كان SL يتحرك في اتجاه واحد
                if len(trade.sl_history) >= 3:
                    diffs = [trade.sl_history[i+1] - trade.sl_history[i]
                             for i in range(len(trade.sl_history)-1)]

                    if trade.trade_type == "BUY":
                        # كل التغييرات للأعلى = trailing
                        if all(d >= 0 for d in diffs):
                            trailing_detected = True
                            trailing_trades += 1
                    else:
                        # كل التغييرات للأسفل = trailing
                        if all(d <= 0 for d in diffs):
                            trailing_detected = True
                            trailing_trades += 1

        return {
            'detected': trailing_detected,
            'trades_with_trailing': trailing_trades,
            'percentage': trailing_trades / len(self.trades) * 100 if self.trades else 0
        }

    def get_full_analysis(self) -> Dict[str, Any]:
        """الحصول على التحليل الكامل"""
        self.analyze_entry_conditions()
        self.analyze_sl_behavior()
        self.analyze_tp_behavior()
        trailing = self.detect_trailing_stop()

        return {
            'summary': {
                'total_trades': self.total_trades,
                'total_events': len(self.events),
                'total_modifications': self.total_modifications,
                'sl_changes': self.total_sl_changes,
                'tp_changes': self.total_tp_changes,
                'avg_modifications_per_trade': self.total_modifications / self.total_trades if self.total_trades else 0
            },
            'trailing_stop': trailing,
            'entry_patterns_count': len(self.entry_patterns),
            'sl_patterns_count': len(self.sl_patterns),
            'tp_patterns_count': len(self.tp_patterns),
            'trades': [t.get_summary() for t in self.trades.values()]
        }

    def export_to_dataframe(self) -> pd.DataFrame:
        """تصدير لـ DataFrame للتحليل"""
        data = []

        for event in self.events:
            data.append({
                'timestamp': event.timestamp,
                'event': event.event_type,
                'ticket': event.ticket,
                'symbol': event.symbol,
                'type': event.trade_type,
                'lots': event.lots,
                'price': event.current_price,
                'sl': event.sl,
                'tp': event.tp,
                'profit': event.profit,
                'rsi': event.rsi_14,
                'macd': event.macd,
                'atr': event.atr_14,
                'bb_percent': event.bb_percent
            })

        return pd.DataFrame(data)


if __name__ == "__main__":
    analyzer = LogAnalyzer()

    if analyzer.load_log("./data/trade_log.csv"):
        analysis = analyzer.get_full_analysis()

        print("\n📊 تحليل اللوج:")
        print(f"  الصفقات: {analysis['summary']['total_trades']}")
        print(f"  الأحداث: {analysis['summary']['total_events']}")
        print(f"  التعديلات: {analysis['summary']['total_modifications']}")
        print(f"  تغييرات SL: {analysis['summary']['sl_changes']}")
        print(f"  تغييرات TP: {analysis['summary']['tp_changes']}")

        print(f"\n🔄 Trailing Stop:")
        print(f"  مكتشف: {'✓' if analysis['trailing_stop']['detected'] else '✗'}")
        print(f"  النسبة: {analysis['trailing_stop']['percentage']:.1f}%")
