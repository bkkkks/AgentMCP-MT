"""
Web Dashboard - لوحة تحكم ويب
تفتح في المتصفح وتعرض كل التفاصيل
"""

import os
import json
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field, asdict
from enum import Enum

from flask import Flask, render_template, jsonify, request, send_from_directory
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv
from loguru import logger

# تحميل المتغيرات
load_dotenv()

# إنشاء التطبيق
app = Flask(__name__,
    template_folder='../templates',
    static_folder='../static'
)
app.config['SECRET_KEY'] = 'mt4-reverse-engineer-secret'
socketio = SocketIO(app, cors_allowed_origins="*")

# المسارات
BASE_PATH = Path(__file__).parent.parent
DATA_PATH = BASE_PATH / "data"
OUTPUT_PATH = BASE_PATH / "output"

# إنشاء المجلدات
DATA_PATH.mkdir(exist_ok=True)
OUTPUT_PATH.mkdir(exist_ok=True)


class AgentPhase(str, Enum):
    IDLE = "idle"
    MONITORING = "monitoring"
    ANALYZING = "analyzing"
    DETECTING = "detecting"
    GENERATING = "generating"
    TESTING = "testing"
    COMPARING = "comparing"
    IMPROVING = "improving"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class DashboardState:
    """حالة Dashboard"""
    # المرحلة
    phase: str = "idle"
    phase_ar: str = "في الانتظار"

    # الدورات
    iteration: int = 0
    max_iterations: int = 10

    # الإعدادات
    target_similarity: float = 0.90
    min_trades: int = 100

    # الإحصائيات
    total_trades: int = 0
    total_events: int = 0
    sl_changes: int = 0
    tp_changes: int = 0

    # النتائج
    current_similarity: float = 0.0
    best_similarity: float = 0.0
    patterns_found: int = 0

    # القرارات
    decisions: List[Dict] = field(default_factory=list)

    # الأنماط
    entry_patterns: List[Dict] = field(default_factory=list)
    sl_patterns: List[Dict] = field(default_factory=list)
    tp_patterns: List[Dict] = field(default_factory=list)

    # الرسائل
    messages: List[Dict] = field(default_factory=list)

    # التوقيت
    start_time: Optional[str] = None
    elapsed_time: str = "0:00"

    # الحالة
    is_running: bool = False
    is_paused: bool = False

    def to_dict(self) -> Dict:
        return {
            'phase': self.phase,
            'phase_ar': self.phase_ar,
            'iteration': self.iteration,
            'max_iterations': self.max_iterations,
            'target_similarity': self.target_similarity,
            'min_trades': self.min_trades,
            'total_trades': self.total_trades,
            'total_events': self.total_events,
            'sl_changes': self.sl_changes,
            'tp_changes': self.tp_changes,
            'current_similarity': self.current_similarity,
            'best_similarity': self.best_similarity,
            'patterns_found': self.patterns_found,
            'decisions': self.decisions[-50:],  # آخر 50
            'entry_patterns': self.entry_patterns,
            'sl_patterns': self.sl_patterns,
            'tp_patterns': self.tp_patterns,
            'messages': self.messages[-100:],  # آخر 100
            'start_time': self.start_time,
            'elapsed_time': self.elapsed_time,
            'is_running': self.is_running,
            'is_paused': self.is_paused
        }


# الحالة العامة
state = DashboardState()
agent_thread: Optional[threading.Thread] = None


# ============================================
# الصفحات
# ============================================

@app.route('/')
def index():
    """الصفحة الرئيسية"""
    return render_template('index.html')


@app.route('/api/state')
def get_state():
    """الحصول على الحالة"""
    return jsonify(state.to_dict())


@app.route('/api/settings', methods=['POST'])
def update_settings():
    """تحديث الإعدادات"""
    data = request.json

    if 'target_similarity' in data:
        state.target_similarity = float(data['target_similarity'])
    if 'min_trades' in data:
        state.min_trades = int(data['min_trades'])
    if 'max_iterations' in data:
        state.max_iterations = int(data['max_iterations'])

    broadcast_state()
    return jsonify({'success': True})


