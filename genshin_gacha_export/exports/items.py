from pathlib import Path
from time import time
from typing import Annotated, Self

import requests
from loguru import logger
from pydantic import BaseModel, Field, RootModel, StrictInt, model_validator

from ..storage import write_json
from ..version import VERSION

URL = "https://api.uigf.org/dict/genshin/chs.json"
BUNDLED = Path(__file__).with_name("items.json")
CACHE_NAME = "uigf-items-cache.json"
CHECK_INTERVAL = 24 * 3600
RETRY_INTERVAL = 3600

type ItemId = Annotated[StrictInt, Field(gt=0)]
type ItemName = Annotated[str, Field(min_length=1)]


class ItemDictionary(RootModel[dict[ItemName, ItemId]]):
    @model_validator(mode="after")
    def check_contents(self) -> Self:
        if self.root.get("冷刃") != 11301 or self.root.get("琴") != 10000003:
            raise ValueError("物品字典缺少已知武器或角色")
        return self

    def lookup(self, name: str) -> str:
        return str(self.root.get(name, ""))

    def check_coverage(self, baseline: Self) -> None:
        if not self.root.keys() >= baseline.root.keys():
            raise ValueError("物品字典缺少已有条目")


class CacheEntry(BaseModel, frozen=True):
    version: str = VERSION
    checked_at: int
    failed: bool = False
    items: ItemDictionary

    def fresh(self, now: int) -> bool:
        interval = RETRY_INTERVAL if self.failed else CHECK_INTERVAL
        return self.version == VERSION and 0 <= now - self.checked_at < interval


def bundled() -> ItemDictionary:
    return ItemDictionary.model_validate_json(BUNDLED.read_bytes())


def download(baseline: ItemDictionary) -> ItemDictionary:
    response = requests.get(URL, timeout=(4, 8))
    response.raise_for_status()
    items = ItemDictionary.model_validate_json(response.content)
    items.check_coverage(baseline)
    return items


def load_items(directory: Path, *, check_updates: bool) -> ItemDictionary:
    baseline = bundled()
    path = directory / CACHE_NAME
    now = int(time())
    fallback = baseline
    try:
        cached = CacheEntry.model_validate_json(path.read_bytes())
        cached.items.check_coverage(baseline)
        if cached.fresh(now):
            return cached.items
        if cached.version == VERSION:
            fallback = cached.items
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        logger.warning("物品字典缓存不可用，将使用内置字典")
    if not check_updates:
        return fallback
    try:
        items = download(fallback)
        entry = CacheEntry(checked_at=now, items=items)
    except (requests.RequestException, ValueError):
        logger.warning("物品字典更新失败，使用本地字典")
        entry = CacheEntry(checked_at=now, failed=True, items=fallback)
    try:
        write_json(path, entry)
    except OSError:
        logger.warning("无法保存物品字典缓存，本次导出仍可继续")
    return entry.items


def refresh_bundle() -> None:
    baseline = bundled()
    try:
        items = download(baseline)
    except (requests.RequestException, ValueError):
        logger.warning("物品字典更新失败，打包使用已校验的内置字典")
        return
    write_json(BUNDLED, items)
    logger.info("已更新内置物品字典，共 {} 条", len(items.root))


if __name__ == "__main__":
    refresh_bundle()
