"""Chrome 路径探测与 headless 截图。

跨平台探测顺序：
  1. 环境变量 CHROME_PATH
  2. 各平台常见安装位置
  3. PATH 中的 google-chrome / chromium

找不到时抛出 RuntimeError，附带安装指引。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

# 各平台常见安装位置
_CANDIDATES = {
    "darwin": [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ],
    "win32": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ],
    "linux": [
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ],
}

# PATH 中可探测的命令名
_PATH_COMMANDS = ["google-chrome", "chromium", "chromium-browser", "chrome"]

_cache: str | None = None


def find_chrome() -> str:
    """返回可用的 Chrome/Chromium 可执行文件路径。"""
    global _cache
    if _cache:
        return _cache

    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        _cache = env
        return _cache

    for path in _CANDIDATES.get(sys.platform, []):
        if Path(path).exists():
            _cache = path
            return _cache

    # Windows 的 LOCALAPPDATA 位置
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            p = Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if p.exists():
                _cache = str(p)
                return _cache

    for cmd in _PATH_COMMANDS:
        found = shutil.which(cmd)
        if found:
            _cache = found
            return _cache

    raise RuntimeError(
        "找不到 Chrome / Chromium。请任选其一：\n"
        "  1. 安装 Google Chrome\n"
        "  2. 设置环境变量 CHROME_PATH 指向浏览器可执行文件\n"
        "     export CHROME_PATH=/path/to/chrome"
    )


def screenshot(html_path: Path, png_path: Path, size: str = "1080,1080", timeout: int = 60) -> bool:
    """用 Chrome headless 截图。返回是否成功。"""
    chrome = find_chrome()
    png_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-sandbox",
        "--virtual-time-budget=15000",
        f"--window-size={size}",
        f"--screenshot={png_path}",
        f"file://{html_path.resolve()}",
    ]
    try:
        subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False
    return png_path.exists() and png_path.stat().st_size > 0


def dump_dom(html_path: Path, size: str = "1080,1440", timeout: int = 60) -> str:
    """跑一遍页面并返回渲染后的 DOM 文本。

    用途：注入测量 / 序列化脚本后，把结果从 DOM 里取回来。
    （headless 截图拿不到 JS 计算结果，--dump-dom 是唯一可靠的回传通道。）
    """
    chrome = find_chrome()
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-sandbox",
        "--allow-file-access-from-files",
        "--virtual-time-budget=15000",
        f"--window-size={size}",
        "--dump-dom",
        f"file://{html_path.resolve()}",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ""
    return proc.stdout.decode("utf-8", errors="replace")


def inject_script(html: str, script: str) -> str:
    """把脚本插到 </body> 之前。"""
    if "</body>" in html:
        return html.replace("</body>", script + "\n</body>", 1)
    return html + script
