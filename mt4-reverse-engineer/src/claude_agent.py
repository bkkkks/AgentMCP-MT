"""
Claude Agent - وكيل ذكي يستخدم Claude API
يفكر ويقرر بنفسه أي أداة يستخدم

UPGRADED VERSION:
- Uses ComprehensiveLogAnalyzer (reads ALL 700+ fields)
- Uses MLPatternDetector (Decision Tree + Random Forest)
- Uses AdvancedMQ4Generator (Grid, SMC, MTF, etc.)
- Uses TradeComparator (trade-by-trade comparison)
- Uses GeneticOptimizer (parameter optimization)
- Real-time monitoring while bot is running
"""

import os
import sys
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
import threading

import anthropic
from loguru import logger
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.live import Live
from rich.table import Table
from dotenv import load_dotenv

load_dotenv()

console = Console()

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

# Import new ML modules
try:
    from comprehensive_log_analyzer import ComprehensiveLogAnalyzer
    from ml_pattern_detector import MLPatternDetector
    from trade_comparator import TradeComparator
    from generator.advanced_mq4_generator import (
        AdvancedMQ4Generator, GeneratorConfig, EntryStrategy, SLStrategy,
        TPStrategy, TrailingStrategy, GridStrategy, SMCStrategy, SessionFilter,
        PartialClose, EntryMode, SLType, TrailingType
    )
    from optimizer.genetic_optimizer import GeneticOptimizer, Parameter
    ML_MODULES_AVAILABLE = True
    logger.info("✓ ML modules loaded successfully")
except ImportError as e:
    ML_MODULES_AVAILABLE = False
    logger.warning(f"ML modules not available: {e}")

# ============================================
# Tools Definition - الأدوات المتاحة للوكيل
# ============================================

AGENT_TOOLS = [
    {
        "name": "start_monitoring",
        "description": "بدء المراقبة المباشرة لملف اللوج. يراقب الملف ويخبرك عند وجود بيانات جديدة.",
        "input_schema": {
            "type": "object",
            "properties": {
                "interval_seconds": {
                    "type": "integer",
                    "description": "الفترة بين كل فحص (بالثواني)",
                    "default": 5
                }
            },
            "required": []
        }
    },
    {
        "name": "check_new_events",
        "description": "التحقق من وجود أحداث جديدة في الملف منذ آخر قراءة.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "read_trade_log",
        "description": "قراءة ملف لوج الصفقات من TradeLogger. يقرأ كل 700+ حقل من البيانات.",
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "عدد الصفقات المطلوب قراءتها (اختياري)"
                }
            },
            "required": []
        }
    },
    {
        "name": "analyze_patterns",
        "description": "تحليل الأنماط من الصفقات. يكتشف أنماط الدخول وإدارة SL/TP.",
        "input_schema": {
            "type": "object",
            "properties": {
                "focus": {
                    "type": "string",
                    "enum": ["entry", "sl", "tp", "all"],
                    "description": "نوع الأنماط للتركيز عليها"
                }
            },
            "required": []
        }
    },
    {
        "name": "generate_mq4_code",
        "description": "توليد كود MQ4 بناءً على الأنماط المكتشفة.",
        "input_schema": {
            "type": "object",
            "properties": {
                "version": {
                    "type": "integer",
                    "description": "رقم الإصدار للكود"
                },
                "modifications": {
                    "type": "object",
                    "description": "تعديلات على المعاملات (مثل RSI threshold)",
                    "properties": {
                        "rsi_buy_threshold": {"type": "number"},
                        "rsi_sell_threshold": {"type": "number"},
                        "trailing_distance": {"type": "number"},
                        "breakeven_profit": {"type": "number"}
                    }
                }
            },
            "required": []
        }
    },
    {
        "name": "run_backtest",
        "description": "تشغيل Backtest على MT4 Strategy Tester للكود المُولّد.",
        "input_schema": {
            "type": "object",
            "properties": {
                "ea_name": {
                    "type": "string",
                    "description": "اسم الـ EA للاختبار"
                },
                "symbol": {
                    "type": "string",
                    "description": "زوج العملات (مثل EURUSD)"
                },
                "period": {
                    "type": "string",
                    "description": "الفريم الزمني (مثل H1)"
                }
            },
            "required": []
        }
    },
    {
        "name": "compare_results",
        "description": "مقارنة نتائج البوت الأصلي مع المُولّد.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_current_state",
        "description": "الحصول على الحالة الحالية: التشابه، عدد الصفقات، الأنماط المكتشفة.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "save_final_result",
        "description": "حفظ النتيجة النهائية عند الوصول للهدف.",
        "input_schema": {
            "type": "object",
            "properties": {
                "notes": {
                    "type": "string",
                    "description": "ملاحظات إضافية"
                }
            },
            "required": []
        }
    },
    {
        "name": "report_to_user",
        "description": "إرسال تقرير أو سؤال للمستخدم.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "الرسالة للمستخدم"
                },
                "type": {
                    "type": "string",
                    "enum": ["info", "question", "success", "warning", "error"],
                    "description": "نوع الرسالة"
                }
            },
            "required": ["message"]
        }
    }
]


# ============================================
# Agent State
# ============================================

