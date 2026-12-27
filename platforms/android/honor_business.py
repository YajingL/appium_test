"""荣耀厂商业务流：设置页导航、关于手机、荣耀车联、荣耀分享与图库互传。

设备级能力来自 device.py，通用 UI 能力来自 ui.py；本模块只放荣耀特有的入口、文案与流程
（业务知识不写进 devices.yaml）。devices.yaml 中 vendor: honor 的设备由
utils.driver_factory.for_vendor() 路由到这里。

真机已确认的控件事实（荣耀 MagicOS）：
- 控制中心荣耀分享开关 content-desc 形如「荣耀分享,已关闭」，点击后变「已开启」，需 contains 匹配。
- 图库包 com.hihonor.photos，入口 com.hihonor.gallery.app.GalleryMain。
- 分享面板内嵌荣耀分享组件（包 com.hihonor.android.instantshare），对端设备以设备名图标出现。
"""

import pathlib
import time

from platforms.android import device, ui

REPORTS = pathlib.Path(__file__).resolve().parents[2] / "reports"
GALLERY_PACKAGE = "com.hihonor.photos"
GALLERY_ACTIVITY = "com.hihonor.gallery.app.GalleryMain"
SHARE_SWITCH = ("荣耀分享",)
# 打开分享开关后可能出现的协议/权限弹窗按钮，逐个同意
SHARE_CONFIRM = ("同意", "确定", "允许")
SHARE_BUTTON = ("分享",)
SEND_SUCCESS = ("发送成功", "已发送", "发送完成")
# 测试照片固定放相机目录并触发媒体扫描，图库才能索引到
TEST_PHOTO_DIR = "/sdcard/DCIM/Camera"


# ---------- 系统设置导航（荣耀设置页布局） ----------

def open_settings(driver):
    """打开系统设置首页。"""
    package, activity = device.app_component()
    return ui.launch(driver, package, activity)


def about_phone(driver):
    """设置 -> 关于手机，返回截图路径（按设备 SN 分目录）。"""
    open_settings(driver)
    ui.tap(driver, ABOUT_PHONE, max_swipes=6)
    return ui.screenshot(driver, REPORTS / "android" / (ui.serial_of(driver) or "unknown") / "about_phone.png")


# ---------- 荣耀分享与图库互传 ----------

def enable_share(driver):
    """下拉控制中心打开荣耀分享开关，并依次同意随后出现的协议/权限弹窗。"""
    ui.open_control_center(driver)
    ui.tap(driver, SHARE_SWITCH, desc=True, contains=True, timeout=8)
    clicked = []
    for _ in range(3):
        if not ui.exists(driver, SHARE_CONFIRM, timeout=3):
            break
        clicked.append(ui.tap(driver, SHARE_CONFIRM, timeout=3))
    return clicked


def prepare_test_photo(serial=None):
    """用 screencap 在图库目录生成一张测试照片并触发媒体扫描，返回设备上的完整路径。"""
    path = f"{TEST_PHOTO_DIR}/appium_share_{int(time.time())}.png"
    device.adb("shell", "screencap", "-p", path, serial=serial)
    device.adb(
        "shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
        "-d", f"file://{path}", serial=serial,
    )
    return path


def share_photo_to(driver, photo, target, timeout=60):
    """图库打开测试照片 -> 点分享 -> 在荣耀分享面板识别并点击对端设备（设备名或 SN）。

    图库网格缩略图在控件树中不可见（自绘），因此用 ACTION_VIEW 让图库直接打开指定照片，
    等价于「打开图库选择照片」，再点分享按钮进入荣耀分享面板。
    """
    serial = ui.serial_of(driver)
    device.adb("shell", "am", "force-stop", GALLERY_PACKAGE, serial=serial)
    device.adb(
        "shell", "am", "start", "-a", "android.intent.action.VIEW",
        "-d", f"file://{photo}", "-t", "image/png", GALLERY_PACKAGE, serial=serial,
    )
    ui.tap(driver, SHARE_BUTTON, timeout=15)
    # 对端设备可能稍后才被发现，长超时等待并允许在面板里滑动查找
    return ui.tap(driver, (target,), contains=True, timeout=timeout, max_swipes=2)


def wait_send_success(driver, timeout=120):
    """等待荣耀端出现「发送成功」字样。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if ui.exists(driver, SEND_SUCCESS, contains=True, timeout=2):
            return True
        time.sleep(2)
    raise AssertionError(f"{timeout}s 内荣耀端未出现发送成功字样（{SEND_SUCCESS}）")


# ---------- 荣耀车联：设置入口、首次同意与注销（荣耀专属业务，只放在本模块） ----------

MORE_CONNECTIONS = ("更多连接",)
ABOUT_PHONE = ("关于手机", "About phone")
CAR_ENTRY = ("荣耀车联",)
AGREE = ("同意",)
# 首次安装是「欢迎使用」隐私弹窗，协议更新后是「变更通知」弹窗，两者都要认
AGREEMENT_TEXTS = ("欢迎使用", "变更通知", "荣耀车联用户协议", "点击“同意”")
PERMISSION_CONFIRM = ("确定", "允许")
MORE_OPTIONS = ("更多选项", "更多")
SETTINGS_ENTRY = ("设置",)
ABOUT_ENTRY = ("关于",)
STOP_SERVICE_ENTRY = ("停止荣耀车联服务",)
STOP_SERVICE_CONFIRM = ("停止服务", "同意")


def open_more_connections(driver):
    open_settings(driver)
    return ui.tap(driver, MORE_CONNECTIONS)


def open_honor_car_from_settings(driver):
    """业务入口：设置 -> 更多连接 -> 荣耀车联。"""
    open_more_connections(driver)
    return ui.tap(driver, CAR_ENTRY)


def launch_honor_car(driver):
    """拉起荣耀车联应用。"""
    package, activity = device.car_app()
    return ui.launch(driver, package, activity)


def agreement_visible(driver, timeout=3):
    """是否处于用户协议弹窗：有「同意」按钮且带协议变更文案。"""
    return ui.exists(driver, AGREE, timeout=timeout) and ui.exists(driver, AGREEMENT_TEXTS, timeout=timeout)


def agree_honor_car_service(driver):
    """首次同意：协议弹窗点「同意」，随后系统权限弹窗点「确定」。返回点过的按钮。"""
    clicked = [ui.tap(driver, AGREE, timeout=10)]
    if ui.exists(driver, PERMISSION_CONFIRM, timeout=5):
        clicked.append(ui.tap(driver, PERMISSION_CONFIRM, timeout=5))
    return clicked


def agree_if_needed(driver):
    """已同意过则跳过，未同意则走首次同意流程。"""
    if not agreement_visible(driver):
        return []
    return agree_honor_car_service(driver)


def revoke_honor_car_service(driver):
    """注销：拉起荣耀车联 -> 右上角三个点 -> 设置 -> 关于 -> 停止荣耀车联服务 -> 确认。"""
    launch_honor_car(driver)
    if agreement_visible(driver, timeout=10):
        agree_honor_car_service(driver)
        # 首次同意后向导会退出应用，需要重新拉起才能进主页面
        launch_honor_car(driver)
    ui.tap(driver, MORE_OPTIONS, desc=True, timeout=15)
    ui.tap(driver, SETTINGS_ENTRY, timeout=5)
    ui.tap(driver, ABOUT_ENTRY, timeout=5)
    ui.tap(driver, STOP_SERVICE_ENTRY, max_swipes=2, timeout=5)
    return ui.tap(driver, STOP_SERVICE_CONFIRM, timeout=5)