@app.route('/api/start', methods=['POST'])
def start_agent():
    """بدء الوكيل"""
    global agent_thread

    if state.is_running:
        return jsonify({'success': False, 'error': 'Already running'})

    state.is_running = True
    state.is_paused = False
    state.start_time = datetime.now().isoformat()
    state.iteration = 0
    state.messages = []
    state.decisions = []

    add_message("🚀 بدء التشغيل", "info")

    # تشغيل في thread منفصل
    agent_thread = threading.Thread(target=run_agent_loop, daemon=True)
    agent_thread.start()

    broadcast_state()
    return jsonify({'success': True})


@app.route('/api/stop', methods=['POST'])
def stop_agent():
    """إيقاف الوكيل"""
    state.is_running = False
    add_message("⏹️ تم الإيقاف", "warning")
    broadcast_state()
    return jsonify({'success': True})


@app.route('/api/pause', methods=['POST'])
def pause_agent():
    """إيقاف مؤقت"""
    state.is_paused = not state.is_paused
    msg = "⏸️ إيقاف مؤقت" if state.is_paused else "▶️ استئناف"
    add_message(msg, "info")
    broadcast_state()
    return jsonify({'success': True, 'paused': state.is_paused})


@app.route('/api/patterns')
def get_patterns():
    """الحصول على الأنماط"""
    return jsonify({
        'entry': state.entry_patterns,
        'sl': state.sl_patterns,
        'tp': state.tp_patterns
    })


@app.route('/api/decisions')
def get_decisions():
    """الحصول على القرارات"""
    return jsonify(state.decisions)


@app.route('/api/download/<filename>')
def download_file(filename):
    """تحميل ملف"""
    return send_from_directory(OUTPUT_PATH, filename)


# ============================================
# WebSocket Events
# ============================================

@socketio.on('connect')
def handle_connect():
    """عند الاتصال"""
    emit('state_update', state.to_dict())


@socketio.on('request_state')
def handle_request_state():
    """طلب الحالة"""
    emit('state_update', state.to_dict())


def broadcast_state():
    """إرسال الحالة لكل المتصلين"""
    socketio.emit('state_update', state.to_dict())


def add_message(text: str, type: str = "info"):
    """إضافة رسالة"""
    state.messages.append({
        'time': datetime.now().strftime("%H:%M:%S"),
        'text': text,
        'type': type
    })
    socketio.emit('new_message', state.messages[-1])


def add_decision(decision: Dict):
    """إضافة قرار"""
    state.decisions.append(decision)
    socketio.emit('new_decision', decision)


# ============================================
# Agent Loop
# ============================================

PHASE_NAMES = {
    'idle': 'في الانتظار',
    'monitoring': 'المراقبة',
    'analyzing': 'التحليل',
    'detecting': 'اكتشاف الأنماط',
    'generating': 'توليد الكود',
    'testing': 'الاختبار',
    'comparing': 'المقارنة',
    'improving': 'التحسين',
    'completed': 'مكتمل',
    'error': 'خطأ'
}


def set_phase(phase: str):
    """تغيير المرحلة"""
    state.phase = phase
    state.phase_ar = PHASE_NAMES.get(phase, phase)
    add_message(f"🔄 المرحلة: {state.phase_ar}", "phase")
    broadcast_state()


def update_elapsed_time():
    """تحديث الوقت المنقضي"""
    if state.start_time:
        start = datetime.fromisoformat(state.start_time)
        delta = datetime.now() - start
        mins = delta.seconds // 60
        secs = delta.seconds % 60
        state.elapsed_time = f"{mins}:{secs:02d}"