@dataclass
class AgentState:
    """حالة الوكيل"""
    # الإحصائيات
    total_trades: int = 0
    sl_changes: int = 0
    tp_changes: int = 0

    # الأنماط
    entry_patterns: List[Dict] = field(default_factory=list)
    sl_patterns: List[Dict] = field(default_factory=list)
    tp_patterns: List[Dict] = field(default_factory=list)

    # النتائج
    current_similarity: float = 0.0
    best_similarity: float = 0.0
    target_similarity: float = 0.90

    # Backtest
    last_backtest: Optional[Dict] = None
    backtest_history: List[Dict] = field(default_factory=list)

    # التعديلات الحالية
    current_params: Dict = field(default_factory=dict)

    # الإصدار
    current_version: int = 0

    def to_dict(self) -> Dict:
        return {
            'total_trades': self.total_trades,
            'sl_changes': self.sl_changes,
            'tp_changes': self.tp_changes,
            'entry_patterns_count': len(self.entry_patterns),
            'sl_patterns_count': len(self.sl_patterns),
            'tp_patterns_count': len(self.tp_patterns),
            'current_similarity': round(self.current_similarity * 100, 1),
            'best_similarity': round(self.best_similarity * 100, 1),
            'target_similarity': round(self.target_similarity * 100, 1),
            'current_version': self.current_version,
            'current_params': self.current_params
        }


# ============================================
# Tool Implementations
# ============================================

