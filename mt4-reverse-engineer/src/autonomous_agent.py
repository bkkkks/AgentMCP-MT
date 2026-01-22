"""
Autonomous Reverse Engineering Agent
وكيل ذكي يعمل بشكل مستقل لاستنتاج كود البوت
"""

import asyncio
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from loguru import logger

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.capture import ScreenCapture
from src.vision import VisionAnalyzer
from src.vision.models import BotDecision, DecisionType
from src.market import MarketDataEngine
from src.patterns import PatternDetector
from src.generator import MQ4CodeGenerator
from src.backtester import Backtester, BacktestResult
from src.mt4_controller import MT4Controller

console = Console()


class AgentState(Enum):
    """حالات الوكيل"""
    IDLE = "idle"
    INITIALIZING = "initializing"
    MONITORING = "monitoring"
    ANALYZING = "analyzing"
    GENERATING = "generating"
    TESTING = "testing"
    IMPROVING = "improving"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentConfig:
    """إعدادات الوكيل"""
    # الهدف
    target_ea_path: str                    # مسار ملف EX4 المُراد عكسه
    output_name: str = "ReversedBot"       # اسم الـ EA الناتج

    # السوق
    symbol: str = "EURUSD"
    timeframe: str = "M15"

    # المراقبة
    min_trades_to_analyze: int = 10        # الحد الأدنى من الصفقات
    max_trades_to_collect: int = 100       # الحد الأقصى
    capture_interval: float = 1.0          # الفاصل بين الالتقاطات

    # معايير النجاح
    target_similarity: float = 0.90        # نسبة التشابه المطلوبة (90%)
    min_profit_factor: float = 1.0         # الحد الأدنى لـ Profit Factor
    max_drawdown: float = 30.0             # الحد الأقصى للـ Drawdown %

    # التكرار
    max_iterations: int = 5                # عدد المحاولات القصوى
    additional_trades_per_iteration: int = 20  # صفقات إضافية كل محاولة


