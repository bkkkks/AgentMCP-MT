"""
MT4 Bot Reverse Engineering System
النظام الرئيسي لاستنتاج كود البوت من سلوكه
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.live import Live
from loguru import logger

# إضافة المسار للـ imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.capture import ScreenCapture, MT4Window
from src.vision import VisionAnalyzer, TradeParser
from src.market import MarketDataEngine, IndicatorCalculator
from src.patterns import PatternDetector, StrategyAnalyzer
from src.generator import MQ4CodeGenerator

# إعداد Console
console = Console()
app = typer.Typer(help="MT4 Bot Reverse Engineering System")


class ReverseEngineerAgent:
    """
    الوكيل الرئيسي للهندسة العكسية
    """

    def __init__(
            self,
            symbol: str = "EURUSD",
            capture_interval: float = 2.0,
            save_screenshots: bool = True
    ):
        self.symbol = symbol
        self.capture_interval = capture_interval
        self.save_screenshots = save_screenshots

        # إنشاء المجلدات
        self.data_dir = Path("./data")
        self.screenshots_dir = self.data_dir / "screenshots"
        self.output_dir = Path("./output")

        for d in [self.data_dir, self.screenshots_dir, self.output_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # المكونات
        self.screen_capture: Optional[ScreenCapture] = None
        self.vision_analyzer: Optional[VisionAnalyzer] = None
        self.market_engine: Optional[MarketDataEngine] = None
        self.pattern_detector: Optional[PatternDetector] = None
        self.code_generator: Optional[MQ4CodeGenerator] = None

        # الحالة
        self._running = False
        self._decisions_count = 0
        self._last_frame_time: Optional[datetime] = None

    async def initialize(self):
        """
        تهيئة جميع المكونات
        """
        console.print("\n[bold blue]🚀 تهيئة النظام...[/bold blue]\n")

        with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
        ) as progress:

            # 1. Screen Capture
            task = progress.add_task("تهيئة التقاط الشاشة...", total=None)
            self.screen_capture = ScreenCapture(
                window_title="MetaTrader 4",
                interval=self.capture_interval,
                save_path=str(self.screenshots_dir) if self.save_screenshots else None
            )
            progress.update(task, completed=True)

            # 2. Vision Analyzer
            task = progress.add_task("تهيئة محلل الرؤية...", total=None)
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if api_key:
                self.vision_analyzer = VisionAnalyzer(api_key=api_key)
                console.print("   [green]✓[/green] Claude Vision API متصل")
            else:
                console.print("   [yellow]⚠[/yellow] لم يتم العثور على ANTHROPIC_API_KEY")
                console.print("   [dim]سيتم استخدام المحلل التجريبي[/dim]")
                from src.vision.analyzer import MockVisionAnalyzer
                self.vision_analyzer = MockVisionAnalyzer()
            progress.update(task, completed=True)

            # 3. Market Data Engine
            task = progress.add_task("تهيئة محرك البيانات...", total=None)
            self.market_engine = MarketDataEngine(
                symbol=self.symbol,
                timeframe="M15"
            )
            progress.update(task, completed=True)

            # 4. Pattern Detector
            task = progress.add_task("تهيئة كاشف الأنماط...", total=None)
            self.pattern_detector = PatternDetector(confidence_threshold=0.6)
            progress.update(task, completed=True)

            # 5. Code Generator
            task = progress.add_task("تهيئة مولد الكود...", total=None)
            self.code_generator = MQ4CodeGenerator(ea_name="ReversedBot")
            progress.update(task, completed=True)

        console.print("\n[bold green]✅ تم تهيئة النظام بنجاح![/bold green]\n")

    async def find_mt4_window(self) -> bool:
        """
        البحث عن نافذة MT4
        """
        console.print("[bold]🔍 البحث عن نافذة MetaTrader 4...[/bold]")

        mt4_window = MT4Window()
        window = mt4_window.find_window()

        if window:
            console.print(f"[green]✓ تم العثور على النافذة:[/green] {window.title}")
            console.print(f"  الموقع: ({window.x}, {window.y})")
            console.print(f"  الحجم: {window.width}x{window.height}")
            return True
        else:
            console.print("[red]✗ لم يتم العثور على نافذة MT4[/red]")
            console.print("[dim]تأكد من أن MetaTrader 4 مفتوح[/dim]")
            return False

    async def start_monitoring(self):
        """
        بدء المراقبة
        """
        if not await self.find_mt4_window():
            return

        console.print("\n[bold blue]📺 بدء المراقبة...[/bold blue]")
        console.print("[dim]اضغط Ctrl+C للإيقاف[/dim]\n")

        # جلب بيانات السوق
        console.print("[yellow]📊 جلب بيانات السوق...[/yellow]")
        await self.market_engine.fetch_data(period="7d")

        # إعداد الـ callback للالتقاط
        async def on_frame_captured(frame):
            await self._process_frame(frame)

        self.screen_capture.on_capture(on_frame_captured)

        # بدء الالتقاط
        self._running = True

        try:
            await self.screen_capture.start_continuous_capture()
        except KeyboardInterrupt:
            console.print("\n[yellow]⏹ تم إيقاف المراقبة[/yellow]")
        finally:
            self._running = False

    async def _process_frame(self, frame):
        """
        معالجة إطار ملتقط
        """
        self._last_frame_time = frame.timestamp

        # تحليل الصورة
        result = await self.vision_analyzer.analyze_frame(frame)

        if result.market_state:
            state = result.market_state

            # عرض الحالة
            status = f"[cyan]{state.symbol}[/cyan] | Bid: {state.bid} | Ask: {state.ask}"
            if state.open_trades:
                status += f" | [green]صفقات: {len(state.open_trades)}[/green]"
            console.print(f"📸 {frame.timestamp.strftime('%H:%M:%S')} | {status}")

            # معالجة القرارات المكتشفة
            for decision in result.decisions_detected:
                self._decisions_count += 1

                # الحصول على المؤشرات
                indicators = self.market_engine.get_latest_indicators()

                if indicators:
                    self.pattern_detector.add_decision(decision, indicators)

                # عرض القرار
                dec_type = decision.decision_type.value
                console.print(f"   [bold yellow]🎯 قرار #{self._decisions_count}: {dec_type}[/bold yellow]")

                if decision.trade_info:
                    t = decision.trade_info
                    console.print(f"      {t.trade_type.value} @ {t.open_price}, SL: {t.stop_loss}, TP: {t.take_profit}")

    async def analyze_collected_data(self):
        """
        تحليل البيانات المجمعة
        """
        console.print("\n[bold blue]🔬 تحليل البيانات المجمعة...[/bold blue]\n")

        if self._decisions_count < 5:
            console.print("[yellow]⚠ عدد القرارات قليل (أقل من 5)[/yellow]")
            console.print("[dim]استمر في المراقبة لجمع المزيد من البيانات[/dim]")
            return

        # تحليل الأنماط
        hypotheses = self.pattern_detector.analyze()

        # عرض النتائج
        stats = self.pattern_detector.get_statistics()

        table = Table(title="📊 إحصائيات التحليل")
        table.add_column("المؤشر", style="cyan")
        table.add_column("القيمة", style="green")

        table.add_row("إجمالي القرارات", str(stats['total_decisions']))
        table.add_row("الارتباطات المكتشفة", str(stats['correlations_found']))
        table.add_row("الفرضيات المولدة", str(stats['hypotheses_generated']))
        table.add_row("متوسط الثقة", f"{stats['average_confidence']:.2%}")

        console.print(table)

        # عرض الفرضيات
        if hypotheses:
            console.print("\n[bold]🎯 الفرضيات المُستنتَجة:[/bold]\n")

            for h in hypotheses:
                console.print(Panel(
                    f"[bold]{h.name}[/bold]\n"
                    f"الوصف: {h.description}\n"
                    f"الثقة: [green]{h.confidence:.2%}[/green]\n"
                    f"شروط الدخول: {len(h.entry_conditions)}\n"
                    f"شروط الخروج: {len(h.exit_conditions)}",
                    title=f"فرضية: {h.name}"
                ))

        # حفظ التحليل
        analysis_file = self.data_dir / "analysis_result.json"
        self.pattern_detector.export_analysis(str(analysis_file))
        console.print(f"\n[green]✓ تم حفظ التحليل: {analysis_file}[/green]")

        return hypotheses

    async def generate_code(self, ea_name: str = "ReversedBot"):
        """
        توليد كود MQ4
        """
        console.print("\n[bold blue]🔨 توليد كود MQ4...[/bold blue]\n")

        # الحصول على الفرضيات
        hypotheses = self.pattern_detector.get_hypotheses()

        if not hypotheses:
            console.print("[yellow]⚠ لا توجد فرضيات للتوليد[/yellow]")
            console.print("[dim]قم بتشغيل التحليل أولاً[/dim]")
            return

        # توليد الكود
        self.code_generator.ea_name = ea_name
        output_file = self.output_dir / f"{ea_name}.mq4"

        code = self.code_generator.generate_from_hypotheses(
            hypotheses,
            str(output_file)
        )

        # عرض النتيجة
        console.print(f"[green]✅ تم توليد الكود بنجاح![/green]")
        console.print(f"   📄 الملف: {output_file}")
        console.print(f"   📏 عدد الأسطر: {len(code.splitlines())}")

        # عرض معاينة
        console.print("\n[bold]📝 معاينة الكود:[/bold]")
        preview = '\n'.join(code.splitlines()[:30])
        console.print(Panel(preview, title="أول 30 سطر"))

        return str(output_file)


# ==================== CLI Commands ====================

@app.command()
def monitor(
        symbol: str = typer.Option("EURUSD", help="الزوج المُراقَب"),
        interval: float = typer.Option(2.0, help="الفاصل بين الالتقاطات (ثواني)"),
        save_screenshots: bool = typer.Option(True, help="حفظ الصور")
):
    """
    🔍 بدء مراقبة MT4 والتقاط الصفقات
    """
    async def run():
        agent = ReverseEngineerAgent(
            symbol=symbol,
            capture_interval=interval,
            save_screenshots=save_screenshots
        )
        await agent.initialize()
        await agent.start_monitoring()

    asyncio.run(run())


@app.command()
def analyze():
    """
    🔬 تحليل البيانات المجمعة واستنتاج الاستراتيجية
    """
    async def run():
        agent = ReverseEngineerAgent()
        await agent.initialize()

        # تحميل البيانات المحفوظة
        # TODO: تحميل من قاعدة البيانات

        await agent.analyze_collected_data()

    asyncio.run(run())


@app.command()
def generate(
        name: str = typer.Option("ReversedBot", help="اسم الـ EA")
):
    """
    🔨 توليد كود MQ4 من الاستراتيجية المُستنتَجة
    """
    async def run():
        agent = ReverseEngineerAgent()
        await agent.initialize()
        await agent.generate_code(ea_name=name)

    asyncio.run(run())


@app.command()
def full_pipeline(
        symbol: str = typer.Option("EURUSD", help="الزوج"),
        duration: int = typer.Option(60, help="مدة المراقبة بالدقائق"),
        ea_name: str = typer.Option("ReversedBot", help="اسم الـ EA")
):
    """
    🚀 تشغيل العملية الكاملة: مراقبة → تحليل → توليد
    """
    async def run():
        agent = ReverseEngineerAgent(symbol=symbol)
        await agent.initialize()

        console.print(f"\n[bold]📋 خطة العمل:[/bold]")
        console.print(f"1. مراقبة MT4 لمدة {duration} دقيقة")
        console.print(f"2. تحليل القرارات المُسجَّلة")
        console.print(f"3. توليد كود {ea_name}.mq4")
        console.print()

        # المراقبة
        # TODO: إضافة timeout

        await agent.start_monitoring()

        # التحليل
        await agent.analyze_collected_data()

        # التوليد
        await agent.generate_code(ea_name=ea_name)

    asyncio.run(run())


@app.command()
def test_capture():
    """
    🧪 اختبار التقاط شاشة MT4
    """
    console.print("\n[bold blue]🧪 اختبار التقاط الشاشة...[/bold blue]\n")

    capture = ScreenCapture(save_path="./test_captures")
    frame = capture.capture_once()

    if frame:
        filename = f"test_{datetime.now().strftime('%H%M%S')}.png"
        frame.save(filename)
        console.print(f"[green]✅ تم الالتقاط بنجاح![/green]")
        console.print(f"   الملف: {filename}")
        console.print(f"   الحجم: {frame.image.size}")
    else:
        console.print("[red]❌ فشل الالتقاط[/red]")


@app.command()
def check_api():
    """
    🔑 التحقق من Claude API
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")

    if api_key:
        console.print("[green]✅ ANTHROPIC_API_KEY موجود[/green]")
        console.print(f"   البداية: {api_key[:10]}...")
    else:
        console.print("[red]❌ ANTHROPIC_API_KEY غير موجود[/red]")
        console.print("\n[yellow]للتعيين:[/yellow]")
        console.print("  Windows: set ANTHROPIC_API_KEY=sk-ant-...")
        console.print("  Linux/Mac: export ANTHROPIC_API_KEY=sk-ant-...")


