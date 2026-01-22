"""
Screen Capture Module
يلتقط شاشة MT4 بشكل مستمر
"""

import asyncio
import base64
import io
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable, Tuple
from dataclasses import dataclass

import mss
import mss.tools
from PIL import Image
from loguru import logger

from .mt4_window import MT4Window, WindowInfo


@dataclass
class CapturedFrame:
    """إطار ملتقط"""
    image: Image.Image
    timestamp: datetime
    region: Tuple[int, int, int, int]
    base64_data: Optional[str] = None

    def to_base64(self) -> str:
        """يحول الصورة إلى base64"""
        if self.base64_data is None:
            buffer = io.BytesIO()
            self.image.save(buffer, format='PNG')
            self.base64_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
        return self.base64_data

    def save(self, path: str) -> str:
        """يحفظ الصورة"""
        self.image.save(path)
        return path


class ScreenCapture:
    """
    يلتقط شاشة MT4 بشكل مستمر ويرسلها للتحليل
    """

    def __init__(
            self,
            window_title: str = "MetaTrader 4",
            interval: float = 1.0,
            save_path: Optional[str] = None,
            quality: int = 95
    ):
        self.mt4_window = MT4Window(window_title)
        self.interval = interval
        self.save_path = Path(save_path) if save_path else None
        self.quality = quality

        self._running = False
        self._on_capture_callbacks: list[Callable] = []
        self._frame_count = 0

        # إنشاء مجلد الحفظ
        if self.save_path:
            self.save_path.mkdir(parents=True, exist_ok=True)

    def on_capture(self, callback: Callable[[CapturedFrame], None]):
        """
        يضيف callback يُستدعى عند كل التقاط
        """
        self._on_capture_callbacks.append(callback)

    def capture_once(self, region: Optional[Tuple[int, int, int, int]] = None) -> Optional[CapturedFrame]:
        """
        يلتقط صورة واحدة
        """
        # البحث عن النافذة إذا لم تكن موجودة
        if not self.mt4_window.window:
            if not self.mt4_window.find_window():
                logger.error("❌ لم أجد نافذة MT4")
                return None

        # تحديد المنطقة
        if region is None:
            region = self.mt4_window.get_region()

        if not region:
            logger.error("❌ لا توجد منطقة للالتقاط")
            return None

        # الالتقاط
        with mss.mss() as sct:
            monitor = {
                "left": region[0],
                "top": region[1],
                "width": region[2],
                "height": region[3]
            }

            screenshot = sct.grab(monitor)
            image = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")

        # إنشاء الإطار
        frame = CapturedFrame(
            image=image,
            timestamp=datetime.now(),
            region=region
        )

        self._frame_count += 1

        # حفظ الصورة إذا مطلوب
        if self.save_path:
            filename = f"frame_{self._frame_count:06d}_{frame.timestamp.strftime('%H%M%S')}.png"
            frame.save(str(self.save_path / filename))

        return frame

    def capture_terminal(self) -> Optional[CapturedFrame]:
        """
        يلتقط منطقة Terminal فقط (حيث الصفقات)
        """
        region = self.mt4_window.get_trade_terminal_region()
        return self.capture_once(region)

    def capture_chart(self) -> Optional[CapturedFrame]:
        """
        يلتقط منطقة الشارت فقط
        """
        region = self.mt4_window.get_chart_region()
        return self.capture_once(region)

    async def start_continuous_capture(self):
        """
        يبدأ الالتقاط المستمر
        """
        logger.info(f"🎬 بدء الالتقاط المستمر (كل {self.interval} ثانية)")
        self._running = True

        while self._running:
            try:
                # التقاط الشاشة الكاملة
                frame = self.capture_once()

                if frame:
                    # استدعاء الـ callbacks
                    for callback in self._on_capture_callbacks:
                        try:
                            if asyncio.iscoroutinefunction(callback):
                                await callback(frame)
                            else:
                                callback(frame)
                        except Exception as e:
                            logger.error(f"خطأ في callback: {e}")

                # الانتظار
                await asyncio.sleep(self.interval)

            except Exception as e:
                logger.error(f"❌ خطأ في الالتقاط: {e}")
                await asyncio.sleep(1)

    def stop(self):
        """
        يوقف الالتقاط
        """
        self._running = False
        logger.info("⏹️ تم إيقاف الالتقاط")

    def get_frame_count(self) -> int:
        """
        يرجع عدد الإطارات الملتقطة
        """
        return self._frame_count


class SmartCapture(ScreenCapture):
    """
    التقاط ذكي - يلتقط فقط عند حدوث تغيير
    يوفر موارد ويركز على اللحظات المهمة
    """

    def __init__(self, *args, change_threshold: float = 0.01, **kwargs):
        super().__init__(*args, **kwargs)
        self.change_threshold = change_threshold
        self._last_frame: Optional[CapturedFrame] = None

    def _calculate_difference(self, frame1: CapturedFrame, frame2: CapturedFrame) -> float:
        """
        يحسب نسبة الاختلاف بين إطارين
        """
        import numpy as np

        arr1 = np.array(frame1.image)
        arr2 = np.array(frame2.image)

        if arr1.shape != arr2.shape:
            return 1.0  # مختلفين تماماً

        diff = np.abs(arr1.astype(float) - arr2.astype(float))
        return np.mean(diff) / 255.0

    async def start_continuous_capture(self):
        """
        يبدأ الالتقاط الذكي - فقط عند التغيير
        """
        logger.info(f"🧠 بدء الالتقاط الذكي (حد التغيير: {self.change_threshold * 100}%)")
        self._running = True

        while self._running:
            try:
                frame = self.capture_once()

                if frame:
                    # مقارنة مع الإطار السابق
                    should_process = True

                    if self._last_frame:
                        diff = self._calculate_difference(self._last_frame, frame)
                        should_process = diff > self.change_threshold

                        if should_process:
                            logger.debug(f"📸 تم اكتشاف تغيير ({diff * 100:.2f}%)")

                    if should_process:
                        self._last_frame = frame

                        for callback in self._on_capture_callbacks:
                            try:
                                if asyncio.iscoroutinefunction(callback):
                                    await callback(frame)
                                else:
                                    callback(frame)
                            except Exception as e:
                                logger.error(f"خطأ في callback: {e}")

                await asyncio.sleep(self.interval)

            except Exception as e:
                logger.error(f"❌ خطأ: {e}")
                await asyncio.sleep(1)


if __name__ == "__main__":
    # اختبار
    import sys

    logger.remove()
    logger.add(sys.stderr, level="DEBUG")

    async def test():
        capture = ScreenCapture(
            save_path="./test_captures",
            interval=2
        )

        # التقاط صورة واحدة
        frame = capture.capture_once()
        if frame:
            print(f"✅ تم الالتقاط: {frame.timestamp}")
            print(f"   الحجم: {frame.image.size}")
            frame.save("test_capture.png")
            print("   تم الحفظ: test_capture.png")

    asyncio.run(test())
