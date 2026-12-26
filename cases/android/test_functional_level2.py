"""Android 功能 2 级：双机互传文件（荣耀分享 -> OPPO 一加分享）。

链路：两台都开 WLAN 与蓝牙 -> 荣耀控制中心开荣耀分享并同意弹窗 -> OPPO 控制中心开一加分享并同意弹窗
-> 荣耀图库选照片点分享，识别并点击 OPPO 设备 -> OPPO 收通知点接收 -> 荣耀显示发送成功 -> OPPO 存储出现新照片。

multi_device：需要 honor 与 oppo 同时在线，缺任一台跳过；不按 SN 参数化，只执行一次；
两台设备的基线复位由本用例按 SN 自行执行（conftest 的自动 baseline 对 multi_device 不生效）。
"""

import contextlib
import pathlib

import pytest

from platforms.android import business, device, ui
from utils.driver_factory import create_driver, get_device, online_by_vendor

ROOT = pathlib.Path(__file__).resolve().parents[2]

pytestmark = [pytest.mark.android, pytest.mark.functional, pytest.mark.level2, pytest.mark.multi_device]


def _dump_two_devices(drivers):
    """失败时双机各留一份截图与控件树，按 SN 分目录，便于分清是哪一端的问题。"""
    for drv in drivers:
        if drv is None:
            continue
        sn = ui.serial_of(drv) or "unknown"
        out_dir = ROOT / "reports" / "android" / sn
        with contextlib.suppress(Exception):
            ui.screenshot(drv, out_dir / "test_honor_oppo_share_photo.png")
        with contextlib.suppress(Exception):
            (out_dir / "test_honor_oppo_share_photo_page_source.xml").write_text(drv.page_source, encoding="utf-8")


def _reset_two_devices(serials):
    """用例结束逐台复位：回桌面、关蓝牙、关 WLAN，不把状态留给下一条用例。"""
    for sn in serials:
        with contextlib.suppress(Exception):
            device.press_home(serial=sn)
        with contextlib.suppress(Exception):
            device.set_bluetooth(False, serial=sn)
        with contextlib.suppress(Exception):
            device.set_wlan(False, serial=sn)


def test_honor_oppo_share_photo():
    online = online_by_vendor("android")
    if "honor" not in online or "oppo" not in online:
        pytest.skip(f"双机互传需要 honor 与 oppo 同时在线，当前在线厂商 {online or '无'}")

    honor_sn, oppo_sn = online["honor"], online["oppo"]
    honor_business = business.for_vendor("honor")
    oppo_business = business.for_vendor("oppo")
    # 分享面板显示的是对端设备名；未配置 shareName 时退化为按 SN 匹配
    target = get_device("android", oppo_sn).get("shareName") or oppo_sn

    # 设备级：两台都打开 WLAN 与蓝牙开关并解锁
    for sn in (honor_sn, oppo_sn):
        device.set_wlan(True, serial=sn)
        device.set_bluetooth(True, serial=sn)
        device.unlock(serial=sn)

    honor = create_driver("android", serial=honor_sn)
    oppo = None
    try:
        oppo = create_driver("android", serial=oppo_sn)

        honor_business.enable_share(honor)
        oppo_business.enable_share(oppo)

        before = oppo_business.received_files(serial=oppo_sn)
        photo = honor_business.prepare_test_photo(serial=honor_sn)

        # 荣耀图库选择照片点分享，识别到 OPPO（一加分享）设备并点击其图标
        honor_business.share_photo_to(honor, photo, target)
        # OPPO 收到通知并点击接收，随后荣耀端应显示发送成功
        oppo_business.accept_incoming(oppo)
        assert honor_business.wait_send_success(honor), "荣耀端未显示发送成功"
        # OPPO 存储下必须真正出现这张照片（接收目录前后差集）
        new_files = oppo_business.wait_new_photo(before, serial=oppo_sn)
        assert new_files, "OPPO 存储未出现新照片"
    except Exception:
        _dump_two_devices((honor, oppo))
        raise
    finally:
        for drv in (honor, oppo):
            if drv is not None:
                with contextlib.suppress(Exception):
                    drv.quit()
        _reset_two_devices((honor_sn, oppo_sn))
