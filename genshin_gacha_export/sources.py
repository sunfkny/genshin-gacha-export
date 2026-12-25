import re
import sys
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from loguru import logger

from .config import Config


def extract_url(text: str) -> str | None:
    matches = re.findall(
        r'https://[^\s"<>]*?webview_gacha[^\s"<>]*?game_biz=hk4e_(?:cn|global)', text
    )
    return matches[-1] if matches else None


def clipboard_url() -> str | None:
    import win32clipboard as clipboard
    import win32con

    clipboard.OpenClipboard()
    try:
        for fmt in (
            clipboard.RegisterClipboardFormat("HTML Format"),
            win32con.CF_UNICODETEXT,
            win32con.CF_TEXT,
        ):
            if clipboard.IsClipboardFormatAvailable(fmt):
                data: object = clipboard.GetClipboardData(fmt)
                if isinstance(data, bytes):
                    data = data.decode(errors="ignore")
                if isinstance(data, str) and (url := extract_url(data)):
                    return url
        return None
    finally:
        clipboard.CloseClipboard()


def cloud_logs(local: Path) -> list[Path]:
    daily: list[tuple[float, Path]] = []
    sdk: list[tuple[float, Path]] = []

    def collect(path: Path, group: list[tuple[float, Path]]) -> None:
        try:
            if path.is_file():
                group.append((path.stat().st_mtime, path))
        except OSError:
            return

    for vendor in ("miHoYo", "", "HoYoverse"):
        root = local / vendor / "GenshinImpactCloudGame"
        for path in root.glob("logs/GenshinImpactCloudGame_*.log"):
            collect(path, daily)
        for name in ("NativeSDK.log", "MiHoYoSDK.log"):
            collect(root / "config/logs" / name, sdk)
    recent = sorted(daily, reverse=True)[:10]
    return [path for _, path in sorted(recent + sdk, reverse=True)]


def cloud_urls() -> Iterator[str]:
    for path in cloud_logs(Path.home() / "AppData/Local"):
        try:
            text = path.read_text(encoding="utf8", errors="ignore")
        except OSError:
            logger.warning("无法读取云原神日志 {}", path)
            continue
        if url := extract_url(text):
            yield url


def cached_url() -> str | None:
    from win32api import CopyFile

    root = Path.home() / "AppData/LocalLow/miHoYo"
    paths = [root / game / "output_log.txt" for game in ("原神", "Genshin Impact")]
    log = max((p for p in paths if p.is_file()), key=lambda p: p.stat().st_mtime, default=None)
    if not log:
        return None
    try:
        text = log.read_text(encoding="utf8")
    except UnicodeDecodeError:
        text = log.read_text(encoding="mbcs", errors="ignore")
    match = re.search(r"[A-Z]:/.+?(?:GenshinImpact_Data|YuanShen_Data)", text)
    if not match:
        return None
    root = Path(match.group()) / "webCaches"
    files = [root / "Cache/Cache_Data/data_2", *root.glob("*/Cache/Cache_Data/data_2")]
    cache = max((p for p in files if p.is_file()), key=lambda p: p.stat().st_mtime, default=None)
    if not cache:
        logger.warning(
            "未找到缓存，游戏日志 {} 最后修改于 {}",
            log,
            datetime.fromtimestamp(log.stat().st_mtime),
        )
        return None
    with TemporaryDirectory() as folder:
        copy = Path(folder) / "cache"
        CopyFile(str(cache), str(copy), True)
        data = copy.read_bytes()
    prefix = (
        b"https://webstatic.mihoyo.com/hk4e/"
        if log == paths[0]
        else b"https://gs.hoyoverse.com/genshin/"
    )
    start = data.rfind(prefix + b"event/e20190909gacha-v3/index.html")
    return data[start:].partition(b"\0")[0].decode(errors="ignore") if start >= 0 else None


def candidates(config: Config, directory: Path) -> Iterator[tuple[str, bool]]:
    if config.use_config_url and config.url:
        yield config.url, False
    windows = sys.platform == "win32"
    if windows and config.use_clipboard:
        try:
            if url := clipboard_url():
                yield url, False
        except Exception as exc:
            logger.warning("读取剪贴板失败 ({})", type(exc).__name__)
    if config.use_cloudys_log_url:
        for url in cloud_urls():
            yield url, True
    if windows and config.use_log_url:
        try:
            if url := cached_url():
                yield url, True
        except Exception as exc:
            logger.warning("读取游戏缓存失败 ({})", type(exc).__name__)
    if windows and config.use_capture:
        try:
            from .capture import capture
        except ModuleNotFoundError:
            return

        if url := capture(directory / config.use_capture_binary):
            yield url, False