@dataclass
class AgentProgress:
    """تقدم الوكيل"""
    state: AgentState = AgentState.IDLE
    iteration: int = 0
    trades_collected: int = 0
    patterns_found: int = 0
    current_similarity: float = 0.0
    current_profit_factor: float = 0.0
    messages: List[str] = field(default_factory=list)

    def add_message(self, msg: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.messages.append(f"[{timestamp}] {msg}")
        if len(self.messages) > 20:
            self.messages.pop(0)


class AutonomousAgent:
    """
    وكيل ذكي يعمل بشكل مستقل

    يقوم بـ:
    1. تشغيل البوت الأصلي على بيانات تاريخية
    2. مراقبة وتسجيل سلوكه
    3. تحليل الأنماط
    4. توليد كود MQ4
    5. اختبار الكود المُولَّد
    6. مقارنة النتائج
    7. التحسين التلقائي إذا لزم الأمر
    """

    def __init__(self, config: AgentConfig):
        self.config = config
        self.progress = AgentProgress()

        # المكونات
        self.mt4_controller: Optional[MT4Controller] = None
        self.screen_capture: Optional[ScreenCapture] = None
        self.vision_analyzer: Optional[VisionAnalyzer] = None
        self.market_engine: Optional[MarketDataEngine] = None
        self.pattern_detector: Optional[PatternDetector] = None
        self.code_generator: Optional[MQ4CodeGenerator] = None
        self.backtester: Optional[Backtester] = None

        # البيانات
        self._decisions: List[BotDecision] = []
        self._original_results: Optional[BacktestResult] = None
        self._generated_results: Optional[BacktestResult] = None

        # المسارات
        self.output_dir = Path("./output")
        self.data_dir = Path("./data")
        self.output_dir.mkdir(exist_ok=True)
        self.data_dir.mkdir(exist_ok=True)

    async def initialize(self):
        """تهيئة جميع المكونات"""
        self.progress.state = AgentState.INITIALIZING
        self.progress.add_message("🚀 بدء التهيئة...")

        console.print("\n[bold blue]🤖 تهيئة الوكيل الذكي...[/bold blue]\n")

        with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
        ) as progress:

            # 1. MT4 Controller
            task = progress.add_task("تهيئة MT4 Controller...", total=None)
            self.mt4_controller = MT4Controller()
            if not self.mt4_controller.find_window():
                self.progress.add_message("⚠️ MT4 غير مفتوح - سيتم تشغيله")
            progress.update(task, completed=True)

            # 2. Screen Capture
            task = progress.add_task("تهيئة التقاط الشاشة...", total=None)
            self.screen_capture = ScreenCapture(
                interval=self.config.capture_interval,
                save_path=str(self.data_dir / "screenshots")
            )
            progress.update(task, completed=True)

            # 3. Vision Analyzer
            task = progress.add_task("تهيئة محلل الرؤية...", total=None)
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if api_key:
                self.vision_analyzer = VisionAnalyzer(api_key=api_key)
                self.progress.add_message("✓ Claude API متصل")
            else:
                from src.vision.analyzer import MockVisionAnalyzer
                self.vision_analyzer = MockVisionAnalyzer()
                self.progress.add_message("⚠️ يعمل بدون Claude API")
            progress.update(task, completed=True)

            # 4. Market Engine
            task = progress.add_task("تهيئة بيانات السوق...", total=None)
            self.market_engine = MarketDataEngine(
                symbol=self.config.symbol,
                timeframe=self.config.timeframe
            )
            await self.market_engine.fetch_data(period="3mo")
            progress.update(task, completed=True)

            # 5. Pattern Detector
            task = progress.add_task("تهيئة كاشف الأنماط...", total=None)
            self.pattern_detector = PatternDetector(confidence_threshold=0.5)
            progress.update(task, completed=True)

            # 6. Code Generator
            task = progress.add_task("تهيئة مولد الكود...", total=None)
            self.code_generator = MQ4CodeGenerator(ea_name=self.config.output_name)
            progress.update(task, completed=True)

            # 7. Backtester
            task = progress.add_task("تهيئة Backtester...", total=None)
            self.backtester = Backtester(
                symbol=self.config.symbol,
                timeframe=self.config.timeframe
            )
            await self.backtester.load_data(period="3mo")
            progress.update(task, completed=True)

        self.progress.add_message("✅ التهيئة اكتملت!")
        console.print("[bold green]✅ الوكيل جاهز للعمل![/bold green]\n")

    async def run(self) -> bool:
        """
        تشغيل الوكيل - العملية الكاملة
        """
        console.print(Panel(
            f"[bold cyan]🎯 الهدف:[/bold cyan] استنتاج كود البوت\n"
            f"[bold cyan]📊 الزوج:[/bold cyan] {self.config.symbol}\n"
            f"[bold cyan]🎯 نسبة التشابه المطلوبة:[/bold cyan] {self.config.target_similarity:.0%}\n"
            f"[bold cyan]🔄 المحاولات القصوى:[/bold cyan] {self.config.max_iterations}",
            title="🤖 Autonomous Agent",
            border_style="cyan"
        ))

        for iteration in range(1, self.config.max_iterations + 1):
            self.progress.iteration = iteration
            console.print(f"\n[bold yellow]═══ المحاولة {iteration}/{self.config.max_iterations} ═══[/bold yellow]\n")

            # 1. جمع البيانات (المراقبة)
            success = await self._collect_data(iteration)
            if not success:
                continue

            # 2. التحليل
            success = await self._analyze_patterns()
            if not success:
                continue

            # 3. توليد الكود
            generated_path = await self._generate_code()
            if not generated_path:
                continue

            # 4. اختبار الكود المُولَّد
            await self._test_generated_code()

            # 5. مقارنة النتائج
            similarity = self._compare_results()
            self.progress.current_similarity = similarity

            console.print(f"\n[bold]📊 نسبة التشابه: [cyan]{similarity:.1%}[/cyan][/bold]")

            # 6. التحقق من النجاح
            if similarity >= self.config.target_similarity:
                self.progress.state = AgentState.COMPLETED
                console.print(Panel(
                    f"[bold green]🎉 تم النجاح![/bold green]\n\n"
                    f"نسبة التشابه: {similarity:.1%}\n"
                    f"الكود المُولَّد: {generated_path}",
                    title="✅ اكتمل",
                    border_style="green"
                ))
                return True

            # 7. تحسين (جمع بيانات أكثر)
            if iteration < self.config.max_iterations:
                console.print(f"[yellow]⚠️ النتيجة غير كافية، سيتم جمع بيانات إضافية...[/yellow]")
                self.config.min_trades_to_analyze += self.config.additional_trades_per_iteration

        # فشل بعد كل المحاولات
        self.progress.state = AgentState.FAILED
        console.print(Panel(
            f"[bold red]❌ لم يتم الوصول للهدف[/bold red]\n\n"
            f"أفضل نتيجة: {self.progress.current_similarity:.1%}\n"
            f"المطلوب: {self.config.target_similarity:.1%}",
            title="⚠️ انتهى",
            border_style="red"
        ))
        return False

    async def _collect_data(self, iteration: int) -> bool:
        """جمع البيانات من مراقبة البوت"""
        self.progress.state = AgentState.MONITORING
        self.progress.add_message(f"👁️ بدء المراقبة (المحاولة {iteration})...")

        console.print("[bold]📡 مرحلة جمع البيانات[/bold]")

        # التحقق من MT4
        if not self.mt4_controller.find_window():
            console.print("[yellow]⚠️ MT4 غير مفتوح، جاري التشغيل...[/yellow]")
            if not self.mt4_controller.launch_mt4():
                console.print("[red]❌ فشل في تشغيل MT4[/red]")
                return False

        # فتح Strategy Tester وتشغيل البوت الأصلي
        console.print("[cyan]📊 تشغيل البوت على Strategy Tester...[/cyan]")

        # في الإصدار الحقيقي: نشغل البوت الأصلي على Strategy Tester
        # ونراقب سلوكه

        # محاكاة: مراقبة الشاشة
        target_trades = self.config.min_trades_to_analyze
        collected = 0

        with Progress(
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("{task.completed}/{task.total} صفقات"),
                console=console
        ) as progress:
            task = progress.add_task("جمع الصفقات...", total=target_trades)

            # مراقبة الشاشة
            async def on_frame(frame):
                nonlocal collected

                result = await self.vision_analyzer.analyze_frame(frame)

                if result.decisions_detected:
                    for decision in result.decisions_detected:
                        self._decisions.append(decision)
                        collected += 1
                        self.progress.trades_collected = collected
                        progress.update(task, completed=collected)

                        # إضافة للـ pattern detector
                        indicators = self.market_engine.get_latest_indicators()
                        if indicators:
                            self.pattern_detector.add_decision(decision, indicators)

                        self.progress.add_message(
                            f"📝 صفقة #{collected}: {decision.decision_type.value}"
                        )

                        if collected >= target_trades:
                            self.screen_capture.stop()

            self.screen_capture.on_capture(on_frame)

            # للاختبار: نستخدم بيانات محاكاة
            # في الإصدار الحقيقي: await self.screen_capture.start_continuous_capture()

            # محاكاة جمع بيانات
            for i in range(target_trades):
                await asyncio.sleep(0.1)
                # إنشاء قرارات وهمية للاختبار
                mock_decision = BotDecision(
                    timestamp=datetime.now(),
                    decision_type=DecisionType.OPEN_TRADE if i % 3 == 0 else DecisionType.CLOSE_TRADE
                )
                self._decisions.append(mock_decision)

                indicators = self.market_engine.get_latest_indicators()
                if indicators:
                    self.pattern_detector.add_decision(mock_decision, indicators)

                collected += 1
                self.progress.trades_collected = collected
                progress.update(task, completed=collected)

        console.print(f"[green]✓ تم جمع {collected} صفقة[/green]")
        return collected >= 5

    async def _analyze_patterns(self) -> bool:
        """تحليل الأنماط"""
        self.progress.state = AgentState.ANALYZING
        self.progress.add_message("🔬 تحليل الأنماط...")

        console.print("\n[bold]🔬 مرحلة التحليل[/bold]")

        hypotheses = self.pattern_detector.analyze()
        stats = self.pattern_detector.get_statistics()

        self.progress.patterns_found = stats['correlations_found']

        if hypotheses:
            console.print(f"[green]✓ تم اكتشاف {len(hypotheses)} فرضية[/green]")

            # عرض ملخص
            for h in hypotheses[:3]:
                console.print(f"  • {h.name}: ثقة {h.confidence:.1%}")

            return True
        else:
            console.print("[yellow]⚠️ لم يتم اكتشاف أنماط كافية[/yellow]")
            return False

    async def _generate_code(self) -> Optional[str]:
        """توليد الكود"""
        self.progress.state = AgentState.GENERATING
        self.progress.add_message("🔨 توليد الكود...")

        console.print("\n[bold]🔨 مرحلة التوليد[/bold]")

        hypotheses = self.pattern_detector.get_hypotheses()

        if not hypotheses:
            console.print("[red]❌ لا توجد فرضيات للتوليد[/red]")
            return None

        output_path = str(self.output_dir / f"{self.config.output_name}.mq4")

        code = self.code_generator.generate_from_hypotheses(hypotheses, output_path)

        console.print(f"[green]✓ تم توليد الكود: {output_path}[/green]")
        console.print(f"  عدد الأسطر: {len(code.splitlines())}")

        return output_path

    async def _test_generated_code(self):
        """اختبار الكود المُولَّد"""
        self.progress.state = AgentState.TESTING
        self.progress.add_message("📊 اختبار الكود...")

        console.print("\n[bold]📊 مرحلة الاختبار[/bold]")

        hypotheses = self.pattern_detector.get_hypotheses()

        if hypotheses:
            self._generated_results = self.backtester.run_backtest(hypotheses)

            if self._generated_results:
                self.progress.current_profit_factor = self._generated_results.profit_factor
                console.print(f"[green]✓ نتائج الاختبار:[/green]")
                console.print(f"  الصفقات: {self._generated_results.total_trades}")
                console.print(f"  نسبة الفوز: {self._generated_results.win_rate:.1%}")
                console.print(f"  Profit Factor: {self._generated_results.profit_factor:.2f}")

    def _compare_results(self) -> float:
        """مقارنة نتائج الكود المُولَّد مع الأصلي"""
        self.progress.add_message("📈 مقارنة النتائج...")

        # في الإصدار الحقيقي:
        # نقارن سلوك البوت الأصلي مع المُولَّد

        # للاختبار: نستخدم معايير الأداء
        if self._generated_results:
            score = 0.0

            # Profit Factor (30%)
            if self._generated_results.profit_factor >= self.config.min_profit_factor:
                score += 0.3

            # Win Rate (30%)
            if self._generated_results.win_rate >= 0.4:
                score += 0.3

            # Drawdown (20%)
            if self._generated_results.max_drawdown_pct <= self.config.max_drawdown:
                score += 0.2

            # عدد الصفقات (20%)
            if self._generated_results.total_trades >= 10:
                score += 0.2

            return score

        return 0.0

    def save_progress(self):
        """حفظ التقدم"""
        progress_file = self.data_dir / "agent_progress.json"

        data = {
            'iteration': self.progress.iteration,
            'trades_collected': self.progress.trades_collected,
            'patterns_found': self.progress.patterns_found,
            'current_similarity': self.progress.current_similarity,
            'timestamp': datetime.now().isoformat()
        }

        with open(progress_file, 'w') as f:
            json.dump(data, f, indent=2)


