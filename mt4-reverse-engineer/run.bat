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
echo │   [1] 🤖 ULTIMATE AGENT - الوكيل الذكي الكامل (مُوصى به)            │
echo │       → يراقب، يحلل، يفهم، يولّد، يختبر، ويحسّن تلقائياً            │
echo │                                                                      │
echo │   [2] 📺 FULL DASHBOARD - لوحة تحكم كاملة                           │
echo │       → مع إمكانية تحديد نسبة التشابه المطلوبة                       │
echo │                                                                      │
echo │   [3] 🌐 WEB DASHBOARD - لوحة ويب (الأفضل)                           │
echo │       → تفتح في المتصفح - أجمل وأوضح - فيها رسومات                  │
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
echo   🤖 ULTIMATE AGENT - الوكيل الذكي الكامل
echo
echo   ✨ ما يفعله الوكيل:
echo   ══════════════════════════════════════════════════════════════════════
echo   1. 👁️  يراقب ملف اللوج من TradeLogger
echo   2. 🔬 يحلل كل قرار ويفهم السبب (لماذا غيّر SL/TP؟)
echo   3. 🔍 يكتشف الأنماط (Trailing Stop, Breakeven, ATR-based...)
echo   4. 🔨 يولّد كود MQ4 بناءً على الأنماط
echo   5. 📊 يختبر الكود على نفس البيانات
echo   6. 📈 يقارن النتائج ويحسّن تلقائياً
echo   7. 🔄 يكرر حتى الوصول لنسبة التشابه المطلوبة
echo
echo   📋 تأكد من:
echo   - MT4 Strategy Tester يعمل
echo   - TradeLogger.mq4 مُفعّل مع البوت الأصلي
echo
echo   اضغط Ctrl+C للإيقاف
echo ══════════════════════════════════════════════════════════════════════
echo.
python src/ultimate_agent.py
goto menu

:fulldash
echo.
echo ══════════════════════════════════════════════════════════════════════
echo   📺 FULL DASHBOARD - لوحة التحكم الكاملة
echo
echo   ✨ المميزات:
echo   - تحديد نسبة التشابه المطلوبة
echo   - متابعة كل مرحلة
echo   - عرض القرارات والأسباب
echo   - عرض الأنماط المكتشفة
echo
echo   اضغط Ctrl+C للخروج
echo ══════════════════════════════════════════════════════════════════════
echo.
python src/full_dashboard.py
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
