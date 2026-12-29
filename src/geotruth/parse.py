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
        # type 只认字符串（Round TF）：list/dict 型 type 曾让
        # inventory 以 unhashable key 崩溃；非字符串按无类型
        # 处理，与未知记录类型同口径跳过语义层。
        # head 非 dict 守卫（Round TG，TF 交叉残留）：Record
        # 可被直接构造绕过 iter_records 的 dict 校验，
        # head=list/str 时 .get 裸崩；按无类型处理。
        if not isinstance(self.head, dict):
            return ""
        value = self.head.get("type", "")
        return value if isinstance(value, str) else ""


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
        # head 同 body 须为 dict（Round TF）：此前只验 body，
        # head 为 list/str/int/null 的行让全部入口在
        # Record.type 的 head.get 上 AttributeError 崩溃；
        # 畸形行与 JSON 解码失败行同口径跳过，不猜记录。
        if isinstance(head, dict) and isinstance(body, dict):
            yield Record(head=head, body=body)


def inventory(path: str | Path) -> dict[str, int]:
    """记录类型计数清单 — 判断一份源文件里到底有什么的第一手证据。"""
    counts: dict[str, int] = {}
    for rec in iter_records(path):
        counts[rec.type] = counts.get(rec.type, 0) + 1
    return counts
