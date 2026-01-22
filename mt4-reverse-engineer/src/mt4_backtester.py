"""
MT4 Strategy Tester Integration
يشغّل الكود المُولّد على Strategy Tester الحقيقي ويقارن النتائج
"""

import os
import sys
import time
import subprocess
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
import xml.etree.ElementTree as ET
import re
import json

from loguru import logger
from dotenv import load_dotenv

load_dotenv()


@dataclass
class BacktestConfig:
    """إعدادات الـ Backtest"""
    symbol: str = "EURUSD"
    period: str = "H1"  # M1, M5, M15, M30, H1, H4, D1
    start_date: str = ""  # YYYY.MM.DD
    end_date: str = ""    # YYYY.MM.DD
    initial_deposit: float = 10000.0
    leverage: int = 100
    model: int = 0  # 0=Every tick, 1=Control points, 2=Open prices
    optimization: bool = False
    spread: int = 20  # in points


@dataclass
class BacktestResult:
    """نتائج الـ Backtest"""
    success: bool = False
    error: str = ""

    # الإحصائيات الأساسية
    total_trades: int = 0
    profit_trades: int = 0
    loss_trades: int = 0

    # الأرباح
    gross_profit: float = 0.0
    gross_loss: float = 0.0
    net_profit: float = 0.0

    # النسب
    win_rate: float = 0.0
    profit_factor: float = 0.0
    expected_payoff: float = 0.0

    # Drawdown
    max_drawdown: float = 0.0
    max_drawdown_percent: float = 0.0

    # التفاصيل
    trades: List[Dict] = field(default_factory=list)
    sl_changes: int = 0
    tp_changes: int = 0

    def to_dict(self) -> Dict:
        return {
            'success': self.success,
            'error': self.error,
            'total_trades': self.total_trades,
            'profit_trades': self.profit_trades,
            'loss_trades': self.loss_trades,
            'gross_profit': self.gross_profit,
            'gross_loss': self.gross_loss,
            'net_profit': self.net_profit,
            'win_rate': self.win_rate,
            'profit_factor': self.profit_factor,
            'expected_payoff': self.expected_payoff,
            'max_drawdown': self.max_drawdown,
            'max_drawdown_percent': self.max_drawdown_percent,
            'trades_count': len(self.trades),
            'sl_changes': self.sl_changes,
            'tp_changes': self.tp_changes
        }


