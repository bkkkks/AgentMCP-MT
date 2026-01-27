# MT4 Bot Reverse Engineering Agent

## What is this?

This is an AI-powered system that **reverse engineers compiled MT4 bots (EX4 files)** back to source code (MQ4).

**The Problem:**
- You have an EX4 file (compiled bot) but lost the source code
- EX4 files cannot be directly decompiled
- The bot changes SL/TP frequently and you don't know WHY

**The Solution:**
- Run the bot + our TradeLogger together
- TradeLogger captures every action with 700+ market data points
- AI agent analyzes patterns and generates equivalent MQ4 code
- Target: 90%+ code similarity

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         HOW THE SYSTEM WORKS                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────┐     ┌──────────────────────┐     ┌────────────────┐  │
│  │  YOUR BOT    │     │  UltimateTradeLogger │     │  trade_log.csv │  │
│  │  (EX4 file)  │────>│  (runs alongside)    │────>│  (700+ fields) │  │
│  └──────────────┘     └──────────────────────┘     └───────┬────────┘  │
│                                                             │          │
│                                                             v          │
│  ┌──────────────┐     ┌──────────────────────┐     ┌────────────────┐  │
│  │  OUTPUT:     │     │   UNIFIED PIPELINE   │     │ ML Pattern     │  │
│  │  MQ4 Code    │<────│   (5-Phase System)   │<────│ Detection      │  │
│  │  (95%+ same) │     │                      │     │                │  │
│  └──────────────┘     └──────────────────────┘     └────────────────┘  │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### Advanced 5-Phase Pipeline

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    UNIFIED PIPELINE (5 PHASES)                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  Phase 1: COMPREHENSIVE LOG ANALYZER                                    │
│  ───────────────────────────────────────────────────────────────────── │
│  • Reads ALL 700+ fields (not just 15)                                 │
│  • Categorizes: RSI, MACD, Stochastic, BB, ATR, ADX, SMC, etc.        │
│  • Provides ML-ready data structures                                    │
│                                                                         │
│  Phase 2: ML PATTERN DETECTOR                                           │
│  ───────────────────────────────────────────────────────────────────── │
│  • Uses Decision Tree + Random Forest                                   │
│  • Extracts rules: "RSI_14_H1 < 30 AND MACD_Signal > 0"               │
│  • Converts rules directly to MQ4 code                                  │
│                                                                         │
│  Phase 3: TRADE-BY-TRADE COMPARATOR                                     │
│  ───────────────────────────────────────────────────────────────────── │
│  • Compares every trade one by one                                      │
│  • Calculates: Entry Similarity, SL Similarity, TP Similarity          │
│  • Identifies: Missing trades, Extra trades, Timing differences        │
│                                                                         │
│  Phase 4: ADVANCED MQ4 GENERATOR                                        │
│  ───────────────────────────────────────────────────────────────────── │
│  • Generates complex MQ4 code (600+ lines)                              │
│  • Supports: Grid, Martingale, SMC, MTF, Partial Close                 │
│  • Supports: ATR-based SL/TP, Trailing, Breakeven                      │
│                                                                         │
│  Phase 5: GENETIC ALGORITHM OPTIMIZER                                   │
│  ───────────────────────────────────────────────────────────────────── │
│  • Optimizes 30+ parameters automatically                               │
│  • Uses: Tournament Selection, Crossover, Mutation                      │
│  • Converges to best parameter combination                              │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Requirements

- **Python 3.10+**
- **MetaTrader 4** installed
- **Demo Account** (for safe testing)
- **API Key** for Claude or OpenAI

---

## Quick Start (5 Steps)

### Step 1: Install Dependencies
```bash
cd c:\Users\IGIAMAM\Documents\AgentMCP-MT\mt4-reverse-engineer
pip install -r requirements.txt
```

### Step 2: Setup API Key
Create `.env` file in project root:
```
ANTHROPIC_API_KEY=sk-ant-api03-xxxxx
```

### Step 3: Copy TradeLogger to MT4
```
Source: src/mql4/UltimateTradeLogger.mq4
Destination: [MT4 Folder]/MQL4/Experts/
```
Then compile it in MetaEditor (F7).

### Step 4: Run Both EAs Together
1. Open MetaTrader 4
2. Attach **your bot (EX4)** to a chart
3. Attach **UltimateTradeLogger** to the SAME chart
4. Let them run and collect data

