@echo off
chcp 65001 > nul
title MT4 Bot Reverse Engineer - Ultimate Agent

echo.
echo ╔══════════════════════════════════════════════════════════════════════╗
echo ║                                                                      ║
echo ║     🤖 MT4 Bot Reverse Engineering System v2.0                      ║
echo ║        نظام الهندسة العكسية الذكي لبوتات MT4                        ║
echo ║                                                                      ║
echo ║     ✨ يفهم سبب كل قرار - يحلل كل تغيير SL/TP                      ║
echo ║     ✨ يولّد كود MQ4 - يختبر ويحسّن تلقائياً                        ║
echo ║                                                                      ║
echo ╚══════════════════════════════════════════════════════════════════════╝
echo.

:menu
echo.
echo ┌──────────────────────────────────────────────────────────────────────┐
echo │  اختر العملية:                                                       │
echo ├──────────────────────────────────────────────────────────────────────┤
echo │                                                                      │
echo │   [1] 🧠 CLAUDE AGENT - وكيل ذكي مع Claude (الأفضل)                   │
echo │       → يفكر ويقرر بنفسه - يستخدم Claude API                        │
echo │                                                                      │
echo │   [2] 🤖 PIPELINE AGENT - خطوات تلقائية                             │
echo │       → يراقب، يحلل، يفهم، يولّد، يختبر، ويحسّن                     │
echo │                                                                      │
echo │   [3] 🌐 WEB DASHBOARD - لوحة ويب                                    │
echo │       → تفتح في المتصفح - أجمل وأوضح                                │
echo │                                                                      │
echo ├──────────────────────────────────────────────────────────────────────┤
echo │   [4] 👁️  المراقبة فقط (Monitor)                                    │
echo │   [5] 🔬 التحليل فقط (Analyze)                                      │
echo │   [6] 🔨 توليد الكود فقط (Generate MQ4)                             │
echo │   [7] 📊 الاختبار فقط (Backtest)                                    │
echo │                                                                      │
echo ├──────────────────────────────────────────────────────────────────────┤
echo │   [8] 🧪 اختبار الالتقاط                                            │
echo │   [9] 🔑 التحقق من API                                               │
echo │                                                                      │
echo │   [0] ❌ خروج                                                        │
echo │                                                                      │
echo └──────────────────────────────────────────────────────────────────────┘
echo.

set /p choice="اختيارك: "

if "%choice%"=="1" goto ultimate
if "%choice%"=="2" goto fulldash
if "%choice%"=="3" goto livedash
if "%choice%"=="4" goto monitor
if "%choice%"=="5" goto analyze
if "%choice%"=="6" goto generate
if "%choice%"=="7" goto backtest
if "%choice%"=="8" goto test
if "%choice%"=="9" goto api
if "%choice%"=="0" goto exit

echo.
echo ⚠️  اختيار غير صحيح، حاول مرة ثانية
goto menu

:ultimate
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   🧠 CLAUDE AGENT - الوكيل الذكي مع Claude
echo
echo   ✨ كيف يعمل:
echo   ══════════════════════════════════════════════════════════════════════
echo   Claude يفكر ويقرر بنفسه:
echo   - "أشوف الصفقات... Win Rate منخفض..."
echo   - "خلني أغيّر RSI threshold من 30 إلى 25"
echo   - "النتيجة أفضل! خلني أجرب Trailing أقصر"
echo
echo   📋 متطلبات:
echo   - ANTHROPIC_API_KEY في ملف .env
echo   - TradeLogger.mq4 يعمل مع البوت
echo
echo   اضغط Ctrl+C للإيقاف
echo ══════════════════════════════════════════════════════════════════════
echo.
python src/claude_agent.py
goto menu

:fulldash
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   🤖 PIPELINE AGENT - خطوات تلقائية
echo
echo   ✨ المراحل:
echo   1. Monitor  - مراقبة اللوج
echo   2. Analyze  - تحليل القرارات
echo   3. Detect   - اكتشاف الأنماط
echo   4. Generate - توليد MQ4
echo   5. Test     - اختبار على MT4
echo   6. Compare  - مقارنة النتائج
echo   7. Improve  - تحسين وتكرار
echo
echo   اضغط Ctrl+C للإيقاف
echo ══════════════════════════════════════════════════════════════════════
echo.
python src/ultimate_agent.py
goto menu

:livedash
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   🌐 WEB DASHBOARD - لوحة الويب
echo
echo   ✨ المميزات:
echo   - واجهة جميلة في المتصفح
echo   - تحديث تلقائي بدون تحديث الصفحة
echo   - رسومات بيانية
echo   - كل التفاصيل والقرارات
echo
echo   📋 بعد التشغيل، افتح المتصفح على:
echo      http://localhost:5000
echo
echo   اضغط Ctrl+C للخروج
echo ══════════════════════════════════════════════════════════════════════
echo.
start http://localhost:5000
python src/web_dashboard.py
goto menu

:monitor
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   👁️  المراقبة فقط
echo   يقرأ ملف اللوج ويعرض الأحداث
echo   اضغط Ctrl+C للإيقاف
echo ══════════════════════════════════════════════════════════════════════
echo.
python src/main.py monitor
goto menu

:analyze
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   🔬 التحليل فقط
echo   يحلل ملف اللوج ويستخرج الأنماط
echo ══════════════════════════════════════════════════════════════════════
echo.
python src/main.py analyze
goto menu

:generate
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   🔨 توليد الكود فقط
echo ══════════════════════════════════════════════════════════════════════
echo.
set /p eaname="اسم الـ EA (اضغط Enter للافتراضي ReversedBot): "
if "%eaname%"=="" set eaname=ReversedBot
python src/main.py generate --name %eaname%
echo.
echo ✅ الكود محفوظ في: output\%eaname%.mq4
goto menu

:backtest
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   📊 الاختبار فقط
echo   يختبر آخر كود مُولّد
echo ══════════════════════════════════════════════════════════════════════
echo.
python src/backtester.py
goto menu

:test
echo.
echo ══════════════════════════════════════════════════════════════
echo   🧪 اختبار التقاط الشاشة...
echo ══════════════════════════════════════════════════════════════
echo.
python src/main.py test-capture
goto menu

:api
echo.
echo ══════════════════════════════════════════════════════════════
echo   🔑 التحقق من Claude API
echo ══════════════════════════════════════════════════════════════
echo.
python src/main.py check-api
echo.
echo لتعيين API Key:
echo   set ANTHROPIC_API_KEY=sk-ant-api03-xxxxx
goto menu

:info
echo.
python src/main.py info
goto menu

:exit
echo.
echo ══════════════════════════════════════════════════════════════
echo   شكراً لاستخدام MT4 Bot Reverse Engineer! 👋
echo ══════════════════════════════════════════════════════════════
echo.
pause
exit