@app.command()
def info():
    """
    ℹ️ معلومات عن النظام
    """
    console.print(Panel(
        """
[bold cyan]MT4 Bot Reverse Engineering System[/bold cyan]

نظام ذكي لاستنتاج الكود المصدري لبوت MT4 من خلال مراقبة سلوكه.

[bold]🔧 المكونات:[/bold]
• Screen Capture - التقاط شاشة MT4
• Vision Analyzer - تحليل الصورة بـ Claude Vision
• Market Data Engine - بيانات السوق و 50+ مؤشر فني
• Pattern Detector - اكتشاف الأنماط والارتباطات
• Code Generator - توليد كود MQ4

[bold]📋 الخطوات:[/bold]
1. افتح MetaTrader 4 وشغل البوت
2. شغل الأمر: python main.py monitor
3. راقب حتى تُسجَّل عدة صفقات
4. شغل: python main.py analyze
5. شغل: python main.py generate

[bold]⚙️ المتطلبات:[/bold]
• Python 3.10+
• MetaTrader 4 مفتوح
• ANTHROPIC_API_KEY (اختياري)
        """,
        title="ℹ️ معلومات",
        border_style="blue"
    ))


if __name__ == "__main__":
    # إعداد اللوج
    logger.remove()
    logger.add(
        sys.stderr,
        level="INFO",
        format="<dim>{time:HH:mm:ss}</dim> | <level>{message}</level>"
    )
    logger.add(
        "./logs/reverse_engineer.log",
        level="DEBUG",
        rotation="10 MB"
    )

    # تشغيل التطبيق
    app()
