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
干净输入输出逐字节不变。hook 计数行级回滚（Round TJ，TI 交叉
残留）：一行最终判畸形时只计 ``malformed_record_lines``，该行
已触发的重复键/非有限常量计数回滚，不双计。UTF-16 无 BOM 且
首部中文为主时 NUL 奇偶嗅探失效（Round TJ）：含 NUL 的可疑
UTF-8 文件零记录时二次尝试 UTF-16LE/BE，仍零记录则恢复原
畸形计数披露。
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


_HOOK_KEYS = ("malformed_record_duplicate_keys",
              "malformed_record_nonfinite_constants")

# UTF-16 二次救援整表缓冲的文件大小上限（Round TK）。
_RESCUE_MAX_BYTES = 64 * 1024 * 1024


def _iter_records_encoding(path: Path, encoding: str,
                           stats: dict[str, int] | None
                           ) -> Iterator[Record]:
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
            # hook 计数行级回滚（Round TJ）：head 已触发重复
            # 键/非有限计数、body 却截断时，此前同行双计
            # （duplicate + malformed lines）；现畸形行只计
            # malformed_record_lines 一次，hook 计数回滚到
            # 行首快照。成功行 hook 计数照常保留。
            snapshot = ({key: stats.get(key) for key in _HOOK_KEYS}
                        if stats is not None else None)

            def rollback() -> None:
                if stats is not None and snapshot is not None:
                    for key, value in snapshot.items():
                        if value is None:
                            stats.pop(key, None)
                        else:
                            stats[key] = value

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
                rollback()
                _count(stats, "malformed_record_lines")
                continue
            # head 同 body 须为 dict（Round TF）：此前只验 body，
            # head 为 list/str/int/null 的行让全部入口在
            # Record.type 的 head.get 上 AttributeError 崩溃；
            # 畸形行与 JSON 解码失败行同口径跳过计数，不猜记录。
            if isinstance(head, dict) and isinstance(body, dict):
                yield Record(head=head, body=body)
            else:
                rollback()
                _count(stats, "malformed_record_lines")


def iter_records(path: str | Path,
                 stats: dict[str, int] | None = None
                 ) -> Iterator[Record]:
    path = Path(path)
    encoding = _sniff_encoding(path)
    if encoding != "utf-8":
        yield from _iter_records_encoding(path, encoding, stats)
        return
    # UTF-16 无 BOM 且首部中文为主：NUL 奇偶嗅探失效、按
    # UTF-8 解码整文件零记录（Round TJ，TI 交叉残留）。
    # 仅含 NUL 的可疑文件走缓冲二次尝试，正常 UTF-8 流式
    # 不变；二次尝试零记录时恢复原畸形计数披露，不静默。
    with path.open("rb") as handle:
        suspicious = b"\x00" in handle.read(8192)
    # 救援缓冲上限（Round TK，TJ 交叉残留）：含 NUL 的可疑
    # 文件此前整表 list() 缓冲，超大文件内存无界。超过上限
    # 不走二次尝试、按原编码流式（畸形行计数披露不变）；
    # 正常源文件远小于上限，救援口径不变。
    if suspicious and path.stat().st_size > _RESCUE_MAX_BYTES:
        suspicious = False
    if not suspicious:
        yield from _iter_records_encoding(path, encoding, stats)
        return
    snapshot = dict(stats) if stats is not None else None
    records = list(_iter_records_encoding(path, encoding, stats))
    if records:
        yield from records
        return
    for fallback in ("utf-16-le", "utf-16-be"):
        if stats is not None and snapshot is not None:
            stats.clear()
            stats.update(snapshot)
        records = list(_iter_records_encoding(path, fallback, stats))
        if records:
            yield from records
            return
    # 两次尝试均零记录：重跑原编码恢复畸形行计数披露。
    if stats is not None and snapshot is not None:
        stats.clear()
        stats.update(snapshot)
    yield from _iter_records_encoding(path, encoding, stats)


def inventory(path: str | Path,
              stats: dict[str, int] | None = None) -> dict[str, int]:
    """记录类型计数清单 — 判断一份源文件里到底有什么的第一手证据。"""
    counts: dict[str, int] = {}
    for rec in iter_records(path, stats):
        counts[rec.type] = counts.get(rec.type, 0) + 1
    return counts
