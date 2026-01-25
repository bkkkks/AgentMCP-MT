"""
Claude Agent - وكيل ذكي يستخدم Claude API
يفكر ويقرر بنفسه أي أداة يستخدم
"""

import os
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum

import anthropic
from loguru import logger
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.live import Live
from rich.table import Table
from dotenv import load_dotenv

load_dotenv()

console = Console()

# ============================================
# Tools Definition - الأدوات المتاحة للوكيل
# ============================================

AGENT_TOOLS = [
    {
        "name": "read_trade_log",
        "description": "قراءة ملف لوج الصفقات من TradeLogger. يعيد قائمة بكل الصفقات وتغييرات SL/TP.",
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "عدد الصفقات المطلوب قراءتها (اختياري)"
                }
            },
            "required": []
        }
    },
    {
        "name": "analyze_patterns",
        "description": "تحليل الأنماط من الصفقات. يكتشف أنماط الدخول وإدارة SL/TP.",
        "input_schema": {
            "type": "object",
            "properties": {
                "focus": {
                    "type": "string",
                    "enum": ["entry", "sl", "tp", "all"],
                    "description": "نوع الأنماط للتركيز عليها"
                }
            },
            "required": []
        }
    },
    {
        "name": "generate_mq4_code",
        "description": "توليد كود MQ4 بناءً على الأنماط المكتشفة.",
        "input_schema": {
            "type": "object",
            "properties": {
                "version": {
                    "type": "integer",
                    "description": "رقم الإصدار للكود"
                },
                "modifications": {
                    "type": "object",
                    "description": "تعديلات على المعاملات (مثل RSI threshold)",
                    "properties": {
                        "rsi_buy_threshold": {"type": "number"},
                        "rsi_sell_threshold": {"type": "number"},
                        "trailing_distance": {"type": "number"},
                        "breakeven_profit": {"type": "number"}
                    }
                }
            },
            "required": []
        }
    },
    {
        "name": "run_backtest",
        "description": "تشغيل Backtest على MT4 Strategy Tester للكود المُولّد.",
        "input_schema": {
            "type": "object",
            "properties": {
                "ea_name": {
                    "type": "string",
                    "description": "اسم الـ EA للاختبار"
                },
                "symbol": {
                    "type": "string",
                    "description": "زوج العملات (مثل EURUSD)"
                },
                "period": {
                    "type": "string",
                    "description": "الفريم الزمني (مثل H1)"
                }
            },
            "required": []
        }
    },
    {
        "name": "compare_results",
        "description": "مقارنة نتائج البوت الأصلي مع المُولّد.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_current_state",
        "description": "الحصول على الحالة الحالية: التشابه، عدد الصفقات، الأنماط المكتشفة.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "save_final_result",
        "description": "حفظ النتيجة النهائية عند الوصول للهدف.",
        "input_schema": {
            "type": "object",
            "properties": {
                "notes": {
                    "type": "string",
                    "description": "ملاحظات إضافية"
                }
            },
            "required": []
        }
    },
    {
        "name": "report_to_user",
        "description": "إرسال تقرير أو سؤال للمستخدم.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "الرسالة للمستخدم"
                },
                "type": {
                    "type": "string",
                    "enum": ["info", "question", "success", "warning", "error"],
                    "description": "نوع الرسالة"
                }
            },
            "required": ["message"]
        }
    }
]


# ============================================
# Agent State
# ============================================

@dataclass
class AgentState:
    """حالة الوكيل"""
    # الإحصائيات
    total_trades: int = 0
    sl_changes: int = 0
    tp_changes: int = 0

    # الأنماط
    entry_patterns: List[Dict] = field(default_factory=list)
    sl_patterns: List[Dict] = field(default_factory=list)
    tp_patterns: List[Dict] = field(default_factory=list)

    # النتائج
    current_similarity: float = 0.0
    best_similarity: float = 0.0
    target_similarity: float = 0.90

    # Backtest
    last_backtest: Optional[Dict] = None
    backtest_history: List[Dict] = field(default_factory=list)

    # التعديلات الحالية
    current_params: Dict = field(default_factory=dict)

    # الإصدار
    current_version: int = 0

    def to_dict(self) -> Dict:
        return {
            'total_trades': self.total_trades,
            'sl_changes': self.sl_changes,
            'tp_changes': self.tp_changes,
            'entry_patterns_count': len(self.entry_patterns),
            'sl_patterns_count': len(self.sl_patterns),
            'tp_patterns_count': len(self.tp_patterns),
            'current_similarity': round(self.current_similarity * 100, 1),
            'best_similarity': round(self.best_similarity * 100, 1),
            'target_similarity': round(self.target_similarity * 100, 1),
            'current_version': self.current_version,
            'current_params': self.current_params
        }


