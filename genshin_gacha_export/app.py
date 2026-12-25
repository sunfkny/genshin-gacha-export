import sys
import webbrowser
from datetime import datetime
from pathlib import Path
from subprocess import CalledProcessError

import requests
from loguru import logger
from pydantic import ValidationError
from xlsxwriter.exceptions import XlsxWriterException

from .api import ApiError, Client, endpoint
from .config import Config
from .exports import excel, report, uigf
from .exports.items import load_items
from .models import History
from .sources import candidates
from .storage import archive, save_history, write_json
from .updater import continue_after_update
from .version import VERSION


def fetch(directory: Path, config: Config) -> History:
    with requests.Session() as session:
        for source, cache in candidates(config, directory):
            try:
                client = Client(endpoint(source), session)
                client.request(client.url)
            except (ValueError, requests.RequestException, ApiError) as exc:
                logger.warning("链接验证失败，尝试下一来源 ({})", type(exc).__name__)
                continue
            if cache:
                config.url = client.url
                try:
                    config.save(directory / "config.json")
                except OSError:
                    logger.warning("无法缓存链接，继续导出")
            elif source == config.url:
                logger.warning("多账号请将 FLAG_USE_CONFIG_URL 设为 false")
            return client.fetch()
    raise ApiError("没有可用链接，请在游戏内打开祈愿历史记录后重试")


def export(directory: Path, config: Config, data: History) -> None:
    now = datetime.now()
    stamp = now.strftime("%Y%m%d%H%M%S")
    history = save_history(directory, data, stamp)
    if config.auto_archive:
        archive(directory)
    suffix = f"{history.uid}-{stamp}"
    if config.uigf_json or config.write_xlsx:
        items = load_items(directory, check_updates=config.update_items)
        document = uigf.convert(history, now, items)
        if config.uigf_json:
            logger.info("导出 UIGF v4.2 https://uigf.org/")
            missing = sum(not w.item_id for w in document.records)
            if missing:
                logger.warning("{} 条记录缺少物品 ID，部分工具可能无法识别", missing)
            write_json(directory / f"uigf-gacha-data-{suffix}.json", document)
        if config.write_xlsx:
            excel.write(directory / f"gacha-export-{suffix}.xlsx", history, document)
    if config.show_report:
        path = directory / "gacha-report.html"
        path.write_text(report.render(history, now), encoding="utf8")
        webbrowser.open_new_tab(path.as_uri())
    logger.info("导出完成 {}", directory)


def run(directory: Path) -> None:
    config = Config.load(directory / "config.json")
    if config.check_update:
        try:
            if not continue_after_update(directory):
                return
        except (OSError, ValueError, EOFError):
            logger.warning("检查或下载更新失败")
    export(directory, config, fetch(directory, config))


def main() -> int:
    if sys.argv[1:] == ["--version"]:
        print(VERSION)
        return 0
    directory = Path(sys.argv[0]).resolve().parent
    logger.remove()
    logger.add(sys.stdout, level="INFO")
    logger.add(directory / "log.txt", mode="w", diagnose=False)
    logger.info("原神抽卡记录导出 {} https://github.com/sunfkny/genshin-gacha-export", VERSION)
    try:
        run(directory)
        return 0
    except ValidationError as exc:
        logger.error("数据格式错误 {}", exc.errors(include_input=False, include_context=False))
    except requests.RequestException:
        logger.error("网络请求失败")
    except (ApiError, OSError, ValueError, CalledProcessError, XlsxWriterException) as exc:
        logger.error("{}", exc)
    finally:
        if sys.platform == "win32" and sys.stdin.isatty():
            from msvcrt import getch

            logger.info("执行结束，按任意键退出")
            getch()
    return 1