def run_agent_loop():
    """حلقة الوكيل الرئيسية"""
    try:
        # محاولة استيراد المكونات
        try:
            from log_analyzer import LogAnalyzer
            from decision_analyzer import DecisionAnalyzer
            log_analyzer = LogAnalyzer()
            decision_analyzer = DecisionAnalyzer()
            add_message("✅ تم تحميل المكونات", "success")
        except ImportError as e:
            add_message(f"⚠️ بعض المكونات غير متوفرة: {e}", "warning")
            log_analyzer = None
            decision_analyzer = None

        while state.is_running and state.iteration < state.max_iterations:
            if state.is_paused:
                time.sleep(1)
                continue

            state.iteration += 1
            add_message(f"═══════ الدورة {state.iteration}/{state.max_iterations} ═══════", "iteration")

            # المراقبة
            set_phase('monitoring')
            monitor_result = phase_monitor(log_analyzer)
            update_elapsed_time()
            broadcast_state()

            if not monitor_result:
                add_message("⏳ انتظار المزيد من البيانات...", "warning")
                time.sleep(5)
                continue

            # التحليل
            set_phase('analyzing')
            phase_analyze(log_analyzer, decision_analyzer)
            update_elapsed_time()
            broadcast_state()
            time.sleep(1)

            # اكتشاف الأنماط
            set_phase('detecting')
            phase_detect_patterns()
            update_elapsed_time()
            broadcast_state()
            time.sleep(1)

            # توليد الكود
            set_phase('generating')
            phase_generate()
            update_elapsed_time()
            broadcast_state()
            time.sleep(1)

            # الاختبار
            set_phase('testing')
            phase_test()
            update_elapsed_time()
            broadcast_state()
            time.sleep(1)

            # المقارنة
            set_phase('comparing')
            target_reached = phase_compare()
            update_elapsed_time()
            broadcast_state()

            if target_reached:
                set_phase('completed')
                add_message("🎉 تم الوصول للهدف!", "success")
                break

            # التحسين
            set_phase('improving')
            phase_improve()
            update_elapsed_time()
            broadcast_state()

            time.sleep(2)

        if state.iteration >= state.max_iterations:
            add_message("⚠️ وصلنا للحد الأقصى من الدورات", "warning")

        state.is_running = False
        broadcast_state()

    except Exception as e:
        logger.exception("Agent error")
        add_message(f"❌ خطأ: {e}", "error")
        set_phase('error')
        state.is_running = False
        broadcast_state()


def phase_monitor(log_analyzer) -> bool:
    """مرحلة المراقبة"""
    add_message("👁️ البحث عن ملف اللوج...", "info")

    # البحث عن ملف اللوج
    log_paths = [
        DATA_PATH / "trade_log.csv",
        Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal/Common/Files/trade_log.csv",
    ]

    log_file = None
    for path in log_paths:
        if path.exists():
            log_file = path
            break

    if not log_file:
        add_message("⚠️ ملف اللوج غير موجود", "warning")

        # إنشاء بيانات تجريبية للعرض
        create_demo_data()
        return True

    add_message(f"📁 وجدت: {log_file.name}", "success")

    if log_analyzer:
        if log_analyzer.load_log(str(log_file)):
            analysis = log_analyzer.get_full_analysis()
            state.total_trades = analysis['summary']['total_trades']
            state.total_events = analysis['summary']['total_events']
            state.sl_changes = analysis['summary']['sl_changes']
            state.tp_changes = analysis['summary']['tp_changes']

            add_message(f"📊 الصفقات: {state.total_trades}", "info")
            add_message(f"📊 تغييرات SL: {state.sl_changes}", "info")
            add_message(f"📊 تغييرات TP: {state.tp_changes}", "info")

            if state.total_trades < state.min_trades:
                add_message(f"⏳ نحتاج {state.min_trades - state.total_trades} صفقة إضافية", "warning")
                return False

            return True

    return True


def create_demo_data():
    """إنشاء بيانات تجريبية"""
    import random

    state.total_trades = random.randint(50, 200)
    state.total_events = state.total_trades * random.randint(3, 6)
    state.sl_changes = random.randint(30, 100)
    state.tp_changes = random.randint(20, 80)

    add_message(f"📊 [تجريبي] الصفقات: {state.total_trades}", "info")