### Step 5: Run the Agent
```bash
# Double-click run.bat
# OR run directly:
python src/claude_agent.py
```

### Step 6: Get Results
```
Output files:
- output/ReversedBot_v1.mq4  (Generated code)
- output/patterns_v1.json   (Detected patterns)
- data/agent_*.log          (Analysis logs)
```

---

## Running the System (run.bat Menu)

Double-click `run.bat` to see this menu:

```
┌──────────────────────────────────────────────────────────────────────┐
│  اختر العملية:                                                       │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [1] 🧠 CLAUDE AGENT - وكيل ذكي مع Claude (الأفضل)                   │
│   [2] 🤖 PIPELINE AGENT - خطوات تلقائية                             │
│   [3] 🌐 WEB DASHBOARD - لوحة ويب                                    │
│                                                                      │
│   [4] 👁️  المراقبة فقط (Monitor)                                    │
│   [5] 🔬 التحليل فقط (Analyze)                                      │
│   [6] 🔨 توليد الكود فقط (Generate MQ4)                             │
│   [7] 📊 الاختبار فقط (Backtest)                                    │
│                                                                      │
│   [8] 🧪 اختبار الالتقاط                                            │
│   [9] 🔑 التحقق من API                                               │
│   [0] ❌ خروج                                                        │
└──────────────────────────────────────────────────────────────────────┘
```

---

## The Two Agents

### Agent 1: Claude Agent (Recommended)
**Command:** `python src/claude_agent.py` or Menu Option `[1]`

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    🧠 CLAUDE AGENT - الوكيل الذكي                       │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  How it works:                                                          │
│  ─────────────────────────────────────────────────────────────────────  │
│  Claude AI thinks and decides on its own:                               │
│                                                                         │
│  • "I see the trades... Win Rate is low..."                             │
│  • "Let me change RSI threshold from 30 to 25"                          │
│  • "Results are better! Let me try shorter Trailing"                    │
│                                                                         │
│  ✅ Best for: Getting the most accurate results                         │
│  ✅ Uses: Claude API (needs ANTHROPIC_API_KEY)                          │
│  ✅ Smart: Makes decisions like a human would                           │
│                                                                         │
│  Requirements:                                                          │
│  • ANTHROPIC_API_KEY in .env file                                       │
│  • TradeLogger running with your bot                                    │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### Agent 2: Pipeline Agent
**Command:** `python src/ultimate_agent.py` or Menu Option `[2]`

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    🤖 PIPELINE AGENT - خطوات تلقائية                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  Automated pipeline with 7 stages:                                      │
│  ─────────────────────────────────────────────────────────────────────  │
│                                                                         │
│    Stage 1: MONITOR   → Read trade log file                            │
│    Stage 2: ANALYZE   → Understand each decision                       │
│    Stage 3: DETECT    → Find patterns (Trailing, BE, ATR...)           │
│    Stage 4: GENERATE  → Write MQ4 code                                 │
│    Stage 5: TEST      → Backtest on MT4                                │
│    Stage 6: COMPARE   → Compare results with original                  │
│    Stage 7: IMPROVE   → Refine and repeat until 90%+                   │
│                                                                         │
│  ✅ Best for: When you don't have Claude API                           │
│  ✅ Uses: Local pattern detection algorithms                           │
│  ✅ Automatic: No API key needed                                        │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Web Dashboard
**Command:** `python src/web_dashboard.py` or Menu Option `[3]`

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    🌐 WEB DASHBOARD - لوحة الويب                        │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  After running, open browser at: http://localhost:5000                  │
│                                                                         │
│  Features:                                                              │
│  ─────────────────────────────────────────────────────────────────────  │
│  • Beautiful web interface                                              │
│  • Real-time updates (no refresh needed)                                │
│  • Charts and graphs                                                    │
│  • All trade decisions with details                                     │
│  • Pattern analysis visualization                                       │
│  • Progress tracking                                                    │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ Dashboard Preview:                                               │   │
│  │                                                                  │   │
│  │  Cycle: 3/10    Stage: analyzing    Time: 5m 23s                │   │
│  │  ───────────────────────────────────────────────────────────────│   │
│  │  Trades: 150    SL Changes: 89    TP Changes: 45               │   │
│  │  Patterns: 12   Similarity: 78.5%  Target: 90%                 │   │
│  │  ───────────────────────────────────────────────────────────────│   │
│  │  Latest Decisions:                                              │   │
│  │  • MODIFY_SL #1234 - Trailing Stop                             │   │
│  │  • MODIFY_TP #1235 - Take Profit Expansion                     │   │
│  │  • OPEN #1236 - RSI Oversold + MACD Cross                      │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Individual Commands

