"""平台 fixture、类别与等级标记解析、失败证据留存、JUnit 属性写入。"""

import json
import pathlib
import subprocess
import sys

import pytest

from utils.driver_factory import create_airtest_device, create_driver

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PLATFORMS = ("android", "ios", "windows", "linux")
CATEGORIES = ("smoke", "functional", "stability", "performance")
LEVELS = ("level0", "level1", "level2")


def _only(node, names, what):
    found = [name for name in names if node.get_closest_marker(name)]
    if len(found) != 1:
        pytest.fail(f"{node.nodeid} 需要且只能有一个{what} marker，当前 {found or '无'}")
    return found[0]


def platform_of(node):
    return _only(node, PLATFORMS, "平台")


def category_of(node):
    return _only(node, CATEGORIES, "类别")


def level_of(node):
    return _only(node, LEVELS, "等级")


@pytest.fixture()
def platform(request):
    return platform_of(request.node)


@pytest.fixture()
def driver(platform):
    if platform == "android":
        from platforms.android import device as android_device

        if not android_device.unlock():
            pytest.skip("设备处于锁屏且未配置 PIN：设置 APPIUM_ANDROID_PIN 或 devices.yaml 的 lockscreenPin")
    drv = create_driver(platform)
    try:
        yield drv
    finally:
        drv.quit()


@pytest.fixture(autouse=True)
def _android_baseline(platform):
    """Android 用例前后统一回到基线：桌面、清业务数据、关蓝牙并清配对、关 WLAN 并清测试网络。"""
    if platform != "android":
        yield
        return
    from platforms.android import business

    business.reset_baseline()
    yield
    business.reset_baseline()


@pytest.fixture()
def airtest_device(platform):
    pytest.importorskip("airtest", reason="未安装 airtest，跳过图像识别用例")
    try:
        return create_airtest_device(platform)
    except Exception as exc:  # 设备不可用属于环境问题，直接跳过并写明原因
        pytest.skip(f"{platform} 的 Airtest 设备不可用：{exc}")


def _android_state():
    """设备级用例没有 Appium 会话，用 adb 抓关键状态作为失败证据。"""
    from platforms.android.device import adb

    parts = []
    for args in (
        ("shell", "settings", "get", "global", "bluetooth_on"),
        ("shell", "settings", "get", "global", "wifi_on"),
        ("shell", "cmd", "wifi", "status"),
        ("shell", "dumpsys", "window"),
    ):
        try:
            output = adb(*args)
        except Exception as exc:
            output = f"抓取失败：{exc}"
        if args[-1] == "window":
            output = "\n".join(line for line in output.splitlines() if "mCurrentFocus" in line)
        parts.append(f"$ adb {' '.join(args)}\n{output.strip()}\n")
    return "\n".join(parts)


def _save_evidence(item, platform, name):
    """失败时落截图、控件树、设备状态，返回已落盘的相对路径列表。"""
    out_dir = REPORTS / platform
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = []

    driver = item.funcargs.get("driver")
    if driver is not None:
        try:
            shot = out_dir / f"{name}.png"
            driver.save_screenshot(str(shot))
            saved.append(shot)
        except Exception:  # 抓取失败不能覆盖原始断言错误
            pass
        try:
            source = out_dir / f"{name}_page_source.xml"
            source.write_text(driver.page_source, encoding="utf-8")
            saved.append(source)
        except Exception:
            pass

    device = item.funcargs.get("airtest_device")
    if device is not None:
        try:
            shot = out_dir / f"{name}.png"
            device.snapshot(str(shot))
            saved.append(shot)
        except Exception:
            pass

    if platform == "android":
        try:
            state = out_dir / f"{name}_device_state.txt"
            state.write_text(_android_state(), encoding="utf-8")
            saved.append(state)
        except Exception:
            pass

    return [str(path.relative_to(ROOT)) for path in saved]


def _reason(text):
    """从 pytest 的 longrepr 里取最有用的一行：优先断言消息，其次异常行，最后末行。"""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in reversed(lines):
        if line.startswith("E ") and "AssertionError" in line:
            return line[2:].strip()
    for line in reversed(lines):
        if line.startswith("E "):
            return line[2:].strip()
    return lines[-1] if lines else "未记录原因"


_RESULTS = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "teardown":
        return
    if report.when == "setup" and not report.failed:
        return  # 正常 setup 不单独记一条，等 call 结果
    try:
        meta = {
            "platform": platform_of(item),
            "category": category_of(item),
            "level": level_of(item),
        }
    except BaseException:  # 标记不合法已由 fixture 报错，这里不再重复失败
        return

    evidence = []
    if report.failed:
        evidence = _save_evidence(item, meta["platform"], item.name)
    status = "passed" if report.passed else "skipped" if report.skipped else "failed"
    detail = (report.longreprtext or "").strip()
    _RESULTS.append(
        {
            **meta,
            "name": item.nodeid,
            "status": status,
            "reason": _reason(detail),
            "message": detail,
            "evidence": evidence,
        }
    )


BUILD_REPORT = ROOT / ".trae" / "skills" / "appium-test" / "scripts" / "build_report.py"


@pytest.fixture(scope="session", autouse=True)
def _dump_results():
    """整轮结束后落结构化结果并自动重建报告，避免报告停留在上一轮结果。"""
    yield
    if not _RESULTS:
        return
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "results.json").write_text(
        json.dumps(_RESULTS, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if BUILD_REPORT.exists():
        subprocess.run(
            [sys.executable, str(BUILD_REPORT), "--reports", str(REPORTS)],
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