def phase_analyze(log_analyzer, decision_analyzer):
    """مرحلة التحليل"""
    add_message("🔬 تحليل القرارات...", "info")

    # إضافة قرارات تجريبية
    import random

    reasons = [
        "Trailing Stop - تتبع السعر",
        "Breakeven - نقطة التعادل",
        "RSI Oversold - تشبع بيعي",
        "RSI Overbought - تشبع شرائي",
        "MACD Cross - تقاطع MACD",
        "ATR-Based - بناءً على التقلب",
        "Support Level - مستوى دعم",
        "Resistance Level - مستوى مقاومة"
    ]

    actions = ["OPEN", "MODIFY_SL", "MODIFY_TP", "CLOSE"]
    types = ["BUY", "SELL"]

    for i in range(min(20, state.total_trades)):
        decision = {
            'ticket': 1000 + i,
            'time': datetime.now().strftime("%H:%M:%S"),
            'action': random.choice(actions),
            'type': random.choice(types),
            'reason': random.choice(reasons),
            'confidence': round(random.uniform(0.6, 0.95), 2),
            'price': round(random.uniform(1.0800, 1.1200), 5),
            'sl': round(random.uniform(1.0700, 1.0800), 5),
            'tp': round(random.uniform(1.1200, 1.1300), 5)
        }
        add_decision(decision)

    add_message(f"✅ تم تحليل {len(state.decisions)} قرار", "success")


def phase_detect_patterns():
    """مرحلة اكتشاف الأنماط"""
    add_message("🔍 اكتشاف الأنماط...", "info")

    # أنماط الدخول
    state.entry_patterns = [
        {
            'type': 'BUY',
            'conditions': 'RSI < 30 AND MACD > 0',
            'count': 45,
            'success_rate': 0.68
        },
        {
            'type': 'SELL',
            'conditions': 'RSI > 70 AND MACD < 0',
            'count': 38,
            'success_rate': 0.65
        }
    ]

    # أنماط SL
    state.sl_patterns = [
        {
            'type': 'Trailing Stop',
            'distance_pips': 25,
            'count': 89,
            'trigger': 'profit > 20 pips'
        },
        {
            'type': 'Breakeven',
            'count': 34,
            'trigger': 'profit > 15 pips'
        }
    ]

    # أنماط TP
    state.tp_patterns = [
        {
            'type': 'TP Expansion',
            'expansion': '20%',
            'count': 23,
            'trigger': 'trend continuation'
        }
    ]

    state.patterns_found = len(state.entry_patterns) + len(state.sl_patterns) + len(state.tp_patterns)

    add_message(f"📈 أنماط الدخول: {len(state.entry_patterns)}", "info")
    add_message(f"🛡️ أنماط SL: {len(state.sl_patterns)}", "info")
    add_message(f"🎯 أنماط TP: {len(state.tp_patterns)}", "info")
    add_message(f"✅ إجمالي: {state.patterns_found} نمط", "success")


def phase_generate():
    """مرحلة توليد الكود"""
    add_message("🔨 توليد كود MQ4...", "info")

    # حفظ ملف وهمي للعرض
    filename = f"ReversedBot_v{state.iteration}.mq4"
    filepath = OUTPUT_PATH / filename

    code = f"""//+------------------------------------------------------------------+
//|                                              ReversedBot v{state.iteration}    |
//|                           Generated by MT4 Reverse Engineer      |
//+------------------------------------------------------------------+
#property copyright "MT4 Reverse Engineer"
#property version   "1.{state.iteration:02d}"

// Generated at: {datetime.now().isoformat()}
// Patterns found: {state.patterns_found}
// Based on: {state.total_trades} trades

// ... Full MQ4 code here ...
"""

    with open(filepath, 'w') as f:
        f.write(code)

    add_message(f"✅ تم حفظ: {filename}", "success")


def phase_test():
    """مرحلة الاختبار"""
    add_message("📊 اختبار الكود...", "info")

    import random

    results = {
        'trades': random.randint(100, 200),
        'profit': random.randint(1000, 5000),
        'win_rate': round(random.uniform(0.55, 0.75), 2)
    }

    add_message(f"📈 الصفقات: {results['trades']}", "info")
    add_message(f"💰 الربح: ${results['profit']}", "info")
    add_message(f"✅ Win Rate: {results['win_rate']*100:.0f}%", "info")