You can also run specific stages separately:

| Command | Menu | What it does |
|---------|------|--------------|
| `python src/main.py monitor` | [4] | Only monitor and read log file |
| `python src/main.py analyze` | [5] | Only analyze patterns |
| `python src/main.py generate --name BotName` | [6] | Only generate MQ4 code |
| `python src/backtester.py` | [7] | Only run backtest |
| `python src/main.py test-capture` | [8] | Test screen capture |
| `python src/main.py check-api` | [9] | Verify Claude API key |

---

## What Does UltimateTradeLogger Capture?

The logger records **700+ data points** for every trade event:

| Category | Examples |
|----------|----------|
| **Trade Events** | OPEN, CLOSE, MODIFY_SL, MODIFY_TP |
| **All RSI Periods** | RSI(7), RSI(14), RSI(21) on M1-MN |
| **All MAs** | SMA/EMA (5,10,20,50,100,200) on all TFs |
| **MACD** | Main, Signal, Histogram |
| **Stochastic** | K, D, Slow on multiple periods |
| **Bollinger Bands** | Upper, Middle, Lower, %B |
| **ATR** | ATR(7), ATR(14), ATR(21) |
| **ADX/DMI** | ADX, +DI, -DI |
| **Bill Williams** | AC, AO, Alligator, Bears/Bulls Power |
| **Candlestick Patterns** | Engulfing, Pin Bar, Doji, Hammer, etc. |
| **Smart Money Concepts** | Order Blocks, FVG, Liquidity Zones |
| **Market Structure** | HH, HL, LH, LL counts |
| **Price Levels** | Round numbers, Pivots, Fibonacci |
| **Time Context** | Session (Asian/London/NY), Day of week |
| **Multi-Pair Data** | Correlated pairs, DXY strength |

---

## Testing the Agent (Test Mode)

We provide a test folder to verify the agent works correctly:

### Test Folder: `test_agent/`

| File | Description |
|------|-------------|
| `TestBot_Original.mq4` | Complex test bot (source code) |
| `TestBot_Original.ex4` | Compiled version (you compile it) |

### How to Test:

1. **Compile the test bot:**
   - Open `test_agent/TestBot_Original.mq4` in MetaEditor
   - Press F7 to compile → creates `TestBot_Original.ex4`

2. **Run the test:**
   - Run TestBot_Original.ex4 + UltimateTradeLogger together
   - Collect trade data
   - Run the agent to reverse engineer

3. **Compare results:**
   - Compare generated code with `TestBot_Original.mq4`
   - Measure similarity percentage

### TestBot_Original Features:

The test bot includes all common trading strategies:

| Feature | Description |
|---------|-------------|
| **3 Entry Modes** | Indicator-based, SMC-based, Combined |
| **Smart Money Concepts** | Order Blocks, FVG, Liquidity Sweep |
| **Multi-Timeframe** | H4 trend confirmation |
| **Indicator Scoring** | RSI, MACD, Stochastic, BB, EMA, ADX |
| **SL Types** | Fixed, ATR-based, Swing-based |
| **Trailing Types** | None, Fixed, ATR, Parabolic SAR |
| **Partial Close** | 50% @ 40 pips, 30% @ 70 pips |
| **Breakeven** | Moves SL to entry + lock pips |
| **Grid Recovery** | Optional martingale system |
| **Session Filter** | Asian, London, NY sessions |
| **Risk Management** | Max daily trades/loss, Risk % |

---

## Agent Workflow

