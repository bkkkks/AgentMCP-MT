"""
Live Dashboard - واجهة مرئية شاملة
تعرض حالة الـ Agent في الوقت الفعلي
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict
from dataclasses import dataclass, field
from enum import Enum

from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.text import Text
from rich.progress import Progress, BarColumn, TextColumn, SpinnerColumn
from rich.align import Align
from rich import box
from loguru import logger

sys.path.insert(0, str(Path(__file__).parent.parent))


class AgentPhase(Enum):
    IDLE = "⏸️  في الانتظار"
    PREPARING = "🔧 التحضير"
    RUNNING_ORIGINAL = "▶️  تشغيل البوت الأصلي"
    COLLECTING = "📊 جمع البيانات"
    ANALYZING = "🔬 التحليل"
    GENERATING = "🔨 توليد الكود"
    TESTING = "🧪 الاختبار"
    COMPARING = "📈 المقارنة"
    IMPROVING = "🔄 التحسين"
    COMPLETED = "✅ مكتمل"
    FAILED = "❌ فشل"


@dataclass
class DashboardData:
    """بيانات الـ Dashboard"""
    # الحالة
    phase: AgentPhase = AgentPhase.IDLE
    iteration: int = 0
    max_iterations: int = 10

    # البوت الأصلي
    original_trades: int = 0
    original_sl_changes: int = 0
    original_tp_changes: int = 0
    original_profit: float = 0.0

    # التحليل
    patterns_found: int = 0
    entry_patterns: int = 0
    sl_patterns: int = 0
    tp_patterns: int = 0
    trailing_detected: bool = False

    # التوليد
    generated_file: str = ""
    code_lines: int = 0

    # الاختبار
    test_trades: int = 0
    test_win_rate: float = 0.0
    test_profit: float = 0.0
    test_profit_factor: float = 0.0
    test_drawdown: float = 0.0

    # المقارنة
    similarity: float = 0.0
    target_similarity: float = 0.90

    # السجل
    log_messages: List[str] = field(default_factory=list)

    # تفاصيل الصفقات الأخيرة
    recent_events: List[Dict] = field(default_factory=list)

    def add_log(self, msg: str, level: str = "INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        icon = {"INFO": "ℹ️", "SUCCESS": "✅", "WARNING": "⚠️", "ERROR": "❌"}.get(level, "•")
        self.log_messages.append(f"[{timestamp}] {icon} {msg}")
        if len(self.log_messages) > 15:
            self.log_messages.pop(0)

    def add_event(self, event: Dict):
        self.recent_events.insert(0, event)
        if len(self.recent_events) > 10:
            self.recent_events.pop()


console = Console()


def create_header(data: DashboardData) -> Panel:
    """الهيدر"""
    title = Text()
    title.append("🤖 ", style="bold")
    title.append("MT4 Bot Reverse Engineer", style="bold cyan")
    title.append(" │ ", style="dim")
    title.append(f"المحاولة {data.iteration}/{data.max_iterations}", style="yellow")

    return Panel(
        Align.center(title),
        style="white on blue",
        height=3
    )


def create_phase_panel(data: DashboardData) -> Panel:
    """لوحة المرحلة الحالية"""
    phases = [
        (AgentPhase.PREPARING, "التحضير"),
        (AgentPhase.RUNNING_ORIGINAL, "تشغيل البوت"),
        (AgentPhase.COLLECTING, "الجمع"),
        (AgentPhase.ANALYZING, "التحليل"),
        (AgentPhase.GENERATING, "التوليد"),
        (AgentPhase.TESTING, "الاختبار"),
        (AgentPhase.COMPARING, "المقارنة"),
    ]

    content = Text()
    for phase, name in phases:
        if data.phase == phase:
            content.append(f"▶ {name}\n", style="bold green")
        elif phases.index((phase, name)) < phases.index((data.phase, data.phase.value.split()[1])) if data.phase in [p[0] for p in phases] else False:
            content.append(f"✓ {name}\n", style="dim green")
        else:
            content.append(f"○ {name}\n", style="dim")

    return Panel(content, title="📍 المراحل", border_style="cyan")


def create_original_bot_panel(data: DashboardData) -> Panel:
    """لوحة البوت الأصلي"""
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Label", style="dim")
    table.add_column("Value", justify="right")

    table.add_row("الصفقات:", f"[bold cyan]{data.original_trades}[/bold cyan]")
    table.add_row("تغييرات SL:", f"[yellow]{data.original_sl_changes}[/yellow]")
    table.add_row("تغييرات TP:", f"[yellow]{data.original_tp_changes}[/yellow]")

    profit_style = "green" if data.original_profit >= 0 else "red"
    table.add_row("الربح:", f"[{profit_style}]${data.original_profit:.2f}[/{profit_style}]")

    trailing = "[green]✓ نعم[/green]" if data.trailing_detected else "[dim]✗ لا[/dim]"
    table.add_row("Trailing Stop:", trailing)

    return Panel(table, title="📊 البوت الأصلي", border_style="blue")


def create_analysis_panel(data: DashboardData) -> Panel:
    """لوحة التحليل"""
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Label", style="dim")
    table.add_column("Value", justify="right")

    table.add_row("أنماط الدخول:", f"[cyan]{data.entry_patterns}[/cyan]")
    table.add_row("أنماط SL:", f"[cyan]{data.sl_patterns}[/cyan]")
    table.add_row("أنماط TP:", f"[cyan]{data.tp_patterns}[/cyan]")
    table.add_row("─" * 15, "─" * 8)
    table.add_row("الإجمالي:", f"[bold]{data.patterns_found}[/bold]")

    return Panel(table, title="🔬 التحليل", border_style="magenta")


def create_generation_panel(data: DashboardData) -> Panel:
    """لوحة التوليد"""
    content = Text()

    if data.generated_file:
        content.append("📄 ", style="bold")
        content.append(f"{data.generated_file}\n", style="cyan")
        content.append(f"   {data.code_lines} سطر\n", style="dim")
    else:
        content.append("في الانتظار...", style="dim")

    return Panel(content, title="🔨 الكود المُولَّد", border_style="yellow")


def create_test_panel(data: DashboardData) -> Panel:
    """لوحة الاختبار"""
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Label", style="dim")
    table.add_column("Value", justify="right")

    table.add_row("الصفقات:", f"{data.test_trades}")

    wr_style = "green" if data.test_win_rate >= 50 else "red"
    table.add_row("نسبة الفوز:", f"[{wr_style}]{data.test_win_rate:.1f}%[/{wr_style}]")

    profit_style = "green" if data.test_profit >= 0 else "red"
    table.add_row("الربح:", f"[{profit_style}]${data.test_profit:.2f}[/{profit_style}]")

    pf_style = "green" if data.test_profit_factor >= 1.5 else "yellow" if data.test_profit_factor >= 1 else "red"
    table.add_row("Profit Factor:", f"[{pf_style}]{data.test_profit_factor:.2f}[/{pf_style}]")

    dd_style = "green" if data.test_drawdown <= 20 else "yellow" if data.test_drawdown <= 30 else "red"
    table.add_row("Drawdown:", f"[{dd_style}]{data.test_drawdown:.1f}%[/{dd_style}]")

    return Panel(table, title="🧪 نتائج الاختبار", border_style="green")


def create_comparison_panel(data: DashboardData) -> Panel:
    """لوحة المقارنة"""
    # شريط التقدم
    progress_pct = min(data.similarity / data.target_similarity * 100, 100)

    bar_width = 20
    filled = int(progress_pct / 100 * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)

    if data.similarity >= data.target_similarity:
        bar_style = "bold green"
        status = "✅ تحقق الهدف!"
    elif data.similarity >= data.target_similarity * 0.8:
        bar_style = "yellow"
        status = "🔄 قريب..."
    else:
        bar_style = "red"
        status = "⏳ يحتاج تحسين"

    content = Text()
    content.append(f"التشابه: [{bar_style}]{data.similarity:.1%}[/{bar_style}]\n")
    content.append(f"الهدف:   {data.target_similarity:.0%}\n\n", style="dim")
    content.append(f"[{bar_style}]{bar}[/{bar_style}] ", style=bar_style)
    content.append(f"{progress_pct:.0f}%\n\n")
    content.append(status)

    return Panel(content, title="📈 المقارنة", border_style="cyan")


def create_events_panel(data: DashboardData) -> Panel:
    """لوحة الأحداث الأخيرة"""
    if not data.recent_events:
        return Panel("[dim]في انتظار الأحداث...[/dim]", title="📋 آخر الأحداث", border_style="dim")

    table = Table(show_header=True, box=box.SIMPLE, padding=(0, 1))
    table.add_column("الوقت", style="dim", width=8)
    table.add_column("الحدث", width=12)
    table.add_column("التفاصيل", style="dim")

    for event in data.recent_events[:8]:
        event_type = event.get('type', '')
        style = "green" if "OPEN" in event_type else "red" if "CLOSE" in event_type else "yellow"
        table.add_row(
            event.get('time', ''),
            f"[{style}]{event_type}[/{style}]",
            event.get('details', '')[:25]
        )

    return Panel(table, title="📋 آخر الأحداث", border_style="blue")


def create_log_panel(data: DashboardData) -> Panel:
    """لوحة السجل"""
    if not data.log_messages:
        return Panel("[dim]في انتظار الرسائل...[/dim]", title="📝 السجل", border_style="dim")

    content = Text()
    for msg in data.log_messages[-12:]:
        content.append(msg + "\n")

    return Panel(content, title="📝 السجل", border_style="dim")


def create_layout(data: DashboardData) -> Layout:
    """إنشاء التخطيط الكامل"""
    layout = Layout()

    # التقسيم الرئيسي
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="main", ratio=1),
        Layout(name="footer", size=15)
    )

    # القسم الرئيسي
    layout["main"].split_row(
        Layout(name="left", ratio=1),
        Layout(name="center", ratio=2),
        Layout(name="right", ratio=1)
    )

    # اليسار
    layout["left"].split_column(
        Layout(name="phase"),
        Layout(name="original"),
    )

    # الوسط
    layout["center"].split_column(
        Layout(name="comparison", size=10),
        Layout(name="events"),
    )

    # اليمين
    layout["right"].split_column(
        Layout(name="analysis"),
        Layout(name="test"),
    )

    # الفوتر
    layout["footer"].split_row(
        Layout(name="generation", ratio=1),
        Layout(name="log", ratio=2),
    )

    # تعبئة اللوحات
    layout["header"].update(create_header(data))
    layout["phase"].update(create_phase_panel(data))
    layout["original"].update(create_original_bot_panel(data))
    layout["comparison"].update(create_comparison_panel(data))
    layout["events"].update(create_events_panel(data))
    layout["analysis"].update(create_analysis_panel(data))
    layout["test"].update(create_test_panel(data))
    layout["generation"].update(create_generation_panel(data))
    layout["log"].update(create_log_panel(data))

    return layout


class LiveDashboard:
    """الـ Dashboard الحي"""

    def __init__(self):
        self.data = DashboardData()
        self._running = False

    async def run(self):
        """تشغيل الـ Dashboard"""
        self._running = True

        with Live(create_layout(self.data), refresh_per_second=4, screen=True) as live:
            while self._running:
                live.update(create_layout(self.data))
                await asyncio.sleep(0.25)

    def stop(self):
        self._running = False

    # ====== API للتحديث ======

    def set_phase(self, phase: AgentPhase):
        self.data.phase = phase
        self.data.add_log(f"المرحلة: {phase.value}")

    def set_iteration(self, iteration: int, max_iterations: int = 10):
        self.data.iteration = iteration
        self.data.max_iterations = max_iterations

    def update_original(self, trades: int, sl_changes: int, tp_changes: int, profit: float, trailing: bool):
        self.data.original_trades = trades
        self.data.original_sl_changes = sl_changes
        self.data.original_tp_changes = tp_changes
        self.data.original_profit = profit
        self.data.trailing_detected = trailing

    def update_analysis(self, entry: int, sl: int, tp: int):
        self.data.entry_patterns = entry
        self.data.sl_patterns = sl
        self.data.tp_patterns = tp
        self.data.patterns_found = entry + sl + tp

    def update_generation(self, filename: str, lines: int):
        self.data.generated_file = filename
        self.data.code_lines = lines

    def update_test(self, trades: int, win_rate: float, profit: float, pf: float, dd: float):
        self.data.test_trades = trades
        self.data.test_win_rate = win_rate
        self.data.test_profit = profit
        self.data.test_profit_factor = pf
        self.data.test_drawdown = dd

    def update_similarity(self, similarity: float):
        self.data.similarity = similarity

    def add_event(self, event_type: str, details: str):
        self.data.add_event({
            'time': datetime.now().strftime("%H:%M:%S"),
            'type': event_type,
            'details': details
        })

    def log(self, message: str, level: str = "INFO"):
        self.data.add_log(message, level)


async def demo():
    """عرض توضيحي"""
    dashboard = LiveDashboard()

    # تشغيل في الخلفية
    task = asyncio.create_task(dashboard.run())

    try:
        # محاكاة العمل
        dashboard.set_iteration(1, 5)

        # التحضير
        dashboard.set_phase(AgentPhase.PREPARING)
        dashboard.log("تهيئة النظام...")
        await asyncio.sleep(2)

        # تشغيل البوت
        dashboard.set_phase(AgentPhase.RUNNING_ORIGINAL)
        dashboard.log("تشغيل البوت على بيانات تاريخية...")

        for i in range(1, 51):
            await asyncio.sleep(0.1)
            dashboard.update_original(i * 20, i * 5, i * 3, i * 10 - 200, i > 20)
            if i % 10 == 0:
                dashboard.add_event("OPEN", f"BUY EURUSD @ 1.085{i}")
            if i % 15 == 0:
                dashboard.add_event("MODIFY_SL", f"SL → 1.084{i}")

        # التحليل
        dashboard.set_phase(AgentPhase.ANALYZING)
        dashboard.log("تحليل الأنماط...")
        await asyncio.sleep(2)
        dashboard.update_analysis(25, 45, 30)

        # التوليد
        dashboard.set_phase(AgentPhase.GENERATING)
        dashboard.log("توليد كود MQ4...")
        await asyncio.sleep(2)
        dashboard.update_generation("ReversedBot.mq4", 450)

        # الاختبار
        dashboard.set_phase(AgentPhase.TESTING)
        dashboard.log("اختبار الكود المُولَّد...")
        await asyncio.sleep(2)
        dashboard.update_test(850, 58.5, 1250.50, 1.65, 15.3)

        # المقارنة
        dashboard.set_phase(AgentPhase.COMPARING)
        for sim in range(0, 92, 5):
            dashboard.update_similarity(sim / 100)
            await asyncio.sleep(0.3)

        dashboard.log("✅ تم الوصول للهدف!", "SUCCESS")
        dashboard.set_phase(AgentPhase.COMPLETED)

        await asyncio.sleep(5)

    except KeyboardInterrupt:
        pass
    finally:
        dashboard.stop()
        task.cancel()


if __name__ == "__main__":
    asyncio.run(demo())