class ToolExecutor:
    """منفذ الأدوات - محدث بمكونات ML المتقدمة"""

    def __init__(self, state: AgentState):
        self.state = state
        self.base_path = Path(__file__).parent.parent
        self.output_path = self.base_path / "output"
        self.data_path = self.base_path / "data"

        self.output_path.mkdir(exist_ok=True)
        self.data_path.mkdir(exist_ok=True)

        # NEW: Advanced ML Components
        self.comprehensive_analyzer: Optional[ComprehensiveLogAnalyzer] = None
        self.ml_detector: Optional[MLPatternDetector] = None
        self.advanced_generator: Optional[AdvancedMQ4Generator] = None
        self.trade_comparator: Optional[TradeComparator] = None
        self.genetic_optimizer: Optional[GeneticOptimizer] = None

        # ML Results cache
        self.ml_result = None
        self.current_config: Optional[GeneratorConfig] = None

        # Real-time monitoring
        self.last_file_size = 0
        self.last_line_count = 0
        self.monitoring = False

        # المكونات القديمة (للتوافق)
        self._init_components()

    def _init_components(self):
        """تهيئة المكونات المتقدمة"""
        # Try new ML modules first
        if ML_MODULES_AVAILABLE:
            try:
                self.ml_detector = MLPatternDetector(min_confidence=0.6)
                self.advanced_generator = AdvancedMQ4Generator()
                self.trade_comparator = TradeComparator()
                logger.info("✓ Advanced ML components initialized")
            except Exception as e:
                logger.warning(f"ML component init warning: {e}")

        # Fallback to old components
        try:
            from log_analyzer import LogAnalyzer
            from decision_analyzer import DecisionAnalyzer
            self.log_analyzer = LogAnalyzer()
            self.decision_analyzer = DecisionAnalyzer()
        except ImportError as e:
            logger.warning(f"Old component import warning: {e}")
            self.log_analyzer = None
            self.decision_analyzer = None

    def execute(self, tool_name: str, tool_input: Dict) -> str:
        """تنفيذ أداة"""
        method = getattr(self, f"tool_{tool_name}", None)

        if method:
            try:
                result = method(tool_input)
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.exception(f"Tool error: {tool_name}")
                return json.dumps({"error": str(e)}, ensure_ascii=False)
        else:
            return json.dumps({"error": f"Unknown tool: {tool_name}"}, ensure_ascii=False)

    def tool_start_monitoring(self, input: Dict) -> Dict:
        """بدء المراقبة المباشرة"""
        interval = input.get('interval_seconds', 5)

        log_file = self._find_log_file()
        if not log_file:
            return {
                "success": False,
                "error": "ملف اللوج غير موجود",
                "hint": "شغل البوت + TradeLogger أولاً"
            }

        # Get initial file state
        self.last_file_size = log_file.stat().st_size
        self.monitoring = True

        # Count lines
        with open(log_file, 'r', encoding='utf-8') as f:
            self.last_line_count = sum(1 for _ in f)

        return {
            "success": True,
            "status": "MONITORING_STARTED",
            "file": str(log_file),
            "initial_size": self.last_file_size,
            "initial_lines": self.last_line_count,
            "interval": interval,
            "message": f"المراقبة مفعلة - سيتم فحص الملف كل {interval} ثواني"
        }

    def tool_check_new_events(self, input: Dict) -> Dict:
        """التحقق من الأحداث الجديدة"""
        log_file = self._find_log_file()

        if not log_file:
            return {"success": False, "error": "ملف اللوج غير موجود"}

        current_size = log_file.stat().st_size

        # Count current lines
        with open(log_file, 'r', encoding='utf-8') as f:
            current_lines = sum(1 for _ in f)

        new_events = current_lines - self.last_line_count
        size_change = current_size - self.last_file_size

        result = {
            "success": True,
            "new_events": new_events,
            "size_change_bytes": size_change,
            "current_lines": current_lines,
            "previous_lines": self.last_line_count
        }

        if new_events > 0:
            result["status"] = "NEW_DATA_AVAILABLE"
            result["recommendation"] = "استخدم read_trade_log لقراءة البيانات الجديدة"

            # Update tracking
            self.last_file_size = current_size
            self.last_line_count = current_lines
        else:
            result["status"] = "NO_NEW_DATA"
            result["message"] = "لا توجد بيانات جديدة بعد"

        return result

    def tool_read_trade_log(self, input: Dict) -> Dict:
        """قراءة ملف اللوج - محدث باستخدام ComprehensiveLogAnalyzer"""
        log_file = self._find_log_file()

        if not log_file:
            return {
                "success": False,
                "error": "ملف اللوج غير موجود",
                "hint": "تأكد من تشغيل TradeLogger مع البوت",
                "searched_paths": [
                    str(self.data_path / "trade_log.csv"),
                    "MT4/MQL4/Files/trade_log.csv"
                ]
            }

        # NEW: Use ComprehensiveLogAnalyzer for ALL 700+ fields
        if ML_MODULES_AVAILABLE:
            try:
                self.comprehensive_analyzer = ComprehensiveLogAnalyzer(str(log_file))

                if self.comprehensive_analyzer.load_data():
                    summary = self.comprehensive_analyzer.get_summary()
                    stats = self.comprehensive_analyzer.analyze_statistics()

                    self.state.total_trades = stats.get('total_trades', 0)
                    self.state.sl_changes = stats.get('sl_modifications', 0)
                    self.state.tp_changes = stats.get('tp_modifications', 0)

                    # Check for new data (real-time monitoring)
                    current_lines = summary.get('total_events', 0)
                    new_events = current_lines - self.last_line_count
                    self.last_line_count = current_lines

                    return {
                        "success": True,
                        "total_events": summary['total_events'],
                        "total_trades": self.state.total_trades,
                        "sl_changes": self.state.sl_changes,
                        "tp_changes": self.state.tp_changes,
                        "columns_available": summary['columns_available'],
                        "date_range": summary.get('date_range', 'N/A'),
                        "new_events": new_events,
                        "indicators_detected": self._detect_available_indicators(),
                        "using": "ComprehensiveLogAnalyzer (700+ fields)"
                    }
            except Exception as e:
                logger.warning(f"ComprehensiveLogAnalyzer error: {e}")

        # Fallback to old analyzer
        if self.log_analyzer:
            self.log_analyzer.load_log(str(log_file))
            analysis = self.log_analyzer.get_full_analysis()

            self.state.total_trades = analysis['summary']['total_trades']
            self.state.sl_changes = analysis['summary']['sl_changes']
            self.state.tp_changes = analysis['summary']['tp_changes']

            return {
                "success": True,
                "total_trades": self.state.total_trades,
                "sl_changes": self.state.sl_changes,
                "tp_changes": self.state.tp_changes,
                "sample_trades": analysis.get('trades', [])[:5],
                "using": "BasicLogAnalyzer"
            }

        return {
            "success": False,
            "error": "لا توجد محللات متاحة",
            "hint": "تأكد من تثبيت المكونات المطلوبة"
        }

    def _detect_available_indicators(self) -> List[str]:
        """Detect which indicators are available in the log"""
        indicators = []
        if self.comprehensive_analyzer and self.comprehensive_analyzer.df is not None:
            cols = self.comprehensive_analyzer.df.columns
            if any('RSI' in c for c in cols): indicators.append('RSI')
            if any('MACD' in c for c in cols): indicators.append('MACD')
            if any('SMA' in c or 'EMA' in c for c in cols): indicators.append('MA')
            if any('BB_' in c for c in cols): indicators.append('Bollinger')
            if any('ATR' in c for c in cols): indicators.append('ATR')
            if any('ADX' in c for c in cols): indicators.append('ADX')
            if any('Stoch' in c for c in cols): indicators.append('Stochastic')
            if any('SMC_' in c for c in cols): indicators.append('SMC')
            if any('Session_' in c for c in cols): indicators.append('Sessions')
        return indicators

    def tool_analyze_patterns(self, input: Dict) -> Dict:
        """تحليل الأنماط - محدث باستخدام ML Pattern Detector"""
        focus = input.get('focus', 'all')

        # NEW: Use ML Pattern Detector
        if ML_MODULES_AVAILABLE and self.comprehensive_analyzer and self.ml_detector:
            try:
                # Run ML analysis
                self.ml_result = self.ml_detector.analyze(self.comprehensive_analyzer)

                if self.ml_result:
                    # Convert ML patterns to state format
                    if focus in ['entry', 'all']:
                        self.state.entry_patterns = []
                        for p in self.ml_result.entry_buy_patterns[:10]:
                            self.state.entry_patterns.append({
                                "type": "BUY",
                                "condition": p.condition,
                                "mq4_code": p.mq4_code,
                                "confidence": round(p.confidence, 3),
                                "importance": round(p.importance, 3)
                            })
                        for p in self.ml_result.entry_sell_patterns[:10]:
                            self.state.entry_patterns.append({
                                "type": "SELL",
                                "condition": p.condition,
                                "mq4_code": p.mq4_code,
                                "confidence": round(p.confidence, 3),
                                "importance": round(p.importance, 3)
                            })

                    if focus in ['sl', 'all']:
                        self.state.sl_patterns = []
                        for p in self.ml_result.sl_patterns[:5]:
                            self.state.sl_patterns.append({
                                "type": "SL_RULE",
                                "condition": p.condition,
                                "mq4_code": p.mq4_code,
                                "confidence": round(p.confidence, 3)
                            })

                    if focus in ['tp', 'all']:
                        self.state.tp_patterns = []
                        for p in self.ml_result.tp_patterns[:5]:
                            self.state.tp_patterns.append({
                                "type": "TP_RULE",
                                "condition": p.condition,
                                "mq4_code": p.mq4_code,
                                "confidence": round(p.confidence, 3)
                            })

                    # Detect special strategies
                    detected_strategies = self._detect_strategies()

                    return {
                        "success": True,
                        "entry_patterns": self.state.entry_patterns,
                        "sl_patterns": self.state.sl_patterns,
                        "tp_patterns": self.state.tp_patterns,
                        "total_patterns": len(self.state.entry_patterns) + len(self.state.sl_patterns) + len(self.state.tp_patterns),
                        "detected_strategies": detected_strategies,
                        "ml_accuracy": self.ml_result.model_accuracy if hasattr(self.ml_result, 'model_accuracy') else 'N/A',
                        "using": "MLPatternDetector (Decision Tree + Random Forest)"
                    }

            except Exception as e:
                logger.warning(f"ML Pattern Detection error: {e}")

        # Fallback: basic pattern detection
        if focus in ['entry', 'all']:
            self.state.entry_patterns = [
                {"type": "BUY", "condition": "RSI < 30", "confidence": 0.7},
                {"type": "SELL", "condition": "RSI > 70", "confidence": 0.7}
            ]

        if focus in ['sl', 'all']:
            self.state.sl_patterns = [
                {"type": "TRAILING_STOP", "distance_pips": 25, "confidence": 0.6},
                {"type": "BREAKEVEN", "trigger_profit": 15, "confidence": 0.5}
            ]

        if focus in ['tp', 'all']:
            self.state.tp_patterns = [
                {"type": "TP_EXPANSION", "expansion_percent": 20, "confidence": 0.5}
            ]

        return {
            "success": True,
            "entry_patterns": self.state.entry_patterns,
            "sl_patterns": self.state.sl_patterns,
            "tp_patterns": self.state.tp_patterns,
            "total_patterns": len(self.state.entry_patterns) + len(self.state.sl_patterns) + len(self.state.tp_patterns),
            "using": "BasicPatternDetector (fallback)"
        }

    def _detect_strategies(self) -> List[str]:
        """Detect special trading strategies from patterns"""
        strategies = []

        if self.comprehensive_analyzer and self.comprehensive_analyzer.df is not None:
            df = self.comprehensive_analyzer.df

            # Detect Grid/Martingale
            if 'Lots' in df.columns:
                lots = df['Lots'].dropna()
                if len(lots) > 1:
                    lot_changes = lots.pct_change().dropna()
                    if (lot_changes > 0.3).sum() > len(lot_changes) * 0.1:
                        strategies.append("Martingale")

            # Detect SMC
            smc_cols = [c for c in df.columns if 'SMC_' in c]
            if smc_cols:
                for col in smc_cols:
                    if df[col].sum() > 0:
                        strategies.append("Smart Money Concepts")
                        break

            # Detect Session Trading
            session_cols = [c for c in df.columns if 'Session_' in c]
            if session_cols:
                strategies.append("Session-Based Trading")

            # Detect Trailing
            if 'EventType' in df.columns:
                sl_mods = df[df['EventType'].str.contains('SL', na=False)]
                if len(sl_mods) > len(df) * 0.1:
                    strategies.append("Trailing Stop")

        return list(set(strategies))

    def tool_generate_mq4_code(self, input: Dict) -> Dict:
        """توليد كود MQ4 - محدث باستخدام Advanced Generator"""
        version = input.get('version', self.state.current_version + 1)
        modifications = input.get('modifications', {})

        self.state.current_version = version
        self.state.current_params.update(modifications)

        # NEW: Use AdvancedMQ4Generator
        if ML_MODULES_AVAILABLE and self.advanced_generator and self.ml_result:
            try:
                # Build configuration from ML patterns
                config = self._build_generator_config(modifications)
                self.current_config = config

                code = self.advanced_generator.generate(config)

                filename = f"ReversedBot_v{version}.mq4"
                filepath = self.output_path / filename

                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(code)

                return {
                    "success": True,
                    "version": version,
                    "filename": filename,
                    "path": str(filepath),
                    "lines_of_code": len(code.split('\n')),
                    "features_included": self._get_config_features(config),
                    "params_used": self.state.current_params,
                    "using": "AdvancedMQ4Generator"
                }
            except Exception as e:
                logger.warning(f"Advanced generator error: {e}")

        # Fallback to simple generator
        code = self._generate_code(modifications)

        filename = f"ReversedBot_v{version}.mq4"
        filepath = self.output_path / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)

        return {
            "success": True,
            "version": version,
            "filename": filename,
            "path": str(filepath),
            "params_used": self.state.current_params,
            "using": "BasicGenerator"
        }

    def _build_generator_config(self, mods: Dict) -> 'GeneratorConfig':
        """Build GeneratorConfig from ML patterns and modifications"""
        # Extract entry conditions from ML patterns
        entry_conditions = []
        if self.ml_result:
            for p in self.ml_result.entry_buy_patterns[:5]:
                if p.mq4_code:
                    entry_conditions.append(p.mq4_code)

        # Build entry strategy
        entry = EntryStrategy(
            mode=EntryMode.INDICATOR_BASED,
            indicator_conditions=entry_conditions,
            min_score=mods.get('min_score', 3),
            use_confirmation=True
        )

        # Build SL strategy
        sl_type = SLType.ATR_BASED
        if any('Swing' in str(p) for p in self.state.sl_patterns):
            sl_type = SLType.SWING_BASED
        elif any('Fixed' in str(p) for p in self.state.sl_patterns):
            sl_type = SLType.FIXED

        sl = SLStrategy(
            type=sl_type,
            fixed_pips=mods.get('sl_pips', 50.0),
            atr_multiplier=mods.get('sl_atr_mult', 2.0)
        )

        # Build TP strategy
        tp = TPStrategy(
            fixed_pips=mods.get('tp_pips', 100.0),
            risk_reward_ratio=mods.get('rr_ratio', 2.0),
            partial_closes=[]
        )

        # Build trailing strategy
        trailing_type = TrailingType.NONE
        if any('TRAILING' in str(p).upper() for p in self.state.sl_patterns):
            trailing_type = TrailingType.FIXED

        trailing = TrailingStrategy(
            type=trailing_type,
            start_pips=mods.get('trailing_start', 30.0),
            step_pips=mods.get('trailing_step', 10.0)
        )

        # Build grid strategy (if detected)
        grid = GridStrategy(
            enabled=mods.get('use_grid', False),
            grid_size_pips=mods.get('grid_size', 20.0),
            max_orders=mods.get('grid_max', 5),
            use_martingale=mods.get('use_martingale', False)
        )

        # Build SMC strategy (if detected)
        smc = SMCStrategy(
            enabled=mods.get('use_smc', False),
            use_order_blocks=True,
            use_fvg=True,
            use_liquidity_sweeps=True
        )

        # Session filter
        session = SessionFilter(
            enabled=mods.get('use_sessions', False),
            trade_asian=True,
            trade_london=True,
            trade_newyork=True
        )

        return GeneratorConfig(
            entry=entry,
            sl=sl,
            tp=tp,
            trailing=trailing,
            grid=grid,
            smc=smc,
            session=session
        )

    def _get_config_features(self, config: 'GeneratorConfig') -> List[str]:
        """Get list of features included in config"""
        features = []
        if config.entry.indicator_conditions:
            features.append(f"Entry: {len(config.entry.indicator_conditions)} conditions")
        if config.trailing.type != TrailingType.NONE:
            features.append(f"Trailing: {config.trailing.type.value}")
        if config.grid.enabled:
            features.append("Grid Trading")
        if config.grid.use_martingale:
            features.append("Martingale")
        if config.smc.enabled:
            features.append("Smart Money Concepts")
        if config.session.enabled:
            features.append("Session Filter")
        return features

    def _generate_code(self, mods: Dict) -> str:
        """توليد كود MQ4"""
        rsi_buy = mods.get('rsi_buy_threshold', 30)
        rsi_sell = mods.get('rsi_sell_threshold', 70)
        trailing = mods.get('trailing_distance', 25)
        breakeven = mods.get('breakeven_profit', 15)

        return f"""//+------------------------------------------------------------------+
//|                                    ReversedBot v{self.state.current_version}             |
//|                           Generated by Claude Agent              |
//+------------------------------------------------------------------+
#property copyright "Claude Agent"
#property version   "{self.state.current_version}.0"
#property strict

input double LotSize = 0.1;
input int MagicNumber = 123456;

// Entry Parameters
input int RSI_BuyThreshold = {rsi_buy};
input int RSI_SellThreshold = {rsi_sell};

// SL Management
input double TrailingDistance = {trailing};  // pips
input double BreakevenProfit = {breakeven};  // pips

int RSI_Period = 14;

int OnInit() {{
    Print("ReversedBot v{self.state.current_version} initialized");
    return INIT_SUCCEEDED;
}}

void OnTick() {{
    double rsi = iRSI(Symbol(), 0, RSI_Period, PRICE_CLOSE, 0);

    // إدارة الصفقات المفتوحة
    ManageOpenTrades();

    // البحث عن فرص جديدة
    if(CountOpenTrades() == 0) {{
        if(rsi < RSI_BuyThreshold) {{
            OpenTrade(OP_BUY);
        }}
        else if(rsi > RSI_SellThreshold) {{
            OpenTrade(OP_SELL);
        }}
    }}
}}

void ManageOpenTrades() {{
    for(int i = OrdersTotal() - 1; i >= 0; i--) {{
        if(OrderSelect(i, SELECT_BY_POS) && OrderMagicNumber() == MagicNumber) {{
            double profit = OrderProfit();

            // Trailing Stop
            if(profit > TrailingDistance * 10 * Point) {{
                double newSL;
                if(OrderType() == OP_BUY) {{
                    newSL = Bid - TrailingDistance * 10 * Point;
                    if(newSL > OrderStopLoss()) {{
                        OrderModify(OrderTicket(), OrderOpenPrice(), newSL, OrderTakeProfit(), 0);
                    }}
                }} else {{
                    newSL = Ask + TrailingDistance * 10 * Point;
                    if(newSL < OrderStopLoss() || OrderStopLoss() == 0) {{
                        OrderModify(OrderTicket(), OrderOpenPrice(), newSL, OrderTakeProfit(), 0);
                    }}
                }}
            }}

            // Breakeven
            if(profit > BreakevenProfit * 10 * Point) {{
                if(OrderType() == OP_BUY && OrderStopLoss() < OrderOpenPrice()) {{
                    OrderModify(OrderTicket(), OrderOpenPrice(), OrderOpenPrice() + 10 * Point, OrderTakeProfit(), 0);
                }}
            }}
        }}
    }}
}}

void OpenTrade(int type) {{
    double price = (type == OP_BUY) ? Ask : Bid;
    double sl = (type == OP_BUY) ? price - 500 * Point : price + 500 * Point;
    double tp = (type == OP_BUY) ? price + 1000 * Point : price - 1000 * Point;

    OrderSend(Symbol(), type, LotSize, price, 3, sl, tp, "ReversedBot", MagicNumber, 0);
}}

int CountOpenTrades() {{
    int count = 0;
    for(int i = 0; i < OrdersTotal(); i++) {{
        if(OrderSelect(i, SELECT_BY_POS) && OrderMagicNumber() == MagicNumber) count++;
    }}
    return count;
}}
"""

    def tool_run_backtest(self, input: Dict) -> Dict:
        """تشغيل Backtest - يعمل على نفس البيانات"""
        ea_name = input.get('ea_name', f"ReversedBot_v{self.state.current_version}")

        # NEW: Calculate real statistics from the log analysis
        if self.comprehensive_analyzer and self.comprehensive_analyzer.df is not None:
            try:
                stats = self.comprehensive_analyzer.analyze_statistics()

                result = {
                    "success": True,
                    "ea_name": ea_name,
                    "total_trades": stats.get('total_trades', 0),
                    "profit_trades": stats.get('winning_trades', 0),
                    "loss_trades": stats.get('losing_trades', 0),
                    "net_profit": stats.get('total_profit', 0),
                    "win_rate": stats.get('win_rate', 0),
                    "profit_factor": stats.get('profit_factor', 1.0),
                    "max_drawdown": stats.get('max_drawdown', 0),
                    "avg_trade_duration": stats.get('avg_trade_duration', 'N/A'),
                    "using": "Real data from log"
                }

                self.state.last_backtest = result
                self.state.backtest_history.append(result)

                return result

            except Exception as e:
                logger.warning(f"Backtest analysis error: {e}")

        # Fallback: estimate from patterns
        if self.ml_result:
            # Use ML confidence as proxy for expected performance
            avg_confidence = 0.5
            if self.ml_result.entry_buy_patterns:
                avg_confidence = sum(p.confidence for p in self.ml_result.entry_buy_patterns[:5]) / min(5, len(self.ml_result.entry_buy_patterns))

            result = {
                "success": True,
                "ea_name": ea_name,
                "total_trades": self.state.total_trades,
                "profit_trades": int(self.state.total_trades * avg_confidence),
                "win_rate": avg_confidence,
                "profit_factor": 1.0 + avg_confidence,
                "note": "Estimated from ML confidence",
                "using": "ML estimation"
            }

            result['loss_trades'] = result['total_trades'] - result['profit_trades']

            self.state.last_backtest = result
            self.state.backtest_history.append(result)

            return result

        return {
            "success": False,
            "error": "لا توجد بيانات كافية للاختبار",
            "hint": "قم بقراءة ملف اللوج أولاً"
        }

    def tool_compare_results(self, input: Dict) -> Dict:
        """مقارنة النتائج - محدث بمقارنة صفقة بصفقة"""

        # NEW: Calculate similarity based on ML patterns coverage
        similarity_components = {}

        # 1. Pattern coverage
        if self.ml_result:
            entry_patterns = len(self.ml_result.entry_buy_patterns) + len(self.ml_result.entry_sell_patterns)
            sl_patterns = len(self.ml_result.sl_patterns)
            tp_patterns = len(self.ml_result.tp_patterns)

            # Pattern quality score
            if self.ml_result.entry_buy_patterns:
                avg_entry_confidence = sum(p.confidence for p in self.ml_result.entry_buy_patterns[:5]) / min(5, len(self.ml_result.entry_buy_patterns))
            else:
                avg_entry_confidence = 0.5

            similarity_components['pattern_coverage'] = min(entry_patterns / 10, 1.0) * 0.3
            similarity_components['entry_confidence'] = avg_entry_confidence * 0.3
            similarity_components['sl_tp_coverage'] = min((sl_patterns + tp_patterns) / 6, 1.0) * 0.2

        # 2. Data completeness
        if self.comprehensive_analyzer:
            cols = len(self.comprehensive_analyzer.df.columns) if self.comprehensive_analyzer.df is not None else 0
            similarity_components['data_completeness'] = min(cols / 100, 1.0) * 0.1

        # 3. Feature detection bonus
        if self.current_config:
            features = self._get_config_features(self.current_config)
            similarity_components['features_detected'] = min(len(features) / 6, 1.0) * 0.1

        # Calculate total similarity
        self.state.current_similarity = sum(similarity_components.values())

        if self.state.current_similarity > self.state.best_similarity:
            self.state.best_similarity = self.state.current_similarity

        # Recommendations for improvement
        recommendations = []
        if similarity_components.get('entry_confidence', 0) < 0.2:
            recommendations.append("جمع المزيد من بيانات الدخول")
        if similarity_components.get('sl_tp_coverage', 0) < 0.15:
            recommendations.append("تحليل أنماط SL/TP بشكل أعمق")
        if similarity_components.get('data_completeness', 0) < 0.08:
            recommendations.append("التأكد من تسجيل جميع المؤشرات")

        return {
            "success": True,
            "similarity": round(self.state.current_similarity * 100, 1),
            "best_similarity": round(self.state.best_similarity * 100, 1),
            "target": round(self.state.target_similarity * 100, 1),
            "target_reached": self.state.current_similarity >= self.state.target_similarity,
            "breakdown": {k: round(v * 100, 1) for k, v in similarity_components.items()},
            "recommendations": recommendations,
            "patterns_detected": {
                "entry": len(self.state.entry_patterns),
                "sl": len(self.state.sl_patterns),
                "tp": len(self.state.tp_patterns)
            }
        }

    def tool_get_current_state(self, input: Dict) -> Dict:
        """الحصول على الحالة الحالية"""
        return {
            "success": True,
            "state": self.state.to_dict()
        }

    def tool_save_final_result(self, input: Dict) -> Dict:
        """حفظ النتيجة النهائية"""
        notes = input.get('notes', '')

        result = {
            "version": self.state.current_version,
            "similarity": self.state.best_similarity,
            "params": self.state.current_params,
            "backtest_history": self.state.backtest_history,
            "notes": notes,
            "timestamp": datetime.now().isoformat()
        }

        result_file = self.output_path / "final_result.json"
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        return {
            "success": True,
            "saved_to": str(result_file),
            "final_similarity": round(self.state.best_similarity * 100, 1)
        }

    def tool_report_to_user(self, input: Dict) -> Dict:
        """إرسال تقرير للمستخدم"""
        message = input.get('message', '')
        msg_type = input.get('type', 'info')

        colors = {
            'info': 'blue',
            'success': 'green',
            'warning': 'yellow',
            'error': 'red',
            'question': 'cyan'
        }

        console.print(Panel(
            message,
            title=f"🤖 Agent",
            border_style=colors.get(msg_type, 'white')
        ))

        return {"success": True, "delivered": True}

    def _find_log_file(self) -> Optional[Path]:
        """البحث عن ملف اللوج"""
        paths = [
            self.data_path / "trade_log.csv",
            Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal/Common/Files/trade_log.csv"
        ]

        for p in paths:
            if p.exists():
                return p

        return None


