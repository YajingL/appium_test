# 设备级接口与 UI 定位速查

设备级状态一律走系统接口，改完必须回读校验，并在用例 fixture 里恢复原值。权限不足时直接报错，不要伪造成功。

## Android

`SERIAL` 为 `config/devices.yaml` 里的 `appium:deviceName`，所有命令前缀 `adb -s SERIAL shell`。

| 能力 | 开启 | 关闭 | 回读校验 |
| --- | --- | --- | --- |
| 蓝牙（Android 12+） | `cmd bluetooth_manager enable` | `cmd bluetooth_manager disable` | `settings get global bluetooth_on`（1/0） |
| 蓝牙（旧版本） | `svc bluetooth enable` | `svc bluetooth disable` | 同上 |
| WiFi（Android 10+） | `cmd wifi set-wifi-enabled enabled` | `cmd wifi set-wifi-enabled disabled` | `settings get global wifi_on` |
| 移动数据 | `svc data enable` | `svc data disable` | `settings get global mobile_data` |
| 飞行模式 | `cmd connectivity airplane-mode enable` | `cmd connectivity airplane-mode disable` | `settings get global airplane_mode_on` |
| 定位 | `settings put secure location_mode 3` | `settings put secure location_mode 0` | `settings get secure location_mode` |
| 免打扰 | `cmd notification set_dnd on` | `cmd notification set_dnd off` | `cmd notification get_dnd` |
| 亮度 | `settings put system screen_brightness 128` | `settings put system screen_brightness_mode 1`（自动） | `settings get system screen_brightness` |

其它常用：

- 唤醒与解锁：`input keyevent KEYCODE_WAKEUP`、`wm dismiss-keyguard`
- 权限：`pm grant PKG android.permission.CAMERA`、`pm revoke PKG PERM`
- 应用：`am force-stop PKG`、`pm clear PKG`、`am start -n PKG/ACTIVITY`
- 设备状态：`dumpsys battery`、`dumpsys thermalservice`、`dumpsys window | grep mCurrentFocus`
- 截图录屏：`screencap -p /sdcard/x.png`、`screenrecord --time-limit 10 /sdcard/x.mp4`
- 日志：`logcat -d -v threadtime`、`dumpsys dropbox --print`（崩溃与 ANR 历史）

## iOS（仅 macOS 执行机）

| 能力 | 命令 |
| --- | --- |
| 启动/关闭模拟器 | `xcrun simctl boot UDID`、`xcrun simctl shutdown UDID` |
| 权限授予 | `xcrun simctl privacy booted grant photos COM.BUNDLE` |
| 状态栏固定 | `xcrun simctl status_bar booted override --time 9:41 --batteryLevel 100` |
| 截图 | `xcrun simctl io booted screenshot shot.png` |
| 模拟器日志 | `xcrun simctl spawn UDID log show --last 15m --style compact` |
| 真机日志 | `idevicesyslog -u UDID`（需 libimobiledevice） |
| 真机崩溃 | `~/Library/Logs/CrashReporter/MobileDevice/<设备名>/` |

蓝牙、WiFi 开关、飞行模式在 iOS 上**没有可脚本化的 CLI**，只能用 XCUITest 走设置页 UI，或明确告知该能力不支持。禁止在文档或代码里写「已支持」的假实现。

## Windows（PowerShell，部分需管理员）

| 能力 | 命令 |
| --- | --- |
| 蓝牙服务 | `Get-Service bthserv`、`Stop-Service bthserv`（管理员） |
| 蓝牙设备 | `Get-PnpDevice -Class Bluetooth`、`Disable-PnpDevice -InstanceId ID -Confirm:$false` |
| WiFi 适配器 | `netsh interface set interface "Wi-Fi" admin=disable` |
| 网络配置 | `netsh wlan show interfaces`、`netsh wlan disconnect` |
| 事件日志 | `wevtutil qe Application /c:300 /rd:true /f:text`、`Get-WinEvent -FilterHashtable @{LogName='Application';Level=2}` |
| 进程 | `Start-Process exe`、`Stop-Process -Name name -Force` |
| 截图 | .NET `System.Windows.Forms` + `System.Drawing` 抓屏 |

## Linux

| 能力 | 开启 | 关闭 | 回读校验 |
| --- | --- | --- | --- |
| 蓝牙 | `rfkill unblock bluetooth` + `bluetoothctl power on` | `bluetoothctl power off`（必要时 `rfkill block bluetooth`） | `rfkill list bluetooth`、`bluetoothctl show` 里的 `Powered` |
| WiFi | `nmcli radio wifi on` | `nmcli radio wifi off` | `nmcli radio wifi` |
| 全部射频 | `nmcli radio all on` | `nmcli radio all off` | `nmcli radio all` |

- 服务：`systemctl restart bluetooth`
- 日志：`journalctl -p err -b -n 300 --no-pager`、`dmesg -T | tail -100`
- 截图与输入：`import -window root shot.png` 或 `scrot`；`xdotool key/type`
- 无 `DISPLAY` 时判定不可执行，不要继续跑

## UI 级定位

| 场景 | 首选 | 说明 |
| --- | --- | --- |
| 原生控件 | `id` / iOS 的 `accessibility_id` | 最稳定，跨版本不易失效 |
| 文案可变 | xpath 取稳定属性组合 | 禁止绝对层级 `/hierarchy/...` 下标 |
| WebView / 自绘 | Airtest `Template` 图像识别 | 阈值默认 0.8，先 `exists()` 再 `touch()` |
| 跨进程弹窗（权限、系统更新） | 图像识别 | 控件树取不到时唯一可靠方式 |

模板图规范：放 `assets/`，命名 `<平台>_<页面>_<元素>.png`，与目标设备同分辨率；同一元素在多分辨率下需多张图并在代码里按设备选择。

交互前显式等待：Appium 用 `WebDriverWait` + `expected_conditions`；Airtest 用 `wait()`；`sleep` 不超过 1 秒且注释原因。