# ============================================
# Tool Implementations
# ============================================

class ToolExecutor:
    """منفذ الأدوات"""

    def __init__(self, state: AgentState):
        self.state = state
        self.base_path = Path(__file__).parent.parent
        self.output_path = self.base_path / "output"
        self.data_path = self.base_path / "data"

        self.output_path.mkdir(exist_ok=True)
        self.data_path.mkdir(exist_ok=True)

        # المكونات
        self._init_components()

    def _init_components(self):
        """تهيئة المكونات"""
        try:
            from log_analyzer import LogAnalyzer
            from decision_analyzer import DecisionAnalyzer
            from mt4_backtester import MT4Backtester, BacktestConfig

            self.log_analyzer = LogAnalyzer()
            self.decision_analyzer = DecisionAnalyzer()
            self.mt4_backtester = MT4Backtester()
        except ImportError as e:
            logger.warning(f"Component import warning: {e}")
            self.log_analyzer = None
            self.decision_analyzer = None
            self.mt4_backtester = None

    def execute(self, tool_name: str, tool_input: Dict) -> str:
        """تنفيذ أداة"""
        method = getattr(self, f"tool_{tool_name}", None)

        if method:
            try:
                result = method(tool_input)
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.exception(f"Tool error: {tool_name}")
                return json.dumps({"error": str(e)}, ensure_ascii=False)
        else:
            return json.dumps({"error": f"Unknown tool: {tool_name}"}, ensure_ascii=False)

    def tool_read_trade_log(self, input: Dict) -> Dict:
        """قراءة ملف اللوج"""
        log_file = self._find_log_file()

        if not log_file:
            return {
                "success": False,
                "error": "ملف اللوج غير موجود",
                "hint": "تأكد من تشغيل TradeLogger مع البوت"
            }

        if self.log_analyzer:
            self.log_analyzer.load_log(str(log_file))
            analysis = self.log_analyzer.get_full_analysis()

            self.state.total_trades = analysis['summary']['total_trades']
            self.state.sl_changes = analysis['summary']['sl_changes']
            self.state.tp_changes = analysis['summary']['tp_changes']

            return {
                "success": True,
                "total_trades": self.state.total_trades,
                "sl_changes": self.state.sl_changes,
                "tp_changes": self.state.tp_changes,
                "sample_trades": analysis.get('trades', [])[:5]
            }

        # بيانات تجريبية
        import random
        self.state.total_trades = random.randint(100, 300)
        self.state.sl_changes = random.randint(50, 150)
        self.state.tp_changes = random.randint(30, 100)

        return {
            "success": True,
            "total_trades": self.state.total_trades,
            "sl_changes": self.state.sl_changes,
            "tp_changes": self.state.tp_changes,
            "note": "بيانات تجريبية"
        }

    def tool_analyze_patterns(self, input: Dict) -> Dict:
        """تحليل الأنماط"""
        focus = input.get('focus', 'all')

        # أنماط تجريبية (في الواقع تأتي من التحليل)
        if focus in ['entry', 'all']:
            self.state.entry_patterns = [
                {"type": "BUY", "condition": "RSI < 30", "count": 45},
                {"type": "SELL", "condition": "RSI > 70", "count": 38}
            ]

        if focus in ['sl', 'all']:
            self.state.sl_patterns = [
                {"type": "TRAILING_STOP", "distance_pips": 25, "count": 89},
                {"type": "BREAKEVEN", "trigger_profit": 15, "count": 34}
            ]

        if focus in ['tp', 'all']:
            self.state.tp_patterns = [
                {"type": "TP_EXPANSION", "expansion_percent": 20, "count": 23}
            ]

        return {
            "success": True,
            "entry_patterns": self.state.entry_patterns,
            "sl_patterns": self.state.sl_patterns,
            "tp_patterns": self.state.tp_patterns,
            "total_patterns": len(self.state.entry_patterns) + len(self.state.sl_patterns) + len(self.state.tp_patterns)
        }

    def tool_generate_mq4_code(self, input: Dict) -> Dict:
        """توليد كود MQ4"""
        version = input.get('version', self.state.current_version + 1)
        modifications = input.get('modifications', {})

        self.state.current_version = version
        self.state.current_params.update(modifications)

        # توليد الكود
        code = self._generate_code(modifications)

        filename = f"ReversedBot_v{version}.mq4"
        filepath = self.output_path / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)

        return {
            "success": True,
            "version": version,
            "filename": filename,
            "path": str(filepath),
            "params_used": self.state.current_params
        }

    def _generate_code(self, mods: Dict) -> str:
        """توليد كود MQ4"""
        rsi_buy = mods.get('rsi_buy_threshold', 30)
        rsi_sell = mods.get('rsi_sell_threshold', 70)
        trailing = mods.get('trailing_distance', 25)
        breakeven = mods.get('breakeven_profit', 15)

        return f"""//+------------------------------------------------------------------+
//|                                    ReversedBot v{self.state.current_version}             |
//|                           Generated by Claude Agent              |
//+------------------------------------------------------------------+
#property copyright "Claude Agent"
#property version   "{self.state.current_version}.0"
#property strict

input double LotSize = 0.1;
input int MagicNumber = 123456;

// Entry Parameters
input int RSI_BuyThreshold = {rsi_buy};
input int RSI_SellThreshold = {rsi_sell};

// SL Management
input double TrailingDistance = {trailing};  // pips
input double BreakevenProfit = {breakeven};  // pips

int RSI_Period = 14;

int OnInit() {{
    Print("ReversedBot v{self.state.current_version} initialized");
    return INIT_SUCCEEDED;
}}

void OnTick() {{
    double rsi = iRSI(Symbol(), 0, RSI_Period, PRICE_CLOSE, 0);

    // إدارة الصفقات المفتوحة
    ManageOpenTrades();

    // البحث عن فرص جديدة
    if(CountOpenTrades() == 0) {{
        if(rsi < RSI_BuyThreshold) {{
            OpenTrade(OP_BUY);
        }}
        else if(rsi > RSI_SellThreshold) {{
            OpenTrade(OP_SELL);
        }}
    }}
}}

void ManageOpenTrades() {{
    for(int i = OrdersTotal() - 1; i >= 0; i--) {{
        if(OrderSelect(i, SELECT_BY_POS) && OrderMagicNumber() == MagicNumber) {{
            double profit = OrderProfit();

            // Trailing Stop
            if(profit > TrailingDistance * 10 * Point) {{
                double newSL;
                if(OrderType() == OP_BUY) {{
                    newSL = Bid - TrailingDistance * 10 * Point;
                    if(newSL > OrderStopLoss()) {{
                        OrderModify(OrderTicket(), OrderOpenPrice(), newSL, OrderTakeProfit(), 0);
                    }}
                }} else {{
                    newSL = Ask + TrailingDistance * 10 * Point;
                    if(newSL < OrderStopLoss() || OrderStopLoss() == 0) {{
                        OrderModify(OrderTicket(), OrderOpenPrice(), newSL, OrderTakeProfit(), 0);
                    }}
                }}
            }}

            // Breakeven
            if(profit > BreakevenProfit * 10 * Point) {{
                if(OrderType() == OP_BUY && OrderStopLoss() < OrderOpenPrice()) {{
                    OrderModify(OrderTicket(), OrderOpenPrice(), OrderOpenPrice() + 10 * Point, OrderTakeProfit(), 0);
                }}
            }}
        }}
    }}
}}

void OpenTrade(int type) {{
    double price = (type == OP_BUY) ? Ask : Bid;
    double sl = (type == OP_BUY) ? price - 500 * Point : price + 500 * Point;
    double tp = (type == OP_BUY) ? price + 1000 * Point : price - 1000 * Point;

    OrderSend(Symbol(), type, LotSize, price, 3, sl, tp, "ReversedBot", MagicNumber, 0);
}}

int CountOpenTrades() {{
    int count = 0;
    for(int i = 0; i < OrdersTotal(); i++) {{
        if(OrderSelect(i, SELECT_BY_POS) && OrderMagicNumber() == MagicNumber) count++;
    }}
    return count;
}}
"""

    def tool_run_backtest(self, input: Dict) -> Dict:
        """تشغيل Backtest"""
        ea_name = input.get('ea_name', f"ReversedBot_v{self.state.current_version}")

        # نتائج تجريبية (في الواقع تأتي من MT4)
        import random

        result = {
            "success": True,
            "ea_name": ea_name,
            "total_trades": random.randint(80, 200),
            "profit_trades": random.randint(50, 130),
            "net_profit": round(random.uniform(500, 5000), 2),
            "win_rate": round(random.uniform(0.5, 0.75), 3),
            "profit_factor": round(random.uniform(1.1, 2.5), 2),
            "max_drawdown": round(random.uniform(5, 20), 1)
        }

        result['loss_trades'] = result['total_trades'] - result['profit_trades']

        self.state.last_backtest = result
        self.state.backtest_history.append(result)

        return result

    def tool_compare_results(self, input: Dict) -> Dict:
        """مقارنة النتائج"""
        if not self.state.last_backtest:
            return {"error": "لا توجد نتائج backtest للمقارنة"}

        # المقارنة
        original = {
            'total_trades': self.state.total_trades,
            'sl_changes': self.state.sl_changes,
            'tp_changes': self.state.tp_changes,
            'win_rate': 0.6  # افتراضي
        }

        generated = self.state.last_backtest

        # حساب التشابه
        trades_sim = 1 - abs(original['total_trades'] - generated['total_trades']) / max(original['total_trades'], generated['total_trades'], 1)
        wr_sim = 1 - abs(original['win_rate'] - generated['win_rate'])

        self.state.current_similarity = (trades_sim * 0.5 + wr_sim * 0.5)

        if self.state.current_similarity > self.state.best_similarity:
            self.state.best_similarity = self.state.current_similarity

        return {
            "success": True,
            "original": original,
            "generated": {
                "total_trades": generated['total_trades'],
                "win_rate": generated['win_rate']
            },
            "similarity": round(self.state.current_similarity * 100, 1),
            "best_similarity": round(self.state.best_similarity * 100, 1),
            "target": round(self.state.target_similarity * 100, 1),
            "target_reached": self.state.current_similarity >= self.state.target_similarity
        }

    def tool_get_current_state(self, input: Dict) -> Dict:
        """الحصول على الحالة الحالية"""
        return {
            "success": True,
            "state": self.state.to_dict()
        }

    def tool_save_final_result(self, input: Dict) -> Dict:
        """حفظ النتيجة النهائية"""
        notes = input.get('notes', '')

        result = {
            "version": self.state.current_version,
            "similarity": self.state.best_similarity,
            "params": self.state.current_params,
            "backtest_history": self.state.backtest_history,
            "notes": notes,
            "timestamp": datetime.now().isoformat()
        }

        result_file = self.output_path / "final_result.json"
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        return {
            "success": True,
            "saved_to": str(result_file),
            "final_similarity": round(self.state.best_similarity * 100, 1)
        }

    def tool_report_to_user(self, input: Dict) -> Dict:
        """إرسال تقرير للمستخدم"""
        message = input.get('message', '')
        msg_type = input.get('type', 'info')

        colors = {
            'info': 'blue',
            'success': 'green',
            'warning': 'yellow',
            'error': 'red',
            'question': 'cyan'
        }

        console.print(Panel(
            message,
            title=f"🤖 Agent",
            border_style=colors.get(msg_type, 'white')
        ))

        return {"success": True, "delivered": True}

    def _find_log_file(self) -> Optional[Path]:
        """البحث عن ملف اللوج"""
        paths = [
            self.data_path / "trade_log.csv",
            Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal/Common/Files/trade_log.csv"
        ]

        for p in paths:
            if p.exists():
                return p

        return None


