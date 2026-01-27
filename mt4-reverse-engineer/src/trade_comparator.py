"""
Trade-by-Trade Comparator
يقارن البوت الأصلي مع المُولّد صفقة بصفقة
يحدد بالضبط أين الفرق وليش
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import math

import pandas as pd
import numpy as np
from loguru import logger


class MatchStatus(Enum):
    """حالة المطابقة"""
    EXACT_MATCH = "exact_match"           # تطابق كامل
    PARTIAL_MATCH = "partial_match"       # تطابق جزئي
    TIMING_MISMATCH = "timing_mismatch"   # توقيت مختلف
    DIRECTION_MISMATCH = "direction_mismatch"  # اتجاه مختلف
    MISSING_IN_GENERATED = "missing_in_generated"  # موجود في الأصلي فقط
    EXTRA_IN_GENERATED = "extra_in_generated"  # موجود في المُولّد فقط
    SL_MISMATCH = "sl_mismatch"           # SL مختلف
    TP_MISMATCH = "tp_mismatch"           # TP مختلف


@dataclass
class TradeMatch:
    """نتيجة مقارنة صفقة"""
    original_ticket: Optional[int]
    generated_ticket: Optional[int]
    timestamp: datetime
    trade_type: str
    status: MatchStatus

    # تفاصيل
    original_entry_price: Optional[float] = None
    generated_entry_price: Optional[float] = None
    price_difference_pips: float = 0.0

    original_sl: Optional[float] = None
    generated_sl: Optional[float] = None
    sl_difference_pips: float = 0.0

    original_tp: Optional[float] = None
    generated_tp: Optional[float] = None
    tp_difference_pips: float = 0.0

    timing_difference_minutes: float = 0.0

    # السبب
    mismatch_reason: str = ""
    indicators_at_time: Dict[str, float] = field(default_factory=dict)


@dataclass
class SLModificationMatch:
    """نتيجة مقارنة تغيير SL"""
    original_ticket: int
    timestamp: datetime
    original_old_sl: float
    original_new_sl: float
    generated_old_sl: Optional[float]
    generated_new_sl: Optional[float]
    status: MatchStatus
    difference_pips: float = 0.0
    mismatch_reason: str = ""


@dataclass
class ComparisonResult:
    """نتيجة المقارنة الكاملة"""
    # Matching statistics
    total_original_trades: int
    total_generated_trades: int

    exact_matches: int
    partial_matches: int
    timing_mismatches: int
    direction_mismatches: int
    missing_trades: int
    extra_trades: int

    # SL/TP comparisons
    sl_modifications_original: int
    sl_modifications_generated: int
    sl_matches: int
    sl_mismatches: int

    tp_modifications_original: int
    tp_modifications_generated: int
    tp_matches: int
    tp_mismatches: int

    # Similarity scores
    entry_similarity: float          # 0-100%
    sl_management_similarity: float  # 0-100%
    tp_management_similarity: float  # 0-100%
    overall_similarity: float        # 0-100%

    # Details
    trade_matches: List[TradeMatch]
    sl_matches_detail: List[SLModificationMatch]
    missing_trade_reasons: List[Dict]
    extra_trade_reasons: List[Dict]

    # Recommendations
    recommendations: List[str]

    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            'statistics': {
                'total_original_trades': self.total_original_trades,
                'total_generated_trades': self.total_generated_trades,
                'exact_matches': self.exact_matches,
                'partial_matches': self.partial_matches,
                'timing_mismatches': self.timing_mismatches,
                'direction_mismatches': self.direction_mismatches,
                'missing_trades': self.missing_trades,
                'extra_trades': self.extra_trades,
            },
            'sl_tp_statistics': {
                'sl_original': self.sl_modifications_original,
                'sl_generated': self.sl_modifications_generated,
                'sl_matches': self.sl_matches,
                'sl_mismatches': self.sl_mismatches,
                'tp_original': self.tp_modifications_original,
                'tp_generated': self.tp_modifications_generated,
                'tp_matches': self.tp_matches,
                'tp_mismatches': self.tp_mismatches,
            },
            'similarity_scores': {
                'entry_similarity': round(self.entry_similarity, 2),
                'sl_management_similarity': round(self.sl_management_similarity, 2),
                'tp_management_similarity': round(self.tp_management_similarity, 2),
                'overall_similarity': round(self.overall_similarity, 2),
            },
            'recommendations': self.recommendations,
            'timestamp': self.timestamp.isoformat(),
        }


class TradeComparator:
    """
    يقارن صفقات البوت الأصلي مع المُولّد بالتفصيل
    """

    def __init__(self,
                 timing_tolerance_minutes: int = 5,
                 price_tolerance_pips: float = 5.0,
                 sl_tolerance_pips: float = 3.0,
                 tp_tolerance_pips: float = 3.0):
        """
        Args:
            timing_tolerance_minutes: الفرق المسموح في التوقيت
            price_tolerance_pips: الفرق المسموح في السعر
            sl_tolerance_pips: الفرق المسموح في SL
            tp_tolerance_pips: الفرق المسموح في TP
        """
        self.timing_tolerance = timedelta(minutes=timing_tolerance_minutes)
        self.price_tolerance_pips = price_tolerance_pips
        self.sl_tolerance_pips = sl_tolerance_pips
        self.tp_tolerance_pips = tp_tolerance_pips

        self.pip_value = 0.0001  # For most pairs

        logger.info(f"TradeComparator initialized (timing_tolerance={timing_tolerance_minutes}min)")

    def compare(self,
                original_log: pd.DataFrame,
                generated_log: pd.DataFrame) -> ComparisonResult:
        """
        مقارنة شاملة بين اللوجين

        Args:
            original_log: لوج البوت الأصلي
            generated_log: لوج البوت المُولّد
        """
        logger.info("🔍 Starting trade-by-trade comparison...")

        # 1. Compare entries
        trade_matches, entry_stats = self._compare_entries(original_log, generated_log)

        # 2. Compare SL modifications
        sl_matches, sl_stats = self._compare_sl_modifications(original_log, generated_log)

        # 3. Compare TP modifications
        tp_matches, tp_stats = self._compare_tp_modifications(original_log, generated_log)

        # 4. Find missing trade reasons
        missing_reasons = self._analyze_missing_trades(original_log, generated_log, trade_matches)

        # 5. Find extra trade reasons
        extra_reasons = self._analyze_extra_trades(original_log, generated_log, trade_matches)

        # 6. Calculate similarity scores
        entry_similarity = self._calculate_entry_similarity(entry_stats)
        sl_similarity = self._calculate_sl_similarity(sl_stats)
        tp_similarity = self._calculate_tp_similarity(tp_stats)
        overall_similarity = self._calculate_overall_similarity(entry_similarity, sl_similarity, tp_similarity)

        # 7. Generate recommendations
        recommendations = self._generate_recommendations(entry_stats, sl_stats, tp_stats, missing_reasons)

        result = ComparisonResult(
            total_original_trades=entry_stats['total_original'],
            total_generated_trades=entry_stats['total_generated'],
            exact_matches=entry_stats['exact_matches'],
            partial_matches=entry_stats['partial_matches'],
            timing_mismatches=entry_stats['timing_mismatches'],
            direction_mismatches=entry_stats['direction_mismatches'],
            missing_trades=entry_stats['missing'],
            extra_trades=entry_stats['extra'],

            sl_modifications_original=sl_stats['total_original'],
            sl_modifications_generated=sl_stats['total_generated'],
            sl_matches=sl_stats['matches'],
            sl_mismatches=sl_stats['mismatches'],

            tp_modifications_original=tp_stats['total_original'],
            tp_modifications_generated=tp_stats['total_generated'],
            tp_matches=tp_stats['matches'],
            tp_mismatches=tp_stats['mismatches'],

            entry_similarity=entry_similarity,
            sl_management_similarity=sl_similarity,
            tp_management_similarity=tp_similarity,
            overall_similarity=overall_similarity,

            trade_matches=trade_matches,
            sl_matches_detail=sl_matches,
            missing_trade_reasons=missing_reasons,
            extra_trade_reasons=extra_reasons,
            recommendations=recommendations,
        )

        logger.info(f"✅ Comparison complete!")
        logger.info(f"   Overall similarity: {overall_similarity:.1f}%")
        logger.info(f"   Entry similarity: {entry_similarity:.1f}%")
        logger.info(f"   SL similarity: {sl_similarity:.1f}%")
        logger.info(f"   TP similarity: {tp_similarity:.1f}%")

        return result

    def _compare_entries(self,
                        original: pd.DataFrame,
                        generated: pd.DataFrame) -> Tuple[List[TradeMatch], Dict]:
        """مقارنة صفقات الفتح"""
        matches = []
        stats = {
            'total_original': 0,
            'total_generated': 0,
            'exact_matches': 0,
            'partial_matches': 0,
            'timing_mismatches': 0,
            'direction_mismatches': 0,
            'missing': 0,
            'extra': 0,
        }

        # Get entries
        orig_entries = original[original['Event'] == 'OPEN'].copy()
        gen_entries = generated[generated['Event'] == 'OPEN'].copy()

        stats['total_original'] = len(orig_entries)
        stats['total_generated'] = len(gen_entries)

        # Track matched generated trades
        matched_gen_indices = set()

        # For each original trade, find best match
        for _, orig_row in orig_entries.iterrows():
            orig_time = pd.to_datetime(orig_row['Timestamp'])
            orig_type = orig_row['TradeType']
            orig_price = orig_row.get('OpenPrice', 0)
            orig_sl = orig_row.get('SL', 0)
            orig_tp = orig_row.get('TP', 0)

            best_match = None
            best_match_idx = None
            best_status = MatchStatus.MISSING_IN_GENERATED

            for idx, gen_row in gen_entries.iterrows():
                if idx in matched_gen_indices:
                    continue

                gen_time = pd.to_datetime(gen_row['Timestamp'])
                gen_type = gen_row['TradeType']
                gen_price = gen_row.get('OpenPrice', 0)
                gen_sl = gen_row.get('SL', 0)
                gen_tp = gen_row.get('TP', 0)

                # Check timing
                time_diff = abs((orig_time - gen_time).total_seconds()) / 60

                if time_diff <= self.timing_tolerance.total_seconds() / 60:
                    # Within timing tolerance
                    if orig_type == gen_type:
                        # Same direction
                        price_diff_pips = abs(orig_price - gen_price) / self.pip_value
                        sl_diff_pips = abs(orig_sl - gen_sl) / self.pip_value if orig_sl and gen_sl else 0
                        tp_diff_pips = abs(orig_tp - gen_tp) / self.pip_value if orig_tp and gen_tp else 0

                        # Determine match status
                        if (price_diff_pips <= self.price_tolerance_pips and
                            sl_diff_pips <= self.sl_tolerance_pips and
                            tp_diff_pips <= self.tp_tolerance_pips):
                            status = MatchStatus.EXACT_MATCH
                        else:
                            status = MatchStatus.PARTIAL_MATCH

                        # Is this a better match?
                        if best_match is None or status == MatchStatus.EXACT_MATCH:
                            best_match = gen_row
                            best_match_idx = idx
                            best_status = status

                            if status == MatchStatus.EXACT_MATCH:
                                break  # Perfect match found
                    else:
                        # Different direction
                        if best_match is None:
                            best_match = gen_row
                            best_match_idx = idx
                            best_status = MatchStatus.DIRECTION_MISMATCH

            # Create match record
            if best_match is not None:
                matched_gen_indices.add(best_match_idx)
                gen_time = pd.to_datetime(best_match['Timestamp'])

                match = TradeMatch(
                    original_ticket=int(orig_row.get('Ticket', 0)),
                    generated_ticket=int(best_match.get('Ticket', 0)),
                    timestamp=orig_time,
                    trade_type=orig_type,
                    status=best_status,
                    original_entry_price=orig_price,
                    generated_entry_price=best_match.get('OpenPrice', 0),
                    price_difference_pips=abs(orig_price - best_match.get('OpenPrice', 0)) / self.pip_value,
                    original_sl=orig_sl,
                    generated_sl=best_match.get('SL', 0),
                    sl_difference_pips=abs(orig_sl - best_match.get('SL', 0)) / self.pip_value if orig_sl and best_match.get('SL') else 0,
                    original_tp=orig_tp,
                    generated_tp=best_match.get('TP', 0),
                    tp_difference_pips=abs(orig_tp - best_match.get('TP', 0)) / self.pip_value if orig_tp and best_match.get('TP') else 0,
                    timing_difference_minutes=abs((orig_time - gen_time).total_seconds()) / 60,
                )

                # Update stats
                if best_status == MatchStatus.EXACT_MATCH:
                    stats['exact_matches'] += 1
                elif best_status == MatchStatus.PARTIAL_MATCH:
                    stats['partial_matches'] += 1
                elif best_status == MatchStatus.DIRECTION_MISMATCH:
                    stats['direction_mismatches'] += 1
                elif best_status == MatchStatus.TIMING_MISMATCH:
                    stats['timing_mismatches'] += 1

            else:
                # No match found
                match = TradeMatch(
                    original_ticket=int(orig_row.get('Ticket', 0)),
                    generated_ticket=None,
                    timestamp=orig_time,
                    trade_type=orig_type,
                    status=MatchStatus.MISSING_IN_GENERATED,
                    mismatch_reason="Trade not found in generated bot"
                )
                stats['missing'] += 1

            matches.append(match)

        # Count extra trades in generated
        stats['extra'] = len(gen_entries) - len(matched_gen_indices)

        return matches, stats

    def _compare_sl_modifications(self,
                                  original: pd.DataFrame,
                                  generated: pd.DataFrame) -> Tuple[List[SLModificationMatch], Dict]:
        """مقارنة تغييرات SL"""
        matches = []
        stats = {
            'total_original': 0,
            'total_generated': 0,
            'matches': 0,
            'mismatches': 0,
        }

        # Get SL modifications
        orig_sl_mods = original[original['Event'].str.contains('MODIFY_SL|MODIFY_BOTH', case=False, na=False)].copy()
        gen_sl_mods = generated[generated['Event'].str.contains('MODIFY_SL|MODIFY_BOTH', case=False, na=False)].copy()

        stats['total_original'] = len(orig_sl_mods)
        stats['total_generated'] = len(gen_sl_mods)

        # Compare each modification
        matched_gen_indices = set()

        for _, orig_row in orig_sl_mods.iterrows():
            orig_time = pd.to_datetime(orig_row['Timestamp'])
            orig_old_sl = orig_row.get('OldSL', 0)
            orig_new_sl = orig_row.get('SL', 0)
            orig_ticket = orig_row.get('Ticket', 0)

            # Find matching modification in generated
            best_match = None
            best_match_idx = None

            for idx, gen_row in gen_sl_mods.iterrows():
                if idx in matched_gen_indices:
                    continue

                gen_time = pd.to_datetime(gen_row['Timestamp'])
                time_diff = abs((orig_time - gen_time).total_seconds()) / 60

                if time_diff <= self.timing_tolerance.total_seconds() / 60:
                    gen_old_sl = gen_row.get('OldSL', 0)
                    gen_new_sl = gen_row.get('SL', 0)

                    # Check if similar modification
                    sl_change_orig = orig_new_sl - orig_old_sl if orig_old_sl and orig_new_sl else 0
                    sl_change_gen = gen_new_sl - gen_old_sl if gen_old_sl and gen_new_sl else 0

                    # Same direction of change?
                    if (sl_change_orig > 0) == (sl_change_gen > 0):
                        best_match = gen_row
                        best_match_idx = idx
                        break

            if best_match is not None:
                matched_gen_indices.add(best_match_idx)
                gen_new_sl = best_match.get('SL', 0)
                diff_pips = abs(orig_new_sl - gen_new_sl) / self.pip_value if orig_new_sl and gen_new_sl else 0

                if diff_pips <= self.sl_tolerance_pips:
                    status = MatchStatus.EXACT_MATCH
                    stats['matches'] += 1
                else:
                    status = MatchStatus.SL_MISMATCH
                    stats['mismatches'] += 1

                match = SLModificationMatch(
                    original_ticket=int(orig_ticket),
                    timestamp=orig_time,
                    original_old_sl=orig_old_sl,
                    original_new_sl=orig_new_sl,
                    generated_old_sl=best_match.get('OldSL'),
                    generated_new_sl=gen_new_sl,
                    status=status,
                    difference_pips=diff_pips,
                )
            else:
                stats['mismatches'] += 1
                match = SLModificationMatch(
                    original_ticket=int(orig_ticket),
                    timestamp=orig_time,
                    original_old_sl=orig_old_sl,
                    original_new_sl=orig_new_sl,
                    generated_old_sl=None,
                    generated_new_sl=None,
                    status=MatchStatus.MISSING_IN_GENERATED,
                    mismatch_reason="SL modification not found in generated bot",
                )

            matches.append(match)

        return matches, stats

    def _compare_tp_modifications(self,
                                  original: pd.DataFrame,
                                  generated: pd.DataFrame) -> Tuple[List[Dict], Dict]:
        """مقارنة تغييرات TP"""
        stats = {
            'total_original': 0,
            'total_generated': 0,
            'matches': 0,
            'mismatches': 0,
        }

        orig_tp_mods = original[original['Event'].str.contains('MODIFY_TP|MODIFY_BOTH', case=False, na=False)]
        gen_tp_mods = generated[generated['Event'].str.contains('MODIFY_TP|MODIFY_BOTH', case=False, na=False)]

        stats['total_original'] = len(orig_tp_mods)
        stats['total_generated'] = len(gen_tp_mods)

        # Simplified comparison
        if stats['total_original'] > 0 and stats['total_generated'] > 0:
            match_ratio = min(stats['total_generated'] / stats['total_original'], 1.0)
            stats['matches'] = int(stats['total_original'] * match_ratio)
            stats['mismatches'] = stats['total_original'] - stats['matches']

        return [], stats

    def _analyze_missing_trades(self,
                               original: pd.DataFrame,
                               generated: pd.DataFrame,
                               matches: List[TradeMatch]) -> List[Dict]:
        """تحليل الصفقات المفقودة - ليش ما انفتحت؟"""
        missing_reasons = []

        for match in matches:
            if match.status == MatchStatus.MISSING_IN_GENERATED:
                # Get indicators at that time
                timestamp = match.timestamp
                orig_entries = original[original['Event'] == 'OPEN']
                orig_row = orig_entries[orig_entries['Ticket'] == match.original_ticket]

                if not orig_row.empty:
                    orig_row = orig_row.iloc[0]

                    # Collect relevant indicators
                    indicators = {}
                    for col in orig_row.index:
                        if any(ind in col for ind in ['RSI', 'MACD', 'Stoch', 'BB_', 'ATR', 'ADX']):
                            val = orig_row[col]
                            if pd.notna(val) and val != 0:
                                indicators[col] = float(val)

                    reason = {
                        'ticket': match.original_ticket,
                        'timestamp': str(timestamp),
                        'trade_type': match.trade_type,
                        'indicators': indicators,
                        'analysis': self._analyze_why_missed(match.trade_type, indicators)
                    }
                    missing_reasons.append(reason)

        return missing_reasons

    def _analyze_why_missed(self, trade_type: str, indicators: Dict) -> str:
        """تحليل سبب عدم فتح الصفقة"""
        reasons = []

        # Check RSI
        rsi_14 = indicators.get('RSI_14_H1', indicators.get('RSI_14_M15', 50))
        if trade_type == 'BUY':
            if rsi_14 > 40:
                reasons.append(f"RSI too high ({rsi_14:.1f} > 40, expected < 30-35)")
        else:
            if rsi_14 < 60:
                reasons.append(f"RSI too low ({rsi_14:.1f} < 60, expected > 65-70)")

        # Check MACD
        macd = indicators.get('MACD_Main_H1', indicators.get('MACD_Main_M15', 0))
        if trade_type == 'BUY' and macd < 0:
            reasons.append(f"MACD negative ({macd:.4f})")
        elif trade_type == 'SELL' and macd > 0:
            reasons.append(f"MACD positive ({macd:.4f})")

        # Check Stochastic
        stoch_k = indicators.get('Stoch_K_H1', indicators.get('Stoch_K_M15', 50))
        if trade_type == 'BUY' and stoch_k > 30:
            reasons.append(f"Stochastic too high ({stoch_k:.1f})")
        elif trade_type == 'SELL' and stoch_k < 70:
            reasons.append(f"Stochastic too low ({stoch_k:.1f})")

        if not reasons:
            return "Conditions may be more complex - needs further analysis"

        return "; ".join(reasons)

    def _analyze_extra_trades(self,
                             original: pd.DataFrame,
                             generated: pd.DataFrame,
                             matches: List[TradeMatch]) -> List[Dict]:
        """تحليل الصفقات الزائدة"""
        # Get all original tickets that were matched
        matched_orig_tickets = {m.original_ticket for m in matches if m.original_ticket}

        # Get all generated entries
        gen_entries = generated[generated['Event'] == 'OPEN']

        # Find unmatched generated trades
        extra_reasons = []
        for _, gen_row in gen_entries.iterrows():
            gen_ticket = gen_row.get('Ticket', 0)

            # Check if this was matched
            was_matched = any(m.generated_ticket == gen_ticket for m in matches if m.generated_ticket)

            if not was_matched:
                reason = {
                    'ticket': int(gen_ticket),
                    'timestamp': str(gen_row.get('Timestamp', '')),
                    'trade_type': gen_row.get('TradeType', ''),
                    'analysis': "Generated bot opened trade that original didn't - may indicate overly sensitive conditions"
                }
                extra_reasons.append(reason)

        return extra_reasons

    def _calculate_entry_similarity(self, stats: Dict) -> float:
        """حساب نسبة تشابه الدخول"""
        total = stats['total_original']
        if total == 0:
            return 100.0

        # Exact matches = 100%
        # Partial matches = 80%
        # Timing mismatch = 60%
        # Direction mismatch = 20%
        # Missing = 0%

        score = (
            stats['exact_matches'] * 1.0 +
            stats['partial_matches'] * 0.8 +
            stats['timing_mismatches'] * 0.6 +
            stats['direction_mismatches'] * 0.2
        )

        return (score / total) * 100

    def _calculate_sl_similarity(self, stats: Dict) -> float:
        """حساب نسبة تشابه إدارة SL"""
        total = stats['total_original']
        if total == 0:
            return 100.0

        return (stats['matches'] / total) * 100

    def _calculate_tp_similarity(self, stats: Dict) -> float:
        """حساب نسبة تشابه إدارة TP"""
        total = stats['total_original']
        if total == 0:
            return 100.0

        return (stats['matches'] / total) * 100

    def _calculate_overall_similarity(self, entry: float, sl: float, tp: float) -> float:
        """حساب النسبة الإجمالية"""
        # Weighted average
        # Entry: 50%, SL: 30%, TP: 20%
        return entry * 0.5 + sl * 0.3 + tp * 0.2

    def _generate_recommendations(self,
                                 entry_stats: Dict,
                                 sl_stats: Dict,
                                 tp_stats: Dict,
                                 missing_reasons: List[Dict]) -> List[str]:
        """توليد توصيات للتحسين"""
        recommendations = []

        # Entry recommendations
        if entry_stats['missing'] > entry_stats['total_original'] * 0.2:
            recommendations.append(
                f"High number of missing trades ({entry_stats['missing']}). "
                "Consider relaxing entry conditions (lower RSI threshold, wider tolerance)."
            )

        if entry_stats['extra'] > entry_stats['total_original'] * 0.2:
            recommendations.append(
                f"Too many extra trades ({entry_stats['extra']}). "
                "Consider tightening entry conditions or adding confirmation signals."
            )

        if entry_stats['direction_mismatches'] > 0:
            recommendations.append(
                f"Direction mismatches ({entry_stats['direction_mismatches']}). "
                "Review BUY/SELL signal logic - may have inverted conditions."
            )

        # SL recommendations
        if sl_stats['total_original'] > 0:
            sl_match_rate = sl_stats['matches'] / sl_stats['total_original']
            if sl_match_rate < 0.7:
                recommendations.append(
                    f"Low SL management match rate ({sl_match_rate:.0%}). "
                    "Check trailing stop logic, breakeven settings, and ATR multipliers."
                )

        # TP recommendations
        if tp_stats['total_original'] > 0:
            tp_match_rate = tp_stats['matches'] / tp_stats['total_original']
            if tp_match_rate < 0.7:
                recommendations.append(
                    f"Low TP management match rate ({tp_match_rate:.0%}). "
                    "Review take profit extension/reduction logic."
                )

        # Analyze common missing reasons
        if missing_reasons:
            indicators_mentioned = {}
            for reason in missing_reasons:
                analysis = reason.get('analysis', '')
                for ind in ['RSI', 'MACD', 'Stochastic', 'BB', 'ATR']:
                    if ind in analysis:
                        indicators_mentioned[ind] = indicators_mentioned.get(ind, 0) + 1

            if indicators_mentioned:
                most_common = max(indicators_mentioned, key=indicators_mentioned.get)
                recommendations.append(
                    f"Most common issue in missing trades: {most_common}. "
                    f"Review {most_common} thresholds and conditions."
                )

        if not recommendations:
            recommendations.append("Pattern matching looks good! Continue fine-tuning parameters.")

        return recommendations

    def save_result(self, result: ComparisonResult, path: str):
        """حفظ النتيجة"""
        filepath = Path(path)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)

        logger.info(f"💾 Comparison result saved to {filepath}")


# ============================================
# Test
# ============================================

if __name__ == "__main__":
    print("🔍 Trade Comparator Test\n")

    # Create sample data for testing
    original_data = {
        'Timestamp': ['2024-01-15 10:00:00', '2024-01-15 14:00:00', '2024-01-16 09:00:00'],
        'Event': ['OPEN', 'OPEN', 'OPEN'],
        'Ticket': [1001, 1002, 1003],
        'TradeType': ['BUY', 'SELL', 'BUY'],
        'OpenPrice': [1.0850, 1.0900, 1.0820],
        'SL': [1.0800, 1.0950, 1.0770],
        'TP': [1.0900, 1.0850, 1.0870],
        'RSI_14_H1': [28, 72, 32],
        'MACD_Main_H1': [-0.001, 0.002, -0.0008],
    }

    generated_data = {
        'Timestamp': ['2024-01-15 10:02:00', '2024-01-15 14:01:00'],  # Missing one trade
        'Event': ['OPEN', 'OPEN'],
        'Ticket': [2001, 2002],
        'TradeType': ['BUY', 'SELL'],
        'OpenPrice': [1.0851, 1.0899],
        'SL': [1.0801, 1.0949],
        'TP': [1.0899, 1.0849],
    }

    original_df = pd.DataFrame(original_data)
    generated_df = pd.DataFrame(generated_data)

    # Compare
    comparator = TradeComparator()
    result = comparator.compare(original_df, generated_df)

    print(f"\n📊 Results:")
    print(f"   Overall similarity: {result.overall_similarity:.1f}%")
    print(f"   Entry similarity: {result.entry_similarity:.1f}%")
    print(f"   Exact matches: {result.exact_matches}")
    print(f"   Missing trades: {result.missing_trades}")

    print(f"\n💡 Recommendations:")
    for rec in result.recommendations:
        print(f"   - {rec}")
