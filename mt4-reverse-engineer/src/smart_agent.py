"""
Smart Reverse Engineering Agent v2.0
الوكيل الذكي الكامل - يعمل تلقائياً من البداية للنهاية
"""

import asyncio
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass

from rich.console import Console
from rich.panel import Panel
from loguru import logger

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.mt4_controller import MT4Controller
from src.log_analyzer import LogAnalyzer
from src.market import MarketDataEngine
from src.patterns import PatternDetector
from src.generator import MQ4CodeGenerator
from src.backtester import Backtester
from src.live_dashboard import LiveDashboard, AgentPhase

console = Console()


@dataclass
class SmartAgentConfig:
    """إعدادات الوكيل الذكي"""
    # البوت الأصلي
    original_ea_name: str = ""           # اسم البوت الأصلي (EX4)

    # الإخراج
    output_name: str = "ReversedBot"

    # السوق
    symbol: str = "EURUSD"
    timeframe: str = "M15"

    # البيانات التاريخية
    history_years: int = 2               # سنوات البيانات
    min_trades: int = 500                # الحد الأدنى للصفقات
    target_trades: int = 1000            # الهدف

    # معايير النجاح
    target_similarity: float = 0.90      # 90% تشابه
    min_profit_factor: float = 1.2
    max_drawdown: float = 25.0

    # التكرار
    max_iterations: int = 10


