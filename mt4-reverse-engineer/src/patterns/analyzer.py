"""
Strategy Analyzer
تحليل متقدم للاستراتيجية باستخدام AI
"""

import asyncio
import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from loguru import logger

try:
    import anthropic
except ImportError:
    anthropic = None

from ..vision.models import BotDecision, StrategyHypothesis


# Prompt لتحليل الاستراتيجية
STRATEGY_ANALYSIS_PROMPT = """أنت خبير في تحليل استراتيجيات التداول واستنتاج الكود من السلوك.

لديك البيانات التالية من مراقبة بوت تداول:

## قرارات البوت:
{decisions_summary}

## الارتباطات المُكتشفة بين المؤشرات والقرارات:
{correlations_summary}

## الفرضيات الأولية:
{hypotheses_summary}

---

مهمتك:
1. تحليل هذه البيانات بعمق
2. استنتاج المنطق الكامل للاستراتيجية
3. تحديد:
   - شروط الدخول (Buy/Sell)
   - شروط الخروج
   - منطق Stop Loss
   - منطق Take Profit
   - أي Trailing Stop
   - إدارة حجم الصفقة

أجب بصيغة JSON بالشكل التالي:
```json
{
    "strategy_name": "اسم الاستراتيجية المُستنتَج",
    "strategy_type": "نوع الاستراتيجية (trend_following, mean_reversion, breakout, etc.)",
    "timeframe_best_guess": "الإطار الزمني المُرجح",

    "entry_logic": {
        "buy_conditions": [
            {
                "indicator": "اسم المؤشر",
                "condition": "الشرط (>, <, ==, crosses_above, etc.)",
                "value": "القيمة",
                "confidence": "مستوى الثقة 0-1",
                "mq4_code": "الكود بصيغة MQ4"
            }
        ],
        "sell_conditions": [
            // نفس الصيغة
        ],
        "logic_operator": "AND أو OR بين الشروط"
    },

    "exit_logic": {
        "close_buy_conditions": [],
        "close_sell_conditions": [],
        "use_opposite_signal": true/false
    },

    "risk_management": {
        "stop_loss": {
            "type": "fixed_pips | atr_based | swing_based | percentage",
            "value": "القيمة",
            "mq4_code": "الكود"
        },
        "take_profit": {
            "type": "fixed_pips | risk_reward | indicator_based",
            "value": "القيمة",
            "risk_reward_ratio": "نسبة المخاطرة للمكافأة",
            "mq4_code": "الكود"
        },
        "trailing_stop": {
            "enabled": true/false,
            "type": "fixed | atr_based | percentage",
            "value": "القيمة",
            "mq4_code": "الكود"
        }
    },

    "position_sizing": {
        "type": "fixed_lot | risk_percentage | martingale | anti_martingale",
        "value": "القيمة",
        "mq4_code": "الكود"
    },

    "overall_confidence": "الثقة الإجمالية 0-1",
    "notes": "ملاحظات إضافية",
    "warnings": ["تحذيرات أو نقاط غير واضحة"]
}
```

كن دقيقاً وحاول استنتاج أكبر قدر من التفاصيل. إذا لم تكن متأكداً من شيء، اذكره في warnings.
"""


@dataclass
class StrategyAnalysisResult:
    """نتيجة تحليل الاستراتيجية"""
    raw_response: str
    strategy_name: str
    strategy_type: str
    entry_logic: Dict[str, Any]
    exit_logic: Dict[str, Any]
    risk_management: Dict[str, Any]
    position_sizing: Dict[str, Any]
    overall_confidence: float
    notes: str
    warnings: List[str]
    timestamp: datetime


