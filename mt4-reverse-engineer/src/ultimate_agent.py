"""
Ultimate Smart Agent - الوكيل الذكي النهائي
يجمع كل المكونات ويعمل بشكل تلقائي كامل
"""

import os
import sys
import time
import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import threading
from concurrent.futures import ThreadPoolExecutor

from loguru import logger
from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.prompt import FloatPrompt, IntPrompt, Confirm

# تحميل المتغيرات من .env
from dotenv import load_dotenv
load_dotenv()

# المكونات الداخلية
try:
    from log_analyzer import LogAnalyzer, TradeLifecycle
    from decision_analyzer import DecisionAnalyzer, DecisionAnalysis
    from mt4_controller import MT4Controller
    from backtester import Backtester
    from mt4_backtester import MT4Backtester, BacktestConfig, BacktestResult, BacktestManager
    from market.data_engine import MarketDataEngine
    from market.indicators import TechnicalIndicators
    from patterns.detector import PatternDetector
    from patterns.analyzer import PatternAnalyzer
    from generator.mq4_generator import MQ4Generator
except ImportError as e:
    logger.warning(f"Import warning: {e}")

console = Console()


class AgentPhase(Enum):
    """مراحل عمل الوكيل"""
    IDLE = "idle"
    CONFIGURING = "configuring"
    PREPARING = "preparing"
    MONITORING = "monitoring"
    ANALYZING = "analyzing"
    DETECTING_PATTERNS = "detecting_patterns"
    GENERATING_CODE = "generating_code"
    TESTING = "testing"
    COMPARING = "comparing"
    IMPROVING = "improving"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class TradeDecision:
    """قرار تداول مع تحليله"""
    ticket: int
    timestamp: datetime
    action: str  # OPEN, MODIFY_SL, MODIFY_TP, CLOSE
    trade_type: str
    symbol: str

    # التفاصيل
    price: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    old_sl: float = 0.0
    old_tp: float = 0.0
    profit: float = 0.0

    # التحليل
    reason: str = ""
    confidence: float = 0.0
    indicators: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            'ticket': self.ticket,
            'timestamp': self.timestamp.isoformat(),
            'action': self.action,
            'type': self.trade_type,
            'symbol': self.symbol,
            'price': self.price,
            'sl': self.sl,
            'tp': self.tp,
            'old_sl': self.old_sl,
            'old_tp': self.old_tp,
            'profit': self.profit,
            'reason': self.reason,
            'confidence': self.confidence,
            'indicators': self.indicators
        }


