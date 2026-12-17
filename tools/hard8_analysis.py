#!/usr/bin/env python3
"""HARD8: disposition evidence and raw-versus-dispositioned HARD census.

The script is read-only with respect to check3's finding levels.  For every
board it:

1. loads the geometry with the production loader (including ARC sampled by the
   HARD8 loader fix);
2. runs ``scan_elements`` to obtain the raw geometry findings and counts HARD;
3. builds a copper-island index and calls ``annotate_dispositions``.

The annotation deliberately does not change ``finding.level``.  The analysis
therefore reports raw HARD and dispositioned HARD side by side; a difference
would mean a rule leaked past the documented predicate.  The only HARD -> WARN
transition is the pre-existing full-enclosure POUR keepout test, which is
reported as its own bucket and not presented as a new disposition rule.

Usage (from the repository root):

    PYTHONPATH=src python3 tools/hard8_analysis.py
    PYTHONPATH=src python3 tools/hard8_analysis.py --corpus ../corpus-files
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from geotruth import check3

CORPUS = Path(__file__).resolve().parents[2] / "corpus-files"
OUT = Path(__file__).resolve().parents[1] / "reports"


def _finding_field(detail: dict, key: str):
    return detail.get(key)


def _counts(findings):
    levels = Counter(finding.level for finding in findings)
    dispositions = Counter(finding.detail.get("disposition", "unclassified")
                           for finding in findings)
    return {
        "findings": len(findings),
        "HARD": levels.get("HARD", 0),
        "WARN": levels.get("WARN", 0),
        "INFO": levels.get("INFO", 0),
        "dispositions": dict(sorted(dispositions.items())),
        "multi_label_findings": sum(1 for finding in findings
                                    if finding.detail.get("multi_label_island")),
        "multi_label_hard": sum(1 for finding in findings
                                if finding.level == "HARD"
                                and finding.detail.get("multi_label_island")),
        "pour_outline_unresolved_findings": sum(
            1 for finding in findings
            if finding.detail.get("pour_outline_unresolved")),
        "pour_outline_unresolved_hard": sum(
            1 for finding in findings
            if finding.level == "HARD"
            and finding.detail.get("pour_outline_unresolved")),
        "both_multi_label_and_pour_outline_hard": sum(
            1 for finding in findings
            if finding.level == "HARD"
            and finding.detail.get("multi_label_island")
            and finding.detail.get("pour_outline_unresolved")),
        "preexisting_pour_warn": sum(
            1 for finding in findings
            if finding.level == "WARN"
            and finding.detail.get("tag") == "pour-clearance-assumed"),
    }


def measure_board(path: Path) -> dict:
    elements = check3.load_elements(path)
    # Raw pass: scan_elements is the geometry-level HARD/WARN decision.  It
    # has no island annotation and therefore defines the raw HARD denominator.
    raw_findings = check3.scan_elements(elements,
                                        attach_dispositions=False)
    raw = _counts(raw_findings)
    raw_hard = raw["HARD"]

    island_index = check3.CopperIslandIndex(elements)
    check3.annotate_dispositions(raw_findings, elements, island_index)
    dispositioned = _counts(raw_findings)
    dispositioned_hard = dispositioned["HARD"]

    rows = []
    for finding in raw_findings:
        detail = finding.detail
        rows.append({
            "kind_a": detail.get("kind_a"),
            "primitive_id_a": detail.get("primitive_id_a"),
            "net_a": detail.get("net_a"),
            "kind_b": detail.get("kind_b"),
            "primitive_id_b": detail.get("primitive_id_b"),
            "net_b": detail.get("net_b"),
            "clearance": detail.get("clearance"),
            "co_island": detail.get("co_island"),
            "island_n_labels": detail.get("island_n_labels"),
            "island_size": detail.get("island_size"),
            "multi_label_island": detail.get("multi_label_island"),
            "pour_id": detail.get("pour_id"),
            "containment_margin": detail.get("containment_margin"),
            "pour_outline_unresolved": detail.get("pour_outline_unresolved"),
            "level_before": detail.get("level_before"),
            "level": finding.level,
            "tag": detail.get("tag"),
            "disposition": detail.get("disposition"),
            "disposition_rule": detail.get("disposition_rule"),
        })

    return {
        "board": path.name,
        "elements": len(elements),
        "element_counts": check3.summarize_elements(elements),
        "raw_hard": raw_hard,
        "dispositioned_hard": dispositioned_hard,
        "unchanged_hard": raw_hard == dispositioned_hard,
        "raw": raw,
        "dispositioned": dispositioned,
        "findings": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    boards = []
    rows = []
    for path in sorted(args.corpus.glob("*.epru")):
        measured = measure_board(path)
        boards.append({key: value for key, value in measured.items()
                       if key != "findings"})
        rows.extend({"board": path.name, **row}
                    for row in measured["findings"])
        print(f"{path.name}: raw/dispositioned HARD "
              f"{measured['raw_hard']}/{measured['dispositioned_hard']} "
              f"({measured['dispositioned_hard'] - measured['raw_hard']:+d})",
              file=sys.stderr, flush=True)

    with (OUT / "hard8_findings.csv").open("w", newline="", encoding="utf-8") as fh:
        fieldnames = [
            "board", "kind_a", "primitive_id_a", "net_a", "kind_b",
            "primitive_id_b", "net_b", "clearance", "co_island",
            "island_n_labels", "island_size", "multi_label_island", "pour_id",
            "containment_margin", "pour_outline_unresolved", "level_before",
            "level", "tag", "disposition", "disposition_rule",
        ]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    output = {
        "generated_by": "tools/hard8_analysis.py",
        "corpus": str(args.corpus),
        "heads_up": "disposition labels are evidence annotations; they do not "
                    "change finding.level except the pre-existing POUR keepout rule",
        "boards": boards,
        "totals": {
            "raw_hard": sum(board["raw_hard"] for board in boards),
            "dispositioned_hard": sum(board["dispositioned_hard"] for board in boards),
            "unchanged": all(board["unchanged_hard"] for board in boards),
        },
    }
    (OUT / "hard8_analysis.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())