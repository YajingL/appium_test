"""平台 fixture、失败抓屏与控件树留存。"""

import pathlib

import pytest

from utils.driver_factory import create_airtest_device, create_driver

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PLATFORMS = ("android", "ios", "windows", "linux")


def platform_of(node):
    found = [name for name in PLATFORMS if node.get_closest_marker(name)]
    if len(found) != 1:
        pytest.fail(f"{node.nodeid} 需要且只能有一个平台 marker，当前 {found or '无'}")
    return found[0]


@pytest.fixture()
def platform(request):
    return platform_of(request.node)


@pytest.fixture()
def driver(platform):
    drv = create_driver(platform)
    try:
        yield drv
    finally:
        drv.quit()


@pytest.fixture()
def airtest_device(platform):
    pytest.importorskip("airtest", reason="未安装 airtest，跳过图像识别用例")
    try:
        return create_airtest_device(platform)
    except Exception as exc:  # 设备不可用属于环境问题，直接跳过并写明原因
        pytest.skip(f"{platform} 的 Airtest 设备不可用：{exc}")


def _save_evidence(item, platform, name):
    out_dir = REPORTS / platform
    out_dir.mkdir(parents=True, exist_ok=True)
    driver = item.funcargs.get("driver")
    if driver is not None:
        try:
            driver.save_screenshot(str(out_dir / f"{name}.png"))
            (out_dir / f"{name}_page_source.xml").write_text(driver.page_source, encoding="utf-8")
        except Exception:  # 抓取失败不能覆盖原始断言错误
            pass
    device = item.funcargs.get("airtest_device")
    if device is not None:
        try:
            device.snapshot(str(out_dir / f"{name}.png"))
        except Exception:
            pass


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    try:
        platform = platform_of(item)
    except BaseException:
        return
    _save_evidence(item, platform, item.name)