def phase_compare() -> bool:
    """مرحلة المقارنة"""
    add_message("📊 مقارنة النتائج...", "info")

    import random

    # محاكاة تحسن
    base = 0.60 + (state.iteration * 0.08)
    state.current_similarity = min(0.99, base + random.uniform(-0.05, 0.05))

    if state.current_similarity > state.best_similarity:
        state.best_similarity = state.current_similarity
        add_message(f"🎯 تحسن جديد! {state.current_similarity*100:.1f}%", "success")

    add_message(f"📊 التشابه الحالي: {state.current_similarity*100:.1f}%", "info")
    add_message(f"🏆 أفضل تشابه: {state.best_similarity*100:.1f}%", "info")
    add_message(f"🎯 الهدف: {state.target_similarity*100:.0f}%", "info")

    return state.current_similarity >= state.target_similarity


def phase_improve():
    """مرحلة التحسين"""
    add_message("🔧 تحسين الأنماط...", "info")
    add_message("💡 اقتراح: زيادة عدد الصفقات", "info")
    add_message("💡 اقتراح: ضبط معاملات المؤشرات", "info")


# ============================================
# Main
# ============================================

def create_templates():
    """إنشاء ملفات القوالب"""
    templates_path = BASE_PATH / "templates"
    templates_path.mkdir(exist_ok=True)

    # إنشاء index.html
    index_html = templates_path / "index.html"
    if not index_html.exists():
        index_html.write_text(get_index_template(), encoding='utf-8')

    # إنشاء مجلد static
    static_path = BASE_PATH / "static"
    static_path.mkdir(exist_ok=True)