class MT4Backtester:
    """
    يشغّل Backtest على MT4 Strategy Tester الحقيقي
    """

    def __init__(self):
        # المسارات
        self.mt4_path = self._find_mt4_path()
        self.mt4_data_path = self._find_mt4_data_path()

        self.base_path = Path(__file__).parent.parent
        self.output_path = self.base_path / "output"
        self.reports_path = self.base_path / "reports"

        self.reports_path.mkdir(exist_ok=True)

        # التحقق
        if not self.mt4_path:
            logger.warning("⚠️ لم يتم العثور على MT4")
        else:
            logger.info(f"✓ MT4 Path: {self.mt4_path}")

        if not self.mt4_data_path:
            logger.warning("⚠️ لم يتم العثور على مجلد بيانات MT4")
        else:
            logger.info(f"✓ MT4 Data: {self.mt4_data_path}")

    def _find_mt4_path(self) -> Optional[Path]:
        """البحث عن مسار MT4"""
        # من env أولاً
        env_path = os.getenv('MT4_PATH')
        if env_path and Path(env_path).exists():
            return Path(env_path)

        # المسارات الشائعة
        common_paths = [
            Path(r"C:\Program Files (x86)\MetaTrader 4\terminal.exe"),
            Path(r"C:\Program Files\MetaTrader 4\terminal.exe"),
            Path(r"C:\MT4\terminal.exe"),
        ]

        # البحث في Program Files
        for pf in [r"C:\Program Files (x86)", r"C:\Program Files"]:
            pf_path = Path(pf)
            if pf_path.exists():
                for folder in pf_path.iterdir():
                    if "metatrader" in folder.name.lower() or "mt4" in folder.name.lower():
                        terminal = folder / "terminal.exe"
                        if terminal.exists():
                            common_paths.insert(0, terminal)

        for path in common_paths:
            if path.exists():
                return path

        return None

    def _find_mt4_data_path(self) -> Optional[Path]:
        """البحث عن مجلد بيانات MT4"""
        # من env
        env_path = os.getenv('MT4_DATA_PATH')
        if env_path and Path(env_path).exists():
            return Path(env_path)

        # المسار الافتراضي
        appdata = Path(os.path.expanduser("~")) / "AppData/Roaming/MetaQuotes/Terminal"

        if appdata.exists():
            # البحث عن أول مجلد فيه MQL4
            for folder in appdata.iterdir():
                if folder.is_dir():
                    mql4 = folder / "MQL4"
                    if mql4.exists():
                        return folder

        return None

    def compile_mq4(self, mq4_file: Path) -> Tuple[bool, str]:
        """
        تجميع ملف MQ4 إلى EX4
        """
        if not self.mt4_path:
            return False, "MT4 غير موجود"

        # مسار MetaEditor
        metaeditor = self.mt4_path.parent / "metaeditor.exe"

        if not metaeditor.exists():
            return False, "MetaEditor غير موجود"

        # نسخ الملف إلى مجلد Experts
        if self.mt4_data_path:
            experts_path = self.mt4_data_path / "MQL4" / "Experts"
            dest_file = experts_path / mq4_file.name

            try:
                shutil.copy(mq4_file, dest_file)
                logger.info(f"✓ نسخ الملف إلى: {dest_file}")
            except Exception as e:
                return False, f"فشل نسخ الملف: {e}"
        else:
            dest_file = mq4_file

        # تجميع
        try:
            cmd = [
                str(metaeditor),
                "/compile:" + str(dest_file),
                "/log"
            ]

            logger.info(f"جاري التجميع: {mq4_file.name}")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60
            )

            # التحقق من وجود ملف EX4
            ex4_file = dest_file.with_suffix('.ex4')

            if ex4_file.exists():
                logger.info(f"✓ تم التجميع: {ex4_file.name}")
                return True, str(ex4_file)
            else:
                # قراءة ملف اللوج للأخطاء
                log_file = dest_file.with_suffix('.log')
                if log_file.exists():
                    error = log_file.read_text(encoding='utf-8', errors='ignore')
                    return False, f"أخطاء التجميع:\n{error}"

                return False, "فشل التجميع - لا يوجد ملف EX4"

        except subprocess.TimeoutExpired:
            return False, "انتهت المهلة الزمنية للتجميع"
        except Exception as e:
            return False, f"خطأ في التجميع: {e}"

    def create_set_file(self, ea_name: str, config: BacktestConfig) -> Path:
        """
        إنشاء ملف SET للـ Strategy Tester
        """
        set_content = f"""
; Strategy Tester Settings
Symbol={config.symbol}
Period={self._period_to_int(config.period)}
Model={config.model}
Optimization=0
FromDate={config.start_date or self._get_default_start_date()}
ToDate={config.end_date or self._get_default_end_date()}
Report={ea_name}_report
ReplaceReport=1
UseCloud=0
Visual=0
Deposit={config.initial_deposit}
Currency=USD
Leverage={config.leverage}
ExecutionMode=0
"""

        set_file = self.reports_path / f"{ea_name}.set"
        set_file.write_text(set_content, encoding='utf-8')

        return set_file

    def _period_to_int(self, period: str) -> int:
        """تحويل الفترة الزمنية لرقم"""
        periods = {
            'M1': 1, 'M5': 5, 'M15': 15, 'M30': 30,
            'H1': 60, 'H4': 240, 'D1': 1440, 'W1': 10080
        }
        return periods.get(period.upper(), 60)

    def _get_default_start_date(self) -> str:
        """تاريخ بداية افتراضي (قبل سنة)"""
        date = datetime.now() - timedelta(days=365)
        return date.strftime("%Y.%m.%d")

    def _get_default_end_date(self) -> str:
        """تاريخ نهاية افتراضي (اليوم)"""
        return datetime.now().strftime("%Y.%m.%d")

    def run_backtest(self, ea_name: str, config: Optional[BacktestConfig] = None) -> BacktestResult:
        """
        تشغيل Backtest على Strategy Tester
        """
        result = BacktestResult()
        config = config or BacktestConfig()

        if not self.mt4_path:
            result.error = "MT4 غير موجود"
            return result

        # البحث عن ملف EX4
        ex4_file = None

        if self.mt4_data_path:
            experts_path = self.mt4_data_path / "MQL4" / "Experts"
            ex4_file = experts_path / f"{ea_name}.ex4"

        if not ex4_file or not ex4_file.exists():
            # محاولة تجميع MQ4
            mq4_file = self.output_path / f"{ea_name}.mq4"

            if mq4_file.exists():
                success, msg = self.compile_mq4(mq4_file)
                if not success:
                    result.error = msg
                    return result
                ex4_file = Path(msg)
            else:
                result.error = f"ملف {ea_name}.mq4 غير موجود"
                return result

        logger.info(f"🔬 بدء Backtest: {ea_name}")

        # إنشاء ملف الإعدادات
        # set_file = self.create_set_file(ea_name, config)

        # تشغيل MT4 مع Strategy Tester
        try:
            # إنشاء ملف ini للتحكم
            ini_content = self._create_tester_ini(ea_name, config)
            ini_file = self.reports_path / "tester.ini"
            ini_file.write_text(ini_content, encoding='utf-8')

            # تشغيل MT4
            cmd = [
                str(self.mt4_path),
                f"/config:{ini_file}"
            ]

            logger.info("جاري تشغيل Strategy Tester...")

            process = subprocess.Popen(cmd)

            # انتظار الانتهاء (أو timeout)
            timeout = 300  # 5 دقائق
            start_time = time.time()

            report_file = self._get_report_path(ea_name)

            while time.time() - start_time < timeout:
                # التحقق من وجود التقرير
                if report_file.exists():
                    # انتظار اكتمال الكتابة
                    time.sleep(2)
                    break

                time.sleep(5)

            # قراءة النتائج
            if report_file.exists():
                result = self._parse_report(report_file)
                result.success = True
                logger.info(f"✓ اكتمل Backtest: {result.total_trades} صفقة")
            else:
                result.error = "لم يتم إنشاء التقرير - تحقق من MT4"

            # إغلاق MT4
            process.terminate()

        except Exception as e:
            result.error = f"خطأ في Backtest: {e}"
            logger.exception("Backtest error")

        return result

    def _create_tester_ini(self, ea_name: str, config: BacktestConfig) -> str:
        """إنشاء ملف ini للـ Tester"""
        report_name = f"{ea_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        return f"""