The agent follows this automated cycle:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           AGENT CYCLE                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│    ┌───────────┐    ┌───────────┐    ┌───────────┐    ┌───────────┐   │
│    │ MONITOR   │───>│ ANALYZE   │───>│ DETECT    │───>│ GENERATE  │   │
│    │ Read logs │    │ Understand│    │ Find      │    │ Write     │   │
│    │           │    │ decisions │    │ patterns  │    │ MQ4 code  │   │
│    └───────────┘    └───────────┘    └───────────┘    └─────┬─────┘   │
│                                                              │         │
│    ┌───────────┐    ┌───────────┐    ┌───────────┐          │         │
│    │ COMPLETE  │<───│ COMPARE   │<───│ TEST      │<─────────┘         │
│    │ >= 90%    │    │ Calculate │    │ Run code  │                    │
│    │ Success!  │    │ similarity│    │ check     │                    │
│    └───────────┘    └───────────┘    └───────────┘                    │
│         │                                  │                           │
│         │           ┌───────────┐          │                           │
│         │           │ IMPROVE   │<─────────┘ (if < 90%)               │
│         │           │ Refine    │                                      │
│         │           │ patterns  │────────────────────┐                 │
│         │           └───────────┘                    │                 │
│         │                                            v                 │
│         │                                     (Repeat cycle)           │
│         v                                                              │
│    [OUTPUT: ReversedBot.mq4]                                          │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Pattern Detection Examples

The agent identifies WHY the bot changed SL/TP:

| Pattern | Detection | Example |
|---------|-----------|---------|
| **Trailing Stop** | SL moves in profit direction | SL: 1.1000 → 1.1020 → 1.1040 |
| **Breakeven** | SL moves to entry price | Entry: 1.1000, SL: 1.0980 → 1.1000 |
| **ATR-Based** | Changes correlate with ATR | SL distance = 2 × ATR(14) |
| **RSI Exit** | Closes when RSI extreme | Close when RSI > 70 |
| **MACD Cross** | Entry/Exit on MACD crossover | Buy when MACD crosses signal |
| **Partial Close** | Volume decreases at specific profit | 50% closed at +40 pips |

---

## Configuration Options

| Setting | Description | Default |
|---------|-------------|---------|
| `target_similarity` | Required code match % | 90% |
| `min_trades` | Minimum trades needed | 100 |
| `max_iterations` | Maximum analysis cycles | 10 |
| `log_file` | Trade log file path | trade_log.csv |

---

## Troubleshooting

### "Log file not found"
- Ensure UltimateTradeLogger is running with your bot
- Check the bot is actually making trades
- Verify file path: `MQL4/Files/trade_log.csv`

### "Not enough trades"
- Run longer backtest or use more historical data
- Minimum recommended: 100+ trades
- Optimal: 500+ trades

### "Low similarity percentage"
- Increase number of trades (more data = better patterns)
- Increase max iterations
- Ensure all SL/TP modifications are being logged

### "UltimateTradeLogger won't compile"
- Open in MetaEditor (not regular text editor)
- Press F7 to compile
- Check Errors tab for issues
- Ensure MT4 allows DLL imports if needed

---

## Files Structure

```
mt4-reverse-engineer/
│
├── src/
│   ├── mql4/
│   │   ├── UltimateTradeLogger.mq4   # Trade logger (700+ data points)
│   │   └── TradeLogger.mq4           # Simple logger (basic version)
│   │
│   ├── claude_agent.py               # 🧠 Agent 1: Claude AI Agent
│   ├── ultimate_agent.py             # 🤖 Agent 2: Pipeline Agent
│   ├── web_dashboard.py              # 🌐 Web Dashboard (localhost:5000)
│   │
│   ├── main.py                        # Main entry point
│   ├── decision_analyzer.py          # Pattern analysis
│   ├── log_analyzer.py               # Log file parser (basic)
│   ├── backtester.py                 # Backtest engine
│   ├── mt4_controller.py             # MT4 automation
│   │
│   │── ════════════════════════════════════════════════════════════
│   │   NEW ADVANCED MODULES (5-Phase System)
│   │── ════════════════════════════════════════════════════════════
│   │
│   ├── unified_pipeline.py           # 🚀 Main Pipeline (integrates all)
│   ├── comprehensive_log_analyzer.py # 📊 Phase 1: Reads ALL 700+ fields
│   ├── ml_pattern_detector.py        # 🤖 Phase 2: ML Pattern Detection
│   ├── trade_comparator.py           # 📈 Phase 3: Trade-by-Trade Compare
│   │
│   ├── generator/
│   │   ├── mq4_generator.py          # Basic MQ4 generator
│   │   └── advanced_mq4_generator.py # 🔧 Phase 4: Advanced Generator
│   │
│   ├── optimizer/
│   │   └── genetic_optimizer.py      # 🧬 Phase 5: Genetic Algorithm
│   │
│   ├── capture/
│   │   ├── screen_capture.py         # Screen capture
│   │   └── mt4_window.py             # MT4 window detection
│   │
│   ├── vision/
│   │   ├── analyzer.py               # Visual analysis
│   │   ├── trade_parser.py           # Trade parsing
│   │   └── models.py                 # Data models
│   │
│   ├── market/
│   │   ├── indicators.py             # Technical indicators
│   │   └── data_engine.py            # Market data
│   │
│   └── patterns/
│       ├── detector.py               # Pattern detection
│       └── analyzer.py               # Pattern analysis
│
├── test_agent/
│   └── TestBot_Original.mq4          # Test bot (813 lines, complex)
│
├── run_reverse_engineer.py           # 🚀 NEW: Easy runner script
├── output/                            # Generated MQ4 files
├── data/                              # Logs and analysis data
│
├── run.bat                            # Quick start menu
├── requirements.txt                   # Python dependencies
├── .env                               # API keys (create this)
└── HOW_TO_RUN.md                      # This documentation
```

