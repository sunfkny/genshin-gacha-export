from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from .storage import write_json


def config_key(name: str) -> str:
    return "url" if name == "url" else "FLAG_" + name.upper()


class Config(BaseModel):
    model_config = ConfigDict(
        alias_generator=config_key,
        validate_by_name=True,
        serialize_by_alias=True,
        strict=True,
        extra="allow",
        validate_assignment=True,
    )
    auto_archive: bool = True
    check_update: bool = True
    update_items: bool = True
    show_report: bool = True
    write_xlsx: bool = True
    use_config_url: bool = True
    use_cloudys_log_url: bool = True
    use_log_url: bool = True
    use_clipboard: bool = True
    use_capture: bool = True
    use_capture_binary: str = "CaptureApp.exe"
    uigf_json: bool = True
    url: str = Field(default="", repr=False)

    @classmethod
    def load(cls, path: Path) -> Config:
        if path.exists():
            return cls.model_validate_json(path.read_bytes())
        settings = cls()
        settings.save(path)
        return settings

    def save(self, path: Path) -> None:
        write_json(path, self)