[Tester]
Expert={ea_name}
Symbol={config.symbol}
Period={self._period_to_int(config.period)}
Model={config.model}
Optimization=false
FromDate={config.start_date or self._get_default_start_date()}
ToDate={config.end_date or self._get_default_end_date()}
Report={report_name}
ReplaceReport=true
UseLocal=true
Visual=false
Deposit={config.initial_deposit}
Currency=USD
Leverage={config.leverage}
"""

    def _get_report_path(self, ea_name: str) -> Path:
        """مسار ملف التقرير"""
        if self.mt4_data_path:
            # التقارير تُحفظ في مجلد MT4
            return self.mt4_data_path / f"{ea_name}.htm"
        return self.reports_path / f"{ea_name}.htm"

    def _parse_report(self, report_file: Path) -> BacktestResult:
        """
        قراءة وتحليل تقرير Strategy Tester
        """
        result = BacktestResult()

        try:
            content = report_file.read_text(encoding='utf-8', errors='ignore')

            # استخراج الإحصائيات من HTML
            # Total trades
            match = re.search(r'Total Trades.*?(\d+)', content, re.IGNORECASE)
            if match:
                result.total_trades = int(match.group(1))

            # Profit trades
            match = re.search(r'Profit Trades.*?(\d+)', content, re.IGNORECASE)
            if match:
                result.profit_trades = int(match.group(1))

            # Loss trades
            match = re.search(r'Loss Trades.*?(\d+)', content, re.IGNORECASE)
            if match:
                result.loss_trades = int(match.group(1))

            # Gross profit
            match = re.search(r'Gross Profit.*?([\d.]+)', content, re.IGNORECASE)
            if match:
                result.gross_profit = float(match.group(1))

            # Gross loss
            match = re.search(r'Gross Loss.*?([\d.]+)', content, re.IGNORECASE)
            if match:
                result.gross_loss = abs(float(match.group(1)))

            # Net profit
            match = re.search(r'Total Net Profit.*?([-\d.]+)', content, re.IGNORECASE)
            if match:
                result.net_profit = float(match.group(1))

            # Profit factor
            match = re.search(r'Profit Factor.*?([\d.]+)', content, re.IGNORECASE)
            if match:
                result.profit_factor = float(match.group(1))

            # Max drawdown
            match = re.search(r'Maximal Drawdown.*?([\d.]+).*?\(([\d.]+)%\)', content, re.IGNORECASE)
            if match:
                result.max_drawdown = float(match.group(1))
                result.max_drawdown_percent = float(match.group(2))

            # حساب Win Rate
            if result.total_trades > 0:
                result.win_rate = result.profit_trades / result.total_trades

            # Expected payoff
            if result.total_trades > 0:
                result.expected_payoff = result.net_profit / result.total_trades

            # استخراج الصفقات
            result.trades = self._extract_trades(content)

            # حساب تغييرات SL/TP (من الصفقات)
            result.sl_changes, result.tp_changes = self._count_modifications(result.trades)

        except Exception as e:
            logger.error(f"خطأ في قراءة التقرير: {e}")
            result.error = str(e)

        return result

    def _extract_trades(self, html_content: str) -> List[Dict]:
        """استخراج الصفقات من التقرير"""
        trades = []

        # البحث عن جدول الصفقات
        # هذا يعتمد على تنسيق تقرير MT4
        pattern = r'<tr[^>]*>.*?(\d+).*?(buy|sell).*?([\d.]+).*?([\d.]+).*?([\d.]+).*?([-\d.]+).*?</tr>'

        for match in re.finditer(pattern, html_content, re.IGNORECASE | re.DOTALL):
            try:
                trades.append({
                    'ticket': int(match.group(1)),
                    'type': match.group(2).upper(),
                    'lots': float(match.group(3)),
                    'price': float(match.group(4)),
                    'sl': float(match.group(5)) if match.group(5) != '0' else 0,
                    'profit': float(match.group(6))
                })
            except:
                continue

        return trades

    def _count_modifications(self, trades: List[Dict]) -> Tuple[int, int]:
        """حساب عدد تعديلات SL/TP"""
        # في التقرير الأساسي لا نستطيع معرفة التعديلات
        # نحتاج TradeLogger لذلك
        return 0, 0

    def compare_results(self, original: BacktestResult, generated: BacktestResult) -> Dict[str, Any]:
        """
        مقارنة نتائج البوت الأصلي والمُولّد
        """
        comparison = {
            'similarity': 0.0,
            'differences': [],
            'metrics': {}
        }

        if not original.success or not generated.success:
            comparison['error'] = "فشل في أحد الاختبارات"
            return comparison

        # مقارنة عدد الصفقات
        trades_diff = abs(original.total_trades - generated.total_trades)
        trades_similarity = 1 - (trades_diff / max(original.total_trades, generated.total_trades, 1))

        # مقارنة Win Rate
        winrate_diff = abs(original.win_rate - generated.win_rate)
        winrate_similarity = 1 - winrate_diff

        # مقارنة Profit Factor
        pf_diff = abs(original.profit_factor - generated.profit_factor)
        pf_similarity = 1 - min(pf_diff / max(original.profit_factor, generated.profit_factor, 1), 1)

        # مقارنة Net Profit (نسبية)
        if original.net_profit != 0:
            profit_diff = abs(original.net_profit - generated.net_profit) / abs(original.net_profit)
            profit_similarity = 1 - min(profit_diff, 1)
        else:
            profit_similarity = 1 if generated.net_profit == 0 else 0

        # حساب التشابه الإجمالي (weighted)
        comparison['similarity'] = (
            trades_similarity * 0.25 +
            winrate_similarity * 0.25 +
            pf_similarity * 0.25 +
            profit_similarity * 0.25
        )

        comparison['metrics'] = {
            'trades': {
                'original': original.total_trades,
                'generated': generated.total_trades,
                'similarity': round(trades_similarity, 3)
            },
            'win_rate': {
                'original': round(original.win_rate, 3),
                'generated': round(generated.win_rate, 3),
                'similarity': round(winrate_similarity, 3)
            },
            'profit_factor': {
                'original': round(original.profit_factor, 3),
                'generated': round(generated.profit_factor, 3),
                'similarity': round(pf_similarity, 3)
            },
            'net_profit': {
                'original': round(original.net_profit, 2),
                'generated': round(generated.net_profit, 2),
                'similarity': round(profit_similarity, 3)
            }
        }

        # تحديد الفروقات الكبيرة
        if trades_similarity < 0.8:
            comparison['differences'].append(f"عدد الصفقات مختلف كثيراً ({original.total_trades} vs {generated.total_trades})")

        if winrate_similarity < 0.9:
            comparison['differences'].append(f"Win Rate مختلف ({original.win_rate:.1%} vs {generated.win_rate:.1%})")

        if pf_similarity < 0.8:
            comparison['differences'].append(f"Profit Factor مختلف ({original.profit_factor:.2f} vs {generated.profit_factor:.2f})")

        return comparison


class BacktestManager:
    """
    مدير الـ Backtest - يربط بين الوكيل والـ Strategy Tester
    """

    def __init__(self):
        self.backtester = MT4Backtester()
        self.original_result: Optional[BacktestResult] = None
        self.generated_results: List[BacktestResult] = []

    def set_original_baseline(self, result: BacktestResult):
        """تعيين نتائج البوت الأصلي كمرجع"""
        self.original_result = result
        logger.info(f"✓ تم تعيين المرجع: {result.total_trades} صفقة")

    def test_generated_code(self, ea_name: str, config: Optional[BacktestConfig] = None) -> Tuple[BacktestResult, Dict]:
        """
        اختبار الكود المُولّد ومقارنته بالأصلي
        """
        # تشغيل Backtest
        result = self.backtester.run_backtest(ea_name, config)
        self.generated_results.append(result)

        # المقارنة
        comparison = {}
        if self.original_result:
            comparison = self.backtester.compare_results(self.original_result, result)

        return result, comparison

    def get_best_result(self) -> Tuple[Optional[BacktestResult], float]:
        """الحصول على أفضل نتيجة"""
        if not self.generated_results or not self.original_result:
            return None, 0.0

        best_result = None
        best_similarity = 0.0

        for result in self.generated_results:
            comparison = self.backtester.compare_results(self.original_result, result)
            if comparison['similarity'] > best_similarity:
                best_similarity = comparison['similarity']
                best_result = result

        return best_result, best_similarity


# ============================================
# Helper Functions
# ============================================

def quick_backtest(mq4_file: str, symbol: str = "EURUSD", period: str = "H1") -> BacktestResult:
    """
    دالة سريعة لتشغيل Backtest
    """
    backtester = MT4Backtester()

    mq4_path = Path(mq4_file)

    if not mq4_path.exists():
        return BacktestResult(error="الملف غير موجود")

    # تجميع
    success, msg = backtester.compile_mq4(mq4_path)
    if not success:
        return BacktestResult(error=msg)

    # تشغيل
    ea_name = mq4_path.stem
    config = BacktestConfig(symbol=symbol, period=period)

    return backtester.run_backtest(ea_name, config)


# ============================================
# Main
# ============================================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("  🔬 MT4 Strategy Tester Integration")
    print("="*60)

    backtester = MT4Backtester()

    print(f"\n  MT4 Path: {backtester.mt4_path or 'غير موجود'}")
    print(f"  Data Path: {backtester.mt4_data_path or 'غير موجود'}")

    # اختبار
    if backtester.mt4_path:
        print("\n  ✓ MT4 جاهز للـ Backtest")

        # البحث عن آخر ملف MQ4
        output_path = backtester.output_path
        mq4_files = list(output_path.glob("*.mq4"))

        if mq4_files:
            latest = max(mq4_files, key=lambda x: x.stat().st_mtime)
            print(f"  📁 آخر ملف: {latest.name}")

            # سؤال المستخدم
            run = input("\n  هل تريد تشغيل Backtest؟ (y/n): ")

            if run.lower() == 'y':
                print("\n  جاري التشغيل...")
                result = quick_backtest(str(latest))

                if result.success:
                    print(f"\n  ✅ النتائج:")
                    print(f"     الصفقات: {result.total_trades}")
                    print(f"     الربح: ${result.net_profit:.2f}")
                    print(f"     Win Rate: {result.win_rate:.1%}")
                    print(f"     Profit Factor: {result.profit_factor:.2f}")
                else:
                    print(f"\n  ❌ خطأ: {result.error}")
        else:
            print("  ⚠️ لا توجد ملفات MQ4 في output/")
    else:
        print("\n  ⚠️ يرجى تثبيت MT4 أو تعيين MT4_PATH في .env")

    print("\n" + "="*60)
