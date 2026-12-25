from __future__ import annotations

from collections.abc import Iterator
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AliasChoices, BaseModel, Field, computed_field, model_validator


class Banner(StrEnum):
    BEGINNER = "100"
    STANDARD = "200"
    CHARACTER = "301"
    WEAPON = "302"
    CHARACTER_SECOND = "400"
    CHRONICLED = "500"

    @property
    def pool(self) -> Banner:
        return Banner.CHARACTER if self is Banner.CHARACTER_SECOND else self

    @property
    def title_cn(self) -> str:
        return NAMES[self]


NAMES = {
    Banner.BEGINNER: "新手祈愿",
    Banner.STANDARD: "常驻祈愿",
    Banner.CHARACTER: "角色活动祈愿",
    Banner.WEAPON: "武器活动祈愿",
    Banner.CHARACTER_SECOND: "角色活动祈愿-2",
    Banner.CHRONICLED: "集录祈愿",
}
POOLS = tuple(b for b in Banner if b.pool is b)
Uid = Annotated[str, Field(pattern=r"^[0-9]+$")]
type Rank = Literal["3", "4", "5"]


class Wish(BaseModel, frozen=True, extra="allow"):
    uid: Uid
    id: str = Field(default="", pattern=r"^[0-9]*$")
    time: str = Field(pattern=r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
    name: str
    item_type: str
    rank_type: Rank
    gacha_type: Banner
    count: str = "1"
    lang: str = "zh-cn"
    item_id: str = ""


type Wishes = tuple[Wish, ...]


class History(BaseModel, frozen=True, serialize_by_alias=True, validate_by_name=True):
    uid: Uid
    timezone: int | None = Field(default=None, ge=-12, le=14)
    logs: dict[Banner, Wishes] = Field(
        validation_alias=AliasChoices("gacha-log", "gachaLog"), serialization_alias="gacha-log"
    )

    @computed_field(alias="gacha-type")
    @property
    def pool_names(self) -> dict[Banner, str]:
        return {b: b.title_cn for b in POOLS}

    @model_validator(mode="after")
    def check_records(self) -> Self:
        for pool, records in self.logs.items():
            if pool not in POOLS or any(
                w.uid != self.uid or w.gacha_type.pool != pool for w in records
            ):
                raise ValueError("抽卡记录与账号或卡池不匹配")
        return self

    def pools(self) -> Iterator[tuple[Banner, Wishes]]:
        for pool in POOLS:
            yield pool, self.logs.get(pool, ())
