"""
Data Models for Vision Analysis
نماذج البيانات لتحليل الرؤية
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any


class TradeType(Enum):
    """نوع الصفقة"""
    BUY = "buy"
    SELL = "sell"
    BUY_LIMIT = "buy_limit"
    SELL_LIMIT = "sell_limit"
    BUY_STOP = "buy_stop"
    SELL_STOP = "sell_stop"


class DecisionType(Enum):
    """نوع القرار"""
    OPEN_TRADE = "open_trade"
    CLOSE_TRADE = "close_trade"
    MODIFY_SL = "modify_sl"
    MODIFY_TP = "modify_tp"
    MODIFY_BOTH = "modify_both"
    PARTIAL_CLOSE = "partial_close"
    NO_ACTION = "no_action"


@dataclass
class TradeInfo:
    """معلومات صفقة واحدة"""
    ticket: int                          # رقم التذكرة
    symbol: str                          # الزوج
    trade_type: TradeType                # نوع الصفقة
    volume: float                        # حجم اللوت
    open_price: float                    # سعر الفتح
    current_price: float                 # السعر الحالي
    stop_loss: Optional[float] = None    # وقف الخسارة
    take_profit: Optional[float] = None  # هدف الربح
    profit: float = 0.0                  # الربح/الخسارة الحالية
    open_time: Optional[datetime] = None # وقت الفتح
    comment: Optional[str] = None        # تعليق
    magic_number: Optional[int] = None   # الرقم السحري

    def to_dict(self) -> Dict[str, Any]:
        return {
            'ticket': self.ticket,
            'symbol': self.symbol,
            'type': self.trade_type.value,
            'volume': self.volume,
            'open_price': self.open_price,
            'current_price': self.current_price,
            'stop_loss': self.stop_loss,
            'take_profit': self.take_profit,
            'profit': self.profit,
            'open_time': self.open_time.isoformat() if self.open_time else None,
            'comment': self.comment,
            'magic_number': self.magic_number
        }


@dataclass
class MarketState:
    """حالة السوق في لحظة معينة"""
    timestamp: datetime
    symbol: str
    bid: float                           # سعر البيع
    ask: float                           # سعر الشراء
    spread: float                        # السبريد

    # الصفقات المفتوحة
    open_trades: List[TradeInfo] = field(default_factory=list)

    # معلومات إضافية من الشاشة
    balance: Optional[float] = None      # الرصيد
    equity: Optional[float] = None       # الملكية
    margin: Optional[float] = None       # الهامش
    free_margin: Optional[float] = None  # الهامش المتاح

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp.isoformat(),
            'symbol': self.symbol,
            'bid': self.bid,
            'ask': self.ask,
            'spread': self.spread,
            'open_trades': [t.to_dict() for t in self.open_trades],
            'balance': self.balance,
            'equity': self.equity,
            'margin': self.margin,
            'free_margin': self.free_margin
        }


@dataclass
class BotDecision:
    """قرار اتخذه البوت"""
    timestamp: datetime
    decision_type: DecisionType

    # تفاصيل القرار
    trade_info: Optional[TradeInfo] = None

    # التغييرات (للتعديلات)
    old_sl: Optional[float] = None
    new_sl: Optional[float] = None
    old_tp: Optional[float] = None
    new_tp: Optional[float] = None

    # حالة السوق وقت القرار
    market_state: Optional[MarketState] = None

    # المؤشرات الفنية وقت القرار
    indicators: Dict[str, float] = field(default_factory=dict)

    # معرف فريد
    decision_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp.isoformat(),
            'decision_type': self.decision_type.value,
            'trade_info': self.trade_info.to_dict() if self.trade_info else None,
            'old_sl': self.old_sl,
            'new_sl': self.new_sl,
            'old_tp': self.old_tp,
            'new_tp': self.new_tp,
            'indicators': self.indicators,
            'decision_id': self.decision_id
        }


@dataclass
class AnalysisResult:
    """نتيجة تحليل صورة"""
    timestamp: datetime
    raw_response: str                    # الرد الخام من Claude
    market_state: Optional[MarketState] = None
    decisions_detected: List[BotDecision] = field(default_factory=list)
    confidence: float = 0.0              # مستوى الثقة
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp.isoformat(),
            'market_state': self.market_state.to_dict() if self.market_state else None,
            'decisions_detected': [d.to_dict() for d in self.decisions_detected],
            'confidence': self.confidence,
            'errors': self.errors
        }


@dataclass
class PatternMatch:
    """نمط مُكتشَف"""
    pattern_name: str                    # اسم النمط
    indicator_name: str                  # المؤشر المرتبط
    indicator_value: float               # قيمة المؤشر
    condition: str                       # الشرط (>, <, ==, crosses_above, etc.)
    threshold: float                     # القيمة الحدية
    correlation: float                   # قوة الارتباط
    occurrences: int                     # عدد المرات
    confidence: float                    # مستوى الثقة

    def to_mq4_condition(self) -> str:
        """يحول النمط لشرط MQ4"""
        conditions_map = {
            '>': '>',
            '<': '<',
            '>=': '>=',
            '<=': '<=',
            '==': '==',
            'crosses_above': 'CrossesAbove',
            'crosses_below': 'CrossesBelow'
        }

        if self.condition in ['crosses_above', 'crosses_below']:
            return f"{self.indicator_name}_{self.condition}({self.threshold})"
        else:
            op = conditions_map.get(self.condition, '>')
            return f"{self.indicator_name} {op} {self.threshold}"


@dataclass
class StrategyHypothesis:
    """فرضية استراتيجية مُستنتَجة"""
    name: str
    description: str

    # شروط الدخول
    entry_conditions: List[PatternMatch] = field(default_factory=list)

    # شروط الخروج
    exit_conditions: List[PatternMatch] = field(default_factory=list)

    # إدارة الصفقة
    sl_logic: Optional[str] = None
    tp_logic: Optional[str] = None
    trailing_stop: bool = False

    # إحصائيات
    total_trades_analyzed: int = 0
    matching_trades: int = 0
    confidence: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'description': self.description,
            'entry_conditions': [
                {
                    'indicator': p.indicator_name,
                    'condition': p.condition,
                    'threshold': p.threshold,
                    'confidence': p.confidence
                }
                for p in self.entry_conditions
            ],
            'exit_conditions': [
                {
                    'indicator': p.indicator_name,
                    'condition': p.condition,
                    'threshold': p.threshold,
                    'confidence': p.confidence
                }
                for p in self.exit_conditions
            ],
            'sl_logic': self.sl_logic,
            'tp_logic': self.tp_logic,
            'trailing_stop': self.trailing_stop,
            'confidence': self.confidence
        }