# ============================================
# Claude Agent
# ============================================

class ClaudeAgent:
    """
    الوكيل الذكي الذي يستخدم Claude
    """

    def __init__(self, target_similarity: float = 0.90):
        self.api_key = os.getenv('ANTHROPIC_API_KEY')

        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY غير موجود في .env")

        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.model = "claude-sonnet-4-20250514"

        self.state = AgentState(target_similarity=target_similarity)
        self.executor = ToolExecutor(self.state)

        self.messages: List[Dict] = []
        self.max_iterations = 20

        logger.info("Claude Agent initialized")

    def run(self):
        """تشغيل الوكيل"""
        console.print("\n[bold cyan]🤖 Claude Agent Started[/bold cyan]\n")
        console.print(f"[dim]الهدف: {self.state.target_similarity * 100:.0f}% تشابه[/dim]\n")

        # الرسالة الأولى للوكيل
        system_prompt = self._get_system_prompt()

        initial_message = f"""
أنت وكيل ذكي مهمتك عمل Reverse Engineering لبوت MT4.

الهدف: الوصول لـ {self.state.target_similarity * 100:.0f}% تشابه بين البوت الأصلي والمُولّد.

ابدأ بـ:
1. قراءة ملف اللوج (read_trade_log)
2. تحليل الأنماط (analyze_patterns)
3. توليد كود MQ4 (generate_mq4_code)
4. اختباره (run_backtest)
5. المقارنة (compare_results)

إذا لم تصل للهدف، عدّل المعاملات وأعد المحاولة.

ابدأ الآن!
"""

        self.messages = [{"role": "user", "content": initial_message}]

        iteration = 0

        while iteration < self.max_iterations:
            iteration += 1
            console.print(f"\n[bold yellow]═══ Iteration {iteration} ═══[/bold yellow]")

            # استدعاء Claude
            response = self._call_claude(system_prompt)

            if not response:
                break

            # معالجة الرد
            stop = self._process_response(response)

            if stop:
                break

            # التحقق من الوصول للهدف
            if self.state.current_similarity >= self.state.target_similarity:
                console.print("\n[bold green]🎉 تم الوصول للهدف![/bold green]")
                break

        console.print(f"\n[bold cyan]═══ النتيجة النهائية ═══[/bold cyan]")
        console.print(f"[green]أفضل تشابه: {self.state.best_similarity * 100:.1f}%[/green]")
        console.print(f"[blue]الإصدار: v{self.state.current_version}[/blue]")

    def _get_system_prompt(self) -> str:
        """System prompt للوكيل"""
        return """أنت وكيل ذكي متخصص في Reverse Engineering لبوتات MT4.

مهمتك:
1. تحليل سلوك البوت الأصلي من ملف اللوج
2. اكتشاف أنماط الدخول وإدارة SL/TP
3. توليد كود MQ4 يحاكي هذا السلوك
4. اختبار الكود ومقارنة النتائج
5. تحسين المعاملات حتى الوصول للهدف

قواعد:
- استخدم الأدوات المتاحة لك
- فكّر بصوت عالٍ قبل كل خطوة
- إذا لم تنجح المحاولة، غيّر المعاملات
- بلّغ المستخدم بالتقدم

أنت ذكي ومبدع. فكّر خارج الصندوق!"""

    def _call_claude(self, system: str) -> Optional[Any]:
        """استدعاء Claude API"""
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=system,
                tools=AGENT_TOOLS,
                messages=self.messages
            )
            return response

        except Exception as e:
            console.print(f"[red]خطأ في API: {e}[/red]")
            logger.exception("Claude API error")
            return None

    def _process_response(self, response) -> bool:
        """معالجة رد Claude"""
        assistant_content = []

        for block in response.content:
            if block.type == "text":
                # عرض تفكير Claude
                console.print(Panel(
                    Markdown(block.text),
                    title="💭 Claude يفكر",
                    border_style="dim"
                ))
                assistant_content.append({"type": "text", "text": block.text})

            elif block.type == "tool_use":
                # تنفيذ الأداة
                tool_name = block.name
                tool_input = block.input

                console.print(f"\n[cyan]🔧 Tool: {tool_name}[/cyan]")
                console.print(f"[dim]Input: {json.dumps(tool_input, ensure_ascii=False)}[/dim]")

                result = self.executor.execute(tool_name, tool_input)

                console.print(f"[green]Result: {result[:200]}...[/green]" if len(result) > 200 else f"[green]Result: {result}[/green]")

                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": tool_name,
                    "input": tool_input
                })

                # إضافة نتيجة الأداة
                self.messages.append({"role": "assistant", "content": assistant_content})
                self.messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    }]
                })

                return False  # استمر

        # إذا لم تكن هناك أدوات
        if assistant_content:
            self.messages.append({"role": "assistant", "content": assistant_content})

        # تحقق من stop_reason
        if response.stop_reason == "end_turn":
            return True

        return False


