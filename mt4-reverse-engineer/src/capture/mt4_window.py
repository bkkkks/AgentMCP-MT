"""
MT4 Window Finder and Manager
يبحث عن نافذة MetaTrader 4 ويديرها
"""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from typing import Optional, List, Tuple
from loguru import logger

# Windows API
user32 = ctypes.windll.user32
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]


@dataclass
class WindowInfo:
    """معلومات النافذة"""
    hwnd: int
    title: str
    x: int
    y: int
    width: int
    height: int


class MT4Window:
    """
    يبحث عن نافذة MT4 ويدير التفاعل معها
    """

    def __init__(self, window_title: str = "MetaTrader 4"):
        self.search_title = window_title
        self.window: Optional[WindowInfo] = None
        self._hwnd: Optional[int] = None

    def find_window(self) -> Optional[WindowInfo]:
        """
        يبحث عن نافذة MT4
        """
        windows = self._enumerate_windows()

        for hwnd, title in windows:
            if self.search_title.lower() in title.lower():
                rect = self._get_window_rect(hwnd)
                if rect:
                    self.window = WindowInfo(
                        hwnd=hwnd,
                        title=title,
                        x=rect[0],
                        y=rect[1],
                        width=rect[2] - rect[0],
                        height=rect[3] - rect[1]
                    )
                    self._hwnd = hwnd
                    logger.info(f"✅ وجدت نافذة MT4: {title}")
                    logger.info(f"   الموقع: ({self.window.x}, {self.window.y})")
                    logger.info(f"   الحجم: {self.window.width}x{self.window.height}")
                    return self.window

        logger.warning(f"❌ لم أجد نافذة تحتوي على: {self.search_title}")
        return None

    def _enumerate_windows(self) -> List[Tuple[int, str]]:
        """
        يعدد جميع النوافذ المفتوحة
        """
        windows = []

        def callback(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buffer, length + 1)
                    windows.append((hwnd, buffer.value))
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(callback), 0)

        return windows

    def _get_window_rect(self, hwnd: int) -> Optional[Tuple[int, int, int, int]]:
        """
        يحصل على موقع وحجم النافذة
        """
        rect = wintypes.RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return (rect.left, rect.top, rect.right, rect.bottom)
        return None

    def get_region(self) -> Optional[Tuple[int, int, int, int]]:
        """
        يرجع منطقة النافذة للالتقاط
        """
        if self.window:
            return (
                self.window.x,
                self.window.y,
                self.window.width,
                self.window.height
            )
        return None

    def bring_to_front(self) -> bool:
        """
        يجلب النافذة للمقدمة
        """
        if self._hwnd:
            user32.SetForegroundWindow(self._hwnd)
            return True
        return False

    def refresh(self) -> Optional[WindowInfo]:
        """
        يحدث معلومات النافذة
        """
        if self._hwnd:
            rect = self._get_window_rect(self._hwnd)
            if rect:
                self.window.x = rect[0]
                self.window.y = rect[1]
                self.window.width = rect[2] - rect[0]
                self.window.height = rect[3] - rect[1]
                return self.window
        return self.find_window()

    def get_trade_terminal_region(self) -> Optional[Tuple[int, int, int, int]]:
        """
        يحدد منطقة Terminal (أسفل الشاشة) حيث تظهر الصفقات
        عادة تكون في الـ 30% السفلية من النافذة
        """
        if self.window:
            terminal_height = int(self.window.height * 0.3)
            return (
                self.window.x,
                self.window.y + self.window.height - terminal_height,
                self.window.width,
                terminal_height
            )
        return None

    def get_chart_region(self) -> Optional[Tuple[int, int, int, int]]:
        """
        يحدد منطقة الشارت
        عادة تكون في الـ 70% العلوية من النافذة
        """
        if self.window:
            chart_height = int(self.window.height * 0.7)
            return (
                self.window.x,
                self.window.y,
                self.window.width,
                chart_height
            )
        return None


if __name__ == "__main__":
    # اختبار
    from loguru import logger
    import sys

    logger.remove()
    logger.add(sys.stderr, level="DEBUG")

    mt4 = MT4Window()
    window = mt4.find_window()

    if window:
        print(f"\n📊 معلومات النافذة:")
        print(f"   العنوان: {window.title}")
        print(f"   الموقع: ({window.x}, {window.y})")
        print(f"   الحجم: {window.width}x{window.height}")

        terminal_region = mt4.get_trade_terminal_region()
        print(f"\n📋 منطقة Terminal: {terminal_region}")

        chart_region = mt4.get_chart_region()
        print(f"📈 منطقة Chart: {chart_region}")
