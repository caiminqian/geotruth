"""命令行入口：geotruth scan|check1 <源文件>

scan：记录类型清单 + 器件放置表（JSON）。
check1：检查①（网络名与几何连通一致性），输出 Finding 列表（JSON）。
后续检查项（引脚映射、几何间距、生产包对账）按 docs/ROADMAP.md 迭代。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .check1 import check_connectivity
from .extract import placements
from .parse import inventory


def scan(path: str) -> dict:
    p = Path(path)
    return {
        "file": str(p),
        "inventory": inventory(p),
        "placements": [vars(x) for x in placements(p)],
    }


def check1(path: str) -> dict:
    p = Path(path)
    return {
        "file": str(p),
        "findings": [f.to_dict() for f in check_connectivity(p)],
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "scan":
        print(json.dumps(scan(argv[1]), ensure_ascii=False, indent=2))
        return 0
    if len(argv) == 2 and argv[0] == "check1":
        print(json.dumps(check1(argv[1]), ensure_ascii=False, indent=2))
        return 0
    print("usage: geotruth scan <file.esch2|file.epcb2>\n"
          "       geotruth check1 <file.esch2>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