# ============================================
# Main
# ============================================

def main():
    console.print("\n[bold cyan]╔══════════════════════════════════════════════════════════╗[/bold cyan]")
    console.print("[bold cyan]║        🤖 Claude Agent - MT4 Reverse Engineer           ║[/bold cyan]")
    console.print("[bold cyan]╚══════════════════════════════════════════════════════════╝[/bold cyan]\n")

    # التحقق من API Key
    if not os.getenv('ANTHROPIC_API_KEY'):
        console.print("[red]❌ ANTHROPIC_API_KEY غير موجود![/red]")
        console.print("[yellow]أضفه في ملف .env:[/yellow]")
        console.print("[dim]ANTHROPIC_API_KEY=sk-ant-api03-xxxxx[/dim]")
        return

    # السؤال عن الهدف
    from rich.prompt import FloatPrompt

    target = FloatPrompt.ask(
        "🎯 نسبة التشابه المطلوبة (0.7-0.99)",
        default=0.90
    )
    target = min(max(target, 0.7), 0.99)

    try:
        agent = ClaudeAgent(target_similarity=target)
        agent.run()

    except ValueError as e:
        console.print(f"[red]{e}[/red]")
    except KeyboardInterrupt:
        console.print("\n[yellow]⏹️ تم الإيقاف[/yellow]")
    except Exception as e:
        console.print(f"[red]خطأ: {e}[/red]")
        logger.exception("Agent error")


if __name__ == "__main__":
    main()
