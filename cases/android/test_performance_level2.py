"""Android 性能 2 级：重复测量平均耗时与抖动，检查耗时是否稳定。"""

import os

import pytest

from cases import perf
from platforms.android import device

pytestmark = [pytest.mark.android, pytest.mark.performance, pytest.mark.level2]

ROUNDS = int(os.environ.get("APPIUM_PERF_ROUNDS", "3"))
MAX_COLD_START_MS = int(os.environ.get("APPIUM_MAX_COLD_START_MS", "5000"))
MAX_WAKE_MS = int(os.environ.get("APPIUM_MAX_WAKE_MS", "2000"))
MAX_JITTER = float(os.environ.get("APPIUM_PERF_JITTER", "0.5"))


def test_android_cold_start_stability():
    package, activity = device.app_component()
    values = perf.measure(lambda: device.launch_app(package, activity, cold=True), ROUNDS)
    mean = perf.average(values)
    ratio = perf.jitter_ratio(values)
    assert mean <= MAX_COLD_START_MS, f"{package} 冷启动平均 {mean:.0f}ms，超过阈值 {MAX_COLD_START_MS}ms"
    assert ratio <= MAX_JITTER, f"冷启动抖动 {ratio:.0%} 超过 {MAX_JITTER:.0%}，各次耗时 {[round(v) for v in values]}"


def test_android_screen_wake_stability():
    def wake():
        device.screen_off()
        device.screen_on()

    values = perf.measure(wake, ROUNDS)
    mean = perf.average(values)
    ratio = perf.jitter_ratio(values)
    assert mean <= MAX_WAKE_MS, f"亮灭屏平均 {mean:.0f}ms，超过阈值 {MAX_WAKE_MS}ms"
    assert ratio <= MAX_JITTER, f"亮灭屏抖动 {ratio:.0%} 超过 {MAX_JITTER:.0%}，各次耗时 {[round(v) for v in values]}"
