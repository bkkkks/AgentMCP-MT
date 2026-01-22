"""
Full Dashboard - واجهة تفاعلية شاملة
تعرض كل شيء + تسمح بتحديد نسبة التشابه المطلوبة
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Callable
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
from rich.prompt import Prompt, IntPrompt, FloatPrompt
from rich import box
from loguru import logger

sys.path.insert(0, str(Path(__file__).parent.parent))

console = Console()


class AgentPhase(Enum):
    """مراحل الوكيل"""
    IDLE = ("⏸️", "في الانتظار", "dim")
    CONFIGURING = ("⚙️", "الإعداد", "cyan")
    PREPARING = ("🔧", "التحضير", "yellow")
    RUNNING_BOT = ("▶️", "تشغيل البوت", "blue")
    COLLECTING = ("📊", "جمع البيانات", "magenta")
    ANALYZING = ("🔬", "التحليل", "cyan")
    UNDERSTANDING = ("🧠", "فهم القرارات", "yellow")
    GENERATING = ("🔨", "توليد الكود", "green")
    TESTING = ("🧪", "الاختبار", "blue")
    COMPARING = ("📈", "المقارنة", "cyan")
    IMPROVING = ("🔄", "التحسين", "yellow")
    COMPLETED = ("✅", "مكتمل", "green")
    FAILED = ("❌", "فشل", "red")


@dataclass
class AgentSettings:
    """إعدادات الوكيل"""
    target_similarity: float = 0.90     # نسبة التشابه المطلوبة
    min_trades: int = 500               # الحد الأدنى للصفقات
    max_iterations: int = 10            # المحاولات القصوى
    symbol: str = "EURUSD"
    timeframe: str = "M15"


@dataclass
class DashboardState:
    """حالة الـ Dashboard"""
    # الإعدادات
    settings: AgentSettings = field(default_factory=AgentSettings)

    # الحالة
    phase: AgentPhase = AgentPhase.IDLE
    iteration: int = 0
    is_running: bool = False
    start_time: Optional[datetime] = None

    # البوت الأصلي
    original_trades: int = 0
    original_events: int = 0
    original_sl_changes: int = 0
    original_tp_changes: int = 0
    original_profit: float = 0.0
    trailing_detected: bool = False

    # فهم القرارات
    decisions_analyzed: int = 0
    entry_reasons: Dict[str, int] = field(default_factory=dict)
    sl_reasons: Dict[str, int] = field(default_factory=dict)
    tp_reasons: Dict[str, int] = field(default_factory=dict)

    # القواعد المُستنتَجة
    entry_rules: int = 0
    sl_rules: int = 0
    tp_rules: int = 0
    exit_rules: int = 0

    # التوليد
    generated_file: str = ""
    code_lines: int = 0
    code_functions: int = 0

    # الاختبار
    test_trades: int = 0
    test_win_rate: float = 0.0
    test_profit: float = 0.0
    test_profit_factor: float = 0.0
    test_drawdown: float = 0.0

    # المقارنة
    current_similarity: float = 0.0
    similarity_history: List[float] = field(default_factory=list)
    best_similarity: float = 0.0

    # السجل
    logs: List[str] = field(default_factory=list)
    recent_events: List[Dict] = field(default_factory=list)
    recent_decisions: List[Dict] = field(default_factory=list)

    def log(self, msg: str, level: str = "INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        icons = {"INFO": "ℹ️", "SUCCESS": "✅", "WARNING": "⚠️", "ERROR": "❌", "DECISION": "🧠"}
        icon = icons.get(level, "•")
        self.logs.append(f"[{timestamp}] {icon} {msg}")
        if len(self.logs) > 20:
            self.logs.pop(0)

    def add_event(self, event_type: str, details: str):
        self.recent_events.insert(0, {
            'time': datetime.now().strftime("%H:%M:%S"),
            'type': event_type,
            'details': details
        })
        if len(self.recent_events) > 15:
            self.recent_events.pop()

    def add_decision(self, reason: str, explanation: str, confidence: float):
        self.recent_decisions.insert(0, {
            'time': datetime.now().strftime("%H:%M:%S"),
            'reason': reason,
            'explanation': explanation[:40],
            'confidence': confidence
        })
        if len(self.recent_decisions) > 10:
            self.recent_decisions.pop()


def create_header(state: DashboardState) -> Panel:
    """الهيدر مع حالة المرحلة"""
    phase = state.phase
    icon, name, style = phase.value

    title = Text()
    title.append("🤖 ", style="bold")
    title.append("MT4 Bot Reverse Engineer", style="bold cyan")
    title.append(" │ ", style="dim")

    if state.is_running:
        title.append(f"{icon} {name}", style=f"bold {style}")
        title.append(" │ ", style="dim")
        title.append(f"المحاولة {state.iteration}/{state.settings.max_iterations}", style="yellow")

        if state.start_time:
            elapsed = datetime.now() - state.start_time
            title.append(f" │ ⏱️ {elapsed.seconds // 60}:{elapsed.seconds % 60:02d}", style="dim")
    else:
        title.append("جاهز للتشغيل", style="dim")

    return Panel(Align.center(title), style="white on blue", height=3)


def create_settings_panel(state: DashboardState) -> Panel:
    """لوحة الإعدادات"""
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Label", style="dim")
    table.add_column("Value", justify="right")

    s = state.settings

    table.add_row("🎯 نسبة التشابه:", f"[bold cyan]{s.target_similarity:.0%}[/bold cyan]")
    table.add_row("📊 الحد الأدنى:", f"{s.min_trades} صفقة")
    table.add_row("🔄 المحاولات:", f"{s.max_iterations}")
    table.add_row("💱 الزوج:", s.symbol)
    table.add_row("⏰ الإطار:", s.timeframe)

    return Panel(table, title="⚙️ الإعدادات", border_style="cyan")


def create_original_panel(state: DashboardState) -> Panel:
    """لوحة البوت الأصلي"""
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Label", style="dim")
    table.add_column("Value", justify="right")

    table.add_row("الصفقات:", f"[bold cyan]{state.original_trades}[/bold cyan]")
    table.add_row("الأحداث:", f"{state.original_events}")
    table.add_row("تغييرات SL:", f"[yellow]{state.original_sl_changes}[/yellow]")
    table.add_row("تغييرات TP:", f"[yellow]{state.original_tp_changes}[/yellow]")

    profit_style = "green" if state.original_profit >= 0 else "red"
    table.add_row("الربح:", f"[{profit_style}]${state.original_profit:.2f}[/{profit_style}]")

    trailing = "[green]✓[/green]" if state.trailing_detected else "[dim]✗[/dim]"
    table.add_row("Trailing:", trailing)

    return Panel(table, title="📊 البوت الأصلي", border_style="blue")


def create_understanding_panel(state: DashboardState) -> Panel:
    """لوحة فهم القرارات"""
    content = Text()

    content.append(f"القرارات المُحللة: ", style="dim")
    content.append(f"{state.decisions_analyzed}\n\n", style="bold cyan")

    content.append("🎯 أسباب الدخول:\n", style="bold")
    for reason, count in list(state.entry_reasons.items())[:3]:
        content.append(f"  • {reason}: {count}\n", style="dim")

    content.append("\n🔄 أسباب SL:\n", style="bold")
    for reason, count in list(state.sl_reasons.items())[:3]:
        content.append(f"  • {reason}: {count}\n", style="dim")

    return Panel(content, title="🧠 فهم القرارات", border_style="magenta")


def create_rules_panel(state: DashboardState) -> Panel:
    """لوحة القواعد المُستنتَجة"""
    table = Table(show_header=False, box=None)
    table.add_column("Type", style="dim")
    table.add_column("Count", justify="right")

    total = state.entry_rules + state.sl_rules + state.tp_rules + state.exit_rules

    table.add_row("قواعد الدخول:", f"[green]{state.entry_rules}[/green]")
    table.add_row("قواعد SL:", f"[yellow]{state.sl_rules}[/yellow]")
    table.add_row("قواعد TP:", f"[yellow]{state.tp_rules}[/yellow]")
    table.add_row("قواعد الخروج:", f"[red]{state.exit_rules}[/red]")
    table.add_row("─" * 15, "─" * 5)
    table.add_row("الإجمالي:", f"[bold]{total}[/bold]")

    return Panel(table, title="📜 القواعد", border_style="yellow")


def create_similarity_panel(state: DashboardState) -> Panel:
    """لوحة التشابه - الأهم!"""
    target = state.settings.target_similarity
    current = state.current_similarity
    best = state.best_similarity

    # شريط التقدم
    progress_pct = min(current / target * 100, 100)
    bar_width = 25
    filled = int(progress_pct / 100 * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)

    if current >= target:
        bar_style = "bold green"
        status = "🎉 تحقق الهدف!"
    elif current >= target * 0.8:
        bar_style = "yellow"
        status = "🔄 قريب جداً..."
    elif current >= target * 0.5:
        bar_style = "yellow"
        status = "📈 تقدم جيد"
    else:
        bar_style = "red"
        status = "⏳ يحتاج عمل أكثر"

    content = Text()
    content.append("التشابه الحالي:\n", style="dim")
    content.append(f"  {current:.1%}", style=f"bold {bar_style} underline")
    content.append(f" / {target:.0%}\n\n", style="dim")

    content.append(f"[{bar_style}]{bar}[/{bar_style}]", style=bar_style)
    content.append(f" {progress_pct:.0f}%\n\n")

    content.append(f"أفضل نتيجة: ", style="dim")
    content.append(f"{best:.1%}\n", style="cyan")

    content.append(f"\n{status}", style="bold")

    # تاريخ التشابه
    if state.similarity_history:
        content.append("\n\nالتاريخ: ", style="dim")
        for sim in state.similarity_history[-5:]:
            style = "green" if sim >= target else "yellow" if sim >= target * 0.7 else "red"
            content.append(f"[{style}]{sim:.0%}[/{style}] ")

    return Panel(content, title=f"🎯 التشابه (الهدف: {target:.0%})", border_style="green")


def create_generation_panel(state: DashboardState) -> Panel:
    """لوحة توليد الكود"""
    content = Text()

    if state.generated_file:
        content.append("📄 ", style="bold")
        content.append(f"{state.generated_file}\n\n", style="cyan")
        content.append(f"   📏 {state.code_lines} سطر\n", style="dim")
        content.append(f"   🔧 {state.code_functions} دالة\n", style="dim")
    else:
        content.append("في انتظار التوليد...", style="dim")

    return Panel(content, title="🔨 الكود المُولَّد", border_style="yellow")


def create_test_panel(state: DashboardState) -> Panel:
    """لوحة نتائج الاختبار"""
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Metric", style="dim")
    table.add_column("Value", justify="right")

    table.add_row("الصفقات:", f"{state.test_trades}")

    wr_style = "green" if state.test_win_rate >= 50 else "yellow" if state.test_win_rate >= 40 else "red"
    table.add_row("نسبة الفوز:", f"[{wr_style}]{state.test_win_rate:.1f}%[/{wr_style}]")

    profit_style = "green" if state.test_profit > 0 else "red"
    table.add_row("الربح:", f"[{profit_style}]${state.test_profit:.2f}[/{profit_style}]")

    pf_style = "green" if state.test_profit_factor >= 1.5 else "yellow" if state.test_profit_factor >= 1 else "red"
    table.add_row("Profit Factor:", f"[{pf_style}]{state.test_profit_factor:.2f}[/{pf_style}]")

    dd_style = "green" if state.test_drawdown <= 15 else "yellow" if state.test_drawdown <= 25 else "red"
    table.add_row("Drawdown:", f"[{dd_style}]{state.test_drawdown:.1f}%[/{dd_style}]")

    return Panel(table, title="🧪 نتائج الاختبار", border_style="blue")


def create_events_panel(state: DashboardState) -> Panel:
    """لوحة الأحداث"""
    if not state.recent_events:
        return Panel("[dim]في انتظار الأحداث...[/dim]", title="📋 الأحداث", border_style="dim")

    table = Table(show_header=True, box=box.SIMPLE, padding=(0, 1))
    table.add_column("⏰", width=8)
    table.add_column("الحدث", width=12)
    table.add_column("التفاصيل")

    for event in state.recent_events[:10]:
        event_type = event.get('type', '')
        style = "green" if "OPEN" in event_type else "red" if "CLOSE" in event_type else "yellow"
        table.add_row(
            event.get('time', ''),
            f"[{style}]{event_type}[/{style}]",
            event.get('details', '')[:30]
        )

    return Panel(table, title="📋 الأحداث", border_style="blue")


def create_decisions_panel(state: DashboardState) -> Panel:
    """لوحة القرارات المفهومة"""
    if not state.recent_decisions:
        return Panel("[dim]في انتظار التحليل...[/dim]", title="🧠 القرارات", border_style="dim")

    table = Table(show_header=True, box=box.SIMPLE, padding=(0, 1))
    table.add_column("⏰", width=8)
    table.add_column("السبب", width=15)
    table.add_column("الثقة", width=6)

    for dec in state.recent_decisions[:8]:
        conf = dec.get('confidence', 0)
        conf_style = "green" if conf >= 0.8 else "yellow" if conf >= 0.5 else "red"
        table.add_row(
            dec.get('time', ''),
            dec.get('reason', '')[:15],
            f"[{conf_style}]{conf:.0%}[/{conf_style}]"
        )

    return Panel(table, title="🧠 فهم القرارات", border_style="magenta")


def create_log_panel(state: DashboardState) -> Panel:
    """لوحة السجل"""
    if not state.logs:
        return Panel("[dim]في انتظار الرسائل...[/dim]", title="📝 السجل", border_style="dim")

    content = Text()
    for msg in state.logs[-15:]:
        content.append(msg + "\n")

    return Panel(content, title="📝 السجل", border_style="dim")


def create_layout(state: DashboardState) -> Layout:
    """إنشاء التخطيط الكامل"""
    layout = Layout()

    # التقسيم الرئيسي
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="main", ratio=1),
        Layout(name="footer", size=18)
    )

    # القسم الرئيسي
    layout["main"].split_row(
        Layout(name="left", ratio=1),
        Layout(name="center", ratio=2),
        Layout(name="right", ratio=1)
    )

    # اليسار
    layout["left"].split_column(
        Layout(name="settings", size=10),
        Layout(name="original"),
    )

    # الوسط
    layout["center"].split_column(
        Layout(name="similarity", size=14),
        Layout(name="events"),
    )

    # اليمين
    layout["right"].split_column(
        Layout(name="understanding"),
        Layout(name="rules", size=10),
    )

    # الفوتر
    layout["footer"].split_row(
        Layout(name="generation", ratio=1),
        Layout(name="test", ratio=1),
        Layout(name="log", ratio=2),
    )

    # تعبئة
    layout["header"].update(create_header(state))
    layout["settings"].update(create_settings_panel(state))
    layout["original"].update(create_original_panel(state))
    layout["similarity"].update(create_similarity_panel(state))
    layout["events"].update(create_events_panel(state))
    layout["understanding"].update(create_understanding_panel(state))
    layout["rules"].update(create_rules_panel(state))
    layout["generation"].update(create_generation_panel(state))
    layout["test"].update(create_test_panel(state))
    layout["log"].update(create_log_panel(state))

    return layout


class FullDashboard:
    """الـ Dashboard الكامل"""

    def __init__(self):
        self.state = DashboardState()
        self._running = False
        self._live: Optional[Live] = None

    def configure(self):
        """إعداد الإعدادات"""
        console.print("\n[bold cyan]⚙️ إعداد الوكيل الذكي[/bold cyan]\n")

        # نسبة التشابه المطلوبة
        console.print("[bold]🎯 نسبة التشابه المطلوبة:[/bold]")
        console.print("   هذا هو الهدف الذي سيحاول الوكيل الوصول إليه")
        console.print("   [dim]90% = دقة عالية، 80% = مقبول، 70% = تقريبي[/dim]")

        target = FloatPrompt.ask(
            "   أدخل النسبة (0.7 - 0.99)",
            default=0.90
        )
        self.state.settings.target_similarity = min(max(target, 0.7), 0.99)

        # الحد الأدنى للصفقات
        console.print("\n[bold]📊 الحد الأدنى للصفقات:[/bold]")
        console.print("   [dim]أكثر = أدق، لكن أبطأ[/dim]")

        trades = IntPrompt.ask(
            "   أدخل العدد (100 - 5000)",
            default=1000
        )
        self.state.settings.min_trades = min(max(trades, 100), 5000)

        # المحاولات القصوى
        console.print("\n[bold]🔄 المحاولات القصوى:[/bold]")
        iterations = IntPrompt.ask(
            "   أدخل العدد (1 - 20)",
            default=10
        )
        self.state.settings.max_iterations = min(max(iterations, 1), 20)

        console.print("\n[green]✅ تم حفظ الإعدادات![/green]")
        console.print(f"   🎯 التشابه: {self.state.settings.target_similarity:.0%}")
        console.print(f"   📊 الصفقات: {self.state.settings.min_trades}")
        console.print(f"   🔄 المحاولات: {self.state.settings.max_iterations}")

    async def run(self):
        """تشغيل الـ Dashboard"""
        self._running = True
        self.state.is_running = True
        self.state.start_time = datetime.now()

        with Live(create_layout(self.state), refresh_per_second=4, screen=True) as live:
            self._live = live
            while self._running:
                live.update(create_layout(self.state))
                await asyncio.sleep(0.25)

    def stop(self):
        """إيقاف الـ Dashboard"""
        self._running = False
        self.state.is_running = False

    # ====== API للتحديث ======

    def set_phase(self, phase: AgentPhase):
        self.state.phase = phase
        name = phase.value[1]
        self.state.log(f"المرحلة: {name}")

    def set_iteration(self, iteration: int):
        self.state.iteration = iteration

    def update_original(self, trades: int, events: int, sl: int, tp: int, profit: float, trailing: bool):
        self.state.original_trades = trades
        self.state.original_events = events
        self.state.original_sl_changes = sl
        self.state.original_tp_changes = tp
        self.state.original_profit = profit
        self.state.trailing_detected = trailing

    def update_understanding(self, analyzed: int, entry_reasons: Dict, sl_reasons: Dict, tp_reasons: Dict):
        self.state.decisions_analyzed = analyzed
        self.state.entry_reasons = entry_reasons
        self.state.sl_reasons = sl_reasons
        self.state.tp_reasons = tp_reasons

    def update_rules(self, entry: int, sl: int, tp: int, exit_: int):
        self.state.entry_rules = entry
        self.state.sl_rules = sl
        self.state.tp_rules = tp
        self.state.exit_rules = exit_

    def update_generation(self, filename: str, lines: int, functions: int = 0):
        self.state.generated_file = filename
        self.state.code_lines = lines
        self.state.code_functions = functions

    def update_test(self, trades: int, win_rate: float, profit: float, pf: float, dd: float):
        self.state.test_trades = trades
        self.state.test_win_rate = win_rate
        self.state.test_profit = profit
        self.state.test_profit_factor = pf
        self.state.test_drawdown = dd

    def update_similarity(self, similarity: float):
        self.state.current_similarity = similarity
        self.state.similarity_history.append(similarity)
        if similarity > self.state.best_similarity:
            self.state.best_similarity = similarity

    def add_event(self, event_type: str, details: str):
        self.state.add_event(event_type, details)

    def add_decision(self, reason: str, explanation: str, confidence: float):
        self.state.add_decision(reason, explanation, confidence)

    def log(self, message: str, level: str = "INFO"):
        self.state.log(message, level)


async def demo():
    """عرض توضيحي"""
    dashboard = FullDashboard()

    # الإعداد
    dashboard.configure()

    console.print("\n[bold]اضغط Enter للبدء...[/bold]")
    input()

    # تشغيل
    task = asyncio.create_task(dashboard.run())

    try:
        target = dashboard.state.settings.target_similarity

        # المحاولات
        for iteration in range(1, 4):
            dashboard.set_iteration(iteration)
            dashboard.log(f"═══ المحاولة {iteration} ═══")

            # التحضير
            dashboard.set_phase(AgentPhase.PREPARING)
            await asyncio.sleep(1)

            # تشغيل البوت
            dashboard.set_phase(AgentPhase.RUNNING_BOT)
            for i in range(50):
                await asyncio.sleep(0.05)
                dashboard.update_original(
                    trades=i * 20,
                    events=i * 50,
                    sl=i * 10,
                    tp=i * 5,
                    profit=i * 15 - 300,
                    trailing=i > 30
                )
                if i % 5 == 0:
                    dashboard.add_event("OPEN", f"BUY @ 1.085{i}")
                if i % 7 == 0:
                    dashboard.add_event("MODIFY_SL", f"SL → 1.084{i}")

            # فهم القرارات
            dashboard.set_phase(AgentPhase.UNDERSTANDING)
            for i in range(20):
                await asyncio.sleep(0.1)
                dashboard.update_understanding(
                    analyzed=i * 50,
                    entry_reasons={"RSI_OVERSOLD": i * 5, "MACD_CROSS": i * 3},
                    sl_reasons={"TRAILING_STOP": i * 8, "ATR_BASED": i * 2},
                    tp_reasons={"EXTEND_PROFIT": i * 4}
                )
                if i % 3 == 0:
                    dashboard.add_decision("TRAILING_STOP", "تتبع السعر لحماية الربح", 0.9)

            # التحليل
            dashboard.set_phase(AgentPhase.ANALYZING)
            await asyncio.sleep(1)
            dashboard.update_rules(entry=15, sl=25, tp=10, exit_=8)

            # التوليد
            dashboard.set_phase(AgentPhase.GENERATING)
            await asyncio.sleep(1)
            dashboard.update_generation("ReversedBot.mq4", 520, 12)
            dashboard.log("✓ تم توليد الكود", "SUCCESS")

            # الاختبار
            dashboard.set_phase(AgentPhase.TESTING)
            await asyncio.sleep(1)
            dashboard.update_test(
                trades=850 + iteration * 50,
                win_rate=55 + iteration * 3,
                profit=1200 + iteration * 300,
                pf=1.5 + iteration * 0.2,
                dd=18 - iteration * 2
            )

            # المقارنة
            dashboard.set_phase(AgentPhase.COMPARING)
            sim = 0.65 + iteration * 0.12
            for s in range(int(sim * 100 - 10), int(sim * 100) + 1):
                dashboard.update_similarity(s / 100)
                await asyncio.sleep(0.1)

            if sim >= target:
                dashboard.set_phase(AgentPhase.COMPLETED)
                dashboard.log("🎉 تحقق الهدف!", "SUCCESS")
                break
            else:
                dashboard.set_phase(AgentPhase.IMPROVING)
                dashboard.log("🔄 جاري التحسين...")
                await asyncio.sleep(1)

        await asyncio.sleep(5)

    except KeyboardInterrupt:
        pass
    finally:
        dashboard.stop()


if __name__ == "__main__":
    asyncio.run(demo())
