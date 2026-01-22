"""
MT4 Controller - التحكم الآلي بـ MetaTrader 4
يشغل Strategy Tester ويتحكم بالمنصة
"""

import asyncio
import ctypes
import os
import time
import subprocess
from ctypes import wintypes
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple, List
from dataclasses import dataclass

import pyautogui
from PIL import Image
from loguru import logger

# Windows API
user32 = ctypes.windll.user32

# تعطيل fail-safe لـ pyautogui
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.1


@dataclass
class MT4Paths:
    """مسارات MT4"""
    terminal_exe: str
    data_folder: str
    experts_folder: str
    history_folder: str
    tester_folder: str


class MT4Controller:
    """
    يتحكم بـ MetaTrader 4 برمجياً
    - يفتح/يغلق MT4
    - يشغل Strategy Tester
    - يحمّل EA
    - يشغل Backtest
    - يقرأ النتائج
    """

    # مواقع العناصر في MT4 (تقريبية - قد تحتاج تعديل)
    MENU_VIEW = (50, 50)
    MENU_STRATEGY_TESTER = (50, 200)
    TESTER_EA_DROPDOWN = (200, 100)
    TESTER_START_BUTTON = (150, 400)
    TESTER_SETTINGS_TAB = (300, 50)

    def __init__(self, mt4_path: Optional[str] = None):
        self.mt4_path = mt4_path
        self.paths: Optional[MT4Paths] = None
        self._hwnd: Optional[int] = None
        self._window_rect: Optional[Tuple[int, int, int, int]] = None

        # البحث عن MT4 تلقائياً
        if not self.mt4_path:
            self.mt4_path = self._find_mt4()

        if self.mt4_path:
            self._setup_paths()

    def _find_mt4(self) -> Optional[str]:
        """البحث عن MT4 تلقائياً"""
        common_paths = [
            r"C:\Program Files\MetaTrader 4\terminal.exe",
            r"C:\Program Files (x86)\MetaTrader 4\terminal.exe",
            r"C:\MT4\terminal.exe",
            os.path.expanduser(r"~\AppData\Roaming\MetaQuotes\Terminal\*\terminal.exe"),
        ]

        for path in common_paths:
            if '*' in path:
                # glob pattern
                import glob
                matches = glob.glob(path)
                if matches:
                    return matches[0]
            elif os.path.exists(path):
                return path

        logger.warning("لم يتم العثور على MT4 تلقائياً")
        return None

    def _setup_paths(self):
        """إعداد مسارات MT4"""
        if not self.mt4_path:
            return

        terminal_dir = os.path.dirname(self.mt4_path)

        # البحث عن data folder
        appdata = os.path.expanduser(r"~\AppData\Roaming\MetaQuotes\Terminal")
        data_folders = []

        if os.path.exists(appdata):
            for folder in os.listdir(appdata):
                folder_path = os.path.join(appdata, folder)
                if os.path.isdir(folder_path):
                    data_folders.append(folder_path)

        # استخدام أول مجلد أو المجلد الرئيسي
        data_folder = data_folders[0] if data_folders else terminal_dir

        self.paths = MT4Paths(
            terminal_exe=self.mt4_path,
            data_folder=data_folder,
            experts_folder=os.path.join(data_folder, "MQL4", "Experts"),
            history_folder=os.path.join(data_folder, "history"),
            tester_folder=os.path.join(data_folder, "tester")
        )

        logger.info(f"MT4 Path: {self.mt4_path}")
        logger.info(f"Data Folder: {data_folder}")

    def find_window(self) -> bool:
        """البحث عن نافذة MT4"""
        def callback(hwnd, windows):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buffer, length + 1)
                    if "MetaTrader" in buffer.value or "MT4" in buffer.value:
                        windows.append((hwnd, buffer.value))
            return True

        windows = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(callback), 0)

        if windows:
            self._hwnd = windows[0][0]
            rect = wintypes.RECT()
            user32.GetWindowRect(self._hwnd, ctypes.byref(rect))
            self._window_rect = (rect.left, rect.top, rect.right, rect.bottom)
            logger.info(f"✓ وجدت نافذة MT4: {windows[0][1]}")
            return True

        return False

    def launch_mt4(self) -> bool:
        """تشغيل MT4"""
        if not self.mt4_path or not os.path.exists(self.mt4_path):
            logger.error("مسار MT4 غير صحيح")
            return False

        logger.info("🚀 تشغيل MT4...")
        subprocess.Popen([self.mt4_path])

        # انتظار فتح النافذة
        for _ in range(30):
            time.sleep(1)
            if self.find_window():
                logger.info("✓ MT4 جاهز")
                return True

        logger.error("فشل في تشغيل MT4")
        return False

    def bring_to_front(self):
        """جلب MT4 للمقدمة"""
        if self._hwnd:
            user32.SetForegroundWindow(self._hwnd)
            time.sleep(0.3)

    def click(self, x: int, y: int, relative: bool = True):
        """نقر على موقع معين"""
        if relative and self._window_rect:
            x += self._window_rect[0]
            y += self._window_rect[1]

        pyautogui.click(x, y)
        time.sleep(0.2)

    def type_text(self, text: str):
        """كتابة نص"""
        pyautogui.typewrite(text, interval=0.05)

    def press_key(self, key: str):
        """ضغط مفتاح"""
        pyautogui.press(key)
        time.sleep(0.1)

    def hotkey(self, *keys):
        """ضغط اختصار"""
        pyautogui.hotkey(*keys)
        time.sleep(0.2)

    async def open_strategy_tester(self) -> bool:
        """فتح Strategy Tester"""
        logger.info("📊 فتح Strategy Tester...")

        self.bring_to_front()
        time.sleep(0.5)

        # Ctrl+R لفتح Strategy Tester
        self.hotkey('ctrl', 'r')
        time.sleep(1)

        logger.info("✓ Strategy Tester مفتوح")
        return True

    async def configure_tester(
            self,
            ea_name: str,
            symbol: str = "EURUSD",
            timeframe: str = "M15",
            start_date: Optional[datetime] = None,
            end_date: Optional[datetime] = None,
            visual_mode: bool = True
    ):
        """
        إعداد Strategy Tester
        """
        logger.info(f"⚙️ إعداد الاختبار: {ea_name} على {symbol}")

        # هذا الجزء يحتاج تعديل حسب إصدار MT4
        # لأن مواقع العناصر تختلف

        # الطريقة البديلة: استخدام ملف set
        await self._create_tester_config(
            ea_name=ea_name,
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date or datetime.now() - timedelta(days=90),
            end_date=end_date or datetime.now(),
            visual_mode=visual_mode
        )

    async def _create_tester_config(
            self,
            ea_name: str,
            symbol: str,
            timeframe: str,
            start_date: datetime,
            end_date: datetime,
            visual_mode: bool
    ):
        """إنشاء ملف إعدادات الاختبار"""
        if not self.paths:
            return

        # تحويل timeframe لرقم MT4
        tf_map = {
            'M1': 1, 'M5': 5, 'M15': 15, 'M30': 30,
            'H1': 60, 'H4': 240, 'D1': 1440
        }
        tf_num = tf_map.get(timeframe, 15)

        # إنشاء ملف الإعدادات
        config_content = f"""
[Tester]
Expert={ea_name}
Symbol={symbol}
Period={tf_num}
Model=0
UseDate=1
FromDate={start_date.strftime('%Y.%m.%d')}
ToDate={end_date.strftime('%Y.%m.%d')}
Optimization=0
Visual={1 if visual_mode else 0}
"""

        config_path = os.path.join(self.paths.tester_folder, "default.set")
        os.makedirs(os.path.dirname(config_path), exist_ok=True)

        with open(config_path, 'w') as f:
            f.write(config_content)

        logger.info(f"✓ تم إنشاء إعدادات الاختبار")

    async def start_backtest(self) -> bool:
        """بدء Backtest"""
        logger.info("▶️ بدء Backtest...")

        self.bring_to_front()
        time.sleep(0.3)

        # F9 لبدء الاختبار في بعض الإصدارات
        # أو نضغط على زر Start
        self.press_key('f9')

        logger.info("✓ تم بدء الاختبار")
        return True

    async def wait_for_backtest_complete(self, timeout: int = 300) -> bool:
        """انتظار انتهاء Backtest"""
        logger.info("⏳ انتظار انتهاء الاختبار...")

        start_time = time.time()

        while time.time() - start_time < timeout:
            # التحقق من حالة الاختبار
            # يمكن مراقبة الشاشة أو قراءة ملف النتائج

            # مؤقتاً: انتظار ثابت
            await asyncio.sleep(5)

            # التحقق من وجود ملف النتائج
            if self.paths:
                report_path = os.path.join(self.paths.tester_folder, "report.htm")
                if os.path.exists(report_path):
                    # التحقق من تحديث الملف
                    mtime = os.path.getmtime(report_path)
                    if time.time() - mtime < 10:
                        logger.info("✓ انتهى الاختبار")
                        return True

        logger.warning("⚠️ انتهى الوقت")
        return False

    async def get_backtest_results(self) -> Optional[dict]:
        """قراءة نتائج Backtest"""
        if not self.paths:
            return None

        report_path = os.path.join(self.paths.tester_folder, "report.htm")

        if not os.path.exists(report_path):
            logger.warning("ملف النتائج غير موجود")
            return None

        try:
            with open(report_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            # تحليل HTML بسيط
            results = {
                'total_trades': 0,
                'profit': 0.0,
                'profit_factor': 0.0,
                'drawdown': 0.0,
                'win_rate': 0.0
            }

            # استخراج البيانات (يحتاج تحسين)
            import re

            # Total trades
            match = re.search(r'Total trades.*?(\d+)', content)
            if match:
                results['total_trades'] = int(match.group(1))

            # Profit
            match = re.search(r'Total net profit.*?([\d.-]+)', content)
            if match:
                results['profit'] = float(match.group(1))

            # Profit factor
            match = re.search(r'Profit factor.*?([\d.]+)', content)
            if match:
                results['profit_factor'] = float(match.group(1))

            logger.info(f"📊 نتائج Backtest: {results}")
            return results

        except Exception as e:
            logger.error(f"خطأ في قراءة النتائج: {e}")
            return None

    def copy_ea_to_mt4(self, source_path: str) -> bool:
        """نسخ EA لمجلد MT4"""
        if not self.paths:
            return False

        try:
            import shutil
            dest_path = os.path.join(
                self.paths.experts_folder,
                os.path.basename(source_path)
            )

            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            shutil.copy2(source_path, dest_path)

            logger.info(f"✓ تم نسخ EA إلى: {dest_path}")
            return True

        except Exception as e:
            logger.error(f"خطأ في نسخ EA: {e}")
            return False

    async def compile_ea(self, mq4_path: str) -> bool:
        """ترجمة ملف MQ4"""
        if not self.paths:
            return False

        # البحث عن metaeditor.exe
        terminal_dir = os.path.dirname(self.mt4_path)
        metaeditor = os.path.join(terminal_dir, "metaeditor.exe")

        if not os.path.exists(metaeditor):
            logger.warning("MetaEditor غير موجود")
            return False

        try:
            # ترجمة الملف
            result = subprocess.run(
                [metaeditor, "/compile", mq4_path],
                capture_output=True,
                timeout=60
            )

            # التحقق من وجود ملف ex4
            ex4_path = mq4_path.replace('.mq4', '.ex4')
            if os.path.exists(ex4_path):
                logger.info(f"✓ تم الترجمة: {ex4_path}")
                return True
            else:
                logger.error("فشل في الترجمة")
                return False

        except Exception as e:
            logger.error(f"خطأ في الترجمة: {e}")
            return False


if __name__ == "__main__":
    # اختبار
    import asyncio

    async def test():
        controller = MT4Controller()

        if controller.find_window():
            print("✓ MT4 موجود")
            await controller.open_strategy_tester()
        else:
            print("✗ MT4 غير موجود")
            if controller.launch_mt4():
                await controller.open_strategy_tester()

    asyncio.run(test())
