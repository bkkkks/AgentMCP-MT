"""
Decision Analyzer - يفهم لماذا البوت اتخذ كل قرار
يربط كل تغيير (SL/TP/فتح/إغلاق) بالمؤشرات ويستنتج السبب
"""

import statistics
from datetime import datetime
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
from enum import Enum

import pandas as pd
import numpy as np
from loguru import logger


class DecisionReason(Enum):
    """أسباب القرارات"""
    # فتح صفقة
    RSI_OVERSOLD = "RSI في منطقة التشبع البيعي"
    RSI_OVERBOUGHT = "RSI في منطقة التشبع الشرائي"
    MACD_CROSS_UP = "MACD تقاطع صعودي"
    MACD_CROSS_DOWN = "MACD تقاطع هبوطي"
    BB_LOWER_TOUCH = "السعر لمس Bollinger السفلي"
    BB_UPPER_TOUCH = "السعر لمس Bollinger العلوي"
    PRICE_BREAKOUT = "اختراق سعري"
    TREND_FOLLOWING = "متابعة الاتجاه"

    # تغيير SL
    TRAILING_STOP = "Trailing Stop - تتبع السعر"
    BREAKEVEN = "نقل SL لنقطة التعادل"
    ATR_BASED = "بناءً على ATR"
    SUPPORT_LEVEL = "عند مستوى دعم"
    RESISTANCE_LEVEL = "عند مستوى مقاومة"

    # تغيير TP
    EXTEND_PROFIT = "تمديد الهدف للمزيد من الربح"
    REDUCE_TARGET = "تقليل الهدف"
    FIBONACCI_LEVEL = "مستوى فيبوناتشي"

    # إغلاق
    SL_HIT = "ضرب وقف الخسارة"
    TP_HIT = "تحقيق الهدف"
    SIGNAL_REVERSE = "إشارة عكسية"
    TIME_BASED = "إغلاق زمني"

    UNKNOWN = "سبب غير محدد"


@dataclass
class DecisionAnalysis:
    """تحليل قرار واحد"""
    timestamp: datetime
    event_type: str
    ticket: int
    trade_type: str

    # السبب المُستنتَج
    primary_reason: DecisionReason
    secondary_reasons: List[DecisionReason] = field(default_factory=list)
    confidence: float = 0.0

    # البيانات المرتبطة
    price_at_decision: float = 0.0
    indicators_at_decision: Dict[str, float] = field(default_factory=dict)

    # التغييرات
    old_value: Optional[float] = None
    new_value: Optional[float] = None
    change_pips: float = 0.0

    # الشرح
    explanation: str = ""


@dataclass
class PatternRule:
    """قاعدة مُستنتَجة"""
    name: str
    description: str
    condition: str                    # الشرط بصيغة نصية
    mq4_code: str                     # الكود بصيغة MQ4
    confidence: float
    occurrences: int
    examples: List[DecisionAnalysis] = field(default_factory=list)