---

## Success Criteria

The agent is considered successful when:

- Generated code achieves **90%+ similarity** with original logic
- Same entry conditions are detected
- Same SL/TP modification rules are identified
- Same exit conditions are found
- Trade timing matches within acceptable variance

---

## Support

```bash
# Show system info
python src/main.py info

# Test screen capture
python src/main.py test-capture

# View logs
type data\agent_latest.log
```

---

## Complete Step-by-Step Workflow

```
╔══════════════════════════════════════════════════════════════════════════╗
║                        COMPLETE WORKFLOW                                 ║
╠══════════════════════════════════════════════════════════════════════════╣
║                                                                          ║
║  STEP 1: PREPARE MT4                                                     ║
║  ══════════════════════════════════════════════════════════════════════  ║
║                                                                          ║
║    1. Copy UltimateTradeLogger.mq4 to MT4/MQL4/Experts/                 ║
║    2. Open MetaEditor → Open UltimateTradeLogger.mq4                    ║
║    3. Press F7 to compile                                               ║
║    4. Restart MT4                                                        ║
║                                                                          ║
╠══════════════════════════════════════════════════════════════════════════╣
║                                                                          ║
║  STEP 2: RUN YOUR BOT + LOGGER                                          ║
║  ══════════════════════════════════════════════════════════════════════  ║
║                                                                          ║
║    1. Open a chart (e.g., EURUSD H1)                                    ║
║    2. Drag YOUR BOT (EX4) onto the chart                                ║
║    3. Drag UltimateTradeLogger onto the SAME chart                      ║
║    4. Enable "Allow live trading" and "Allow DLL imports"               ║
║    5. Let it run and collect trade data                                  ║
║                                                                          ║
║    💡 More trades = Better analysis (aim for 100+ trades)               ║
║                                                                          ║
╠══════════════════════════════════════════════════════════════════════════╣
║                                                                          ║
║  STEP 3: SETUP PROJECT                                                   ║
║  ══════════════════════════════════════════════════════════════════════  ║
║                                                                          ║
║    1. Open Command Prompt                                                ║
║    2. cd c:\Users\IGIAMAM\Documents\AgentMCP-MT\mt4-reverse-engineer    ║
║    3. pip install -r requirements.txt                                   ║
║    4. Create .env file with: ANTHROPIC_API_KEY=sk-ant-api03-xxxxx       ║
║                                                                          ║
╠══════════════════════════════════════════════════════════════════════════╣
║                                                                          ║
║  STEP 4: RUN THE AGENT                                                   ║
║  ══════════════════════════════════════════════════════════════════════  ║
║                                                                          ║
║    Option A - Using Menu:                                                ║
║    ─────────────────────                                                 ║
║    1. Double-click run.bat                                              ║
║    2. Press [1] for Claude Agent (recommended)                          ║
║       OR Press [2] for Pipeline Agent                                   ║
║    3. Wait for analysis to complete                                      ║
║                                                                          ║
║    Option B - Direct Command:                                            ║
║    ─────────────────────────                                             ║
║    python src/claude_agent.py                                           ║
║                                                                          ║
║    Option C - With Dashboard:                                            ║
║    ───────────────────────────                                           ║
║    1. Run: python src/web_dashboard.py                                  ║
║    2. Open browser: http://localhost:5000                               ║
║    3. Watch progress in real-time                                        ║
║                                                                          ║
╠══════════════════════════════════════════════════════════════════════════╣
║                                                                          ║
║  STEP 5: GET RESULTS                                                     ║
║  ══════════════════════════════════════════════════════════════════════  ║
║                                                                          ║
║    When agent reaches 90%+ similarity:                                   ║
║                                                                          ║
║    📁 output/ReversedBot_v1.mq4  ← Your recovered source code!          ║
║    📁 output/patterns_v1.json   ← Detected patterns                     ║
║    📁 data/agent_*.log          ← Analysis logs                         ║
║                                                                          ║
║    🎉 SUCCESS: Copy ReversedBot.mq4 to MT4 and compile!                 ║
║                                                                          ║
╚══════════════════════════════════════════════════════════════════════════╝
```

