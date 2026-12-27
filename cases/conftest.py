"""平台 fixture、类别与等级标记解析、失败证据留存、JUnit 属性写入。"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

from utils.driver_factory import (
    create_airtest_device,
    create_driver,
    current_serial,
    online_serials,
    set_current_serial,
    use_device,
    vendor_of,
)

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


def pytest_generate_tests(metafunc):
    """按当前在线设备把每条用例展开成多份：配置 3 台、只识别到 2 台时就只跑这 2 台。

    multi_device 用例（如双机互传）自身要同时操作多台设备，不按 SN 展开，只执行一次。
    """
    if "serial" not in metafunc.fixturenames:
        return
    if metafunc.definition.get_closest_marker("multi_device"):
        return
    if "share_pair" in metafunc.fixturenames:
        return  # 双机互传用例一轮只跑一次，发送/接收设备由 share_pair fixture 按厂商分配
    platform = platform_of(metafunc.definition)
    serials = online_serials(platform)
    if not serials:
        # 没有在线设备时退回配置第一台，让 preflight 给出明确的缺设备错误
        serials = [current_serial(platform)]
    metafunc.parametrize("serial", serials)


@pytest.fixture()
def serial(request, platform):
    param = getattr(request, "param", None)
    if param:
        return param
    # 未按设备参数化的用例（如双机互传）绑定到第一台在线设备，保证基线复位落在真实设备上
    online = online_serials(platform)
    return online[0] if online else current_serial(platform)


@pytest.fixture(autouse=True)
def _device_context(platform, serial):
    """把当前用例绑定到具体设备 SN，device.py / ui.py 读取的都是这台设备。"""
    set_current_serial(platform, serial)
    yield


def pytest_collection_modifyitems(items):
    """配合 pytest-xdist：同一台设备的用例分到同一 worker，多设备并行互不干扰。"""
    for item in items:
        callspec = getattr(item, "callspec", None)
        if callspec and callspec.params.get("serial"):
            item.add_marker(pytest.mark.xdist_group(str(callspec.params["serial"])))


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
def _android_baseline(request, platform):
    """Android 用例前后统一回到基线：回桌面、清业务数据、关蓝牙并清配对、关 WLAN 并清测试网络。

    multi_device 用例同时操作多台设备，基线复位由用例按 SN 逐台调用 device.reset_baseline()。
    """
    if platform != "android" or request.node.get_closest_marker("multi_device"):
        yield
        return
    from platforms.android import device

    device.reset_baseline()
    yield
    device.reset_baseline()


@pytest.fixture()
def baseline_reset():
    """用例执行前后的固定标准：返回复位函数，多机用例按 SN 逐台调用（不传 serial 复位当前设备）。"""
    from platforms.android import device

    return device.reset_baseline


@pytest.fixture()
def evidence():
    """失败留证固定标准：返回留证函数，多机用例可一次把多台设备的截图与控件树按 SN 落盘。"""
    return save_driver_evidence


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


def save_driver_evidence(drivers, name, platform="android"):
    """把每台设备的截图与控件树按 SN 落盘到 reports/<平台>/<SN>/，返回相对路径列表。

    单机用例的自动留证与多机协同用例共用同一套标准，多机时能分清是哪一端出的问题。
    """
    saved = []
    for drv in drivers:
        if drv is None:
            continue
        sn = (drv.capabilities or {}).get("appium:deviceName") or "unknown"
        out_dir = REPORTS / platform / sn
        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            shot = out_dir / f"{name}.png"
            drv.save_screenshot(str(shot))
            saved.append(shot)
        except Exception:  # 抓取失败不能覆盖原始断言错误
            pass
        try:
            source = out_dir / f"{name}_page_source.xml"
            source.write_text(drv.page_source, encoding="utf-8")
            saved.append(source)
        except Exception:
            pass
    return [str(path.relative_to(ROOT)) for path in saved]


def _save_evidence(item, platform, serial, name):
    """失败时落截图、控件树、设备状态，按平台 + 设备 SN 分目录，返回相对路径列表。"""
    out_dir = REPORTS / platform / serial
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = list(save_driver_evidence([item.funcargs.get("driver")], name, platform))

    device = item.funcargs.get("airtest_device")
    if device is not None:
        try:
            shot = out_dir / f"{name}.png"
            device.snapshot(str(shot))
            saved.append(str(shot.relative_to(ROOT)))
        except Exception:
            pass

    if platform == "android":
        try:
            state = out_dir / f"{name}_device_state.txt"
            state.write_text(_android_state(), encoding="utf-8")
            saved.append(str(state.relative_to(ROOT)))
        except Exception:
            pass

    return saved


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
    callspec = getattr(item, "callspec", None)
    meta["serial"] = (callspec.params.get("serial") if callspec else None) or current_serial(meta["platform"])

    evidence = []
    if report.failed:
        evidence = _save_evidence(item, meta["platform"], meta["serial"], item.name)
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
    """整轮结束后按设备 SN 分别落结构化结果并自动重建报告（多设备并行时各写各的文件）。"""
    yield
    if not _RESULTS:
        return
    REPORTS.mkdir(parents=True, exist_ok=True)
    by_serial = {}
    for row in _RESULTS:
        by_serial.setdefault(row.get("serial") or "local", []).append(row)
    for serial, rows in by_serial.items():
        safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in serial)
        (REPORTS / f"results_{safe}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    if BUILD_REPORT.exists() and not os.environ.get("PYTEST_XDIST_WORKER"):
        # 多设备并行（pytest -n）时各 worker 只写自己的 results 文件，报告由 build_report.py 统一合并重建
        subprocess.run(
            [sys.executable, str(BUILD_REPORT), "--reports", str(REPORTS)],
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
