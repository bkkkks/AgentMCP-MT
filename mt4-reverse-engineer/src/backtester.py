"""
MT4 Strategy Backtester
اختبار الاستراتيجية على بيانات تاريخية

Updated to integrate with the new 5-Phase Unified Pipeline:
- Phase 1: ComprehensiveLogAnalyzer
- Phase 2: MLPatternDetector
- Phase 3: TradeComparator
- Phase 4: AdvancedMQ4Generator
- Phase 5: GeneticOptimizer
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from pathlib import Path
import json
import os

import pandas as pd
import numpy as np
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, BarColumn, TextColumn
from loguru import logger

# Try to import from src.market, fall back gracefully
try:
    from src.market import MarketDataEngine, IndicatorCalculator
except ImportError:
    MarketDataEngine = None
    IndicatorCalculator = None

try:
    from src.patterns.analyzer import StrategyAnalysisResult
    from src.vision.models import StrategyHypothesis
except ImportError:
    StrategyAnalysisResult = None
    StrategyHypothesis = None

# New imports for 5-Phase system
try:
    from src.ml_pattern_detector import MLPatternDetector, ExtractedRule
    from src.trade_comparator import TradeComparator, ComparisonResult
except ImportError:
    MLPatternDetector = None
    TradeComparator = None
    ExtractedRule = None
    ComparisonResult = None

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


class MLBacktester(Backtester):
    """
    Extended Backtester that works with ML patterns from the 5-Phase system.

    Integrates with:
    - MLPatternDetector (Phase 2)
    - TradeComparator (Phase 3)
    - GeneticOptimizer (Phase 5)
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ml_patterns: List[Any] = []
        self.trade_log: List[Dict] = []

    def run_backtest_with_ml_patterns(
        self,
        buy_patterns: List[Any],
        sell_patterns: List[Any],
        sl_patterns: Optional[List[Any]] = None,
        tp_patterns: Optional[List[Any]] = None,
        parameters: Optional[Dict[str, float]] = None
    ) -> BacktestResult:
        """
        Run backtest using ML-detected patterns.

        Args:
            buy_patterns: ExtractedRule list for buy entries
            sell_patterns: ExtractedRule list for sell entries
            sl_patterns: ExtractedRule list for stop loss
            tp_patterns: ExtractedRule list for take profit
            parameters: Optional parameter overrides

        Returns:
            BacktestResult with trade details
        """
        if self._data is None or self._data.empty:
            console.print("[red]No data loaded[/red]")
            return self._empty_result()

        # Default parameters
        params = {
            'sl_pips': 50.0,
            'tp_pips': 100.0,
            'lot_size': 0.01,
            'min_score': 2,
        }
        if parameters:
            params.update(parameters)

        console.print(f"[cyan]Running ML Backtest with {len(buy_patterns)} buy patterns, {len(sell_patterns)} sell patterns[/cyan]")

        balance = self.initial_balance
        self._trades = []
        self._equity_curve = [balance]
        self.trade_log = []

        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console
        ) as progress:
            task = progress.add_task("ML Backtest...", total=len(self._data) - 100)

            for i in range(100, len(self._data)):
                row = self._data.iloc[i]
                timestamp = row.name if hasattr(row, 'name') else datetime.now()
                price = float(row['close'])

                # Check current trade
                if self._current_trade:
                    closed = self._check_trade_exit(i, row, timestamp)
                    if closed:
                        self._trades.append(self._current_trade)
                        balance += self._current_trade.profit_money
                        self._log_trade_event('CLOSE', self._current_trade, timestamp, row)
                        self._current_trade = None

                # Look for new entry
                if not self._current_trade:
                    # Check buy patterns
                    buy_score = self._evaluate_patterns(buy_patterns, i)
                    sell_score = self._evaluate_patterns(sell_patterns, i)

                    if buy_score >= params['min_score'] and buy_score > sell_score:
                        sl = price - (params['sl_pips'] * 0.0001)
                        tp = price + (params['tp_pips'] * 0.0001)

                        self._current_trade = Trade(
                            entry_time=timestamp,
                            entry_price=price,
                            trade_type='buy',
                            lot_size=params['lot_size'],
                            stop_loss=sl,
                            take_profit=tp
                        )
                        self._log_trade_event('ENTRY', self._current_trade, timestamp, row)

                    elif sell_score >= params['min_score'] and sell_score > buy_score:
                        sl = price + (params['sl_pips'] * 0.0001)
                        tp = price - (params['tp_pips'] * 0.0001)

                        self._current_trade = Trade(
                            entry_time=timestamp,
                            entry_price=price,
                            trade_type='sell',
                            lot_size=params['lot_size'],
                            stop_loss=sl,
                            take_profit=tp
                        )
                        self._log_trade_event('ENTRY', self._current_trade, timestamp, row)

                self._equity_curve.append(balance)
                progress.update(task, advance=1)

        # Close any open trade
        if self._current_trade:
            last_row = self._data.iloc[-1]
            last_price = float(last_row['close'])
            last_time = self._data.index[-1]
            self._current_trade.close(last_time, last_price, "End of test")
            self._trades.append(self._current_trade)
            self._log_trade_event('CLOSE', self._current_trade, last_time, last_row)

        result = BacktestResult(
            strategy_name="ML Reversed Strategy",
            symbol=self.symbol,
            timeframe=self.timeframe,
            start_date=self._data.index[0],
            end_date=self._data.index[-1],
            trades=self._trades,
            equity_curve=self._equity_curve
        )
        result.calculate_statistics()

        return result

    def _evaluate_patterns(self, patterns: List[Any], index: int) -> int:
        """Evaluate how many patterns match at this bar"""
        score = 0

        for pattern in patterns:
            if self._check_pattern(pattern, index):
                score += 1

        return score

    def _check_pattern(self, pattern: Any, index: int) -> bool:
        """Check if a single pattern matches"""
        if not hasattr(pattern, 'condition') or not pattern.condition:
            return False

        condition = pattern.condition

        # Parse simple conditions like "RSI_14 < 30"
        try:
            parts = condition.replace('  ', ' ').split(' ')
            if len(parts) >= 3:
                indicator = parts[0]
                operator = parts[1]
                threshold = float(parts[2])

                # Check if indicator exists in data
                if indicator in self._data.columns:
                    value = self._data.iloc[index][indicator]
                    if pd.isna(value):
                        return False

                    if operator == '<':
                        return value < threshold
                    elif operator == '>':
                        return value > threshold
                    elif operator == '<=':
                        return value <= threshold
                    elif operator == '>=':
                        return value >= threshold
                    elif operator == '==':
                        return abs(value - threshold) < 0.001
        except:
            pass

        return False

    def _check_trade_exit(self, index: int, row: pd.Series, timestamp: datetime) -> bool:
        """Check if current trade should be closed"""
        if not self._current_trade:
            return False

        if self._current_trade.trade_type == 'buy':
            low = float(row['low'])
            high = float(row['high'])

            if self._current_trade.stop_loss and low <= self._current_trade.stop_loss:
                self._current_trade.close(timestamp, self._current_trade.stop_loss, "SL")
                return True
            elif self._current_trade.take_profit and high >= self._current_trade.take_profit:
                self._current_trade.close(timestamp, self._current_trade.take_profit, "TP")
                return True
        else:
            high = float(row['high'])
            low = float(row['low'])

            if self._current_trade.stop_loss and high >= self._current_trade.stop_loss:
                self._current_trade.close(timestamp, self._current_trade.stop_loss, "SL")
                return True
            elif self._current_trade.take_profit and low <= self._current_trade.take_profit:
                self._current_trade.close(timestamp, self._current_trade.take_profit, "TP")
                return True

        return False

    def _log_trade_event(self, event_type: str, trade: Trade, timestamp: datetime, row: pd.Series):
        """Log trade event for comparison with original"""
        event = {
            'EventType': event_type,
            'Time': timestamp.isoformat() if hasattr(timestamp, 'isoformat') else str(timestamp),
            'Type': trade.trade_type.upper(),
            'Price': trade.entry_price if event_type == 'ENTRY' else trade.exit_price,
            'SL_Price': trade.stop_loss,
            'TP_Price': trade.take_profit,
            'Lots': trade.lot_size,
        }

        # Add indicator values if available
        for col in ['RSI_14', 'MACD_Main', 'ATR_14', 'ADX_14']:
            if col in row.index:
                event[col] = row[col]

        self.trade_log.append(event)

    def export_trade_log(self, filepath: str) -> str:
        """Export trade log for comparison"""
        if not self.trade_log:
            console.print("[yellow]No trades to export[/yellow]")
            return ""

        df = pd.DataFrame(self.trade_log)
        df.to_csv(filepath, index=False)
        console.print(f"[green]Exported {len(self.trade_log)} events to {filepath}[/green]")
        return filepath

    def get_fitness_score(self, result: BacktestResult) -> float:
        """
        Calculate fitness score for genetic algorithm.
        Higher is better.
        """
        if result.total_trades == 0:
            return 0.0

        # Combine multiple metrics
        score = 0.0

        # Win rate component (0-30 points)
        score += result.win_rate * 30

        # Profit factor component (0-30 points)
        pf = min(result.profit_factor, 3.0)  # Cap at 3
        score += (pf / 3.0) * 30

        # Drawdown penalty (0-20 points, lower is better)
        dd_penalty = min(result.max_drawdown_pct / 50.0, 1.0)  # Cap at 50%
        score += (1 - dd_penalty) * 20

        # Trade count bonus (0-20 points)
        trade_ratio = min(result.total_trades / 100, 1.0)  # Target 100 trades
        score += trade_ratio * 20

        return score

    def _empty_result(self) -> BacktestResult:
        """Return empty result"""
        return BacktestResult(
            strategy_name="Unknown",
            symbol=self.symbol,
            timeframe=self.timeframe,
            start_date=datetime.now(),
            end_date=datetime.now()
        )


def compare_backtests(original_log: str, generated_log: str) -> Optional[Any]:
    """
    Compare original bot trades with generated bot trades.
    Uses TradeComparator from Phase 3.
    """
    if TradeComparator is None:
        console.print("[yellow]TradeComparator not available[/yellow]")
        return None

    comparator = TradeComparator()
    result = comparator.compare(original_log, generated_log)

    if result:
        console.print(f"\n[bold]Trade Comparison Results:[/bold]")
        console.print(f"  Entry Similarity: {result.entry_similarity:.1%}")
        console.print(f"  SL Similarity: {result.sl_similarity:.1%}")
        console.print(f"  TP Similarity: {result.tp_similarity:.1%}")
        console.print(f"  [bold]Overall: {result.overall_similarity:.1%}[/bold]")

    return result


if __name__ == "__main__":
    asyncio.run(run_backtest_cli())