class DecisionAnalyzer:
    """
    يحلل قرارات البوت ويفهم السبب وراء كل قرار
    """

    def __init__(self):
        self.decisions: List[DecisionAnalysis] = []
        self.rules: Dict[str, List[PatternRule]] = {
            'entry_buy': [],
            'entry_sell': [],
            'modify_sl': [],
            'modify_tp': [],
            'exit': []
        }

        # إحصائيات لكل مؤشر
        self._indicator_stats: Dict[str, Dict[str, List[float]]] = defaultdict(
            lambda: defaultdict(list)
        )

    def analyze_decision(
            self,
            event_type: str,
            trade_type: str,
            ticket: int,
            timestamp: datetime,
            price: float,
            indicators: Dict[str, float],
            old_sl: Optional[float] = None,
            new_sl: Optional[float] = None,
            old_tp: Optional[float] = None,
            new_tp: Optional[float] = None,
            profit: float = 0.0
    ) -> DecisionAnalysis:
        """
        تحليل قرار واحد وفهم سببه
        """
        analysis = DecisionAnalysis(
            timestamp=timestamp,
            event_type=event_type,
            ticket=ticket,
            trade_type=trade_type,
            price_at_decision=price,
            indicators_at_decision=indicators.copy()
        )

        # تحديد السبب حسب نوع الحدث
        if event_type == "OPEN":
            self._analyze_entry(analysis, trade_type, indicators)

        elif "MODIFY_SL" in event_type or "MODIFY_BOTH" in event_type:
            analysis.old_value = old_sl
            analysis.new_value = new_sl
            if old_sl and new_sl:
                analysis.change_pips = (new_sl - old_sl) * 10000
            self._analyze_sl_change(analysis, trade_type, price, indicators, profit)

        elif "MODIFY_TP" in event_type:
            analysis.old_value = old_tp
            analysis.new_value = new_tp
            if old_tp and new_tp:
                analysis.change_pips = (new_tp - old_tp) * 10000
            self._analyze_tp_change(analysis, trade_type, price, indicators, profit)

        elif "CLOSE" in event_type:
            self._analyze_exit(analysis, event_type, indicators)

        # حفظ للإحصائيات
        self.decisions.append(analysis)
        self._update_statistics(analysis)

        return analysis

    def _analyze_entry(
            self,
            analysis: DecisionAnalysis,
            trade_type: str,
            indicators: Dict[str, float]
    ):
        """تحليل سبب فتح الصفقة"""
        reasons = []

        rsi = indicators.get('RSI_14', 50)
        macd = indicators.get('MACD', 0)
        macd_signal = indicators.get('MACD_SIGNAL', 0)
        bb_percent = indicators.get('BB_PERCENT', 0.5)

        if trade_type == "BUY":
            # RSI منخفض
            if rsi < 30:
                reasons.append((DecisionReason.RSI_OVERSOLD, 0.9))
            elif rsi < 40:
                reasons.append((DecisionReason.RSI_OVERSOLD, 0.6))

            # MACD تقاطع صعودي
            if macd > macd_signal and macd < 0:
                reasons.append((DecisionReason.MACD_CROSS_UP, 0.8))

            # Bollinger السفلي
            if bb_percent < 0.1:
                reasons.append((DecisionReason.BB_LOWER_TOUCH, 0.85))
            elif bb_percent < 0.2:
                reasons.append((DecisionReason.BB_LOWER_TOUCH, 0.5))

        else:  # SELL
            # RSI مرتفع
            if rsi > 70:
                reasons.append((DecisionReason.RSI_OVERBOUGHT, 0.9))
            elif rsi > 60:
                reasons.append((DecisionReason.RSI_OVERBOUGHT, 0.6))

            # MACD تقاطع هبوطي
            if macd < macd_signal and macd > 0:
                reasons.append((DecisionReason.MACD_CROSS_DOWN, 0.8))

            # Bollinger العلوي
            if bb_percent > 0.9:
                reasons.append((DecisionReason.BB_UPPER_TOUCH, 0.85))
            elif bb_percent > 0.8:
                reasons.append((DecisionReason.BB_UPPER_TOUCH, 0.5))

        # اختيار السبب الأقوى
        if reasons:
            reasons.sort(key=lambda x: x[1], reverse=True)
            analysis.primary_reason = reasons[0][0]
            analysis.confidence = reasons[0][1]
            analysis.secondary_reasons = [r[0] for r in reasons[1:3]]
            analysis.explanation = self._generate_entry_explanation(analysis, trade_type)
        else:
            analysis.primary_reason = DecisionReason.UNKNOWN
            analysis.confidence = 0.3
            analysis.explanation = "لم يتم تحديد سبب واضح"

    def _analyze_sl_change(
            self,
            analysis: DecisionAnalysis,
            trade_type: str,
            price: float,
            indicators: Dict[str, float],
            profit: float
    ):
        """تحليل سبب تغيير SL"""
        old_sl = analysis.old_value
        new_sl = analysis.new_value
        change = analysis.change_pips

        reasons = []
        atr = indicators.get('ATR_14', 0)

        if trade_type == "BUY":
            # Trailing Stop - SL يتحرك للأعلى
            if change > 0:
                # التحقق إذا كان يتبع السعر
                distance_to_price = (price - new_sl) * 10000
                if 10 < distance_to_price < 100:
                    reasons.append((DecisionReason.TRAILING_STOP, 0.9))

                # Breakeven
                if profit > 0 and abs(change) < 20:
                    reasons.append((DecisionReason.BREAKEVEN, 0.8))

            # ATR-based
            if atr > 0:
                atr_pips = atr * 10000
                distance = abs(price - new_sl) * 10000
                if 1.5 <= distance / atr_pips <= 3:
                    reasons.append((DecisionReason.ATR_BASED, 0.7))

        else:  # SELL
            # Trailing Stop - SL يتحرك للأسفل
            if change < 0:
                distance_to_price = (new_sl - price) * 10000
                if 10 < distance_to_price < 100:
                    reasons.append((DecisionReason.TRAILING_STOP, 0.9))

                if profit > 0 and abs(change) < 20:
                    reasons.append((DecisionReason.BREAKEVEN, 0.8))

            if atr > 0:
                atr_pips = atr * 10000
                distance = abs(new_sl - price) * 10000
                if 1.5 <= distance / atr_pips <= 3:
                    reasons.append((DecisionReason.ATR_BASED, 0.7))

        # اختيار السبب
        if reasons:
            reasons.sort(key=lambda x: x[1], reverse=True)
            analysis.primary_reason = reasons[0][0]
            analysis.confidence = reasons[0][1]
            analysis.explanation = self._generate_sl_explanation(analysis, trade_type)
        else:
            analysis.primary_reason = DecisionReason.UNKNOWN
            analysis.confidence = 0.3
            analysis.explanation = f"تغيير SL بـ {change:.1f} نقطة - السبب غير واضح"

    def _analyze_tp_change(
            self,
            analysis: DecisionAnalysis,
            trade_type: str,
            price: float,
            indicators: Dict[str, float],
            profit: float
    ):
        """تحليل سبب تغيير TP"""
        change = analysis.change_pips
        reasons = []

        if trade_type == "BUY":
            if change > 0:  # تمديد الهدف
                reasons.append((DecisionReason.EXTEND_PROFIT, 0.8))
            else:
                reasons.append((DecisionReason.REDUCE_TARGET, 0.7))

        else:  # SELL
            if change < 0:  # تمديد الهدف
                reasons.append((DecisionReason.EXTEND_PROFIT, 0.8))
            else:
                reasons.append((DecisionReason.REDUCE_TARGET, 0.7))

        if reasons:
            analysis.primary_reason = reasons[0][0]
            analysis.confidence = reasons[0][1]
            analysis.explanation = self._generate_tp_explanation(analysis, trade_type)
        else:
            analysis.primary_reason = DecisionReason.UNKNOWN
            analysis.confidence = 0.3

    def _analyze_exit(
            self,
            analysis: DecisionAnalysis,
            event_type: str,
            indicators: Dict[str, float]
    ):
        """تحليل سبب الإغلاق"""
        if "SL" in event_type:
            analysis.primary_reason = DecisionReason.SL_HIT
            analysis.confidence = 1.0
            analysis.explanation = "تم إغلاق الصفقة بسبب ضرب وقف الخسارة"

        elif "TP" in event_type:
            analysis.primary_reason = DecisionReason.TP_HIT
            analysis.confidence = 1.0
            analysis.explanation = "تم إغلاق الصفقة بسبب تحقيق الهدف"

        else:
            analysis.primary_reason = DecisionReason.SIGNAL_REVERSE
            analysis.confidence = 0.6
            analysis.explanation = "إغلاق يدوي أو بسبب إشارة عكسية"

    def _generate_entry_explanation(self, analysis: DecisionAnalysis, trade_type: str) -> str:
        """توليد شرح الدخول"""
        reason = analysis.primary_reason
        indicators = analysis.indicators_at_decision

        if reason == DecisionReason.RSI_OVERSOLD:
            rsi = indicators.get('RSI_14', 0)
            return f"فتح {trade_type} لأن RSI ({rsi:.1f}) في منطقة التشبع البيعي"

        elif reason == DecisionReason.RSI_OVERBOUGHT:
            rsi = indicators.get('RSI_14', 0)
            return f"فتح {trade_type} لأن RSI ({rsi:.1f}) في منطقة التشبع الشرائي"

        elif reason == DecisionReason.MACD_CROSS_UP:
            return f"فتح {trade_type} بسبب تقاطع MACD صعودي"

        elif reason == DecisionReason.BB_LOWER_TOUCH:
            return f"فتح {trade_type} لأن السعر لمس Bollinger Band السفلي"

        return f"فتح {trade_type}"

    def _generate_sl_explanation(self, analysis: DecisionAnalysis, trade_type: str) -> str:
        """توليد شرح تغيير SL"""
        reason = analysis.primary_reason
        change = analysis.change_pips

        if reason == DecisionReason.TRAILING_STOP:
            return f"Trailing Stop: تحريك SL {change:+.1f} نقطة لحماية الأرباح"

        elif reason == DecisionReason.BREAKEVEN:
            return f"نقل SL لنقطة التعادل (Breakeven)"

        elif reason == DecisionReason.ATR_BASED:
            atr = analysis.indicators_at_decision.get('ATR_14', 0)
            return f"SL بناءً على ATR ({atr*10000:.1f} نقطة)"

        return f"تغيير SL بـ {change:+.1f} نقطة"

    def _generate_tp_explanation(self, analysis: DecisionAnalysis, trade_type: str) -> str:
        """توليد شرح تغيير TP"""
        reason = analysis.primary_reason
        change = analysis.change_pips

        if reason == DecisionReason.EXTEND_PROFIT:
            return f"تمديد الهدف {abs(change):.1f} نقطة للمزيد من الربح"

        elif reason == DecisionReason.REDUCE_TARGET:
            return f"تقليل الهدف {abs(change):.1f} نقطة"

        return f"تغيير TP بـ {change:+.1f} نقطة"

    def _update_statistics(self, analysis: DecisionAnalysis):
        """تحديث الإحصائيات"""
        key = f"{analysis.event_type}_{analysis.trade_type}"

        for ind_name, ind_value in analysis.indicators_at_decision.items():
            if not pd.isna(ind_value):
                self._indicator_stats[key][ind_name].append(ind_value)

    def generate_rules(self) -> Dict[str, List[PatternRule]]:
        """توليد القواعد من الأنماط المكتشفة"""
        self.rules = {
            'entry_buy': [],
            'entry_sell': [],
            'modify_sl': [],
            'modify_tp': [],
            'exit': []
        }

        # تجميع حسب النوع والسبب
        by_reason: Dict[str, List[DecisionAnalysis]] = defaultdict(list)

        for dec in self.decisions:
            key = f"{dec.event_type}_{dec.trade_type}_{dec.primary_reason.name}"
            by_reason[key].append(dec)

        # توليد قاعدة لكل مجموعة
        for key, decisions in by_reason.items():
            if len(decisions) < 3:
                continue

            rule = self._create_rule_from_decisions(key, decisions)
            if rule:
                # تصنيف القاعدة
                if "OPEN_BUY" in key:
                    self.rules['entry_buy'].append(rule)
                elif "OPEN_SELL" in key:
                    self.rules['entry_sell'].append(rule)
                elif "MODIFY_SL" in key:
                    self.rules['modify_sl'].append(rule)
                elif "MODIFY_TP" in key:
                    self.rules['modify_tp'].append(rule)
                elif "CLOSE" in key:
                    self.rules['exit'].append(rule)

        return self.rules

    def _create_rule_from_decisions(
            self, key: str, decisions: List[DecisionAnalysis]
    ) -> Optional[PatternRule]:
        """إنشاء قاعدة من مجموعة قرارات"""
        if not decisions:
            return None

        # استخراج المؤشرات الأكثر تكراراً
        all_indicators = defaultdict(list)

        for dec in decisions:
            for ind_name, ind_value in dec.indicators_at_decision.items():
                if not pd.isna(ind_value):
                    all_indicators[ind_name].append(ind_value)

        # إيجاد المؤشر الأكثر ثباتاً
        best_indicator = None
        best_consistency = 0
        best_value = 0
        best_condition = ""

        for ind_name, values in all_indicators.items():
            if len(values) < 3:
                continue

            mean_val = statistics.mean(values)
            std_val = statistics.stdev(values) if len(values) > 1 else float('inf')

            # حساب الثبات
            if std_val > 0:
                consistency = 1 - (std_val / abs(mean_val)) if mean_val != 0 else 0
            else:
                consistency = 1

            if consistency > best_consistency:
                best_consistency = consistency
                best_indicator = ind_name
                best_value = mean_val

                # تحديد الشرط
                if 'RSI' in ind_name:
                    if mean_val < 40:
                        best_condition = f"{ind_name} < {mean_val + std_val:.1f}"
                    else:
                        best_condition = f"{ind_name} > {mean_val - std_val:.1f}"
                else:
                    if mean_val > 0:
                        best_condition = f"{ind_name} > {mean_val - std_val:.4f}"
                    else:
                        best_condition = f"{ind_name} < {mean_val + std_val:.4f}"

        if not best_indicator:
            return None

        # السبب الأكثر تكراراً
        reason_counts = defaultdict(int)
        for dec in decisions:
            reason_counts[dec.primary_reason] += 1
        primary_reason = max(reason_counts, key=reason_counts.get)

        # توليد الكود
        mq4_code = self._generate_mq4_condition(best_indicator, best_condition)

        return PatternRule(
            name=f"{primary_reason.name}_{best_indicator}",
            description=decisions[0].explanation,
            condition=best_condition,
            mq4_code=mq4_code,
            confidence=best_consistency,
            occurrences=len(decisions),
            examples=decisions[:3]
        )

    def _generate_mq4_condition(self, indicator: str, condition: str) -> str:
        """توليد كود MQ4 للشرط"""
        indicator_map = {
            'RSI_14': 'iRSI(NULL, 0, 14, PRICE_CLOSE, 0)',
            'RSI_7': 'iRSI(NULL, 0, 7, PRICE_CLOSE, 0)',
            'MACD': 'iMACD(NULL, 0, 12, 26, 9, PRICE_CLOSE, MODE_MAIN, 0)',
            'ATR_14': 'iATR(NULL, 0, 14, 0)',
            'BB_PERCENT': '(Close[0] - iBands(NULL,0,20,2,0,PRICE_CLOSE,MODE_LOWER,0)) / (iBands(NULL,0,20,2,0,PRICE_CLOSE,MODE_UPPER,0) - iBands(NULL,0,20,2,0,PRICE_CLOSE,MODE_LOWER,0))',
        }

        mq4_indicator = indicator_map.get(indicator, indicator)

        # استخراج العملية والقيمة
        import re
        match = re.match(r'(\w+)\s*([<>=]+)\s*([\d.-]+)', condition)
        if match:
            _, op, value = match.groups()
            return f"{mq4_indicator} {op} {value}"

        return f"// {condition}"

    def get_summary(self) -> Dict[str, Any]:
        """ملخص التحليل"""
        reason_counts = defaultdict(int)
        for dec in self.decisions:
            reason_counts[dec.primary_reason.name] += 1

        return {
            'total_decisions': len(self.decisions),
            'reason_distribution': dict(reason_counts),
            'rules_generated': {
                k: len(v) for k, v in self.rules.items()
            },
            'average_confidence': statistics.mean(
                [d.confidence for d in self.decisions]
            ) if self.decisions else 0
        }


if __name__ == "__main__":
    # اختبار
    analyzer = DecisionAnalyzer()

    # محاكاة قرارات
    for i in range(20):
        analysis = analyzer.analyze_decision(
            event_type="OPEN",
            trade_type="BUY",
            ticket=1000 + i,
            timestamp=datetime.now(),
            price=1.0850,
            indicators={
                'RSI_14': 25 + i,
                'MACD': -0.001,
                'BB_PERCENT': 0.1 + i * 0.02,
                'ATR_14': 0.0012
            }
        )
        print(f"📝 {analysis.primary_reason.value}: {analysis.explanation}")

    # توليد القواعد
    rules = analyzer.generate_rules()
    summary = analyzer.get_summary()

    print(f"\n📊 الملخص:")
    print(f"  القرارات: {summary['total_decisions']}")
    print(f"  القواعد: {summary['rules_generated']}")
