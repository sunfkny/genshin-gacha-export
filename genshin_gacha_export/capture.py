import subprocess
from pathlib import Path

from .sources import clipboard_url


def capture(binary: Path) -> str | None:
    if not binary.is_file():
        return None
    subprocess.run([str(binary)], check=True)
    return clipboard_url()
