"""命令行入口：geotruth scan <源文件.esch2|.epcb2>

v0 输出：记录类型清单 + 器件放置表（JSON）。后续检查项（网名—几何一致性、
引脚映射、几何间距、生产包对账）按 docs/ROADMAP.md 迭代。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .extract import placements
from .parse import inventory


def scan(path: str) -> dict:
    p = Path(path)
    return {
        "file": str(p),
        "inventory": inventory(p),
        "placements": [vars(x) for x in placements(p)],
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "scan":
        print(json.dumps(scan(argv[1]), ensure_ascii=False, indent=2))
        return 0
    print("usage: geotruth scan <file.esch2|file.epcb2>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
