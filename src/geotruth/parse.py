"""嘉立创EDA 源文件（.esch2/.epcb2/.epan2）记录解析器。

文件格式（4.1.126 实测）：逐行记录，每行形如
    {"type": "...", "ticket": N}||{...body...}|
即 head JSON 与 body JSON 以 "||" 分隔、行尾带 "|"。本模块只做无损解析，
不解释语义；语义提取见 extract.py。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass
class Record:
    head: dict
    body: dict

    @property
    def type(self) -> str:
        return self.head.get("type", "")


def iter_records(path: str | Path) -> Iterator[Record]:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        line = line.strip()
        if not line or "||" not in line:
            continue
        head_s, body_s = line.split("||", 1)
        body_s = body_s.rstrip("|")
        try:
            head = json.loads(head_s)
            body = json.loads(body_s) if body_s else {}
        except json.JSONDecodeError:
            continue
        if isinstance(body, dict):
            yield Record(head=head, body=body)


def inventory(path: str | Path) -> dict[str, int]:
    """记录类型计数清单 — 判断一份源文件里到底有什么的第一手证据。"""
    counts: dict[str, int] = {}
    for rec in iter_records(path):
        counts[rec.type] = counts.get(rec.type, 0) + 1
    return counts
