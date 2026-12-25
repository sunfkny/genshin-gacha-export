import re
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

from loguru import logger
from pydantic import BaseModel

from .models import History, Wish, Wishes


def write_json(path: Path, data: BaseModel) -> None:
    content = data.model_dump_json(indent=4, by_alias=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        source = Path(tmp.name)
    try:
        source.write_text(content, encoding="utf8")
        source.replace(path)
    finally:
        source.unlink(missing_ok=True)


def merge_records(local: Wishes, incoming: Wishes) -> Wishes:
    seen = {w.id for w in local if w.id}
    legacy = Counter((w.time, w.name) for w in local if not w.id)
    additions: list[Wish] = []
    for wish in sorted(incoming, key=lambda w: bool(w.id)):
        if wish.id and wish.id in seen:
            continue
        seen.add(wish.id)
        key = wish.time, wish.name
        if legacy[key]:
            legacy[key] -= 1
        else:
            additions.append(wish)
    return tuple(sorted((*additions, *local), key=lambda w: w.time, reverse=True))


def merge_history(local: History, incoming: History) -> History:
    return History(
        uid=incoming.uid,
        timezone=incoming.timezone if incoming.timezone is not None else local.timezone,
        logs={
            pool: merge_records(local.logs.get(pool, ()), records)
            for pool, records in incoming.pools()
        },
    )


def save_history(directory: Path, incoming: History, stamp: str) -> History:
    path = directory / f"gacha-data-{incoming.uid}.json"
    legacy = directory / f"gachaData-{incoming.uid}.json"
    local = History(uid=incoming.uid, logs={})
    for source in (legacy, path):
        if source.is_file():
            saved = History.model_validate_json(source.read_bytes())
            if saved.uid != incoming.uid:
                raise ValueError("本地记录 UID 不匹配")
            local = merge_history(local, saved)
    incoming = merge_history(local, incoming)
    write_json(directory / f"{path.stem}-{stamp}.json", incoming)
    write_json(path, incoming)
    return incoming


def archive(directory: Path) -> None:
    target = directory / "archive"
    target.mkdir(exist_ok=True)
    for path in directory.iterdir():
        if path.is_file() and re.fullmatch(
            r"(?:(?:(?:UIGF_)?gachaData|(?:uigf-)?gacha-data)-\d+-\d+\.json|(?:gachaExport|gacha-export)-\d+-\d+\.xlsx)",
            path.name,
        ):
            dest = target / path.name
            try:
                if dest.exists():
                    raise FileExistsError(dest)
                path.rename(dest)
            except OSError:
                logger.warning("归档失败，保留原文件 {}", path)
