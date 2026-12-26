"""Android 性能 0 级：核心路径耗时（应用冷启动、亮屏），阈值可用环境变量覆盖。"""

import os
import time

import pytest

from platforms.android import device

pytestmark = [pytest.mark.android, pytest.mark.performance, pytest.mark.level0]

MAX_COLD_START_MS = int(os.environ.get("APPIUM_MAX_COLD_START_MS", "5000"))
MAX_WAKE_MS = int(os.environ.get("APPIUM_MAX_WAKE_MS", "2000"))


def test_android_cold_start_time():
    package, activity = device.app_component()
    elapsed = device.launch_app(package, activity, cold=True)
    assert elapsed <= MAX_COLD_START_MS, f"{package} 冷启动 {elapsed}ms，超过阈值 {MAX_COLD_START_MS}ms"


def test_android_screen_wake_time():
    device.screen_off()
    start = time.perf_counter()
    device.screen_on()
    elapsed = (time.perf_counter() - start) * 1000
    assert elapsed <= MAX_WAKE_MS, f"亮屏耗时 {elapsed:.0f}ms，超过阈值 {MAX_WAKE_MS}ms"
