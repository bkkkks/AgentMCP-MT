"""
MT4 Reverse Engineer - Live Dashboard
واجهة مرئية لمراقبة عمل النظام
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List
import threading
import time

from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.text import Text
from rich.progress import Progress, BarColumn, TextColumn, SpinnerColumn
from rich.align import Align
from loguru import logger

# إضافة المسار
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.capture import ScreenCapture, MT4Window
from src.vision import VisionAnalyzer
from src.vision.models import BotDecision, DecisionType
from src.market import MarketDataEngine
from src.patterns import PatternDetector

console = Console()


class DashboardState:
    """حالة الـ Dashboard"""

    def __init__(self):
        self.is_running = False
        self.is_monitoring = False
        self.mt4_connected = False
        self.api_connected = False

        # إحصائيات
        self.total_frames = 0
        self.total_decisions = 0
        self.buy_count = 0
        self.sell_count = 0
        self.modify_count = 0
        self.close_count = 0

        # آخر البيانات
        self.last_frame_time: Optional[datetime] = None
        self.last_price = 0.0
        self.last_symbol = "---"
        self.current_trades: List[dict] = []

        # القرارات الأخيرة
        self.recent_decisions: List[dict] = []

        # الأنماط المكتشفة
        self.patterns_found = 0
        self.confidence = 0.0

        # رسائل اللوج
        self.log_messages: List[str] = []

    def add_log(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_messages.append(f"[{timestamp}] {message}")
        if len(self.log_messages) > 10:
            self.log_messages.pop(0)

    def add_decision(self, decision: BotDecision):
        self.total_decisions += 1

        dec_type = decision.decision_type
        if dec_type == DecisionType.OPEN_TRADE:
            if decision.trade_info and decision.trade_info.trade_type.value == 'buy':
                self.buy_count += 1
            else:
                self.sell_count += 1
        elif dec_type == DecisionType.CLOSE_TRADE:
            self.close_count += 1
        elif dec_type in [DecisionType.MODIFY_SL, DecisionType.MODIFY_TP, DecisionType.MODIFY_BOTH]:
            self.modify_count += 1

        # إضافة للقرارات الأخيرة
        self.recent_decisions.insert(0, {
            'time': datetime.now().strftime("%H:%M:%S"),
            'type': dec_type.value,
            'details': str(decision.trade_info) if decision.trade_info else ''
        })
        if len(self.recent_decisions) > 5:
            self.recent_decisions.pop()


def create_header() -> Panel:
    """إنشاء الهيدر"""
    header_text = Text()
    header_text.append("🤖 ", style="bold")
    header_text.append("MT4 Bot Reverse Engineer", style="bold cyan")
    header_text.append(" - ", style="dim")
    header_text.append("Live Dashboard", style="bold green")

    return Panel(
        Align.center(header_text),
        style="bold white on blue",
        height=3
    )


def create_status_panel(state: DashboardState) -> Panel:
    """إنشاء لوحة الحالة"""
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Label", style="dim")
    table.add_column("Value")

    # حالة MT4
    mt4_status = "[green]● متصل[/green]" if state.mt4_connected else "[red]● غير متصل[/red]"
    table.add_row("MT4:", mt4_status)

    # حالة API
    api_status = "[green]● متصل[/green]" if state.api_connected else "[yellow]● بدون API[/yellow]"
    table.add_row("Claude API:", api_status)

    # حالة المراقبة
    monitor_status = "[green]● قيد المراقبة[/green]" if state.is_monitoring else "[dim]● متوقف[/dim]"
    table.add_row("المراقبة:", monitor_status)

    # آخر التقاط
    last_time = state.last_frame_time.strftime("%H:%M:%S") if state.last_frame_time else "---"
    table.add_row("آخر التقاط:", last_time)

    return Panel(table, title="📡 الحالة", border_style="cyan")


def create_market_panel(state: DashboardState) -> Panel:
    """إنشاء لوحة السوق"""
    content = Text()
    content.append(f"الزوج: ", style="dim")
    content.append(f"{state.last_symbol}\n", style="bold cyan")
    content.append(f"السعر: ", style="dim")
    content.append(f"{state.last_price:.5f}\n", style="bold green")
    content.append(f"الصفقات المفتوحة: ", style="dim")
    content.append(f"{len(state.current_trades)}", style="bold yellow")

    return Panel(content, title="💹 السوق", border_style="green")


def create_stats_panel(state: DashboardState) -> Panel:
    """إنشاء لوحة الإحصائيات"""
    table = Table(show_header=False, box=None)
    table.add_column("Stat", style="dim")
    table.add_column("Value", justify="right")

    table.add_row("إجمالي الإطارات:", f"[cyan]{state.total_frames}[/cyan]")
    table.add_row("إجمالي القرارات:", f"[bold yellow]{state.total_decisions}[/bold yellow]")
    table.add_row("", "")
    table.add_row("🟢 Buy:", f"[green]{state.buy_count}[/green]")
    table.add_row("🔴 Sell:", f"[red]{state.sell_count}[/red]")
    table.add_row("🔄 Modify:", f"[blue]{state.modify_count}[/blue]")
    table.add_row("⏹ Close:", f"[dim]{state.close_count}[/dim]")

    return Panel(table, title="📊 الإحصائيات", border_style="yellow")


def create_decisions_panel(state: DashboardState) -> Panel:
    """إنشاء لوحة القرارات الأخيرة"""
    if not state.recent_decisions:
        content = Text("لا توجد قرارات بعد...", style="dim")
    else:
        table = Table(show_header=True, box=None)
        table.add_column("الوقت", style="dim")
        table.add_column("النوع")
        table.add_column("التفاصيل", style="dim")

        for dec in state.recent_decisions[:5]:
            dec_type = dec['type']
            if 'open' in dec_type:
                style = "green" if 'buy' in dec.get('details', '').lower() else "red"
            elif 'close' in dec_type:
                style = "yellow"
            else:
                style = "blue"

            table.add_row(dec['time'], f"[{style}]{dec_type}[/{style}]", dec['details'][:30])

        content = table

    return Panel(content, title="🎯 آخر القرارات", border_style="magenta")


def create_patterns_panel(state: DashboardState) -> Panel:
    """إنشاء لوحة الأنماط"""
    content = Text()
    content.append(f"الأنماط المكتشفة: ", style="dim")
    content.append(f"{state.patterns_found}\n", style="bold cyan")
    content.append(f"مستوى الثقة: ", style="dim")

    if state.confidence > 0.7:
        conf_style = "bold green"
    elif state.confidence > 0.4:
        conf_style = "bold yellow"
    else:
        conf_style = "bold red"

    content.append(f"{state.confidence:.1%}", style=conf_style)

    return Panel(content, title="🔍 الأنماط", border_style="cyan")


def create_log_panel(state: DashboardState) -> Panel:
    """إنشاء لوحة اللوج"""
    if not state.log_messages:
        content = Text("في انتظار الأحداث...", style="dim")
    else:
        content = Text()
        for msg in state.log_messages[-8:]:
            content.append(msg + "\n", style="dim")

    return Panel(content, title="📝 السجل", border_style="dim")


def create_controls_panel() -> Panel:
    """إنشاء لوحة التحكم"""
    content = Text()
    content.append("[M] ", style="bold cyan")
    content.append("بدء/إيقاف المراقبة  ", style="dim")
    content.append("[A] ", style="bold cyan")
    content.append("تحليل  ", style="dim")
    content.append("[G] ", style="bold cyan")
    content.append("توليد الكود  ", style="dim")
    content.append("[B] ", style="bold cyan")
    content.append("Backtest  ", style="dim")
    content.append("[Q] ", style="bold red")
    content.append("خروج", style="dim")

    return Panel(content, title="⌨️ التحكم", border_style="blue")


def create_layout(state: DashboardState) -> Layout:
    """إنشاء التخطيط الكامل"""
    layout = Layout()

    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="main", ratio=1),
        Layout(name="controls", size=3)
    )

    layout["main"].split_row(
        Layout(name="left", ratio=1),
        Layout(name="center", ratio=2),
        Layout(name="right", ratio=1)
    )

    layout["left"].split_column(
        Layout(name="status"),
        Layout(name="market"),
        Layout(name="patterns")
    )

    layout["center"].split_column(
        Layout(name="decisions", ratio=1),
        Layout(name="log", ratio=1)
    )

    layout["right"].split_column(
        Layout(name="stats")
    )

    # تعبئة اللوحات
    layout["header"].update(create_header())
    layout["status"].update(create_status_panel(state))
    layout["market"].update(create_market_panel(state))
    layout["patterns"].update(create_patterns_panel(state))
    layout["stats"].update(create_stats_panel(state))
    layout["decisions"].update(create_decisions_panel(state))
    layout["log"].update(create_log_panel(state))
    layout["controls"].update(create_controls_panel())

    return layout


class Dashboard:
    """الـ Dashboard الرئيسي"""

    def __init__(self):
        self.state = DashboardState()
        self.screen_capture: Optional[ScreenCapture] = None
        self.vision_analyzer: Optional[VisionAnalyzer] = None
        self.market_engine: Optional[MarketDataEngine] = None
        self.pattern_detector: Optional[PatternDetector] = None

        self._running = False
        self._monitor_task: Optional[asyncio.Task] = None

    async def initialize(self):
        """تهيئة المكونات"""
        self.state.add_log("جاري تهيئة النظام...")

        # Screen Capture
        self.screen_capture = ScreenCapture(
            window_title="MetaTrader 4",
            interval=2.0,
            save_path="./data/screenshots"
        )

        # التحقق من MT4
        mt4_window = MT4Window()
        if mt4_window.find_window():
            self.state.mt4_connected = True
            self.state.add_log("✓ MT4 متصل")
        else:
            self.state.add_log("✗ MT4 غير متصل")

        # Vision Analyzer
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if api_key:
            self.vision_analyzer = VisionAnalyzer(api_key=api_key)
            self.state.api_connected = True
            self.state.add_log("✓ Claude API متصل")
        else:
            from src.vision.analyzer import MockVisionAnalyzer
            self.vision_analyzer = MockVisionAnalyzer()
            self.state.add_log("⚠ يعمل بدون API")

        # Market Engine
        self.market_engine = MarketDataEngine(symbol="EURUSD")
        await self.market_engine.fetch_data(period="7d")
        self.state.add_log("✓ بيانات السوق جاهزة")

        # Pattern Detector
        self.pattern_detector = PatternDetector()

        self.state.is_running = True
        self.state.add_log("✓ النظام جاهز!")

    async def start_monitoring(self):
        """بدء المراقبة"""
        if self.state.is_monitoring:
            return

        self.state.is_monitoring = True
        self.state.add_log("▶ بدء المراقبة...")

        async def process_frame(frame):
            self.state.total_frames += 1
            self.state.last_frame_time = frame.timestamp

            # تحليل الصورة
            result = await self.vision_analyzer.analyze_frame(frame)

            if result.market_state:
                self.state.last_symbol = result.market_state.symbol
                self.state.last_price = result.market_state.bid
                self.state.current_trades = [
                    t.to_dict() for t in result.market_state.open_trades
                ]

                # معالجة القرارات
                for decision in result.decisions_detected:
                    self.state.add_decision(decision)
                    self.state.add_log(f"🎯 قرار: {decision.decision_type.value}")

                    # إضافة للـ pattern detector
                    indicators = self.market_engine.get_latest_indicators()
                    if indicators:
                        self.pattern_detector.add_decision(decision, indicators)

        self.screen_capture.on_capture(process_frame)

        try:
            await self.screen_capture.start_continuous_capture()
        except asyncio.CancelledError:
            pass

    def stop_monitoring(self):
        """إيقاف المراقبة"""
        self.state.is_monitoring = False
        self.screen_capture.stop()
        self.state.add_log("⏹ تم إيقاف المراقبة")

    async def analyze(self):
        """تحليل البيانات"""
        self.state.add_log("🔬 جاري التحليل...")

        hypotheses = self.pattern_detector.analyze()
        stats = self.pattern_detector.get_statistics()

        self.state.patterns_found = stats['correlations_found']
        self.state.confidence = stats['average_confidence']

        self.state.add_log(f"✓ تم اكتشاف {len(hypotheses)} فرضية")

        return hypotheses

    async def generate_code(self, ea_name: str = "ReversedBot"):
        """توليد الكود"""
        self.state.add_log(f"🔨 توليد {ea_name}.mq4...")

        from src.generator import MQ4CodeGenerator

        generator = MQ4CodeGenerator(ea_name=ea_name)
        hypotheses = self.pattern_detector.get_hypotheses()

        if hypotheses:
            output_path = f"./output/{ea_name}.mq4"
            generator.generate_from_hypotheses(hypotheses, output_path)
            self.state.add_log(f"✓ تم الحفظ: {output_path}")
            return output_path
        else:
            self.state.add_log("✗ لا توجد فرضيات")
            return None

    async def run(self):
        """تشغيل الـ Dashboard"""
        await self.initialize()

        with Live(create_layout(self.state), refresh_per_second=2, screen=True) as live:
            while self.state.is_running:
                live.update(create_layout(self.state))
                await asyncio.sleep(0.5)


async def main():
    """نقطة البدء"""
    dashboard = Dashboard()

    console.print("\n[bold blue]🚀 جاري تشغيل Dashboard...[/bold blue]\n")

    try:
        await dashboard.initialize()

        # تشغيل المراقبة في الخلفية
        monitor_task = asyncio.create_task(dashboard.start_monitoring())

        # تشغيل الواجهة
        with Live(create_layout(dashboard.state), refresh_per_second=2, screen=True) as live:
            while dashboard.state.is_running:
                live.update(create_layout(dashboard.state))
                await asyncio.sleep(0.5)

    except KeyboardInterrupt:
        console.print("\n[yellow]⏹ تم الإيقاف[/yellow]")
    finally:
        dashboard.stop_monitoring()


if __name__ == "__main__":
    asyncio.run(main())
