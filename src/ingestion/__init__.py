"""Source adapters return bytes without modifying them."""

from pathlib import Path
from typing import Protocol


class Extractor(Protocol):
    def extract(self) -> bytes: ...


class JsonExtractor:
    def __init__(self, path: Path):
        self.path = path

    def extract(self) -> bytes:
        return self.path.read_bytes()
