"""
Vision Analyzer
يستخدم Claude Vision API لتحليل شاشة MT4
"""

import os
import asyncio
from datetime import datetime
from typing import Optional, List, Callable
from loguru import logger

try:
    import anthropic
except ImportError:
    anthropic = None

from .models import AnalysisResult, BotDecision, MarketState
from .trade_parser import TradeParser


# Prompt لتحليل شاشة MT4
MT4_ANALYSIS_PROMPT = """أنت محلل متخصص في قراءة شاشة MetaTrader 4.

مهمتك: تحليل هذه الصورة من MT4 واستخراج جميع المعلومات المتاحة.

استخرج المعلومات التالية بدقة من الصورة:

1. **معلومات السوق:**
   - الزوج (Symbol)
   - سعر Bid
   - سعر Ask
   - السبريد (Spread)

2. **معلومات الحساب (إذا ظاهرة):**
   - Balance (الرصيد)
   - Equity (الملكية)
   - Margin (الهامش)
   - Free Margin (الهامش المتاح)

3. **الصفقات المفتوحة (من نافذة Trade/Terminal):**
   لكل صفقة استخرج:
   - رقم التذكرة (Ticket/Order)
   - الزوج (Symbol)
   - النوع (Buy/Sell)
   - الحجم (Volume/Lots)
   - سعر الفتح (Open Price)
   - السعر الحالي
   - وقف الخسارة (S/L)
   - هدف الربح (T/P)
   - الربح/الخسارة (Profit)

4. **الأوامر المعلقة (إذا موجودة):**
   - Buy Limit, Sell Limit, Buy Stop, Sell Stop

أجب بصيغة JSON فقط بالشكل التالي:
```json
{
  "symbol": "EURUSD",
  "bid": 1.08543,
  "ask": 1.08545,
  "spread": 2,
  "balance": 10000.00,
  "equity": 10050.00,
  "margin": 100.00,
  "free_margin": 9950.00,
  "trades": [
    {
      "ticket": 12345678,
      "symbol": "EURUSD",
      "type": "buy",
      "volume": 0.01,
      "open_price": 1.08500,
      "current_price": 1.08543,
      "sl": 1.08400,
      "tp": 1.08700,
      "profit": 4.30
    }
  ],
  "pending_orders": [],
  "confidence": 0.95
}
```

ملاحظات مهمة:
- إذا لم تستطع قراءة قيمة معينة، اتركها null
- الدقة مهمة جداً - تأكد من الأرقام
- إذا لا يوجد صفقات مفتوحة، أرجع قائمة فارغة []
- قيمة confidence تعبر عن ثقتك في دقة القراءة (0.0 - 1.0)
"""


class VisionAnalyzer:
    """
    يحلل صور MT4 باستخدام Claude Vision API
    """

    def __init__(
            self,
            api_key: Optional[str] = None,
            model: str = "claude-sonnet-4-20250514"
    ):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model = model
        self.parser = TradeParser()

        self._client = None
        self._on_decision_callbacks: List[Callable] = []

        if not self.api_key:
            logger.warning("⚠️ لم يتم تعيين ANTHROPIC_API_KEY")

    def _get_client(self):
        """
        يحصل على Claude client
        """
        if self._client is None:
            if anthropic is None:
                raise ImportError("الرجاء تثبيت مكتبة anthropic: pip install anthropic")
            self._client = anthropic.Anthropic(api_key=self.api_key)
        return self._client

    def on_decision(self, callback: Callable[[BotDecision], None]):
        """
        يضيف callback يُستدعى عند اكتشاف قرار جديد
        """
        self._on_decision_callbacks.append(callback)

    async def analyze_image(self, image_base64: str) -> AnalysisResult:
        """
        يحلل صورة باستخدام Claude Vision
        """
        try:
            client = self._get_client()

            message = client.messages.create(
                model=self.model,
                max_tokens=4096,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": image_base64
                                }
                            },
                            {
                                "type": "text",
                                "text": MT4_ANALYSIS_PROMPT
                            }
                        ]
                    }
                ]
            )

            response_text = message.content[0].text
            result = self.parser.parse_response(response_text, datetime.now())

            # استدعاء callbacks للقرارات المكتشفة
            for decision in result.decisions_detected:
                for callback in self._on_decision_callbacks:
                    try:
                        if asyncio.iscoroutinefunction(callback):
                            await callback(decision)
                        else:
                            callback(decision)
                    except Exception as e:
                        logger.error(f"خطأ في callback: {e}")

            return result

        except Exception as e:
            logger.error(f"❌ خطأ في تحليل الصورة: {e}")
            return AnalysisResult(
                timestamp=datetime.now(),
                raw_response="",
                errors=[str(e)]
            )

    async def analyze_frame(self, frame) -> AnalysisResult:
        """
        يحلل إطار ملتقط من ScreenCapture
        """
        image_base64 = frame.to_base64()
        return await self.analyze_image(image_base64)

    def get_current_state(self) -> Optional[MarketState]:
        """
        يرجع آخر حالة للسوق
        """
        return self.parser._previous_state

    def get_all_decisions(self) -> List[BotDecision]:
        """
        يرجع جميع القرارات المكتشفة
        """
        # هذا سيتم تتبعه في قاعدة البيانات
        return []


class MockVisionAnalyzer(VisionAnalyzer):
    """
    محلل وهمي للاختبار بدون API
    """

    def __init__(self):
        super().__init__(api_key="mock")

    async def analyze_image(self, image_base64: str) -> AnalysisResult:
        """
        يرجع بيانات وهمية للاختبار
        """
        mock_response = """```json
{
    "symbol": "EURUSD",
    "bid": 1.08543,
    "ask": 1.08545,
    "spread": 2,
    "balance": 10000.00,
    "equity": 10050.00,
    "trades": [
        {
            "ticket": 12345678,
            "symbol": "EURUSD",
            "type": "buy",
            "volume": 0.01,
            "open_price": 1.08500,
            "current_price": 1.08543,
            "sl": 1.08400,
            "tp": 1.08700,
            "profit": 4.30
        }
    ],
    "confidence": 0.95
}
```"""
        return self.parser.parse_response(mock_response, datetime.now())


if __name__ == "__main__":
    # اختبار
    import asyncio
    import sys

    logger.remove()
    logger.add(sys.stderr, level="DEBUG")

    async def test():
        # اختبار المحلل الوهمي
        analyzer = MockVisionAnalyzer()
        result = await analyzer.analyze_image("")

        print("\n📊 نتيجة التحليل:")
        print(f"   الثقة: {result.confidence}")

        if result.market_state:
            print(f"\n💹 حالة السوق:")
            print(f"   الزوج: {result.market_state.symbol}")
            print(f"   Bid: {result.market_state.bid}")
            print(f"   Ask: {result.market_state.ask}")
            print(f"   الصفقات: {len(result.market_state.open_trades)}")

            for trade in result.market_state.open_trades:
                print(f"\n   📈 صفقة #{trade.ticket}:")
                print(f"      النوع: {trade.trade_type.value}")
                print(f"      الحجم: {trade.volume}")
                print(f"      SL: {trade.stop_loss}")
                print(f"      TP: {trade.take_profit}")
                print(f"      الربح: {trade.profit}")

        if result.decisions_detected:
            print(f"\n🎯 القرارات المكتشفة: {len(result.decisions_detected)}")
            for dec in result.decisions_detected:
                print(f"   - {dec.decision_type.value}")

    asyncio.run(test())