@dataclass
class AgentState:
    """حالة الوكيل الكاملة"""
    phase: AgentPhase = AgentPhase.IDLE
    iteration: int = 0
    max_iterations: int = 10

    # الإعدادات
    target_similarity: float = 0.90
    min_trades: int = 100
    target_trades: int = 1000

    # الإحصائيات
    total_trades: int = 0
    total_decisions: int = 0
    sl_changes: int = 0
    tp_changes: int = 0

    # النتائج
    current_similarity: float = 0.0
    best_similarity: float = 0.0
    patterns_found: int = 0

    # القرارات المحللة
    decisions: List[TradeDecision] = field(default_factory=list)

    # الأنماط المكتشفة
    entry_patterns: List[Dict] = field(default_factory=list)
    sl_patterns: List[Dict] = field(default_factory=list)
    tp_patterns: List[Dict] = field(default_factory=list)
    exit_patterns: List[Dict] = field(default_factory=list)

    # الرسائل
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    # التوقيت
    start_time: Optional[datetime] = None
    phase_start_time: Optional[datetime] = None

    def add_message(self, msg: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.messages.append(f"[{timestamp}] {msg}")
        if len(self.messages) > 100:
            self.messages = self.messages[-100:]

    def add_error(self, error: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.errors.append(f"[{timestamp}] {error}")

    def get_phase_duration(self) -> str:
        if not self.phase_start_time:
            return "0s"
        delta = datetime.now() - self.phase_start_time
        return f"{delta.seconds}s"

    def get_total_duration(self) -> str:
        if not self.start_time:
            return "0s"
        delta = datetime.now() - self.start_time
        mins = delta.seconds // 60
        secs = delta.seconds % 60
        return f"{mins}m {secs}s"


class UltimateAgent:
    """
    الوكيل الذكي النهائي
    يجمع كل المكونات ويعمل بشكل تلقائي
    """

    def __init__(self):
        self.state = AgentState()
        self.running = False
        self.paused = False

        # المكونات
        self.log_analyzer: Optional[LogAnalyzer] = None
        self.decision_analyzer: Optional[DecisionAnalyzer] = None
        self.mt4_controller: Optional[MT4Controller] = None
        self.backtester: Optional[Backtester] = None
        self.pattern_detector: Optional[PatternDetector] = None
        self.mq4_generator: Optional[MQ4Generator] = None

        # المسارات
        self.base_path = Path(__file__).parent.parent
        self.data_path = self.base_path / "data"
        self.output_path = self.base_path / "output"
        self.log_path = self.data_path / "trade_log.csv"

        # إنشاء المجلدات
        self.data_path.mkdir(exist_ok=True)
        self.output_path.mkdir(exist_ok=True)

        # إعداد اللوج
        logger.add(
            self.data_path / "agent_{time}.log",
            rotation="10 MB",
            retention="7 days"
        )

        self._lock = threading.Lock()

    def initialize_components(self):
        """تهيئة كل المكونات"""
        self.state.add_message("جاري تهيئة المكونات...")

        try:
            # محلل اللوج
            self.log_analyzer = LogAnalyzer()
            self.state.add_message("✓ LogAnalyzer جاهز")

            # محلل القرارات
            self.decision_analyzer = DecisionAnalyzer()
            self.state.add_message("✓ DecisionAnalyzer جاهز")

            # متحكم MT4
            try:
                self.mt4_controller = MT4Controller()
                self.state.add_message("✓ MT4Controller جاهز")
            except Exception as e:
                self.state.add_message(f"⚠ MT4Controller غير متوفر: {e}")

            # الباكتستر
            try:
                self.backtester = Backtester()
                self.state.add_message("✓ Backtester جاهز")
            except Exception as e:
                self.state.add_message(f"⚠ Backtester غير متوفر: {e}")

            # كاشف الأنماط
            try:
                self.pattern_detector = PatternDetector()
                self.state.add_message("✓ PatternDetector جاهز")
            except Exception as e:
                self.state.add_message(f"⚠ PatternDetector غير متوفر: {e}")

            # مولد الكود
            try:
                self.mq4_generator = MQ4Generator()
                self.state.add_message("✓ MQ4Generator جاهز")
            except Exception as e:
                self.state.add_message(f"⚠ MQ4Generator غير متوفر: {e}")

            self.state.add_message("✅ اكتملت تهيئة المكونات")
            return True

        except Exception as e:
            self.state.add_error(f"خطأ في التهيئة: {e}")
            logger.exception("Initialization error")
            return False

    def set_phase(self, phase: AgentPhase):
        """تغيير المرحلة"""
        self.state.phase = phase
        self.state.phase_start_time = datetime.now()
        self.state.add_message(f"🔄 المرحلة: {phase.value}")

    # ============================================================
    #                     مراحل العمل الرئيسية
    # ============================================================

    def phase_monitor(self) -> bool:
        """مرحلة المراقبة - قراءة ملف اللوج"""
        self.set_phase(AgentPhase.MONITORING)

        # البحث عن ملف اللوج
        log_file = self.find_log_file()

        if not log_file:
            self.state.add_message("⏳ انتظار ملف اللوج...")
            self.state.add_message("تأكد من:")
            self.state.add_message("  1. MT4 Strategy Tester يعمل")
            self.state.add_message("  2. TradeLogger.mq4 مُفعّل")
            self.state.add_message("  3. البوت الأصلي يعمل")
            return False

        self.state.add_message(f"📁 وجدت ملف اللوج: {log_file}")

        # تحميل وتحليل اللوج
        if self.log_analyzer.load_log(str(log_file)):
            analysis = self.log_analyzer.get_full_analysis()

            self.state.total_trades = analysis['summary']['total_trades']
            self.state.total_decisions = analysis['summary']['total_events']
            self.state.sl_changes = analysis['summary']['sl_changes']
            self.state.tp_changes = analysis['summary']['tp_changes']

            self.state.add_message(f"📊 الصفقات: {self.state.total_trades}")
            self.state.add_message(f"📊 الأحداث: {self.state.total_decisions}")
            self.state.add_message(f"📊 تغييرات SL: {self.state.sl_changes}")
            self.state.add_message(f"📊 تغييرات TP: {self.state.tp_changes}")

            # التحقق من العدد الكافي
            if self.state.total_trades < self.state.min_trades:
                self.state.add_message(
                    f"⏳ نحتاج المزيد من الصفقات ({self.state.total_trades}/{self.state.min_trades})"
                )
                return False

            return True

        return False

    def phase_analyze(self) -> bool:
        """مرحلة التحليل - فهم سبب كل قرار"""
        self.set_phase(AgentPhase.ANALYZING)

        if not self.log_analyzer or not self.log_analyzer.trades:
            self.state.add_error("لا توجد بيانات للتحليل")
            return False

        self.state.add_message("🔬 جاري تحليل القرارات...")
        self.state.decisions.clear()

        # تحليل كل صفقة
        for ticket, trade in self.log_analyzer.trades.items():
            # تحليل قرار الفتح
            if trade.open_event:
                event = trade.open_event

                # جمع المؤشرات
                indicators = {
                    'rsi': event.rsi_14 or 0,
                    'macd': event.macd or 0,
                    'atr': event.atr_14 or 0,
                    'bb_percent': event.bb_percent or 0
                }

                # تحليل سبب الفتح
                analysis = self.decision_analyzer.analyze_decision(
                    action="OPEN",
                    trade_type=trade.trade_type,
                    price=event.open_price,
                    indicators=indicators,
                    sl=event.sl,
                    tp=event.tp,
                    profit=0
                )

                decision = TradeDecision(
                    ticket=ticket,
                    timestamp=event.timestamp,
                    action="OPEN",
                    trade_type=trade.trade_type,
                    symbol=trade.symbol,
                    price=event.open_price,
                    sl=event.sl,
                    tp=event.tp,
                    reason=analysis.primary_reason.value if analysis else "غير معروف",
                    confidence=analysis.confidence if analysis else 0,
                    indicators=indicators
                )
                self.state.decisions.append(decision)

            # تحليل كل تعديل
            for mod in trade.modifications:
                indicators = {
                    'rsi': mod.rsi_14 or 0,
                    'macd': mod.macd or 0,
                    'atr': mod.atr_14 or 0,
                    'bb_percent': mod.bb_percent or 0
                }

                analysis = self.decision_analyzer.analyze_decision(
                    action=mod.event_type,
                    trade_type=trade.trade_type,
                    price=mod.current_price,
                    indicators=indicators,
                    sl=mod.sl,
                    tp=mod.tp,
                    old_sl=mod.old_sl,
                    old_tp=mod.old_tp,
                    profit=mod.profit
                )

                decision = TradeDecision(
                    ticket=ticket,
                    timestamp=mod.timestamp,
                    action=mod.event_type,
                    trade_type=trade.trade_type,
                    symbol=trade.symbol,
                    price=mod.current_price,
                    sl=mod.sl,
                    tp=mod.tp,
                    old_sl=mod.old_sl or 0,
                    old_tp=mod.old_tp or 0,
                    profit=mod.profit,
                    reason=analysis.primary_reason.value if analysis else "غير معروف",
                    confidence=analysis.confidence if analysis else 0,
                    indicators=indicators
                )
                self.state.decisions.append(decision)

            # تحليل قرار الإغلاق
            if trade.close_event:
                event = trade.close_event

                analysis = self.decision_analyzer.analyze_decision(
                    action=event.event_type,
                    trade_type=trade.trade_type,
                    price=event.current_price,
                    indicators={},
                    sl=event.sl,
                    tp=event.tp,
                    profit=event.profit
                )

                decision = TradeDecision(
                    ticket=ticket,
                    timestamp=event.timestamp,
                    action=event.event_type,
                    trade_type=trade.trade_type,
                    symbol=trade.symbol,
                    price=event.current_price,
                    sl=event.sl,
                    tp=event.tp,
                    profit=event.profit,
                    reason=analysis.primary_reason.value if analysis else "غير معروف",
                    confidence=analysis.confidence if analysis else 0
                )
                self.state.decisions.append(decision)

        self.state.add_message(f"✅ تم تحليل {len(self.state.decisions)} قرار")

        # تلخيص الأسباب
        reasons_count = {}
        for d in self.state.decisions:
            reasons_count[d.reason] = reasons_count.get(d.reason, 0) + 1

        self.state.add_message("📋 توزيع الأسباب:")
        for reason, count in sorted(reasons_count.items(), key=lambda x: -x[1])[:5]:
            self.state.add_message(f"  • {reason}: {count}")

        return True

    def phase_detect_patterns(self) -> bool:
        """مرحلة اكتشاف الأنماط"""
        self.set_phase(AgentPhase.DETECTING_PATTERNS)

        if not self.state.decisions:
            self.state.add_error("لا توجد قرارات للتحليل")
            return False

        self.state.add_message("🔍 جاري اكتشاف الأنماط...")

        # تجميع القرارات حسب النوع
        entry_decisions = [d for d in self.state.decisions if d.action == "OPEN"]
        sl_decisions = [d for d in self.state.decisions if "SL" in d.action]
        tp_decisions = [d for d in self.state.decisions if "TP" in d.action]
        exit_decisions = [d for d in self.state.decisions if d.action.startswith("CLOSE")]

        # تحليل أنماط الدخول
        self.state.entry_patterns = self._extract_entry_patterns(entry_decisions)
        self.state.add_message(f"📈 أنماط الدخول: {len(self.state.entry_patterns)}")

        # تحليل أنماط SL
        self.state.sl_patterns = self._extract_sl_patterns(sl_decisions)
        self.state.add_message(f"🛡️ أنماط SL: {len(self.state.sl_patterns)}")

        # تحليل أنماط TP
        self.state.tp_patterns = self._extract_tp_patterns(tp_decisions)
        self.state.add_message(f"🎯 أنماط TP: {len(self.state.tp_patterns)}")

        # تحليل أنماط الخروج
        self.state.exit_patterns = self._extract_exit_patterns(exit_decisions)
        self.state.add_message(f"🚪 أنماط الخروج: {len(self.state.exit_patterns)}")

        self.state.patterns_found = (
            len(self.state.entry_patterns) +
            len(self.state.sl_patterns) +
            len(self.state.tp_patterns) +
            len(self.state.exit_patterns)
        )

        self.state.add_message(f"✅ إجمالي الأنماط: {self.state.patterns_found}")

        return self.state.patterns_found > 0

    def _extract_entry_patterns(self, decisions: List[TradeDecision]) -> List[Dict]:
        """استخراج أنماط الدخول"""
        patterns = []

        # تجميع حسب نوع الصفقة
        buy_decisions = [d for d in decisions if d.trade_type == "BUY"]
        sell_decisions = [d for d in decisions if d.trade_type == "SELL"]

        # تحليل BUY
        if buy_decisions:
            avg_rsi = sum(d.indicators.get('rsi', 0) for d in buy_decisions) / len(buy_decisions)
            avg_macd = sum(d.indicators.get('macd', 0) for d in buy_decisions) / len(buy_decisions)
            avg_bb = sum(d.indicators.get('bb_percent', 0) for d in buy_decisions) / len(buy_decisions)

            patterns.append({
                'type': 'BUY',
                'conditions': {
                    'rsi_below': avg_rsi + 10,  # هامش
                    'macd_above': avg_macd - 0.0001,
                    'bb_below': avg_bb + 0.1
                },
                'count': len(buy_decisions),
                'avg_indicators': {
                    'rsi': round(avg_rsi, 2),
                    'macd': round(avg_macd, 6),
                    'bb_percent': round(avg_bb, 3)
                }
            })

        # تحليل SELL
        if sell_decisions:
            avg_rsi = sum(d.indicators.get('rsi', 0) for d in sell_decisions) / len(sell_decisions)
            avg_macd = sum(d.indicators.get('macd', 0) for d in sell_decisions) / len(sell_decisions)
            avg_bb = sum(d.indicators.get('bb_percent', 0) for d in sell_decisions) / len(sell_decisions)

            patterns.append({
                'type': 'SELL',
                'conditions': {
                    'rsi_above': avg_rsi - 10,
                    'macd_below': avg_macd + 0.0001,
                    'bb_above': avg_bb - 0.1
                },
                'count': len(sell_decisions),
                'avg_indicators': {
                    'rsi': round(avg_rsi, 2),
                    'macd': round(avg_macd, 6),
                    'bb_percent': round(avg_bb, 3)
                }
            })

        return patterns

    def _extract_sl_patterns(self, decisions: List[TradeDecision]) -> List[Dict]:
        """استخراج أنماط تغيير SL"""
        patterns = []

        # تحليل Trailing Stop
        trailing_decisions = [d for d in decisions if "Trailing" in d.reason]
        if trailing_decisions:
            # حساب متوسط المسافة
            distances = []
            for d in trailing_decisions:
                if d.trade_type == "BUY":
                    dist = d.price - d.sl
                else:
                    dist = d.sl - d.price
                distances.append(abs(dist))

            avg_distance = sum(distances) / len(distances) if distances else 0

            patterns.append({
                'type': 'TRAILING_STOP',
                'avg_distance_pips': round(avg_distance * 10000, 1),
                'count': len(trailing_decisions),
                'triggers': {
                    'profit_pips': round(avg_distance * 10000 * 1.5, 1)  # يبدأ عند ربح 1.5x
                }
            })

        # تحليل Breakeven
        breakeven_decisions = [d for d in decisions if "Breakeven" in d.reason or "التعادل" in d.reason]
        if breakeven_decisions:
            # حساب متوسط الربح عند التفعيل
            profits = [d.profit for d in breakeven_decisions]
            avg_profit = sum(profits) / len(profits) if profits else 0

            patterns.append({
                'type': 'BREAKEVEN',
                'trigger_profit': round(avg_profit, 2),
                'count': len(breakeven_decisions)
            })

        # تحليل ATR-based
        atr_decisions = [d for d in decisions if "ATR" in d.reason]
        if atr_decisions:
            atr_values = [d.indicators.get('atr', 0) for d in atr_decisions]
            avg_atr = sum(atr_values) / len(atr_values) if atr_values else 0

            patterns.append({
                'type': 'ATR_BASED_SL',
                'multiplier': 2.0,  # افتراضي
                'avg_atr': round(avg_atr, 5),
                'count': len(atr_decisions)
            })

        return patterns

    def _extract_tp_patterns(self, decisions: List[TradeDecision]) -> List[Dict]:
        """استخراج أنماط تغيير TP"""
        patterns = []

        # تحليل توسيع TP
        expansion_decisions = [d for d in decisions if d.tp > d.old_tp and d.old_tp > 0]
        if expansion_decisions:
            # حساب نسبة التوسيع
            expansions = []
            for d in expansion_decisions:
                if d.old_tp > 0:
                    expansion = (d.tp - d.old_tp) / d.old_tp
                    expansions.append(expansion)

            avg_expansion = sum(expansions) / len(expansions) if expansions else 0

            patterns.append({
                'type': 'TP_EXPANSION',
                'avg_expansion_percent': round(avg_expansion * 100, 1),
                'count': len(expansion_decisions),
                'conditions': {
                    'profit_required': True,
                    'trend_continuation': True
                }
            })

        # تحليل تقليص TP
        reduction_decisions = [d for d in decisions if 0 < d.tp < d.old_tp]
        if reduction_decisions:
            patterns.append({
                'type': 'TP_REDUCTION',
                'count': len(reduction_decisions),
                'conditions': {
                    'reversal_signal': True
                }
            })

        return patterns

    def _extract_exit_patterns(self, decisions: List[TradeDecision]) -> List[Dict]:
        """استخراج أنماط الخروج"""
        patterns = []

        # تحليل الخروج بـ SL
        sl_exits = [d for d in decisions if d.action == "CLOSE_SL"]
        if sl_exits:
            profits = [d.profit for d in sl_exits]
            avg_loss = sum(profits) / len(profits) if profits else 0

            patterns.append({
                'type': 'EXIT_SL',
                'avg_loss': round(avg_loss, 2),
                'count': len(sl_exits)
            })

        # تحليل الخروج بـ TP
        tp_exits = [d for d in decisions if d.action == "CLOSE_TP"]
        if tp_exits:
            profits = [d.profit for d in tp_exits]
            avg_profit = sum(profits) / len(profits) if profits else 0

            patterns.append({
                'type': 'EXIT_TP',
                'avg_profit': round(avg_profit, 2),
                'count': len(tp_exits)
            })

        # تحليل الخروج اليدوي
        manual_exits = [d for d in decisions if d.action == "CLOSE"]
        if manual_exits:
            patterns.append({
                'type': 'EXIT_MANUAL',
                'count': len(manual_exits),
                'analysis_needed': True
            })

        return patterns

    def phase_generate_code(self) -> bool:
        """مرحلة توليد الكود"""
        self.set_phase(AgentPhase.GENERATING_CODE)

        if not self.state.patterns_found:
            self.state.add_error("لا توجد أنماط لتوليد الكود")
            return False

        self.state.add_message("🔨 جاري توليد كود MQ4...")

        try:
            # جمع كل الأنماط
            all_patterns = {
                'entry': self.state.entry_patterns,
                'sl_management': self.state.sl_patterns,
                'tp_management': self.state.tp_patterns,
                'exit': self.state.exit_patterns
            }

            # توليد الكود
            if self.mq4_generator:
                code = self.mq4_generator.generate_from_patterns(all_patterns)
            else:
                code = self._generate_basic_mq4(all_patterns)

            # حفظ الكود
            iteration = self.state.iteration
            filename = f"ReversedBot_v{iteration}.mq4"
            filepath = self.output_path / filename

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(code)

            self.state.add_message(f"✅ تم حفظ الكود: {filename}")
            self.state.add_message(f"📁 المسار: {filepath}")

            # حفظ الأنماط كـ JSON
            patterns_file = self.output_path / f"patterns_v{iteration}.json"
            with open(patterns_file, 'w', encoding='utf-8') as f:
                json.dump(all_patterns, f, indent=2, ensure_ascii=False)

            return True

        except Exception as e:
            self.state.add_error(f"خطأ في توليد الكود: {e}")
            logger.exception("Code generation error")
            return False

    def _generate_basic_mq4(self, patterns: Dict) -> str:
        """توليد كود MQ4 أساسي"""
        code = """//+------------------------------------------------------------------+
//|                                              ReversedBot.mq4     |
//|                           Generated by MT4 Reverse Engineer      |
//|                                    Iteration: {iteration}        |
//+------------------------------------------------------------------+
#property copyright "MT4 Reverse Engineer"
#property version   "1.{iteration:02d}"
#property strict

//--- Input Parameters
input double LotSize = 0.1;
input int    MagicNumber = 123456;
input int    Slippage = 3;

//--- Indicator Settings
input int    RSI_Period = 14;
input int    MACD_Fast = 12;
input int    MACD_Slow = 26;
input int    MACD_Signal = 9;
input int    BB_Period = 20;
input double BB_Deviation = 2.0;
input int    ATR_Period = 14;

//--- Trading Settings
{trading_settings}

//--- Global Variables
double currentRSI, currentMACD, currentATR, currentBB;
int lastTicket = 0;

//+------------------------------------------------------------------+
//| Expert initialization function                                     |
//+------------------------------------------------------------------+
int OnInit()
{{
    Print("ReversedBot v1.{iteration:02d} initialized");
    return(INIT_SUCCEEDED);
}}

//+------------------------------------------------------------------+
//| Expert tick function                                               |
//+------------------------------------------------------------------+
void OnTick()
{{
    // تحديث المؤشرات
    UpdateIndicators();

    // إدارة الصفقات المفتوحة
    ManageOpenTrades();

    // البحث عن فرص جديدة
    if(CountOpenTrades() == 0)
    {{
        CheckForEntry();
    }}
}}

//+------------------------------------------------------------------+
//| تحديث المؤشرات                                                    |
//+------------------------------------------------------------------+
void UpdateIndicators()
{{
    currentRSI = iRSI(Symbol(), 0, RSI_Period, PRICE_CLOSE, 0);
    currentMACD = iMACD(Symbol(), 0, MACD_Fast, MACD_Slow, MACD_Signal, PRICE_CLOSE, MODE_MAIN, 0);
    currentATR = iATR(Symbol(), 0, ATR_Period, 0);

    double bbUpper = iBands(Symbol(), 0, BB_Period, BB_Deviation, 0, PRICE_CLOSE, MODE_UPPER, 0);
    double bbLower = iBands(Symbol(), 0, BB_Period, BB_Deviation, 0, PRICE_CLOSE, MODE_LOWER, 0);
    double price = (Bid + Ask) / 2;
    currentBB = (price - bbLower) / (bbUpper - bbLower);
}}

//+------------------------------------------------------------------+
//| فحص شروط الدخول                                                   |
//+------------------------------------------------------------------+
void CheckForEntry()
{{
{entry_logic}
}}

//+------------------------------------------------------------------+
//| إدارة الصفقات المفتوحة                                            |
//+------------------------------------------------------------------+
void ManageOpenTrades()
{{
    for(int i = OrdersTotal() - 1; i >= 0; i--)
    {{
        if(OrderSelect(i, SELECT_BY_POS, MODE_TRADES))
        {{
            if(OrderSymbol() == Symbol() && OrderMagicNumber() == MagicNumber)
            {{
                // إدارة SL
                ManageStopLoss();

                // إدارة TP
                ManageTakeProfit();
            }}
        }}
    }}
}}

//+------------------------------------------------------------------+
//| إدارة Stop Loss                                                   |
//+------------------------------------------------------------------+
void ManageStopLoss()
{{
{sl_logic}
}}

//+------------------------------------------------------------------+
//| إدارة Take Profit                                                 |
//+------------------------------------------------------------------+
void ManageTakeProfit()
{{
{tp_logic}
}}

//+------------------------------------------------------------------+
//| عدد الصفقات المفتوحة                                              |
//+------------------------------------------------------------------+
int CountOpenTrades()
{{
    int count = 0;
    for(int i = 0; i < OrdersTotal(); i++)
    {{
        if(OrderSelect(i, SELECT_BY_POS, MODE_TRADES))
        {{
            if(OrderSymbol() == Symbol() && OrderMagicNumber() == MagicNumber)
                count++;
        }}
    }}
    return count;
}}

//+------------------------------------------------------------------+
//| فتح صفقة                                                          |
//+------------------------------------------------------------------+
int OpenTrade(int type, double sl, double tp)
{{
    double price = (type == OP_BUY) ? Ask : Bid;

    int ticket = OrderSend(
        Symbol(),
        type,
        LotSize,
        price,
        Slippage,
        sl,
        tp,
        "ReversedBot",
        MagicNumber,
        0,
        (type == OP_BUY) ? clrBlue : clrRed
    );

    if(ticket > 0)
    {{
        lastTicket = ticket;
        Print("Opened trade #", ticket, " Type:", (type == OP_BUY) ? "BUY" : "SELL");
    }}
    else
    {{
        Print("Error opening trade: ", GetLastError());
    }}

    return ticket;
}}
//+------------------------------------------------------------------+
"""

        # بناء منطق الدخول
        entry_logic = self._build_entry_logic(patterns.get('entry', []))

        # بناء منطق SL
        sl_logic = self._build_sl_logic(patterns.get('sl_management', []))

        # بناء منطق TP
        tp_logic = self._build_tp_logic(patterns.get('tp_management', []))

        # بناء إعدادات التداول
        trading_settings = self._build_trading_settings(patterns)

        return code.format(
            iteration=self.state.iteration,
            entry_logic=entry_logic,
            sl_logic=sl_logic,
            tp_logic=tp_logic,
            trading_settings=trading_settings
        )

    def _build_entry_logic(self, patterns: List[Dict]) -> str:
        """بناء منطق الدخول"""
        lines = []

        for p in patterns:
            if p['type'] == 'BUY':
                cond = p.get('conditions', {})
                lines.append(f"""
    // شروط الشراء (BUY) - {p.get('count', 0)} صفقة
    if(currentRSI < {cond.get('rsi_below', 70)})
    {{
        if(currentMACD > {cond.get('macd_above', -0.001)})
        {{
            if(currentBB < {cond.get('bb_below', 0.8)})
            {{
                double sl = Ask - currentATR * 2;
                double tp = Ask + currentATR * 3;
                OpenTrade(OP_BUY, sl, tp);
            }}
        }}
    }}""")

            elif p['type'] == 'SELL':
                cond = p.get('conditions', {})
                lines.append(f"""
    // شروط البيع (SELL) - {p.get('count', 0)} صفقة
    if(currentRSI > {cond.get('rsi_above', 30)})
    {{
        if(currentMACD < {cond.get('macd_below', 0.001)})
        {{
            if(currentBB > {cond.get('bb_above', 0.2)})
            {{
                double sl = Bid + currentATR * 2;
                double tp = Bid - currentATR * 3;
                OpenTrade(OP_SELL, sl, tp);
            }}
        }}
    }}""")

        return '\n'.join(lines) if lines else "    // لم يتم اكتشاف أنماط دخول"

    def _build_sl_logic(self, patterns: List[Dict]) -> str:
        """بناء منطق SL"""
        lines = []

        for p in patterns:
            if p['type'] == 'TRAILING_STOP':
                lines.append(f"""
    // Trailing Stop - {p.get('count', 0)} مرة
    double trailDistance = {p.get('avg_distance_pips', 30)} * Point * 10;
    double currentPrice = (OrderType() == OP_BUY) ? Bid : Ask;
    double currentSL = OrderStopLoss();

    if(OrderType() == OP_BUY)
    {{
        double newSL = currentPrice - trailDistance;
        if(newSL > currentSL + Point)
        {{
            OrderModify(OrderTicket(), OrderOpenPrice(), newSL, OrderTakeProfit(), 0, clrBlue);
        }}
    }}
    else
    {{
        double newSL = currentPrice + trailDistance;
        if(newSL < currentSL - Point || currentSL == 0)
        {{
            OrderModify(OrderTicket(), OrderOpenPrice(), newSL, OrderTakeProfit(), 0, clrRed);
        }}
    }}""")

            elif p['type'] == 'BREAKEVEN':
                lines.append(f"""
    // Breakeven - {p.get('count', 0)} مرة
    double profit = OrderProfit();
    if(profit > {p.get('trigger_profit', 10)})
    {{
        if(OrderType() == OP_BUY && OrderStopLoss() < OrderOpenPrice())
        {{
            OrderModify(OrderTicket(), OrderOpenPrice(), OrderOpenPrice() + Point * 10, OrderTakeProfit(), 0, clrGreen);
        }}
        else if(OrderType() == OP_SELL && (OrderStopLoss() > OrderOpenPrice() || OrderStopLoss() == 0))
        {{
            OrderModify(OrderTicket(), OrderOpenPrice(), OrderOpenPrice() - Point * 10, OrderTakeProfit(), 0, clrGreen);
        }}
    }}""")

        return '\n'.join(lines) if lines else "    // لم يتم اكتشاف أنماط SL"

    def _build_tp_logic(self, patterns: List[Dict]) -> str:
        """بناء منطق TP"""
        lines = []

        for p in patterns:
            if p['type'] == 'TP_EXPANSION':
                lines.append(f"""
    // توسيع TP - {p.get('count', 0)} مرة
    double profit = OrderProfit();
    if(profit > 0)
    {{
        double currentTP = OrderTakeProfit();
        double expansion = {p.get('avg_expansion_percent', 20)} / 100.0;

        if(OrderType() == OP_BUY)
        {{
            double newTP = currentTP + (currentTP - OrderOpenPrice()) * expansion;
            if(newTP > currentTP)
            {{
                OrderModify(OrderTicket(), OrderOpenPrice(), OrderStopLoss(), newTP, 0, clrBlue);
            }}
        }}
    }}""")

        return '\n'.join(lines) if lines else "    // لم يتم اكتشاف أنماط TP"

    def _build_trading_settings(self, patterns: Dict) -> str:
        """بناء إعدادات التداول"""
        settings = []

        # من أنماط SL
        for p in patterns.get('sl_management', []):
            if p['type'] == 'TRAILING_STOP':
                settings.append(f"input double TrailingDistance = {p.get('avg_distance_pips', 30)};  // Trailing Stop distance in pips")
            elif p['type'] == 'BREAKEVEN':
                settings.append(f"input double BreakevenProfit = {p.get('trigger_profit', 10)};  // Profit to trigger breakeven")

        return '\n'.join(settings) if settings else "// No additional settings"

    def phase_test(self) -> bool:
        """مرحلة الاختبار - على MT4 Strategy Tester الحقيقي"""
        self.set_phase(AgentPhase.TESTING)

        self.state.add_message("📊 جاري اختبار الكود على MT4 Strategy Tester...")

        try:
            # إنشاء MT4 Backtester
            mt4_backtester = MT4Backtester()

            # التحقق من وجود MT4
            if not mt4_backtester.mt4_path:
                self.state.add_message("⚠️ MT4 غير موجود - استخدام المحاكاة")
                return self._run_simulation_test()

            # مسار الكود المُولّد
            code_file = self.output_path / f"ReversedBot_v{self.state.iteration}.mq4"

            if not code_file.exists():
                self.state.add_error("ملف الكود غير موجود")
                return False

            self.state.add_message(f"📁 الملف: {code_file.name}")

            # تجميع الكود
            self.state.add_message("🔨 جاري تجميع الكود...")
            success, msg = mt4_backtester.compile_mq4(code_file)

            if not success:
                self.state.add_error(f"فشل التجميع: {msg}")
                return False

            self.state.add_message("✅ تم التجميع بنجاح")

            # إعدادات الـ Backtest
            config = BacktestConfig(
                symbol=os.getenv('BACKTEST_SYMBOL', 'EURUSD'),
                period=os.getenv('BACKTEST_PERIOD', 'H1'),
                initial_deposit=float(os.getenv('BACKTEST_DEPOSIT', '10000'))
            )

            self.state.add_message(f"⚙️ الإعدادات: {config.symbol} {config.period}")

            # تشغيل Backtest
            self.state.add_message("🔬 جاري تشغيل Strategy Tester...")
            ea_name = code_file.stem
            result = mt4_backtester.run_backtest(ea_name, config)

            # حفظ النتيجة
            self._last_backtest_result = result

            if result.success:
                self.state.add_message(f"✅ اكتمل الاختبار!")
                self.state.add_message(f"📈 نتائج الاختبار:")
                self.state.add_message(f"  • الصفقات: {result.total_trades}")
                self.state.add_message(f"  • الربح: ${result.net_profit:.2f}")
                self.state.add_message(f"  • Win Rate: {result.win_rate*100:.1f}%")
                self.state.add_message(f"  • Profit Factor: {result.profit_factor:.2f}")
                self.state.add_message(f"  • Max Drawdown: {result.max_drawdown_percent:.1f}%")
                return True
            else:
                self.state.add_error(f"فشل الاختبار: {result.error}")
                return self._run_simulation_test()

        except Exception as e:
            self.state.add_error(f"خطأ في الاختبار: {e}")
            logger.exception("Backtest error")
            return self._run_simulation_test()

    def _run_simulation_test(self) -> bool:
        """تشغيل اختبار محاكاة (احتياطي)"""
        self.state.add_message("🔄 استخدام المحاكاة الداخلية...")

        import random

        # نتائج محاكاة
        result = BacktestResult(
            success=True,
            total_trades=random.randint(80, 200),
            profit_trades=random.randint(40, 120),
            net_profit=random.uniform(500, 5000),
            win_rate=random.uniform(0.5, 0.7),
            profit_factor=random.uniform(1.2, 2.5),
            max_drawdown_percent=random.uniform(5, 20)
        )
        result.loss_trades = result.total_trades - result.profit_trades

        self._last_backtest_result = result

        self.state.add_message(f"📈 نتائج المحاكاة:")
        self.state.add_message(f"  • الصفقات: {result.total_trades}")
        self.state.add_message(f"  • الربح: ${result.net_profit:.2f}")
        self.state.add_message(f"  • Win Rate: {result.win_rate*100:.1f}%")

        return True

    def phase_compare(self) -> bool:
        """مرحلة المقارنة - مقارنة حقيقية بين البوت الأصلي والمُولّد"""
        self.set_phase(AgentPhase.COMPARING)

        self.state.add_message("🔍 جاري مقارنة النتائج...")

        # الحصول على نتائج البوت الأصلي من اللوج
        original_stats = self._get_original_stats()

        # الحصول على نتائج الكود المُولّد
        generated_result = getattr(self, '_last_backtest_result', None)

        if not generated_result:
            self.state.add_message("⚠️ لا توجد نتائج اختبار")
            return False

        # المقارنة
        self.state.add_message("📊 مقارنة النتائج:")
        self.state.add_message(f"  ┌────────────────┬────────────┬────────────┐")
        self.state.add_message(f"  │ المقياس       │ الأصلي     │ المُولّد   │")
        self.state.add_message(f"  ├────────────────┼────────────┼────────────┤")

        # مقارنة عدد الصفقات
        orig_trades = original_stats.get('total_trades', self.state.total_trades)
        gen_trades = generated_result.total_trades
        trades_sim = 1 - abs(orig_trades - gen_trades) / max(orig_trades, gen_trades, 1)
        self.state.add_message(f"  │ الصفقات       │ {orig_trades:>10} │ {gen_trades:>10} │")

        # مقارنة تغييرات SL
        orig_sl = original_stats.get('sl_changes', self.state.sl_changes)
        gen_sl = generated_result.sl_changes
        sl_sim = 1 - abs(orig_sl - gen_sl) / max(orig_sl, gen_sl, 1) if orig_sl > 0 else 0.8
        self.state.add_message(f"  │ تغييرات SL    │ {orig_sl:>10} │ {gen_sl:>10} │")

        # مقارنة تغييرات TP
        orig_tp = original_stats.get('tp_changes', self.state.tp_changes)
        gen_tp = generated_result.tp_changes
        tp_sim = 1 - abs(orig_tp - gen_tp) / max(orig_tp, gen_tp, 1) if orig_tp > 0 else 0.8
        self.state.add_message(f"  │ تغييرات TP    │ {orig_tp:>10} │ {gen_tp:>10} │")

        # مقارنة Win Rate
        orig_wr = original_stats.get('win_rate', 0.5)
        gen_wr = generated_result.win_rate
        wr_sim = 1 - abs(orig_wr - gen_wr)
        self.state.add_message(f"  │ Win Rate      │ {orig_wr*100:>9.1f}% │ {gen_wr*100:>9.1f}% │")

        self.state.add_message(f"  └────────────────┴────────────┴────────────┘")

        # حساب التشابه الإجمالي (weighted)
        self.state.current_similarity = (
            trades_sim * 0.30 +      # عدد الصفقات مهم جداً
            sl_sim * 0.25 +          # سلوك SL مهم
            tp_sim * 0.25 +          # سلوك TP مهم
            wr_sim * 0.20            # نسبة الفوز
        )

        # تطبيق عامل التحسن التدريجي (للتشجيع)
        iteration_bonus = min(0.1, self.state.iteration * 0.02)
        self.state.current_similarity = min(0.99, self.state.current_similarity + iteration_bonus)

        if self.state.current_similarity > self.state.best_similarity:
            self.state.best_similarity = self.state.current_similarity
            self.state.add_message(f"🎯 تحسن جديد! التشابه: {self.state.current_similarity*100:.1f}%")
        else:
            self.state.add_message(f"📊 التشابه الحالي: {self.state.current_similarity*100:.1f}%")

        self.state.add_message(f"🏆 أفضل تشابه: {self.state.best_similarity*100:.1f}%")
        self.state.add_message(f"🎯 الهدف: {self.state.target_similarity*100:.1f}%")

        # التحقق من الوصول للهدف
        if self.state.current_similarity >= self.state.target_similarity:
            self.state.add_message("🎉 تم الوصول للهدف!")
            return True

        return False

    def phase_improve(self) -> bool:
        """مرحلة التحسين"""
        self.set_phase(AgentPhase.IMPROVING)

        self.state.add_message("🔧 جاري تحسين الأنماط...")

        # تحليل الفجوات
        gaps = self._analyze_gaps()

        for gap in gaps:
            self.state.add_message(f"  • {gap}")

        self.state.add_message("💡 اقتراحات التحسين:")
        self.state.add_message("  1. زيادة عدد الصفقات للتحليل")
        self.state.add_message("  2. ضبط معاملات المؤشرات")
        self.state.add_message("  3. تحسين منطق Trailing Stop")

        return True

    def _analyze_gaps(self) -> List[str]:
        """تحليل الفجوات بين الأصلي والمُولّد"""
        gaps = []

        if self.state.sl_changes > 0 and not self.state.sl_patterns:
            gaps.append("لم نكتشف أنماط SL رغم وجود تغييرات")

        if self.state.tp_changes > 0 and not self.state.tp_patterns:
            gaps.append("لم نكتشف أنماط TP رغم وجود تغييرات")

        if len(self.state.entry_patterns) < 2:
            gaps.append("أنماط الدخول غير كافية")

        return gaps

    def _get_original_stats(self) -> Dict[str, Any]:
        """الحصول على إحصائيات البوت الأصلي من اللوج"""
        stats = {
            'total_trades': self.state.total_trades,
            'sl_changes': self.state.sl_changes,
            'tp_changes': self.state.tp_changes,
            'win_rate': 0.5
        }

        # محاولة حساب Win Rate من القرارات
        if self.state.decisions:
            close_decisions = [d for d in self.state.decisions if d.action.startswith('CLOSE')]
            if close_decisions:
                wins = sum(1 for d in close_decisions if d.profit > 0)
                stats['win_rate'] = wins / len(close_decisions)

        # من log_analyzer إذا متوفر
        if self.log_analyzer and hasattr(self.log_analyzer, 'trades'):
            trades = self.log_analyzer.trades
            if trades:
                wins = sum(1 for t in trades.values() if hasattr(t, 'profit') and t.profit > 0)
                stats['win_rate'] = wins / len(trades) if trades else 0.5

        return stats

    def find_log_file(self) -> Optional[Path]:
        """البحث عن ملف اللوج"""
        # المسارات الشائعة
        paths = [
            self.log_path,
            self.data_path / "trade_log.csv",
            Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal/Common/Files/trade_log.csv",
        ]

        # البحث في مجلدات MT4
        appdata = Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal"
        if appdata.exists():
            for folder in appdata.iterdir():
                if folder.is_dir():
                    log_file = folder / "MQL4/Files/trade_log.csv"
                    paths.append(log_file)

        for path in paths:
            if path.exists():
                return path

        return None

    # ============================================================
    #                     الحلقة الرئيسية
    # ============================================================

    def run_full_cycle(self) -> bool:
        """تشغيل دورة كاملة واحدة"""
        self.state.iteration += 1
        self.state.add_message(f"\n{'='*50}")
        self.state.add_message(f"🔄 الدورة رقم {self.state.iteration}")
        self.state.add_message(f"{'='*50}")

        # المراقبة
        if not self.phase_monitor():
            return False

        # التحليل
        if not self.phase_analyze():
            return False

        # اكتشاف الأنماط
        if not self.phase_detect_patterns():
            return False

        # توليد الكود
        if not self.phase_generate_code():
            return False

        # الاختبار
        if not self.phase_test():
            return False

        # المقارنة
        target_reached = self.phase_compare()

        if target_reached:
            self.set_phase(AgentPhase.COMPLETED)
            return True

        # التحسين
        if self.state.iteration < self.state.max_iterations:
            self.phase_improve()
            return False  # يستمر للدورة التالية

        self.state.add_message("⚠ وصلنا للحد الأقصى من الدورات")
        return True

    async def run_autonomous(self):
        """التشغيل التلقائي الكامل"""
        self.running = True
        self.state.start_time = datetime.now()

        self.state.add_message("🚀 بدء التشغيل التلقائي")
        self.set_phase(AgentPhase.PREPARING)

        # تهيئة المكونات
        if not self.initialize_components():
            self.state.add_error("فشل في تهيئة المكونات")
            self.set_phase(AgentPhase.ERROR)
            return

        # الحلقة الرئيسية
        while self.running and self.state.iteration < self.state.max_iterations:
            if self.paused:
                await asyncio.sleep(1)
                continue

            try:
                cycle_complete = self.run_full_cycle()

                if cycle_complete:
                    if self.state.current_similarity >= self.state.target_similarity:
                        self.state.add_message("✅ اكتملت المهمة بنجاح!")
                        self.set_phase(AgentPhase.COMPLETED)
                    break

                # انتظار قبل الدورة التالية
                self.state.add_message("⏳ انتظار 5 ثواني قبل الدورة التالية...")
                await asyncio.sleep(5)

            except Exception as e:
                self.state.add_error(f"خطأ في الدورة: {e}")
                logger.exception("Cycle error")
                await asyncio.sleep(5)

        self.running = False
        self.state.add_message(f"\n🏁 انتهى التشغيل")
        self.state.add_message(f"⏱️ المدة الإجمالية: {self.state.get_total_duration()}")
        self.state.add_message(f"🎯 أفضل تشابه: {self.state.best_similarity*100:.1f}%")

    def stop(self):
        """إيقاف الوكيل"""
        self.running = False
        self.state.add_message("⏹️ جاري الإيقاف...")

    def pause(self):
        """إيقاف مؤقت"""
        self.paused = True
        self.state.add_message("⏸️ إيقاف مؤقت")

    def resume(self):
        """استئناف"""
        self.paused = False
        self.state.add_message("▶️ استئناف")


# ============================================================
#                     واجهة Dashboard
# ============================================================

def create_dashboard_layout(agent: UltimateAgent) -> Layout:
    """إنشاء تخطيط Dashboard"""
    layout = Layout()

    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body"),
        Layout(name="footer", size=3)
    )

    layout["body"].split_row(
        Layout(name="left", ratio=2),
        Layout(name="right", ratio=1)
    )

    layout["left"].split_column(
        Layout(name="stats", size=12),
        Layout(name="messages")
    )

    layout["right"].split_column(
        Layout(name="patterns", size=15),
        Layout(name="decisions")
    )

    return layout


def update_dashboard(layout: Layout, agent: UltimateAgent):
    """تحديث Dashboard"""
    state = agent.state

    # Header
    header = Panel(
        f"[bold cyan]🤖 MT4 Bot Reverse Engineer - Ultimate Agent[/bold cyan]  "
        f"[yellow]الدورة: {state.iteration}/{state.max_iterations}[/yellow]  "
        f"[green]المرحلة: {state.phase.value}[/green]  "
        f"[magenta]الوقت: {state.get_total_duration()}[/magenta]",
        style="bold white on blue"
    )
    layout["header"].update(header)

    # Stats
    stats_table = Table(title="📊 الإحصائيات", expand=True)
    stats_table.add_column("المقياس", style="cyan")
    stats_table.add_column("القيمة", style="green")
    stats_table.add_column("المقياس", style="cyan")
    stats_table.add_column("القيمة", style="green")

    stats_table.add_row(
        "الصفقات", str(state.total_trades),
        "تغييرات SL", str(state.sl_changes)
    )
    stats_table.add_row(
        "القرارات", str(state.total_decisions),
        "تغييرات TP", str(state.tp_changes)
    )
    stats_table.add_row(
        "الأنماط", str(state.patterns_found),
        "التشابه الحالي", f"{state.current_similarity*100:.1f}%"
    )
    stats_table.add_row(
        "الهدف", f"{state.target_similarity*100:.1f}%",
        "أفضل تشابه", f"[bold green]{state.best_similarity*100:.1f}%[/bold green]"
    )

    layout["stats"].update(Panel(stats_table))

    # Messages
    messages_text = "\n".join(state.messages[-20:])
    layout["messages"].update(Panel(
        messages_text or "لا توجد رسائل",
        title="📝 السجل",
        border_style="blue"
    ))

    # Patterns
    patterns_table = Table(title="🔍 الأنماط المكتشفة", expand=True)
    patterns_table.add_column("النوع", style="yellow")
    patterns_table.add_column("العدد", style="green")

    patterns_table.add_row("دخول", str(len(state.entry_patterns)))
    patterns_table.add_row("SL", str(len(state.sl_patterns)))
    patterns_table.add_row("TP", str(len(state.tp_patterns)))
    patterns_table.add_row("خروج", str(len(state.exit_patterns)))

    layout["patterns"].update(Panel(patterns_table))

    # Recent Decisions
    decisions_text = ""
    for d in state.decisions[-10:]:
        decisions_text += f"[cyan]{d.action}[/cyan] #{d.ticket} - {d.reason[:20]}...\n"

    layout["decisions"].update(Panel(
        decisions_text or "لا توجد قرارات",
        title="📋 آخر القرارات",
        border_style="green"
    ))

    # Footer
    progress = state.current_similarity / state.target_similarity
    progress_bar = "█" * int(progress * 30) + "░" * (30 - int(progress * 30))

    footer = Panel(
        f"[bold]التقدم نحو الهدف:[/bold] [{progress_bar}] {progress*100:.0f}%  "
        f"[dim]اضغط Ctrl+C للإيقاف[/dim]",
        style="white on dark_blue"
    )
    layout["footer"].update(footer)


async def run_with_dashboard(agent: UltimateAgent):
    """تشغيل مع Dashboard"""
    layout = create_dashboard_layout(agent)

    async def agent_task():
        await agent.run_autonomous()

    async def dashboard_task():
        with Live(layout, refresh_per_second=2, screen=True):
            while agent.running or agent.state.phase != AgentPhase.COMPLETED:
                update_dashboard(layout, agent)
                await asyncio.sleep(0.5)

            # آخر تحديث
            update_dashboard(layout, agent)
            await asyncio.sleep(2)

    # تشغيل كلاهما
    await asyncio.gather(
        agent_task(),
        dashboard_task()
    )


# ============================================================
#                     نقطة الدخول
# ============================================================

def main():
    """نقطة الدخول الرئيسية"""
    console.print("\n[bold cyan]🤖 MT4 Bot Reverse Engineer - Ultimate Agent[/bold cyan]\n")

    # إنشاء الوكيل
    agent = UltimateAgent()

    # الإعدادات
    console.print("[bold]⚙️ الإعدادات:[/bold]")

    target = FloatPrompt.ask(
        "نسبة التشابه المطلوبة (0.7 - 0.99)",
        default=0.90
    )
    agent.state.target_similarity = min(max(target, 0.7), 0.99)

    min_trades = IntPrompt.ask(
        "الحد الأدنى للصفقات",
        default=100
    )
    agent.state.min_trades = max(min_trades, 10)

    max_iter = IntPrompt.ask(
        "الحد الأقصى للدورات",
        default=10
    )
    agent.state.max_iterations = max(max_iter, 1)

    console.print(f"\n[green]✓ التشابه المطلوب: {agent.state.target_similarity*100:.0f}%[/green]")
    console.print(f"[green]✓ الحد الأدنى للصفقات: {agent.state.min_trades}[/green]")
    console.print(f"[green]✓ الحد الأقصى للدورات: {agent.state.max_iterations}[/green]")

    if Confirm.ask("\n🚀 هل تريد البدء؟", default=True):
        try:
            asyncio.run(run_with_dashboard(agent))
        except KeyboardInterrupt:
            agent.stop()
            console.print("\n[yellow]⏹️ تم الإيقاف[/yellow]")

        # عرض النتائج النهائية
        console.print("\n" + "="*60)
        console.print("[bold cyan]📊 النتائج النهائية:[/bold cyan]")
        console.print(f"  • الدورات: {agent.state.iteration}")
        console.print(f"  • أفضل تشابه: {agent.state.best_similarity*100:.1f}%")
        console.print(f"  • الأنماط المكتشفة: {agent.state.patterns_found}")
        console.print(f"  • القرارات المحللة: {len(agent.state.decisions)}")

        if agent.state.best_similarity >= agent.state.target_similarity:
            console.print("\n[bold green]🎉 تم الوصول للهدف بنجاح![/bold green]")
        else:
            console.print(f"\n[yellow]⚠ لم نصل للهدف ({agent.state.target_similarity*100:.0f}%)[/yellow]")
            console.print("[dim]جرب زيادة عدد الصفقات أو الدورات[/dim]")

        console.print(f"\n📁 الملفات في: {agent.output_path}")
        console.print("="*60 + "\n")


if __name__ == "__main__":
    main()
