"""Linux 设备级操作：rfkill / bluetoothctl / nmcli，改完回读校验。"""

import subprocess

TIMEOUT = 20


def _run(cmd):
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT, check=False
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def get_bluetooth():
    code, output = _run(["rfkill", "list", "bluetooth"])
    if code != 0:
        raise RuntimeError(f"rfkill 不可用：{output.strip()}")
    return "Soft blocked: no" in output


def set_bluetooth(enable):
    _run(["rfkill", "unblock" if enable else "block", "bluetooth"])
    _run(["bluetoothctl", "power", "on" if enable else "off"])
    actual = get_bluetooth()
    if actual != enable:
        raise RuntimeError(f"蓝牙状态未生效，期望 {enable}，实际 {actual}，检查 bluetoothd 与权限")
    return actual


def get_wlan():
    code, output = _run(["nmcli", "radio", "wifi"])
    if code != 0:
        raise RuntimeError(f"nmcli 不可用：{output.strip()}")
    return "enabled" in output.lower()


def set_wlan(enable):
    _run(["nmcli", "radio", "wifi", "on" if enable else "off"])
    actual = get_wlan()
    if actual != enable:
        raise RuntimeError(f"WLAN 状态未生效，期望 {enable}，实际 {actual}")
    return actual