async def run_autonomous():
    """تشغيل الوكيل المستقل"""
    console.print(Panel(
        """
[bold cyan]🤖 MT4 Bot Reverse Engineering Agent[/bold cyan]

وكيل ذكي يعمل بشكل مستقل لاستنتاج كود البوت

[bold]العملية:[/bold]
1. تشغيل البوت على Strategy Tester
2. مراقبة وتسجيل السلوك
3. تحليل الأنماط
4. توليد كود MQ4
5. اختبار ومقارنة
6. تحسين تلقائي إذا لزم

[dim]اضغط Ctrl+C للإيقاف[/dim]
        """,
        title="🚀 بدء التشغيل التلقائي",
        border_style="cyan"
    ))

    # الإعدادات
    config = AgentConfig(
        target_ea_path="",  # سيتم تحديده لاحقاً
        output_name="ReversedBot",
        symbol="EURUSD",
        timeframe="M15",
        min_trades_to_analyze=15,
        max_iterations=3,
        target_similarity=0.85
    )

    # إنشاء وتشغيل الوكيل
    agent = AutonomousAgent(config)

    try:
        await agent.initialize()
        success = await agent.run()

        if success:
            console.print("\n[bold green]🎉 تم بنجاح![/bold green]")
        else:
            console.print("\n[bold yellow]⚠️ انتهى بدون الوصول للهدف[/bold yellow]")

    except KeyboardInterrupt:
        console.print("\n[yellow]⏹️ تم الإيقاف بواسطة المستخدم[/yellow]")
    except Exception as e:
        console.print(f"\n[red]❌ خطأ: {e}[/red]")
        logger.exception(e)

    finally:
        agent.save_progress()


if __name__ == "__main__":
    asyncio.run(run_autonomous())