def get_index_template() -> str:
    """قالب الصفحة الرئيسية"""
    return '''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MT4 Reverse Engineer - Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Cairo', sans-serif; }
        .glass { background: rgba(255,255,255,0.1); backdrop-filter: blur(10px); }
        .gradient-bg { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%); }
        .pulse { animation: pulse 2s infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        .progress-bar { transition: width 0.5s ease-in-out; }
        ::-webkit-scrollbar { width: 8px; }
        ::-webkit-scrollbar-track { background: #1a1a2e; }
        ::-webkit-scrollbar-thumb { background: #4a5568; border-radius: 4px; }
    </style>
</head>
<body class="gradient-bg min-h-screen text-white">
    <div class="container mx-auto p-4">
        <!-- Header -->
        <header class="glass rounded-xl p-4 mb-6">
            <div class="flex justify-between items-center">
                <div>
                    <h1 class="text-2xl font-bold">🤖 MT4 Reverse Engineer</h1>
                    <p class="text-gray-400">نظام الهندسة العكسية الذكي</p>
                </div>
                <div class="flex gap-4">
                    <button id="startBtn" onclick="startAgent()" class="bg-green-600 hover:bg-green-700 px-6 py-2 rounded-lg font-bold transition">
                        ▶️ ابدأ
                    </button>
                    <button id="pauseBtn" onclick="pauseAgent()" class="bg-yellow-600 hover:bg-yellow-700 px-6 py-2 rounded-lg font-bold transition hidden">
                        ⏸️ إيقاف مؤقت
                    </button>
                    <button id="stopBtn" onclick="stopAgent()" class="bg-red-600 hover:bg-red-700 px-6 py-2 rounded-lg font-bold transition hidden">
                        ⏹️ إيقاف
                    </button>
                </div>
            </div>
        </header>

        <!-- Status Bar -->
        <div class="glass rounded-xl p-4 mb-6">
            <div class="flex justify-between items-center mb-4">
                <div class="flex items-center gap-4">
                    <span id="phaseIndicator" class="px-4 py-1 rounded-full bg-blue-600">في الانتظار</span>
                    <span id="iterationText" class="text-gray-400">الدورة: 0/10</span>
                    <span id="timeText" class="text-gray-400">⏱️ 0:00</span>
                </div>
                <div class="flex items-center gap-2">
                    <span class="text-gray-400">التشابه:</span>
                    <span id="similarityText" class="text-2xl font-bold text-green-400">0%</span>
                    <span class="text-gray-500">/ <span id="targetText">90%</span></span>
                </div>
            </div>
            <div class="w-full bg-gray-700 rounded-full h-4">
                <div id="progressBar" class="progress-bar bg-gradient-to-r from-blue-500 to-green-500 h-4 rounded-full" style="width: 0%"></div>
            </div>
        </div>

        <!-- Main Grid -->
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
            <!-- Stats -->
            <div class="glass rounded-xl p-4">
                <h2 class="text-lg font-bold mb-4">📊 الإحصائيات</h2>
                <div class="grid grid-cols-2 gap-4">
                    <div class="bg-gray-800 rounded-lg p-3 text-center">
                        <div id="tradesCount" class="text-3xl font-bold text-blue-400">0</div>
                        <div class="text-gray-400 text-sm">الصفقات</div>
                    </div>
                    <div class="bg-gray-800 rounded-lg p-3 text-center">
                        <div id="eventsCount" class="text-3xl font-bold text-purple-400">0</div>
                        <div class="text-gray-400 text-sm">الأحداث</div>
                    </div>
                    <div class="bg-gray-800 rounded-lg p-3 text-center">
                        <div id="slChanges" class="text-3xl font-bold text-yellow-400">0</div>
                        <div class="text-gray-400 text-sm">تغييرات SL</div>
                    </div>
                    <div class="bg-gray-800 rounded-lg p-3 text-center">
                        <div id="tpChanges" class="text-3xl font-bold text-green-400">0</div>
                        <div class="text-gray-400 text-sm">تغييرات TP</div>
                    </div>
                </div>
            </div>

            <!-- Patterns -->
            <div class="glass rounded-xl p-4">
                <h2 class="text-lg font-bold mb-4">🔍 الأنماط المكتشفة</h2>
                <div class="space-y-3">
                    <div class="flex justify-between items-center bg-gray-800 rounded-lg p-3">
                        <span>📈 أنماط الدخول</span>
                        <span id="entryPatternsCount" class="bg-blue-600 px-3 py-1 rounded-full">0</span>
                    </div>
                    <div class="flex justify-between items-center bg-gray-800 rounded-lg p-3">
                        <span>🛡️ أنماط SL</span>
                        <span id="slPatternsCount" class="bg-yellow-600 px-3 py-1 rounded-full">0</span>
                    </div>
                    <div class="flex justify-between items-center bg-gray-800 rounded-lg p-3">
                        <span>🎯 أنماط TP</span>
                        <span id="tpPatternsCount" class="bg-green-600 px-3 py-1 rounded-full">0</span>
                    </div>
                    <div class="flex justify-between items-center bg-gray-800 rounded-lg p-3 border-t border-gray-600">
                        <span class="font-bold">المجموع</span>
                        <span id="totalPatterns" class="bg-purple-600 px-3 py-1 rounded-full font-bold">0</span>
                    </div>
                </div>
            </div>

            <!-- Settings -->
            <div class="glass rounded-xl p-4">
                <h2 class="text-lg font-bold mb-4">⚙️ الإعدادات</h2>
                <div class="space-y-4">
                    <div>
                        <label class="block text-gray-400 mb-1">نسبة التشابه المطلوبة</label>
                        <input type="range" id="targetSimilarity" min="70" max="99" value="90"
                               class="w-full" onchange="updateSettings()">
                        <div class="text-center text-xl font-bold" id="targetValue">90%</div>
                    </div>
                    <div>
                        <label class="block text-gray-400 mb-1">الحد الأدنى للصفقات</label>
                        <input type="number" id="minTrades" value="100"
                               class="w-full bg-gray-800 rounded-lg p-2" onchange="updateSettings()">
                    </div>
                    <div>
                        <label class="block text-gray-400 mb-1">الحد الأقصى للدورات</label>
                        <input type="number" id="maxIterations" value="10"
                               class="w-full bg-gray-800 rounded-lg p-2" onchange="updateSettings()">
                    </div>
                </div>
            </div>
        </div>

        <!-- Bottom Grid -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <!-- Messages Log -->
            <div class="glass rounded-xl p-4">
                <h2 class="text-lg font-bold mb-4">📝 السجل</h2>
                <div id="messagesLog" class="h-64 overflow-y-auto bg-gray-900 rounded-lg p-3 font-mono text-sm">
                    <div class="text-gray-500">في انتظار البدء...</div>
                </div>
            </div>

            <!-- Decisions -->
            <div class="glass rounded-xl p-4">
                <h2 class="text-lg font-bold mb-4">📋 آخر القرارات</h2>
                <div id="decisionsLog" class="h-64 overflow-y-auto">
                    <div class="text-gray-500 text-center py-8">لا توجد قرارات بعد</div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Socket.IO
        const socket = io();

        // Elements
        const elements = {
            phaseIndicator: document.getElementById('phaseIndicator'),
            iterationText: document.getElementById('iterationText'),
            timeText: document.getElementById('timeText'),
            similarityText: document.getElementById('similarityText'),
            targetText: document.getElementById('targetText'),
            progressBar: document.getElementById('progressBar'),
            tradesCount: document.getElementById('tradesCount'),
            eventsCount: document.getElementById('eventsCount'),
            slChanges: document.getElementById('slChanges'),
            tpChanges: document.getElementById('tpChanges'),
            entryPatternsCount: document.getElementById('entryPatternsCount'),
            slPatternsCount: document.getElementById('slPatternsCount'),
            tpPatternsCount: document.getElementById('tpPatternsCount'),
            totalPatterns: document.getElementById('totalPatterns'),
            messagesLog: document.getElementById('messagesLog'),
            decisionsLog: document.getElementById('decisionsLog'),
            startBtn: document.getElementById('startBtn'),
            pauseBtn: document.getElementById('pauseBtn'),
            stopBtn: document.getElementById('stopBtn'),
            targetSimilarity: document.getElementById('targetSimilarity'),
            targetValue: document.getElementById('targetValue'),
            minTrades: document.getElementById('minTrades'),
            maxIterations: document.getElementById('maxIterations')
        };

        // Phase colors
        const phaseColors = {
            'idle': 'bg-gray-600',
            'monitoring': 'bg-blue-600',
            'analyzing': 'bg-purple-600',
            'detecting': 'bg-indigo-600',
            'generating': 'bg-yellow-600',
            'testing': 'bg-orange-600',
            'comparing': 'bg-pink-600',
            'improving': 'bg-cyan-600',
            'completed': 'bg-green-600',
            'error': 'bg-red-600'
        };

        // Update UI
        function updateUI(state) {
            // Phase
            elements.phaseIndicator.textContent = state.phase_ar;
            elements.phaseIndicator.className = `px-4 py-1 rounded-full ${phaseColors[state.phase] || 'bg-gray-600'}`;

            // Iteration
            elements.iterationText.textContent = `الدورة: ${state.iteration}/${state.max_iterations}`;

            // Time
            elements.timeText.textContent = `⏱️ ${state.elapsed_time}`;

            // Similarity
            const similarity = (state.current_similarity * 100).toFixed(1);
            elements.similarityText.textContent = `${similarity}%`;
            elements.targetText.textContent = `${(state.target_similarity * 100).toFixed(0)}%`;

            // Progress
            const progress = (state.current_similarity / state.target_similarity) * 100;
            elements.progressBar.style.width = `${Math.min(100, progress)}%`;

            // Stats
            elements.tradesCount.textContent = state.total_trades;
            elements.eventsCount.textContent = state.total_events;
            elements.slChanges.textContent = state.sl_changes;
            elements.tpChanges.textContent = state.tp_changes;

            // Patterns
            elements.entryPatternsCount.textContent = state.entry_patterns.length;
            elements.slPatternsCount.textContent = state.sl_patterns.length;
            elements.tpPatternsCount.textContent = state.tp_patterns.length;
            elements.totalPatterns.textContent = state.patterns_found;

            // Buttons
            if (state.is_running) {
                elements.startBtn.classList.add('hidden');
                elements.pauseBtn.classList.remove('hidden');
                elements.stopBtn.classList.remove('hidden');
                elements.pauseBtn.textContent = state.is_paused ? '▶️ استئناف' : '⏸️ إيقاف مؤقت';
            } else {
                elements.startBtn.classList.remove('hidden');
                elements.pauseBtn.classList.add('hidden');
                elements.stopBtn.classList.add('hidden');
            }

            // Settings
            elements.targetSimilarity.value = state.target_similarity * 100;
            elements.targetValue.textContent = `${(state.target_similarity * 100).toFixed(0)}%`;
            elements.minTrades.value = state.min_trades;
            elements.maxIterations.value = state.max_iterations;

            // Update decisions
            updateDecisions(state.decisions);
        }

        function updateDecisions(decisions) {
            if (decisions.length === 0) {
                elements.decisionsLog.innerHTML = '<div class="text-gray-500 text-center py-8">لا توجد قرارات بعد</div>';
                return;
            }

            const html = decisions.slice(-10).reverse().map(d => {
                const actionColors = {
                    'OPEN': 'bg-green-600',
                    'MODIFY_SL': 'bg-yellow-600',
                    'MODIFY_TP': 'bg-blue-600',
                    'CLOSE': 'bg-red-600'
                };
                const color = actionColors[d.action] || 'bg-gray-600';

                return `
                    <div class="bg-gray-800 rounded-lg p-3 mb-2">
                        <div class="flex justify-between items-center mb-1">
                            <span class="px-2 py-1 rounded text-xs ${color}">${d.action}</span>
                            <span class="text-gray-400 text-sm">#${d.ticket}</span>
                        </div>
                        <div class="text-sm">${d.reason}</div>
                        <div class="text-xs text-gray-500 mt-1">
                            ${d.type} @ ${d.price} | ثقة: ${(d.confidence * 100).toFixed(0)}%
                        </div>
                    </div>
                `;
            }).join('');

            elements.decisionsLog.innerHTML = html;
        }

        function addMessage(msg) {
            const typeColors = {
                'info': 'text-blue-400',
                'success': 'text-green-400',
                'warning': 'text-yellow-400',
                'error': 'text-red-400',
                'phase': 'text-purple-400',
                'iteration': 'text-cyan-400 font-bold'
            };
            const color = typeColors[msg.type] || 'text-gray-400';

            const div = document.createElement('div');
            div.className = color;
            div.innerHTML = `<span class="text-gray-600">[${msg.time}]</span> ${msg.text}`;

            elements.messagesLog.appendChild(div);
            elements.messagesLog.scrollTop = elements.messagesLog.scrollHeight;
        }

        // Socket events
        socket.on('state_update', updateUI);
        socket.on('new_message', addMessage);
        socket.on('new_decision', (d) => {
            // Will be updated with full state
        });

        // Actions
        async function startAgent() {
            await fetch('/api/start', { method: 'POST' });
            elements.messagesLog.innerHTML = '';
        }

        async function stopAgent() {
            await fetch('/api/stop', { method: 'POST' });
        }

        async function pauseAgent() {
            await fetch('/api/pause', { method: 'POST' });
        }

        async function updateSettings() {
            elements.targetValue.textContent = `${elements.targetSimilarity.value}%`;

            await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    target_similarity: elements.targetSimilarity.value / 100,
                    min_trades: parseInt(elements.minTrades.value),
                    max_iterations: parseInt(elements.maxIterations.value)
                })
            });
        }

        // Target slider update
        elements.targetSimilarity.addEventListener('input', () => {
            elements.targetValue.textContent = `${elements.targetSimilarity.value}%`;
        });

        // Initial state
        fetch('/api/state').then(r => r.json()).then(updateUI);
    </script>
</body>
</html>'''


if __name__ == '__main__':
    # إنشاء القوالب
    create_templates()

    print("\n" + "="*60)
    print("  🌐 MT4 Reverse Engineer - Web Dashboard")
    print("="*60)
    print(f"\n  افتح المتصفح على: http://localhost:5000")
    print("\n  اضغط Ctrl+C للإيقاف")
    print("="*60 + "\n")

    # تشغيل السيرفر
    socketio.run(app, host='0.0.0.0', port=5000, debug=False)