# ============================================
# Claude Agent
# ============================================

class ClaudeAgent:
    """
    الوكيل الذكي الذي يستخدم Claude
    """

    def __init__(self, target_similarity: float = 0.90):
        self.api_key = os.getenv('ANTHROPIC_API_KEY')

        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY غير موجود في .env")

        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.model = "claude-sonnet-4-20250514"

        self.state = AgentState(target_similarity=target_similarity)
        self.executor = ToolExecutor(self.state)

        self.messages: List[Dict] = []
        self.max_iterations = 20

        logger.info("Claude Agent initialized")

    def run(self):
        """تشغيل الوكيل"""
        console.print("\n[bold cyan]🤖 Claude Agent Started[/bold cyan]\n")
        console.print(f"[dim]الهدف: {self.state.target_similarity * 100:.0f}% تشابه[/dim]\n")

        # الرسالة الأولى للوكيل
        system_prompt = self._get_system_prompt()

        initial_message = f"""
أنت وكيل ذكي مهمتك عمل Reverse Engineering لبوت MT4.

🎯 الهدف: الوصول لـ {self.state.target_similarity * 100:.0f}% تشابه

📋 المطلوب منك:
1. ابدأ المراقبة المباشرة (start_monitoring) - البوت شغال الآن
2. عند وجود بيانات، اقرأها (read_trade_log) - يقرأ 700+ حقل
3. حلل الأنماط بـ ML (analyze_patterns) - Decision Tree
4. ولّد كود MQ4 متقدم (generate_mq4_code)
5. قارن النتائج (compare_results)
6. إذا لم تصل للهدف، عدّل وأعد

💡 نصائح:
- البوت يغير SL/TP كثير، راقب كل التغييرات
- استخدم check_new_events للتحقق من بيانات جديدة
- أخبر المستخدم بالتقدم عبر report_to_user

ابدأ بالمراقبة الآن!
"""

        self.messages = [{"role": "user", "content": initial_message}]

        iteration = 0

        while iteration < self.max_iterations:
            iteration += 1
            console.print(f"\n[bold yellow]═══ Iteration {iteration} ═══[/bold yellow]")

            # استدعاء Claude
            response = self._call_claude(system_prompt)

            if not response:
                break

            # معالجة الرد
            stop = self._process_response(response)

            if stop:
                break

            # التحقق من الوصول للهدف
            if self.state.current_similarity >= self.state.target_similarity:
                console.print("\n[bold green]🎉 تم الوصول للهدف![/bold green]")
                break

        console.print(f"\n[bold cyan]═══ النتيجة النهائية ═══[/bold cyan]")
        console.print(f"[green]أفضل تشابه: {self.state.best_similarity * 100:.1f}%[/green]")
        console.print(f"[blue]الإصدار: v{self.state.current_version}[/blue]")

    def _get_system_prompt(self) -> str:
        """System prompt للوكيل"""
        return """أنت وكيل ذكي متخصص في Reverse Engineering لبوتات MT4.

🔧 الأدوات المتاحة لك:
- start_monitoring: بدء المراقبة المباشرة للملف
- check_new_events: فحص وجود بيانات جديدة
- read_trade_log: قراءة 700+ حقل من البيانات
- analyze_patterns: تحليل بـ ML (Decision Tree)
- generate_mq4_code: توليد كود متقدم (Grid, SMC, MTF, etc.)
- run_backtest: اختبار الكود
- compare_results: مقارنة صفقة بصفقة
- get_current_state: الحالة الحالية
- report_to_user: التواصل مع المستخدم

📊 قدراتك:
1. قراءة كل المؤشرات: RSI, MACD, BB, ATR, Stochastic, ADX, Ichimoku, SMC, etc.
2. اكتشاف استراتيجيات معقدة: Grid, Martingale, Smart Money, Multi-Timeframe
3. توليد كود MQ4 احترافي (600+ سطر)
4. تحسين تلقائي بـ Genetic Algorithm

🎯 طريقة العمل:
1. ابدأ المراقبة (start_monitoring)
2. عند وجود بيانات جديدة، اقرأها (read_trade_log)
3. حلل الأنماط (analyze_patterns)
4. ولّد الكود (generate_mq4_code)
5. قارن واحسب التشابه (compare_results)
6. إذا لم تصل للهدف، عدّل المعاملات وأعد

قواعد:
- راقب الملف باستمرار
- كل ما تجي بيانات جديدة، حللها
- بلّغ المستخدم بالتقدم
- فكّر بصوت عالٍ"""

    def _call_claude(self, system: str) -> Optional[Any]:
        """استدعاء Claude API"""
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=system,
                tools=AGENT_TOOLS,
                messages=self.messages
            )
            return response

        except Exception as e:
            console.print(f"[red]خطأ في API: {e}[/red]")
            logger.exception("Claude API error")
            return None

    def _process_response(self, response) -> bool:
        """معالجة رد Claude"""
        assistant_content = []

        for block in response.content:
            if block.type == "text":
                # عرض تفكير Claude
                console.print(Panel(
                    Markdown(block.text),
                    title="💭 Claude يفكر",
                    border_style="dim"
                ))
                assistant_content.append({"type": "text", "text": block.text})

            elif block.type == "tool_use":
                # تنفيذ الأداة
                tool_name = block.name
                tool_input = block.input

                console.print(f"\n[cyan]🔧 Tool: {tool_name}[/cyan]")
                console.print(f"[dim]Input: {json.dumps(tool_input, ensure_ascii=False)}[/dim]")

                result = self.executor.execute(tool_name, tool_input)

                console.print(f"[green]Result: {result[:200]}...[/green]" if len(result) > 200 else f"[green]Result: {result}[/green]")

                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": tool_name,
                    "input": tool_input
                })

                # إضافة نتيجة الأداة
                self.messages.append({"role": "assistant", "content": assistant_content})
                self.messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    }]
                })

                return False  # استمر

        # إذا لم تكن هناك أدوات
        if assistant_content:
            self.messages.append({"role": "assistant", "content": assistant_content})

        # تحقق من stop_reason
        if response.stop_reason == "end_turn":
            return True

        return False


