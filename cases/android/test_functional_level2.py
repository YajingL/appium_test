"""Android 功能 2 级：双机互传文件（荣耀分享 -> OPPO 一加分享）。

链路：两台都开 WLAN 与蓝牙 -> 荣耀控制中心开荣耀分享并同意弹窗 -> OPPO 控制中心开一加分享并同意弹窗
-> 荣耀图库选照片点分享，识别并点击 OPPO 设备 -> OPPO 收通知点接收 -> 荣耀显示发送成功 -> OPPO 存储出现新照片。

multi_device：需要 honor 与 oppo 同时在线，缺任一台跳过；不按 SN 参数化，只执行一次。
基线复位与失败留证复用 conftest 的通用标准（baseline_reset / evidence），按 SN 逐台执行。
"""

import pytest

from platforms.android import device, ui
from utils.driver_factory import create_driver, for_vendor, get_device, online_by_vendor

pytestmark = [pytest.mark.android, pytest.mark.functional, pytest.mark.level2, pytest.mark.multi_device]


def test_honor_oppo_share_photo(baseline_reset, evidence):
    online = online_by_vendor("android")
    if "honor" not in online or "oppo" not in online:
        pytest.skip(f"双机互传需要 honor 与 oppo 同时在线，当前在线厂商 {online or '无'}")

    honor_sn, oppo_sn = online["honor"], online["oppo"]
    honor_business = for_vendor("android", "honor")
    oppo_business = for_vendor("android", "oppo")
    # 分享面板显示的是对端设备名；未配置 shareName 时退化为按 SN 匹配
    target = get_device("android", oppo_sn).get("shareName") or oppo_sn

    # 设备级：两台都打开 WLAN 与蓝牙开关并解锁
    for sn in (honor_sn, oppo_sn):
        device.set_wlan(True, serial=sn)
        device.set_bluetooth(True, serial=sn)
        device.unlock(serial=sn)

    honor = oppo = None
    try:
        honor = create_driver("android", serial=honor_sn)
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
        evidence((honor, oppo), "test_honor_oppo_share_photo")
        raise
    finally:
        for drv in (honor, oppo):
            if drv is not None:
                with contextlib.suppress(Exception):
                    drv.quit()
        # 用例前后固定标准：两台各自复位
        for sn in (honor_sn, oppo_sn):
            with contextlib.suppress(Exception):
                baseline_reset(sn)
