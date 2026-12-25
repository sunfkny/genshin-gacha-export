from datetime import datetime
from itertools import count
from typing import Literal

from pydantic import BaseModel, Field

from ..models import Banner, History, Wish
from ..version import VERSION
from .items import ItemDictionary, bundled


def resolve_item_id(wish: Wish, items: ItemDictionary) -> str:
    if wish.item_id and wish.item_id != "0":
        return wish.item_id
    return items.lookup(wish.name)


class ExportInfo(BaseModel):
    export_timestamp: int
    export_app: str = "genshin-gacha-export"
    export_app_version: str = VERSION
    version: Literal["v4.2"] = "v4.2"


class ExportWish(Wish):
    uid: str = Field(exclude=True)
    lang: str = Field(exclude=True)
    id: str = Field(pattern=r"^[0-9]{1,19}$")
    uigf_gacha_type: Banner


class Account(BaseModel, serialize_by_alias=True):
    uid: str
    timezone: int
    lang: str = "zh-cn"
    records: tuple[ExportWish, ...] = Field(serialization_alias="list")


class Export(BaseModel):
    info: ExportInfo
    hk4e: tuple[Account]

    @property
    def records(self) -> tuple[ExportWish, ...]:
        return self.hk4e[0].records


def convert(history: History, now: datetime, items: ItemDictionary | None = None) -> Export:
    if items is None:
        items = bundled()
    info = ExportInfo(export_timestamp=int(now.timestamp()))
    wishes = sorted(
        (w for _, pool in history.pools() for w in reversed(pool)), key=lambda w: w.time
    )
    used = {w.id for w in wishes}
    ids = (str(i) for i in count(10**18 + 1) if str(i) not in used)
    records = [
        ExportWish.model_validate(
            w.model_dump()
            | {
                "item_id": resolve_item_id(w, items),
                "id": w.id or next(ids),
                "uigf_gacha_type": w.gacha_type.pool,
            }
        )
        for w in wishes
    ]
    timezone = history.timezone
    if timezone is None:
        timezone = {"6": -5, "7": 1}.get(history.uid[0], 8)
    account = Account(
        uid=history.uid, timezone=timezone, records=tuple(sorted(records, key=lambda w: int(w.id)))
    )
    return Export(info=info, hk4e=(account,))
