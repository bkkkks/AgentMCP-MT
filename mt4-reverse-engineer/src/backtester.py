"""
MT4 Strategy Backtester
اختبار الاستراتيجية على بيانات تاريخية
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import numpy as np
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, BarColumn, TextColumn
from loguru import logger

from src.market import MarketDataEngine, IndicatorCalculator
from src.patterns.analyzer import StrategyAnalysisResult
from src.vision.models import StrategyHypothesis

console = Console()


@dataclass
class Trade:
    """صفقة في الـ Backtest"""
    entry_time: datetime
    entry_price: float
    trade_type: str  # 'buy' or 'sell'
    lot_size: float = 0.01
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None

    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: str = ""

    profit_pips: float = 0.0
    profit_money: float = 0.0

    def close(self, exit_time: datetime, exit_price: float, reason: str = ""):
        self.exit_time = exit_time
        self.exit_price = exit_price
        self.exit_reason = reason

        # حساب الربح بالنقاط
        if self.trade_type == 'buy':
            self.profit_pips = (exit_price - self.entry_price) * 10000
        else:
            self.profit_pips = (self.entry_price - exit_price) * 10000

        # حساب الربح بالدولار (تقريبي)
        self.profit_money = self.profit_pips * self.lot_size * 10


@dataclass
class BacktestResult:
    """نتائج الـ Backtest"""
    strategy_name: str
    symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime

    # الإحصائيات
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0

    # الأرباح
    total_profit_pips: float = 0.0
    total_profit_money: float = 0.0
    max_profit: float = 0.0
    max_loss: float = 0.0
    average_profit: float = 0.0

    # Drawdown
    max_drawdown: float = 0.0
    max_drawdown_pct: float = 0.0

    # معاملات أخرى
    profit_factor: float = 0.0
    sharpe_ratio: float = 0.0
    recovery_factor: float = 0.0

    # الصفقات
    trades: List[Trade] = field(default_factory=list)

    # منحنى الرصيد
    equity_curve: List[float] = field(default_factory=list)

    def calculate_statistics(self):
        """حساب الإحصائيات"""
        if not self.trades:
            return

        self.total_trades = len(self.trades)

        profits = [t.profit_pips for t in self.trades]
        self.winning_trades = len([p for p in profits if p > 0])
        self.losing_trades = len([p for p in profits if p < 0])

        self.win_rate = self.winning_trades / self.total_trades if self.total_trades > 0 else 0

        self.total_profit_pips = sum(profits)
        self.total_profit_money = sum(t.profit_money for t in self.trades)

        self.max_profit = max(profits) if profits else 0
        self.max_loss = min(profits) if profits else 0
        self.average_profit = np.mean(profits) if profits else 0

        # Profit Factor
        gross_profit = sum(p for p in profits if p > 0)
        gross_loss = abs(sum(p for p in profits if p < 0))
        self.profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

        # Max Drawdown
        if self.equity_curve:
            peak = self.equity_curve[0]
            max_dd = 0
            for equity in self.equity_curve:
                if equity > peak:
                    peak = equity
                dd = peak - equity
                if dd > max_dd:
                    max_dd = dd
            self.max_drawdown = max_dd
            self.max_drawdown_pct = (max_dd / peak * 100) if peak > 0 else 0

        # Recovery Factor
        if self.max_drawdown > 0:
            self.recovery_factor = self.total_profit_pips / self.max_drawdown

    def print_report(self):
        """طباعة تقرير النتائج"""
        console.print("\n")
        console.print(Panel(
            f"[bold cyan]{self.strategy_name}[/bold cyan]\n"
            f"{self.symbol} | {self.timeframe}\n"
            f"{self.start_date.strftime('%Y-%m-%d')} → {self.end_date.strftime('%Y-%m-%d')}",
            title="📊 تقرير Backtest",
            border_style="cyan"
        ))

        # جدول الإحصائيات
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("المؤشر", style="cyan")
        table.add_column("القيمة", justify="right")

        table.add_row("إجمالي الصفقات", str(self.total_trades))
        table.add_row("الصفقات الرابحة", f"[green]{self.winning_trades}[/green]")
        table.add_row("الصفقات الخاسرة", f"[red]{self.losing_trades}[/red]")
        table.add_row("نسبة الفوز", f"[bold]{self.win_rate:.1%}[/bold]")
        table.add_row("─" * 20, "─" * 15)

        # الأرباح
        profit_style = "green" if self.total_profit_pips > 0 else "red"
        table.add_row("إجمالي الربح (نقاط)", f"[{profit_style}]{self.total_profit_pips:.1f}[/{profit_style}]")
        table.add_row("إجمالي الربح ($)", f"[{profit_style}]${self.total_profit_money:.2f}[/{profit_style}]")
        table.add_row("أكبر ربح", f"[green]{self.max_profit:.1f}[/green]")
        table.add_row("أكبر خسارة", f"[red]{self.max_loss:.1f}[/red]")
        table.add_row("متوسط الصفقة", f"{self.average_profit:.1f}")
        table.add_row("─" * 20, "─" * 15)

        # معاملات الأداء
        table.add_row("Profit Factor", f"{self.profit_factor:.2f}")
        table.add_row("Max Drawdown", f"[red]{self.max_drawdown:.1f} pips[/red]")
        table.add_row("Max Drawdown %", f"[red]{self.max_drawdown_pct:.1f}%[/red]")
        table.add_row("Recovery Factor", f"{self.recovery_factor:.2f}")

        console.print(table)

        # تقييم الاستراتيجية
        console.print("\n")
        if self.profit_factor > 1.5 and self.win_rate > 0.5 and self.max_drawdown_pct < 20:
            console.print(Panel(
                "[bold green]✅ استراتيجية واعدة![/bold green]\n"
                "الأداء جيد على البيانات التاريخية",
                border_style="green"
            ))
        elif self.profit_factor > 1.0:
            console.print(Panel(
                "[bold yellow]⚠️ استراتيجية مقبولة[/bold yellow]\n"
                "تحتاج تحسين أو مزيد من البيانات",
                border_style="yellow"
            ))
        else:
            console.print(Panel(
                "[bold red]❌ استراتيجية ضعيفة[/bold red]\n"
                "راقب صفقات أكثر وأعد التحليل",
                border_style="red"
            ))


class Backtester:
    """
    محاكي Backtest للاستراتيجية
    """

    def __init__(
            self,
            symbol: str = "EURUSD",
            timeframe: str = "M15",
            initial_balance: float = 10000.0,
            lot_size: float = 0.01
    ):
        self.symbol = symbol
        self.timeframe = timeframe
        self.initial_balance = initial_balance
        self.lot_size = lot_size

        self.market_engine = MarketDataEngine(symbol=symbol, timeframe=timeframe)
        self.indicator_calc = IndicatorCalculator()

        self._data: Optional[pd.DataFrame] = None
        self._current_trade: Optional[Trade] = None
        self._trades: List[Trade] = []
        self._equity_curve: List[float] = []

    async def load_data(self, period: str = "1mo") -> bool:
        """تحميل البيانات التاريخية"""
        console.print(f"[yellow]📥 جلب بيانات {self.symbol}...[/yellow]")

        self._data = await self.market_engine.fetch_data(period=period)

        if self._data is not None and not self._data.empty:
            console.print(f"[green]✓ تم جلب {len(self._data)} شمعة[/green]")
            return True
        else:
            console.print("[red]✗ فشل جلب البيانات[/red]")
            return False

    def run_backtest(
            self,
            hypotheses: List[StrategyHypothesis],
            use_sl: bool = True,
            use_tp: bool = True,
            sl_pips: float = 50,
            tp_pips: float = 100
    ) -> BacktestResult:
        """
        تشغيل Backtest على الفرضيات
        """
        if self._data is None or self._data.empty:
            console.print("[red]لا توجد بيانات[/red]")
            return BacktestResult(
                strategy_name="Unknown",
                symbol=self.symbol,
                timeframe=self.timeframe,
                start_date=datetime.now(),
                end_date=datetime.now()
            )

        # تجميع شروط الدخول
        buy_conditions = []
        sell_conditions = []

        for h in hypotheses:
            if 'BUY' in h.name.upper():
                buy_conditions.extend(h.entry_conditions)
            elif 'SELL' in h.name.upper():
                sell_conditions.extend(h.entry_conditions)

        console.print(f"[cyan]🔬 شروط Buy: {len(buy_conditions)}[/cyan]")
        console.print(f"[cyan]🔬 شروط Sell: {len(sell_conditions)}[/cyan]")

        # بدء المحاكاة
        balance = self.initial_balance
        self._trades = []
        self._equity_curve = [balance]

        console.print("\n[bold]🚀 بدء Backtest...[/bold]\n")

        with Progress(
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                console=console
        ) as progress:

            task = progress.add_task("المحاكاة...", total=len(self._data))

            for i in range(100, len(self._data)):
                row = self._data.iloc[i]
                timestamp = row.name if hasattr(row, 'name') else datetime.now()
                price = float(row['close'])

                # التحقق من الصفقة الحالية
                if self._current_trade:
                    # التحقق من SL/TP
                    closed = False

                    if self._current_trade.trade_type == 'buy':
                        low = float(row['low'])
                        high = float(row['high'])

                        if use_sl and self._current_trade.stop_loss and low <= self._current_trade.stop_loss:
                            self._current_trade.close(timestamp, self._current_trade.stop_loss, "SL")
                            closed = True
                        elif use_tp and self._current_trade.take_profit and high >= self._current_trade.take_profit:
                            self._current_trade.close(timestamp, self._current_trade.take_profit, "TP")
                            closed = True

                    else:  # sell
                        high = float(row['high'])
                        low = float(row['low'])

                        if use_sl and self._current_trade.stop_loss and high >= self._current_trade.stop_loss:
                            self._current_trade.close(timestamp, self._current_trade.stop_loss, "SL")
                            closed = True
                        elif use_tp and self._current_trade.take_profit and low <= self._current_trade.take_profit:
                            self._current_trade.close(timestamp, self._current_trade.take_profit, "TP")
                            closed = True

                    if closed:
                        self._trades.append(self._current_trade)
                        balance += self._current_trade.profit_money
                        self._current_trade = None

                # البحث عن إشارة جديدة إذا لا توجد صفقة
                if not self._current_trade:
                    # التحقق من شروط Buy
                    if self._check_conditions(buy_conditions, i):
                        sl = price - (sl_pips * 0.0001) if use_sl else None
                        tp = price + (tp_pips * 0.0001) if use_tp else None

                        self._current_trade = Trade(
                            entry_time=timestamp,
                            entry_price=price,
                            trade_type='buy',
                            lot_size=self.lot_size,
                            stop_loss=sl,
                            take_profit=tp
                        )

                    # التحقق من شروط Sell
                    elif self._check_conditions(sell_conditions, i):
                        sl = price + (sl_pips * 0.0001) if use_sl else None
                        tp = price - (tp_pips * 0.0001) if use_tp else None

                        self._current_trade = Trade(
                            entry_time=timestamp,
                            entry_price=price,
                            trade_type='sell',
                            lot_size=self.lot_size,
                            stop_loss=sl,
                            take_profit=tp
                        )

                self._equity_curve.append(balance)
                progress.update(task, advance=1)

        # إغلاق الصفقة المفتوحة
        if self._current_trade:
            last_price = float(self._data.iloc[-1]['close'])
            self._current_trade.close(
                self._data.index[-1],
                last_price,
                "End of test"
            )
            self._trades.append(self._current_trade)

        # إنشاء النتيجة
        result = BacktestResult(
            strategy_name="Reversed Strategy",
            symbol=self.symbol,
            timeframe=self.timeframe,
            start_date=self._data.index[0],
            end_date=self._data.index[-1],
            trades=self._trades,
            equity_curve=self._equity_curve
        )

        result.calculate_statistics()

        return result

    def _check_conditions(self, conditions: list, index: int) -> bool:
        """التحقق من شروط الدخول"""
        if not conditions:
            return False

        for cond in conditions:
            ind_name = cond.indicator_name
            condition = cond.condition
            threshold = cond.threshold

            # الحصول على قيمة المؤشر
            if ind_name in self._data.columns:
                value = self._data.iloc[index][ind_name]

                if pd.isna(value):
                    return False

                # التحقق من الشرط
                if condition == '<' and not (value < threshold):
                    return False
                elif condition == '>' and not (value > threshold):
                    return False
                elif condition == '<=' and not (value <= threshold):
                    return False
                elif condition == '>=' and not (value >= threshold):
                    return False
                elif condition == '==' and not (abs(value - threshold) < 0.001):
                    return False

        return True


async def run_backtest_cli():
    """تشغيل Backtest من CLI"""
    console.print("\n[bold blue]📊 MT4 Strategy Backtester[/bold blue]\n")

    # التحقق من وجود فرضيات
    analysis_file = Path("./data/analysis_result.json")

    if not analysis_file.exists():
        console.print("[red]❌ لم يتم العثور على نتائج التحليل[/red]")
        console.print("[dim]شغل التحليل أولاً: python src/main.py analyze[/dim]")
        return

    # تحميل الفرضيات
    import json
    with open(analysis_file) as f:
        data = json.load(f)

    # تحويل لـ Hypotheses
    from src.vision.models import PatternMatch

    hypotheses = []
    for h_data in data.get('hypotheses', []):
        entry_conditions = []
        for c in h_data.get('entry_conditions', []):
            entry_conditions.append(PatternMatch(
                pattern_name=f"{h_data['name']}_{c['indicator']}",
                indicator_name=c['indicator'],
                indicator_value=c.get('threshold', 0),
                condition=c['condition'],
                threshold=c['threshold'],
                correlation=c.get('confidence', 0.5),
                occurrences=1,
                confidence=c.get('confidence', 0.5)
            ))

        hypotheses.append(StrategyHypothesis(
            name=h_data['name'],
            description=h_data.get('description', ''),
            entry_conditions=entry_conditions,
            confidence=h_data.get('confidence', 0.5)
        ))

    if not hypotheses:
        console.print("[yellow]⚠ لا توجد فرضيات للاختبار[/yellow]")
        return

    console.print(f"[green]✓ تم تحميل {len(hypotheses)} فرضية[/green]")

    # تشغيل Backtest
    backtester = Backtester(
        symbol="EURUSD",
        timeframe="M15",
        initial_balance=10000,
        lot_size=0.01
    )

    if await backtester.load_data(period="3mo"):
        result = backtester.run_backtest(
            hypotheses,
            use_sl=True,
            use_tp=True,
            sl_pips=50,
            tp_pips=100
        )

        result.print_report()


if __name__ == "__main__":
    asyncio.run(run_backtest_cli())