class StrategyAnalyzer:
    """
    يحلل الاستراتيجية باستخدام Claude AI
    """

    def __init__(
            self,
            api_key: Optional[str] = None,
            model: str = "claude-sonnet-4-20250514"
    ):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model = model
        self._client = None

    def _get_client(self):
        """يحصل على Claude client"""
        if self._client is None:
            if anthropic is None:
                raise ImportError("الرجاء تثبيت مكتبة anthropic")
            self._client = anthropic.Anthropic(api_key=self.api_key)
        return self._client

    async def analyze_strategy(
            self,
            decisions: List[BotDecision],
            correlations: Dict[str, List[Dict]],
            hypotheses: List[StrategyHypothesis]
    ) -> Optional[StrategyAnalysisResult]:
        """
        يحلل الاستراتيجية بشكل شامل
        """
        try:
            # إعداد الملخصات
            decisions_summary = self._summarize_decisions(decisions)
            correlations_summary = self._summarize_correlations(correlations)
            hypotheses_summary = self._summarize_hypotheses(hypotheses)

            # بناء الـ prompt
            prompt = STRATEGY_ANALYSIS_PROMPT.format(
                decisions_summary=decisions_summary,
                correlations_summary=correlations_summary,
                hypotheses_summary=hypotheses_summary
            )

            # استدعاء Claude
            client = self._get_client()

            message = client.messages.create(
                model=self.model,
                max_tokens=8192,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            response_text = message.content[0].text

            # تحليل الاستجابة
            return self._parse_response(response_text)

        except Exception as e:
            logger.error(f"❌ خطأ في تحليل الاستراتيجية: {e}")
            return None

    def _summarize_decisions(self, decisions: List[BotDecision]) -> str:
        """يلخص القرارات"""
        if not decisions:
            return "لا توجد قرارات"

        summary_parts = []

        # تجميع حسب النوع
        by_type = {}
        for d in decisions:
            key = d.decision_type.value
            if d.trade_info:
                key += f" ({d.trade_info.trade_type.value})"
            by_type[key] = by_type.get(key, 0) + 1

        summary_parts.append("### إحصائيات القرارات:")
        for dec_type, count in by_type.items():
            summary_parts.append(f"- {dec_type}: {count} مرة")

        # عينة من القرارات
        summary_parts.append("\n### عينة من القرارات:")
        for d in decisions[:10]:
            summary_parts.append(
                f"- {d.timestamp}: {d.decision_type.value}"
            )
            if d.trade_info:
                t = d.trade_info
                summary_parts.append(
                    f"  {t.trade_type.value} {t.symbol} @ {t.open_price}, "
                    f"SL: {t.stop_loss}, TP: {t.take_profit}"
                )

        return "\n".join(summary_parts)

    def _summarize_correlations(self, correlations: Dict[str, List[Dict]]) -> str:
        """يلخص الارتباطات"""
        if not correlations:
            return "لا توجد ارتباطات"

        summary_parts = []

        for dec_type, corrs in correlations.items():
            summary_parts.append(f"\n### {dec_type}:")
            for c in corrs[:5]:  # أقوى 5
                summary_parts.append(
                    f"- {c['indicator']} {c['condition']} {c['threshold']} "
                    f"(ثقة: {c['correlation']:.2%}, تكرار: {c['occurrences']})"
                )

        return "\n".join(summary_parts)

    def _summarize_hypotheses(self, hypotheses: List[StrategyHypothesis]) -> str:
        """يلخص الفرضيات"""
        if not hypotheses:
            return "لا توجد فرضيات"

        summary_parts = []

        for h in hypotheses:
            summary_parts.append(f"\n### {h.name} (ثقة: {h.confidence:.2%}):")
            summary_parts.append(f"الوصف: {h.description}")

            if h.entry_conditions:
                summary_parts.append("شروط الدخول:")
                for cond in h.entry_conditions:
                    summary_parts.append(
                        f"  - {cond.indicator_name} {cond.condition} {cond.threshold}"
                    )

            if h.exit_conditions:
                summary_parts.append("شروط الخروج:")
                for cond in h.exit_conditions:
                    summary_parts.append(
                        f"  - {cond.indicator_name} {cond.condition} {cond.threshold}"
                    )

        return "\n".join(summary_parts)

    def _parse_response(self, response: str) -> Optional[StrategyAnalysisResult]:
        """يحلل استجابة Claude"""
        try:
            # استخراج JSON
            import re
            json_match = re.search(r'```json\s*([\s\S]*?)\s*```', response)

            if json_match:
                data = json.loads(json_match.group(1))
            else:
                # محاولة تحليل كـ JSON مباشرة
                data = json.loads(response)

            return StrategyAnalysisResult(
                raw_response=response,
                strategy_name=data.get('strategy_name', 'Unknown'),
                strategy_type=data.get('strategy_type', 'unknown'),
                entry_logic=data.get('entry_logic', {}),
                exit_logic=data.get('exit_logic', {}),
                risk_management=data.get('risk_management', {}),
                position_sizing=data.get('position_sizing', {}),
                overall_confidence=float(data.get('overall_confidence', 0)),
                notes=data.get('notes', ''),
                warnings=data.get('warnings', []),
                timestamp=datetime.now()
            )

        except Exception as e:
            logger.error(f"خطأ في تحليل الاستجابة: {e}")
            return StrategyAnalysisResult(
                raw_response=response,
                strategy_name="Parse Error",
                strategy_type="unknown",
                entry_logic={},
                exit_logic={},
                risk_management={},
                position_sizing={},
                overall_confidence=0,
                notes="فشل في تحليل الاستجابة",
                warnings=[str(e)],
                timestamp=datetime.now()
            )


class MockStrategyAnalyzer(StrategyAnalyzer):
    """محلل وهمي للاختبار"""

    def __init__(self):
        super().__init__(api_key="mock")

    async def analyze_strategy(self, *args, **kwargs) -> StrategyAnalysisResult:
        return StrategyAnalysisResult(
            raw_response="Mock response",
            strategy_name="RSI Mean Reversion",
            strategy_type="mean_reversion",
            entry_logic={
                "buy_conditions": [
                    {
                        "indicator": "RSI_14",
                        "condition": "<",
                        "value": 30,
                        "confidence": 0.85,
                        "mq4_code": "iRSI(NULL, 0, 14, PRICE_CLOSE, 0) < 30"
                    }
                ],
                "sell_conditions": [
                    {
                        "indicator": "RSI_14",
                        "condition": ">",
                        "value": 70,
                        "confidence": 0.82,
                        "mq4_code": "iRSI(NULL, 0, 14, PRICE_CLOSE, 0) > 70"
                    }
                ],
                "logic_operator": "AND"
            },
            exit_logic={
                "use_opposite_signal": True
            },
            risk_management={
                "stop_loss": {
                    "type": "atr_based",
                    "value": 2,
                    "mq4_code": "iATR(NULL, 0, 14, 0) * 2"
                },
                "take_profit": {
                    "type": "risk_reward",
                    "risk_reward_ratio": 2.0
                }
            },
            position_sizing={
                "type": "fixed_lot",
                "value": 0.01
            },
            overall_confidence=0.78,
            notes="استراتيجية Mean Reversion بسيطة باستخدام RSI",
            warnings=["قد تحتاج لمرشح اتجاه إضافي"],
            timestamp=datetime.now()
        )


if __name__ == "__main__":
    async def test():
        analyzer = MockStrategyAnalyzer()
        result = await analyzer.analyze_strategy([], {}, [])

        print(f"\n📊 نتيجة التحليل:")
        print(f"   الاستراتيجية: {result.strategy_name}")
        print(f"   النوع: {result.strategy_type}")
        print(f"   الثقة: {result.overall_confidence:.2%}")
        print(f"\n📝 شروط الدخول:")
        for cond in result.entry_logic.get('buy_conditions', []):
            print(f"   Buy: {cond['indicator']} {cond['condition']} {cond['value']}")
        print(f"\n⚠️ تحذيرات:")
        for w in result.warnings:
            print(f"   - {w}")

    asyncio.run(test())