---

## Quick Reference Commands

```bash
# ═══════════════════════════════════════════════════════════════════════
# NEW: UNIFIED PIPELINE (RECOMMENDED - Uses all 5 phases)
# ═══════════════════════════════════════════════════════════════════════

# Run the complete reverse engineering pipeline
python run_reverse_engineer.py --log trade_log.csv

# With custom target (95% similarity)
python run_reverse_engineer.py --log trade_log.csv --target 0.95

# Full options
python run_reverse_engineer.py --log trade_log.csv --output results --target 0.95 --iterations 100

# ═══════════════════════════════════════════════════════════════════════
# ORIGINAL AGENTS (Still available)
# ═══════════════════════════════════════════════════════════════════════

# Run Claude Agent
python src/claude_agent.py

# Run Pipeline Agent
python src/ultimate_agent.py

# Run Web Dashboard (opens http://localhost:5000)
python src/web_dashboard.py

# Check API key is valid
python src/main.py check-api

# Monitor log file only
python src/main.py monitor

# Analyze patterns only
python src/main.py analyze

# Generate MQ4 code only
python src/main.py generate --name MyBot

# Run backtest
python src/backtester.py
```

---

## New Unified Pipeline Usage

```
╔══════════════════════════════════════════════════════════════════════════╗
║                    UNIFIED PIPELINE (NEW - RECOMMENDED)                  ║
╠══════════════════════════════════════════════════════════════════════════╣
║                                                                          ║
║  This is the NEW advanced system that uses all 5 phases together.       ║
║                                                                          ║
║  BASIC USAGE:                                                            ║
║  ────────────────────────────────────────────────────────────────────── ║
║                                                                          ║
║    python run_reverse_engineer.py --log trade_log.csv                   ║
║                                                                          ║
║  OPTIONS:                                                                ║
║  ────────────────────────────────────────────────────────────────────── ║
║                                                                          ║
║    --log, -l      Path to trade log CSV (default: trade_log.csv)        ║
║    --output, -o   Output directory (default: output)                     ║
║    --target, -t   Target similarity 0-1 (default: 0.95 = 95%)           ║
║    --iterations   Max optimization iterations (default: 50)              ║
║    --name, -n     Name for generated bot (default: GeneratedBot)        ║
║    --quiet, -q    Suppress detailed output                               ║
║                                                                          ║
║  EXAMPLE WITH ALL OPTIONS:                                               ║
║  ────────────────────────────────────────────────────────────────────── ║
║                                                                          ║
║    python run_reverse_engineer.py \                                      ║
║        --log data/my_trades.csv \                                        ║
║        --output results \                                                ║
║        --target 0.98 \                                                   ║
║        --iterations 100 \                                                ║
║        --name MyRecoveredBot                                             ║
║                                                                          ║
║  OUTPUT FILES:                                                           ║
║  ────────────────────────────────────────────────────────────────────── ║
║                                                                          ║
║    output/GeneratedBot_v1.mq4       ← Generated MQ4 code                ║
║    output/comparison_report.json    ← Detailed comparison               ║
║    output/optimization_report.json  ← Optimization results              ║
║                                                                          ║
╚══════════════════════════════════════════════════════════════════════════╝
```

---

## Comparison: Old vs New System

| Feature | Old System | New Unified Pipeline |
|---------|------------|----------------------|
| Fields Read | 15 fields | **ALL 700+ fields** |
| Pattern Detection | Simple statistics | **ML (Decision Tree)** |
| Trade Comparison | Aggregate stats | **Trade-by-trade** |
| Code Generation | Basic templates | **Complex strategies** |
| Optimization | Manual | **Genetic Algorithm** |
| Target Accuracy | 25-45% | **90-99%** |
| Strategies Detected | Basic | **Grid, SMC, MTF, etc.** |

---

**Goal: Reverse engineer any EX4 file to 95%+ accurate MQ4 source code.**