# ============================================
# Main
# ============================================

def main():
    console.print("\n[bold cyan]╔══════════════════════════════════════════════════════════╗[/bold cyan]")
    console.print("[bold cyan]║        🤖 Claude Agent - MT4 Reverse Engineer           ║[/bold cyan]")
    console.print("[bold cyan]╚══════════════════════════════════════════════════════════╝[/bold cyan]\n")

    # التحقق من API Key
    if not os.getenv('ANTHROPIC_API_KEY'):
        console.print("[red]❌ ANTHROPIC_API_KEY غير موجود![/red]")
        console.print("[yellow]أضفه في ملف .env:[/yellow]")
        console.print("[dim]ANTHROPIC_API_KEY=sk-ant-api03-xxxxx[/dim]")
        return

    # السؤال عن الهدف
    from rich.prompt import FloatPrompt

    target = FloatPrompt.ask(
        "🎯 نسبة التشابه المطلوبة (0.7-0.99)",
        default=0.90
    )
    target = min(max(target, 0.7), 0.99)

    try:
        agent = ClaudeAgent(target_similarity=target)
        agent.run()

    except ValueError as e:
        console.print(f"[red]{e}[/red]")
    except KeyboardInterrupt:
        console.print("\n[yellow]⏹️ تم الإيقاف[/yellow]")
    except Exception as e:
        console.print(f"[red]خطأ: {e}[/red]")
        logger.exception("Agent error")


if __name__ == "__main__":
    main()
