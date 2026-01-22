"""
Pattern Detector
يكتشف الأنماط بين قرارات البوت والمؤشرات الفنية
"""

import json
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import statistics

import numpy as np
import pandas as pd
from loguru import logger

from ..vision.models import (
    BotDecision, DecisionType, PatternMatch, StrategyHypothesis, TradeType
)
from ..market.indicators import IndicatorSnapshot


@dataclass
class DecisionRecord:
    """سجل قرار مع المؤشرات"""
    decision: BotDecision
    indicators: Dict[str, float]
    price: float
    timestamp: datetime


@dataclass
class CorrelationResult:
    """نتيجة correlation بين مؤشر وقرار"""
    indicator_name: str
    decision_type: DecisionType
    trade_type: Optional[TradeType]

    # إحصائيات
    mean_value: float              # متوسط قيمة المؤشر عند القرار
    std_value: float               # الانحراف المعياري
    min_value: float
    max_value: float

    # الشرط المُستنتَج
    condition: str                 # '>', '<', 'between', etc.
    threshold: float               # القيمة الحدية
    threshold_high: Optional[float] = None  # للـ between

    # قوة الارتباط
    correlation: float             # 0 to 1
    occurrences: int               # عدد المرات


class PatternDetector:
    """
    يكتشف الأنماط بين قرارات البوت والمؤشرات
    """

    # المؤشرات المهمة للتحليل
    KEY_INDICATORS = [
        'RSI_14', 'RSI_7', 'RSI_21',
        'STOCH_K', 'STOCH_D',
        'MACD', 'MACD_SIGNAL', 'MACD_HIST',
        'ADX_14', 'PLUS_DI', 'MINUS_DI',
        'CCI_20', 'CCI_14',
        'WILLIAMS_R_14',
        'BB_PERCENT', 'BB_WIDTH',
        'ATR_14',
        'MOM_10', 'MOM_14',
        'SMA_20', 'SMA_50', 'EMA_20', 'EMA_50',
        'AROON_OSC',
    ]

    def __init__(self, confidence_threshold: float = 0.6):
        self.confidence_threshold = confidence_threshold

        # سجلات القرارات
        self._records: List[DecisionRecord] = []

        # نتائج التحليل
        self._correlations: Dict[str, List[CorrelationResult]] = defaultdict(list)

        # الفرضيات المُستنتَجة
        self._hypotheses: List[StrategyHypothesis] = []

    def add_decision(
            self,
            decision: BotDecision,
            indicators: IndicatorSnapshot
    ):
        """
        يضيف قرار مع المؤشرات المرتبطة
        """
        record = DecisionRecord(
            decision=decision,
            indicators=indicators.indicators,
            price=indicators.price,
            timestamp=indicators.timestamp
        )
        self._records.append(record)

        logger.info(
            f"📝 تم تسجيل قرار: {decision.decision_type.value} "
            f"مع {len(indicators.indicators)} مؤشر"
        )

    def analyze(self) -> List[StrategyHypothesis]:
        """
        يحلل جميع القرارات ويستنتج الاستراتيجية
        """
        if len(self._records) < 5:
            logger.warning("عدد القرارات قليل للتحليل (أقل من 5)")
            return []

        logger.info(f"🔍 بدء تحليل {len(self._records)} قرار...")

        # تجميع القرارات حسب النوع
        grouped = self._group_by_decision_type()

        # تحليل كل نوع قرار
        for dec_type, records in grouped.items():
            if len(records) >= 3:  # الحد الأدنى للتحليل
                self._analyze_decision_type(dec_type, records)

        # بناء الفرضيات
        self._build_hypotheses()

        return self._hypotheses

    def _group_by_decision_type(self) -> Dict[str, List[DecisionRecord]]:
        """
        يجمع القرارات حسب النوع
        """
        grouped = defaultdict(list)

        for record in self._records:
            key = record.decision.decision_type.value

            # إضافة نوع الصفقة للتمييز بين buy و sell
            if record.decision.trade_info:
                key += f"_{record.decision.trade_info.trade_type.value}"

            grouped[key].append(record)

        return grouped

    def _analyze_decision_type(
            self,
            decision_key: str,
            records: List[DecisionRecord]
    ):
        """
        يحلل نوع قرار معين
        """
        logger.info(f"  📊 تحليل {decision_key}: {len(records)} قرار")

        for indicator in self.KEY_INDICATORS:
            values = []

            for record in records:
                if indicator in record.indicators:
                    val = record.indicators[indicator]
                    if not np.isnan(val):
                        values.append(val)

            if len(values) >= 3:
                correlation = self._calculate_correlation(
                    indicator, decision_key, values
                )
                if correlation and correlation.correlation >= self.confidence_threshold:
                    self._correlations[decision_key].append(correlation)
                    logger.info(
                        f"    ✅ {indicator}: {correlation.condition} {correlation.threshold:.4f} "
                        f"(ثقة: {correlation.correlation:.2%})"
                    )

    def _calculate_correlation(
            self,
            indicator: str,
            decision_key: str,
            values: List[float]
    ) -> Optional[CorrelationResult]:
        """
        يحسب الارتباط بين مؤشر وقرار
        """
        if len(values) < 3:
            return None

        mean_val = statistics.mean(values)
        std_val = statistics.stdev(values) if len(values) > 1 else 0
        min_val = min(values)
        max_val = max(values)

        # تحديد الشرط
        condition, threshold, threshold_high, correlation = self._determine_condition(
            indicator, values
        )

        # استخراج نوع القرار ونوع الصفقة
        parts = decision_key.split('_')
        dec_type = DecisionType(parts[0])
        trade_type = None
        if len(parts) > 1 and parts[1] in ['buy', 'sell']:
            trade_type = TradeType(parts[1])

        return CorrelationResult(
            indicator_name=indicator,
            decision_type=dec_type,
            trade_type=trade_type,
            mean_value=mean_val,
            std_value=std_val,
            min_value=min_val,
            max_value=max_val,
            condition=condition,
            threshold=threshold,
            threshold_high=threshold_high,
            correlation=correlation,
            occurrences=len(values)
        )

    def _determine_condition(
            self,
            indicator: str,
            values: List[float]
    ) -> Tuple[str, float, Optional[float], float]:
        """
        يحدد الشرط الأنسب للمؤشر
        """
        mean_val = statistics.mean(values)
        std_val = statistics.stdev(values) if len(values) > 1 else 0

        # معرفة نطاق المؤشر
        indicator_ranges = {
            'RSI': (0, 100),
            'STOCH': (0, 100),
            'WILLIAMS': (-100, 0),
            'CCI': (-200, 200),
            'BB_PERCENT': (0, 1),
            'ADX': (0, 100),
        }

        # تحديد نوع الشرط بناءً على التوزيع
        range_key = next(
            (k for k in indicator_ranges if k in indicator.upper()),
            None
        )

        if range_key:
            low, high = indicator_ranges[range_key]
            mid = (low + high) / 2

            # إذا التجمع في الطرف السفلي
            if mean_val < mid - (high - low) * 0.2:
                threshold = mean_val + std_val
                # نسبة القيم تحت الـ threshold
                below_count = sum(1 for v in values if v < threshold)
                correlation = below_count / len(values)
                return '<', round(threshold, 4), None, correlation

            # إذا التجمع في الطرف العلوي
            elif mean_val > mid + (high - low) * 0.2:
                threshold = mean_val - std_val
                above_count = sum(1 for v in values if v > threshold)
                correlation = above_count / len(values)
                return '>', round(threshold, 4), None, correlation

            # التجمع في المنتصف
            else:
                low_threshold = mean_val - std_val
                high_threshold = mean_val + std_val
                between_count = sum(
                    1 for v in values if low_threshold <= v <= high_threshold
                )
                correlation = between_count / len(values)
                return 'between', round(low_threshold, 4), round(high_threshold, 4), correlation

        # للمؤشرات بدون نطاق محدد
        threshold = mean_val
        # حساب correlation بناءً على القرب من المتوسط
        within_std = sum(
            1 for v in values if abs(v - mean_val) <= std_val
        )
        correlation = within_std / len(values)

        if std_val < abs(mean_val) * 0.1:  # تجمع ضيق
            return '==', round(mean_val, 4), None, correlation
        elif mean_val > 0:
            return '>', round(mean_val - std_val, 4), None, correlation
        else:
            return '<', round(mean_val + std_val, 4), None, correlation

    def _build_hypotheses(self):
        """
        يبني الفرضيات من الارتباطات
        """
        self._hypotheses.clear()

        # فرضية لكل نوع قرار
        for decision_key, correlations in self._correlations.items():
            if not correlations:
                continue

            # ترتيب حسب قوة الارتباط
            sorted_corrs = sorted(
                correlations,
                key=lambda x: x.correlation,
                reverse=True
            )

            # أخذ أقوى 5 ارتباطات
            top_corrs = sorted_corrs[:5]

            # تحديد نوع القرار
            parts = decision_key.split('_')
            dec_type = parts[0]

            if dec_type == 'open_trade':
                trade_type = parts[1] if len(parts) > 1 else 'unknown'
                hypothesis = self._build_entry_hypothesis(trade_type, top_corrs)
            elif dec_type in ['close_trade', 'modify_sl', 'modify_tp']:
                hypothesis = self._build_exit_hypothesis(dec_type, top_corrs)
            else:
                continue

            if hypothesis:
                self._hypotheses.append(hypothesis)

    def _build_entry_hypothesis(
            self,
            trade_type: str,
            correlations: List[CorrelationResult]
    ) -> Optional[StrategyHypothesis]:
        """
        يبني فرضية دخول
        """
        entry_conditions = []

        for corr in correlations:
            pattern = PatternMatch(
                pattern_name=f"{trade_type}_entry_{corr.indicator_name}",
                indicator_name=corr.indicator_name,
                indicator_value=corr.mean_value,
                condition=corr.condition,
                threshold=corr.threshold,
                correlation=corr.correlation,
                occurrences=corr.occurrences,
                confidence=corr.correlation
            )
            entry_conditions.append(pattern)

        if not entry_conditions:
            return None

        total_confidence = statistics.mean([c.confidence for c in entry_conditions])

        return StrategyHypothesis(
            name=f"{trade_type.upper()}_Strategy",
            description=f"استراتيجية {trade_type} مُستنتَجة من {len(self._records)} قرار",
            entry_conditions=entry_conditions,
            total_trades_analyzed=len(self._records),
            matching_trades=sum(c.occurrences for c in entry_conditions) // len(entry_conditions),
            confidence=total_confidence
        )

    def _build_exit_hypothesis(
            self,
            exit_type: str,
            correlations: List[CorrelationResult]
    ) -> Optional[StrategyHypothesis]:
        """
        يبني فرضية خروج
        """
        exit_conditions = []

        for corr in correlations:
            pattern = PatternMatch(
                pattern_name=f"{exit_type}_{corr.indicator_name}",
                indicator_name=corr.indicator_name,
                indicator_value=corr.mean_value,
                condition=corr.condition,
                threshold=corr.threshold,
                correlation=corr.correlation,
                occurrences=corr.occurrences,
                confidence=corr.correlation
            )
            exit_conditions.append(pattern)

        if not exit_conditions:
            return None

        total_confidence = statistics.mean([c.confidence for c in exit_conditions])

        return StrategyHypothesis(
            name=f"{exit_type.upper()}_Logic",
            description=f"منطق {exit_type} مُستنتَج",
            exit_conditions=exit_conditions,
            total_trades_analyzed=len(self._records),
            confidence=total_confidence
        )

    def get_hypotheses(self) -> List[StrategyHypothesis]:
        """
        يرجع الفرضيات المُستنتَجة
        """
        return self._hypotheses

    def get_statistics(self) -> Dict[str, Any]:
        """
        يرجع إحصائيات التحليل
        """
        return {
            'total_decisions': len(self._records),
            'decision_types': {
                k: len(v) for k, v in self._group_by_decision_type().items()
            },
            'correlations_found': sum(
                len(v) for v in self._correlations.values()
            ),
            'hypotheses_generated': len(self._hypotheses),
            'average_confidence': statistics.mean(
                [h.confidence for h in self._hypotheses]
            ) if self._hypotheses else 0
        }

    def export_analysis(self, filepath: str):
        """
        يصدر التحليل لملف JSON
        """
        data = {
            'statistics': self.get_statistics(),
            'hypotheses': [h.to_dict() for h in self._hypotheses],
            'correlations': {
                k: [
                    {
                        'indicator': c.indicator_name,
                        'condition': c.condition,
                        'threshold': c.threshold,
                        'correlation': c.correlation,
                        'occurrences': c.occurrences
                    }
                    for c in v
                ]
                for k, v in self._correlations.items()
            }
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.info(f"💾 تم تصدير التحليل: {filepath}")


if __name__ == "__main__":
    # اختبار
    import sys
    from datetime import datetime, timedelta

    logger.remove()
    logger.add(sys.stderr, level="DEBUG")

    detector = PatternDetector()

    # بيانات وهمية للاختبار
    for i in range(20):
        decision = BotDecision(
            timestamp=datetime.now() - timedelta(hours=i),
            decision_type=DecisionType.OPEN_TRADE,
            trade_info=None  # سيتم تعبئته في الاستخدام الفعلي
        )

        # مؤشرات وهمية
        indicators = IndicatorSnapshot(
            timestamp=pd.Timestamp.now(),
            price=1.08500 + i * 0.0001,
            indicators={
                'RSI_14': 30 + i * 2,  # RSI منخفض
                'MACD': -0.001 + i * 0.0001,
                'BB_PERCENT': 0.1 + i * 0.02,
            }
        )

        detector.add_decision(decision, indicators)

    # تحليل
    hypotheses = detector.analyze()

    print(f"\n📊 نتائج التحليل:")
    print(f"   القرارات: {detector.get_statistics()['total_decisions']}")
    print(f"   الفرضيات: {len(hypotheses)}")

    for h in hypotheses:
        print(f"\n🎯 {h.name}:")
        print(f"   الوصف: {h.description}")
        print(f"   الثقة: {h.confidence:.2%}")
        for cond in h.entry_conditions:
            print(f"   - {cond.indicator_name} {cond.condition} {cond.threshold}")
