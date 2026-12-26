"""Windows 设备级操作：PowerShell / netsh 系统接口，改完回读校验。"""

import subprocess

TIMEOUT = 30
ADAPTER = "Wi-Fi"


def _powershell(script):
    # PowerShell 5.1 重定向输出按系统代码页（中文 Windows 为 GBK），不能强制 UTF-8；
    # 只加 errors=replace，避免个别字符解码失败导致 stdout 变成 None
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=TIMEOUT,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"PowerShell 执行失败：{(proc.stderr or proc.stdout).strip()[:300]}")
    return proc.stdout.strip()


def get_bluetooth():
    return "Running" in _powershell("(Get-Service bthserv).Status")


def set_bluetooth(enable):
    action = "Start-Service" if enable else "Stop-Service"
    _powershell(f"{action} bthserv -ErrorAction Stop")
    actual = get_bluetooth()
    if actual != enable:
        raise RuntimeError(f"bthserv 状态未生效，期望 {enable}，实际 {actual}")
    return actual


def get_wlan():
    output = _powershell(f'(netsh interface show interface "{ADAPTER}") -join " "')
    if "已启用" in output or "Enabled" in output:
        return True
    if "已禁用" in output or "Disabled" in output:
        return False
    raise RuntimeError(f"无法从 netsh 输出判断 WLAN 状态：{output[:200]}")


def set_wlan(enable):
    state = "enabled" if enable else "disabled"
    _powershell(f'netsh interface set interface "{ADAPTER}" admin={state} | Out-Null')
    actual = get_wlan()
    if actual != enable:
        raise RuntimeError(f"WLAN 状态未生效，期望 {enable}，实际 {actual}，通常需要管理员权限")
    return actual