class SmartAgent:
    """
    الوكيل الذكي v2.0

    العملية:
    1. يشغل البوت الأصلي على Strategy Tester مع TradeLogger
    2. يقرأ ملف اللوج ويحلل كل تغيير (SL/TP/فتح/إغلاق)
    3. يربط كل حدث بالمؤشرات الفنية وقتها
    4. يولد كود MQ4 يحاكي نفس السلوك
    5. يختبر الكود المُولَّد على نفس البيانات
    6. يقارن النتائج
    7. يكرر مع تحسينات حتى الوصول للهدف
    """

    def __init__(self, config: SmartAgentConfig, dashboard: Optional[LiveDashboard] = None):
        self.config = config
        self.dashboard = dashboard

        # المكونات
        self.mt4 = MT4Controller()
        self.log_analyzer = LogAnalyzer()
        self.market_engine: Optional[MarketDataEngine] = None
        self.pattern_detector = PatternDetector()
        self.code_generator = MQ4CodeGenerator(config.output_name)
        self.backtester: Optional[Backtester] = None

        # النتائج
        self.original_analysis: Dict[str, Any] = {}
        self.generated_analysis: Dict[str, Any] = {}
        self.best_similarity = 0.0
        self.best_code_path: Optional[str] = None

    def _log(self, msg: str, level: str = "INFO"):
        """سجل رسالة"""
        if self.dashboard:
            self.dashboard.log(msg, level)
        logger.info(msg)

    def _set_phase(self, phase: AgentPhase):
        """تغيير المرحلة"""
        if self.dashboard:
            self.dashboard.set_phase(phase)

    async def initialize(self):
        """تهيئة المكونات"""
        self._set_phase(AgentPhase.PREPARING)
        self._log("🚀 بدء التهيئة...")

        # Market Engine
        self.market_engine = MarketDataEngine(
            symbol=self.config.symbol,
            timeframe=self.config.timeframe
        )

        # تحميل البيانات التاريخية
        self._log(f"📥 تحميل بيانات {self.config.history_years} سنة...")
        period = f"{self.config.history_years * 12}mo"
        await self.market_engine.fetch_data(period=period)

        # Backtester
        self.backtester = Backtester(
            symbol=self.config.symbol,
            timeframe=self.config.timeframe
        )
        await self.backtester.load_data(period=period)

        self._log("✅ التهيئة اكتملت", "SUCCESS")

    async def run_original_bot(self) -> bool:
        """تشغيل البوت الأصلي على بيانات تاريخية"""
        self._set_phase(AgentPhase.RUNNING_ORIGINAL)
        self._log("▶️ تشغيل البوت الأصلي على Strategy Tester...")

        # 1. التحقق من MT4
        if not self.mt4.find_window():
            self._log("⚠️ MT4 غير مفتوح، جاري التشغيل...", "WARNING")
            if not self.mt4.launch_mt4():
                self._log("❌ فشل في تشغيل MT4", "ERROR")
                return False

        # 2. نسخ TradeLogger للـ MT4
        logger_path = Path(__file__).parent / "mql4" / "TradeLogger.mq4"
        if logger_path.exists():
            self.mt4.copy_ea_to_mt4(str(logger_path))
            self._log("✓ تم نسخ TradeLogger")

        # 3. فتح Strategy Tester
        await self.mt4.open_strategy_tester()

        # 4. إعداد الاختبار
        start_date = datetime.now() - timedelta(days=365 * self.config.history_years)
        await self.mt4.configure_tester(
            ea_name=self.config.original_ea_name or "TradeLogger",
            symbol=self.config.symbol,
            timeframe=self.config.timeframe,
            start_date=start_date,
            visual_mode=True  # مهم لتسجيل كل التغييرات
        )

        # 5. بدء الاختبار
        await self.mt4.start_backtest()

        # 6. انتظار الانتهاء
        self._log("⏳ انتظار انتهاء الاختبار...")

        # في الوقت الفعلي نراقب ملف اللوج
        await self._monitor_log_file()

        return True

    async def _monitor_log_file(self):
        """مراقبة ملف اللوج أثناء الاختبار"""
        self._set_phase(AgentPhase.COLLECTING)

        log_path = self.log_analyzer.find_log_file()
        if not log_path:
            self._log("⚠️ ملف اللوج غير موجود بعد", "WARNING")
            return

        last_size = 0
        stable_count = 0

        while stable_count < 10:  # 10 ثواني بدون تغيير = انتهى
            await asyncio.sleep(1)

            if os.path.exists(log_path):
                current_size = os.path.getsize(log_path)

                if current_size > last_size:
                    # تحميل وتحديث
                    self.log_analyzer.load_log(log_path)
                    analysis = self.log_analyzer.get_full_analysis()

                    if self.dashboard:
                        self.dashboard.update_original(
                            trades=analysis['summary']['total_trades'],
                            sl_changes=analysis['summary']['sl_changes'],
                            tp_changes=analysis['summary']['tp_changes'],
                            profit=0,  # سيتم حسابه
                            trailing=analysis['trailing_stop']['detected']
                        )

                        # إضافة آخر الأحداث
                        for event in self.log_analyzer.events[-5:]:
                            self.dashboard.add_event(
                                event.event_type,
                                f"{event.trade_type} @ {event.current_price:.5f}"
                            )

                    self._log(f"📊 الصفقات: {analysis['summary']['total_trades']}, "
                              f"تعديلات: {analysis['summary']['total_modifications']}")

                    last_size = current_size
                    stable_count = 0
                else:
                    stable_count += 1

    async def analyze_original_behavior(self):
        """تحليل سلوك البوت الأصلي"""
        self._set_phase(AgentPhase.ANALYZING)
        self._log("🔬 تحليل سلوك البوت...")

        # تحميل اللوج
        if not self.log_analyzer.events:
            log_path = self.log_analyzer.find_log_file()
            if log_path:
                self.log_analyzer.load_log(log_path)

        # التحليل الكامل
        self.original_analysis = self.log_analyzer.get_full_analysis()

        # تحليل أنماط الدخول
        entry_patterns = self.log_analyzer.analyze_entry_conditions()
        sl_patterns = self.log_analyzer.analyze_sl_behavior()
        tp_patterns = self.log_analyzer.analyze_tp_behavior()

        # تحديث الـ Dashboard
        if self.dashboard:
            self.dashboard.update_analysis(
                entry=len(entry_patterns),
                sl=len(sl_patterns),
                tp=len(tp_patterns)
            )

        self._log(f"✓ أنماط الدخول: {len(entry_patterns)}")
        self._log(f"✓ أنماط SL: {len(sl_patterns)}")
        self._log(f"✓ أنماط TP: {len(tp_patterns)}")

        # إضافة للـ Pattern Detector
        for pattern in entry_patterns:
            # تحويل لصيغة مناسبة
            pass  # سيتم تطويره

        return self.original_analysis

    async def generate_code(self) -> Optional[str]:
        """توليد كود MQ4"""
        self._set_phase(AgentPhase.GENERATING)
        self._log("🔨 توليد كود MQ4...")

        # الحصول على الفرضيات من التحليل
        hypotheses = self.pattern_detector.get_hypotheses()

        # توليد الكود
        output_path = f"./output/{self.config.output_name}.mq4"
        code = self.code_generator.generate_from_hypotheses(hypotheses, output_path)

        lines = len(code.splitlines())

        if self.dashboard:
            self.dashboard.update_generation(
                filename=f"{self.config.output_name}.mq4",
                lines=lines
            )

        self._log(f"✓ تم توليد {lines} سطر", "SUCCESS")

        return output_path

    async def test_generated_code(self):
        """اختبار الكود المُولَّد"""
        self._set_phase(AgentPhase.TESTING)
        self._log("🧪 اختبار الكود المُولَّد...")

        hypotheses = self.pattern_detector.get_hypotheses()

        if hypotheses and self.backtester:
            result = self.backtester.run_backtest(hypotheses)

            if result:
                self.generated_analysis = {
                    'total_trades': result.total_trades,
                    'win_rate': result.win_rate,
                    'profit': result.total_profit_money,
                    'profit_factor': result.profit_factor,
                    'drawdown': result.max_drawdown_pct
                }

                if self.dashboard:
                    self.dashboard.update_test(
                        trades=result.total_trades,
                        win_rate=result.win_rate * 100,
                        profit=result.total_profit_money,
                        pf=result.profit_factor,
                        dd=result.max_drawdown_pct
                    )

                self._log(f"✓ الصفقات: {result.total_trades}, نسبة الفوز: {result.win_rate:.1%}")

    def compare_results(self) -> float:
        """مقارنة النتائج"""
        self._set_phase(AgentPhase.COMPARING)
        self._log("📈 مقارنة النتائج...")

        # حساب التشابه
        similarity = 0.0

        original = self.original_analysis.get('summary', {})
        generated = self.generated_analysis

        if not original or not generated:
            return 0.0

        # مقارنة عدد الصفقات (25%)
        orig_trades = original.get('total_trades', 0)
        gen_trades = generated.get('total_trades', 0)
        if orig_trades > 0:
            trade_sim = min(gen_trades, orig_trades) / max(gen_trades, orig_trades)
            similarity += trade_sim * 0.25

        # مقارنة نسبة الفوز (25%)
        # سيتم حسابها من اللوج الأصلي

        # مقارنة Profit Factor (25%)
        gen_pf = generated.get('profit_factor', 0)
        if gen_pf >= self.config.min_profit_factor:
            similarity += 0.25

        # مقارنة Drawdown (25%)
        gen_dd = generated.get('drawdown', 100)
        if gen_dd <= self.config.max_drawdown:
            similarity += 0.25

        if self.dashboard:
            self.dashboard.update_similarity(similarity)

        self._log(f"📊 نسبة التشابه: {similarity:.1%}")

        return similarity

    async def run(self) -> bool:
        """تشغيل العملية الكاملة"""
        console.print(Panel(
            f"[bold cyan]🎯 الهدف:[/bold cyan] استنتاج كود البوت\n"
            f"[bold cyan]📊 الزوج:[/bold cyan] {self.config.symbol}\n"
            f"[bold cyan]📅 البيانات:[/bold cyan] {self.config.history_years} سنة\n"
            f"[bold cyan]🎯 الصفقات:[/bold cyan] {self.config.target_trades}+\n"
            f"[bold cyan]✓ التشابه المطلوب:[/bold cyan] {self.config.target_similarity:.0%}",
            title="🤖 Smart Agent v2.0",
            border_style="cyan"
        ))

        # التهيئة
        await self.initialize()

        for iteration in range(1, self.config.max_iterations + 1):
            if self.dashboard:
                self.dashboard.set_iteration(iteration, self.config.max_iterations)

            self._log(f"═══ المحاولة {iteration}/{self.config.max_iterations} ═══")

            # 1. تشغيل البوت الأصلي (أو استخدام البيانات الموجودة)
            if iteration == 1:
                await self.run_original_bot()

            # 2. التحليل
            await self.analyze_original_behavior()

            # 3. التوليد
            code_path = await self.generate_code()
            if not code_path:
                continue

            # 4. الاختبار
            await self.test_generated_code()

            # 5. المقارنة
            similarity = self.compare_results()

            # حفظ أفضل نتيجة
            if similarity > self.best_similarity:
                self.best_similarity = similarity
                self.best_code_path = code_path

            # التحقق من النجاح
            if similarity >= self.config.target_similarity:
                self._set_phase(AgentPhase.COMPLETED)
                self._log(f"🎉 تم النجاح! التشابه: {similarity:.1%}", "SUCCESS")
                return True

            # تحسين للمحاولة التالية
            if iteration < self.config.max_iterations:
                self._set_phase(AgentPhase.IMPROVING)
                self._log("🔄 جاري التحسين...")
                await asyncio.sleep(2)

        # انتهى بدون نجاح
        self._set_phase(AgentPhase.FAILED)
        self._log(f"⚠️ أفضل نتيجة: {self.best_similarity:.1%}", "WARNING")
        return False


async def main():
    """نقطة البدء"""
    # إنشاء الـ Dashboard
    dashboard = LiveDashboard()

    # إعدادات الوكيل
    config = SmartAgentConfig(
        output_name="ReversedBot",
        symbol="EURUSD",
        timeframe="M15",
        history_years=2,
        target_trades=1000,
        target_similarity=0.90,
        max_iterations=10
    )

    # إنشاء الوكيل
    agent = SmartAgent(config, dashboard)

    # تشغيل كلاهما
    try:
        dashboard_task = asyncio.create_task(dashboard.run())
        agent_task = asyncio.create_task(agent.run())

        await agent_task

        # انتظار قليلاً لرؤية النتيجة
        await asyncio.sleep(5)

    except KeyboardInterrupt:
        console.print("\n[yellow]⏹️ تم الإيقاف[/yellow]")
    finally:
        dashboard.stop()


if __name__ == "__main__":
    asyncio.run(main())
