import sys
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from loguru import logger
from pydantic import AliasPath, BaseModel, Field
from tqdm import tqdm

from .version import VERSION


class Artifact(BaseModel):
    version: str
    checksum: str = Field(alias="hash", pattern=r"^(md5 )?[a-fA-F0-9]{32}$")
    name: str = Field(alias="pkgName", pattern=r"^[a-zA-Z0-9_.-]+\.zip$")
    registry: str = Field(alias="registryUrl", pattern="^https://")
    project: str = Field(alias="projectName")
    repo: str = Field(alias="repoName")

    @property
    def url(self) -> str:
        return f"{self.registry}/{self.project}/{self.repo}/{self.name}?version={self.version}"


class Release(BaseModel):
    latest: Artifact = Field(validation_alias=AliasPath("data", "list", 0))


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "md5").hexdigest()


def download(artifact: Artifact, directory: Path) -> None:
    target = directory / artifact.name
    expected = artifact.checksum.split()[-1].lower()
    if target.is_file() and checksum(target) == expected:
        return
    with TemporaryDirectory(dir=directory) as folder:
        temp = Path(folder) / artifact.name
        with requests.get(artifact.url, stream=True, timeout=30) as response:
            response.raise_for_status()
            size = int(response.headers.get("content-length", "0"))
            with temp.open("wb") as stream, tqdm(total=size, unit="B", unit_scale=True) as bar:
                for chunk in response.iter_content(65536):
                    bar.update(stream.write(chunk))
        if checksum(temp) != expected:
            raise ValueError("下载文件校验失败")
        temp.replace(target)


def continue_after_update(directory: Path) -> bool:
    response = requests.get(
        "https://sunfkny.coding.net/api/team/sunfkny/anonymity/artifacts/repositories/12991235/packages/3990120/versions?page=1&pageSize=1&type=1",
        timeout=10,
    )
    response.raise_for_status()
    artifact = Release.model_validate_json(response.content).latest
    if artifact.version == VERSION:
        return True
    logger.info("可用版本 {} {}", artifact.version, artifact.url)
    if sys.platform == "win32" and input("是否下载更新? (Y/n) ").lower() in ("", "y"):
        download(artifact, directory)
        logger.info("下载完成，请解压替换文件 {}", directory / artifact.name)
        return input("是否继续运行? (y/N) ").lower() == "y"
    return True
