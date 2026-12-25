from dataclasses import dataclass
from time import sleep
from urllib.parse import parse_qsl, urlencode, urlsplit

import requests
from loguru import logger
from pydantic import BaseModel, Field

from .models import POOLS, Banner, History, Wish, Wishes


class Page(BaseModel):
    region_time_zone: int | None = None
    records: Wishes = Field(alias="list")


class Response(BaseModel):
    data: Page | None
    message: str = ""
    retcode: int = 0


class ApiError(Exception):
    pass


def endpoint(source: str) -> str:
    parts = urlsplit(source)
    if not parts.query:
        raise ValueError("无效链接")
    overseas = any(
        key in (parts.hostname or "") for key in ("hoyoverse", "webstatic-sea", "hk4e-api-os")
    )
    host = "hk4e-api-os.hoyoverse.com" if overseas else "public-operation-hk4e.mihoyo.com"
    return f"https://{host}/gacha_info/api/getGachaLog?{parts.query}"


@dataclass(repr=False)
class Client:
    url: str
    session: requests.Session
    timezone: int | None = None

    def request(self, url: str) -> Wishes:
        response = self.session.get(url, timeout=15)
        response.raise_for_status()
        result = Response.model_validate_json(response.content)
        if result.retcode or result.data is None:
            raise ApiError(
                "链接过期" if result.message == "authkey timeout" else "抽卡接口返回错误"
            )
        if result.data.region_time_zone is not None:
            self.timezone = result.data.region_time_zone
        return result.data.records

    def fetch_pool(self, pool: Banner) -> Wishes:
        base, _, query = self.url.partition("?")
        params = dict(parse_qsl(query))
        records: list[Wish] = []
        cursor = "0"
        seen = {"0"}
        page = 1
        while True:
            logger.info("正在获取 {} 第 {} 页", pool.title_cn, page)
            params.update(
                size="20", gacha_type=pool.value, page=str(page), lang="zh-cn", end_id=cursor
            )
            batch = self.request(base + "?" + urlencode(params))
            if not batch:
                return tuple(records)
            cursor = batch[-1].id
            if cursor in seen or any(not w.id for w in batch):
                raise ApiError("分页游标缺失或重复")
            seen.add(cursor)
            records.extend(batch)
            page += 1
            sleep(0.5)

    def fetch(self) -> History:
        logs = {pool: self.fetch_pool(pool) for pool in POOLS}
        first = next((records[0] for records in logs.values() if records), None)
        if first is None:
            raise ApiError("没有可导出的抽卡记录")
        return History(uid=first.uid, logs=logs, timezone=self.timezone)
