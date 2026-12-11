"""Read a single optional setting without executing a shell or loading other secrets."""

import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def jev_key() -> str:
    name = "TYPESAFE_API_KEY"
    if os.environ.get(name):
        return os.environ[name].strip()
    try:
        with ENV_FILE.open(encoding="utf-8-sig") as env:
            for line in env:
                key, _, value = line.partition("=")
                if key.strip() == name:
                    return value.strip().strip("'\"")
    except (OSError, UnicodeError):
        pass
    return ""
