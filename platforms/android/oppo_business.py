"""OPPO 厂商业务流：一加分享开关、接收对端文件、校验存储里的新照片。

设备级 adb 与 UI 级定位/点击/滑动全部复用 device.py / ui.py，本模块只放 OPPO 特有的
入口、文案与流程（业务知识集中在厂商模块，不写进 devices.yaml）。
devices.yaml 中 vendor: oppo 的设备由 business.for_vendor() 路由到这里。

注意：OPPO 真机暂未联调，SHARE_SWITCH / RECEIVE_CONFIRM / RECEIVE_DIRS 需在真机上校准。
"""

import time

from platforms.android import device, ui

# 控制中心里的分享开关文案：真机系统版本不同叫法可能不同，按优先级依次尝试
SHARE_SWITCH = ("一加分享",)
SHARE_CONFIRM = ("同意", "确定", "允许")
# 收到文件时的接收确认按钮：可能出现在弹窗，也可能在状态栏通知里
RECEIVE_CONFIRM = ("接收", "接受", "同意接收", "确定")
# 接收文件落盘目录，用于传输前后差集校验照片是否真正保存
RECEIVE_DIRS = ("/sdcard/Pictures", "/sdcard/Download", "/sdcard/DCIM")


def enable_share(driver):
    """下拉控制中心打开一加分享开关，并依次同意随后出现的协议/权限弹窗。"""
    ui.open_control_center(driver)
    # 开关可能以 text 或 content-desc 暴露，且带状态后缀，两种定位都试
    for desc in (False, True):
        if ui.exists(driver, SHARE_SWITCH, desc=desc, contains=True, timeout=6):
            ui.tap(driver, SHARE_SWITCH, desc=desc, contains=True, timeout=3)
            break
    else:
        raise AssertionError(f"控制中心找不到一加分享开关（{SHARE_SWITCH}）")
    clicked = []
    for _ in range(3):
        if not ui.exists(driver, SHARE_CONFIRM, timeout=3):
            break
        clicked.append(ui.tap(driver, SHARE_CONFIRM, timeout=3))
    return clicked


def accept_incoming(driver, timeout=120):
    """等待对端发来的接收请求并确认：优先直接点弹窗，没弹窗则展开通知栏找通知再点接收。"""
    deadline = time.time() + timeout
    expanded = False
    while time.time() < deadline:
        if ui.exists(driver, RECEIVE_CONFIRM, timeout=2):
            return ui.tap(driver, RECEIVE_CONFIRM, timeout=3)
        if not expanded:
            # 部分机型只有状态栏通知，不弹窗：展开通知栏后再找接收按钮（adb 按 driver 绑定 SN 执行）
            ui.expand_notifications(driver)
            expanded = True
        time.sleep(1)
    raise AssertionError(f"{timeout}s 内未等到文件接收请求（按钮文案 {RECEIVE_CONFIRM}）")


def received_files(serial=None):
    """列出接收目录下的文件集合，用于前后差集判断照片是否真正落盘。"""
    files = set()
    for directory in RECEIVE_DIRS:
        try:
            output = device.adb("shell", "ls", "-1", directory, serial=serial)
        except RuntimeError:
            continue  # 目录不存在不算失败
        files.update(f"{directory}/{line.strip()}" for line in output.splitlines() if line.strip())
    return files


def wait_new_photo(before, serial=None, timeout=90):
    """轮询接收目录，返回相对 before 新增的文件列表；超时抛 AssertionError。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        new = sorted(received_files(serial) - set(before))
        if new:
            return new
        time.sleep(2)
    raise AssertionError("接收目录没有出现新文件，照片未保存到本机存储")
