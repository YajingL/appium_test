"""Linux UI 级操作：Airtest 图像识别 + xdotool 兜底，控件树走 pyatspi。"""

from pathlib import Path


class LinuxScreen:
    """基于 Airtest device 的页面对象基类，模板图统一放 assets/。"""

    def __init__(self, device, assets_dir="assets"):
        self.device = device
        self.assets = Path(assets_dir)

    def template(self, name):
        path = self.assets / f"linux_{name}.png"
        if not path.exists():
            raise FileNotFoundError(f"缺少模板图 {path}")
        return str(path)

    def exists(self, name, threshold=0.8):
        return self.device.exists(self.template(name), threshold=threshold)

    def tap(self, name, threshold=0.8):
        return self.device.touch(self.template(name), threshold=threshold)

    def snapshot(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        self.device.snapshot(str(target))
        return target
