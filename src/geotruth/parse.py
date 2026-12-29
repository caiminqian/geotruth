"""嘉立创EDA 源文件（.esch2/.epcb2/.epan2）记录解析器。

文件格式（4.1.126 实测）：逐行记录，每行形如
    {"type": "...", "ticket": N}||{...body...}|
即 head JSON 与 body JSON 以 "||" 分隔、行尾带 "|"。本模块只做无损解析，
不解释语义；语义提取见 extract.py。

容器面畸形口径（Round TI 横扫）：截断行 / 坏 JSON / 非 dict
head·body / 无 "||" 的非空行跳过并计数
``malformed_record_lines``（此前静默丢弃，截断文件会静默少报）；
重复 JSON 键保留后值（与既有 json 语义一致）但计数
``malformed_record_duplicate_keys``；NaN/Infinity 常量保留值
（下游严格判定计数）但计数 ``malformed_record_nonfinite_constants``。
深嵌套 JSON 的 RecursionError 与超长整数的 ValueError（int 位数
上限）此前裸崩全部入口，现与坏 JSON 同口径跳过计数。UTF-8 BOM
此前让首条记录静默丢失、UTF-16 整文件静默零记录，现嗅探编码
救援（BOM / NUL 奇偶）；流式逐行读，不再整文件读入+splitlines
双份内存。``stats`` 为可选 out-param，非零才由调用方带动态键，
干净输入输出逐字节不变。
"""

from __future__ import annotations

import json
import math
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


def _count(stats: dict[str, int] | None, key: str) -> None:
    if stats is not None:
        stats[key] = stats.get(key, 0) + 1


def _sniff_encoding(path: Path) -> str:
    """按文件头嗅探编码：UTF-16 BOM / 无 BOM NUL 奇偶 / UTF-8。

    源文件正常为 UTF-8；UTF-8 BOM 用 utf-8-sig 剥除（否则首行
    head 带 \\ufeff 解码失败、首条记录静默丢失）。UTF-16（带或
    不带 BOM）此前按 UTF-8 replace 解码成垃圾、整文件静默零
    记录，与 TG 的 BOM/PnP CSV 同族救援。
    """
    with path.open("rb") as handle:
        head = handle.read(8192)
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    if head.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if len(head) >= 4:
        even_nuls = sum(1 for i in range(0, len(head), 2)
                        if head[i] == 0)
        odd_nuls = sum(1 for i in range(1, len(head), 2)
                       if head[i] == 0)
        pairs = len(head) // 2
        # ASCII 为主的 UTF-16LE：奇位多为 NUL、偶位鲜有；
        # UTF-16BE 相反。要求过半且对侧近零，避免误判含
        # 少量 NUL 的 UTF-8 垃圾文件。
        if odd_nuls > pairs // 2 and even_nuls * 8 < pairs:
            return "utf-16-le"
        if even_nuls > pairs // 2 and odd_nuls * 8 < pairs:
            return "utf-16-be"
    return "utf-8"


def iter_records(path: str | Path,
                 stats: dict[str, int] | None = None
                 ) -> Iterator[Record]:
    path = Path(path)
    encoding = _sniff_encoding(path)

    def pairs_hook(pairs: list) -> dict:
        obj: dict = {}
        for key, value in pairs:
            if key in obj:
                _count(stats, "malformed_record_duplicate_keys")
            obj[key] = value
        return obj

    def constant_hook(name: str) -> float:
        _count(stats, "malformed_record_nonfinite_constants")
        return {"NaN": math.nan, "Infinity": math.inf,
                "-Infinity": -math.inf}[name]

    with path.open(encoding=encoding, errors="replace") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            if "||" not in line:
                _count(stats, "malformed_record_lines")
                continue
            head_s, body_s = line.split("||", 1)
            body_s = body_s.rstrip("|")
            try:
                head = json.loads(head_s,
                                  object_pairs_hook=pairs_hook,
                                  parse_constant=constant_hook)
                body = (json.loads(body_s,
                                   object_pairs_hook=pairs_hook,
                                   parse_constant=constant_hook)
                        if body_s else {})
            except (ValueError, RecursionError):
                # JSONDecodeError（ValueError 子类）、超长整数
                # 位数上限 ValueError、深嵌套 RecursionError
                # 同口径：畸形行跳过计数，不裸崩整批。
                _count(stats, "malformed_record_lines")
                continue
            # head 同 body 须为 dict（Round TF）：此前只验 body，
            # head 为 list/str/int/null 的行让全部入口在
            # Record.type 的 head.get 上 AttributeError 崩溃；
            # 畸形行与 JSON 解码失败行同口径跳过计数，不猜记录。
            if isinstance(head, dict) and isinstance(body, dict):
                yield Record(head=head, body=body)
            else:
                _count(stats, "malformed_record_lines")


def inventory(path: str | Path,
              stats: dict[str, int] | None = None) -> dict[str, int]:
    """记录类型计数清单 — 判断一份源文件里到底有什么的第一手证据。"""
    counts: dict[str, int] = {}
    for rec in iter_records(path, stats):
        counts[rec.type] = counts.get(rec.type, 0) + 1
    return counts
