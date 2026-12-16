#!/usr/bin/env python3
"""HARD7 residual-HARD analysis: multi-label copper islands and POUR semantics.

Read-only with respect to check3.  Produces:

* ``reports/hard7_islands.csv``  -- one row per reconstructed copper island;
  columns are board, stable island key, size, distinct labelled-net count, the
  distinct net labels, element-kind counts and the number of HARD findings
  wholly inside that island.
* ``reports/hard7_analysis.json`` -- compact per-board counters and the POUR /
  POURED record audit.

The union-find result is deliberately not called a net identity: it is a
geometric reconstruction of touching copper, and every HARD pair is retained.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from geotruth import check3
from geotruth.check3 import Circle, Polygon, Segment
from geotruth.parse import iter_records

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hard6_experiment import (CENTER_MATCH_TOL, RawIndex,
                              _index_elements, reconstruct_touching_copper,
                              _resolve_indexed)

CORPUS = Path(__file__).resolve().parents[2] / "corpus-files"
OUT = Path(__file__).resolve().parents[1] / "reports"


def centre(element):
    if isinstance(element, Segment):
        return ((element.a[0] + element.b[0]) / 2.0,
                (element.a[1] + element.b[1]) / 2.0)
    if isinstance(element, Circle):
        return element.center
    return element.center()


def island_key(edges, labels, kinds, size):
    # Stable across runs for identical input: the element signature is part of
    # the key; labels are sorted to make the key readable in an audit.
    sig = "|".join(f"{k[0]}:{k[1]}:{k[2]}" for k in edges)
    digest = hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]
    return f"{digest}:{size}:{len(labels)}"


def parse_poured_id(raw_id):
    try:
        value = json.loads(raw_id)
    except (TypeError, ValueError):
        return None
    if isinstance(value, list) and len(value) > 1:
        return str(value[1])
    return str(value)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    boards = {}
    island_rows = []
    all_islands = []
    pour_audit = {}

    for path in sorted(CORPUS.glob("*.epru")):
        name = path.name
        elements = check3.load_elements(path)
        findings = [f for f in check3.scan_elements(elements) if f.level == "HARD"]
        raw = RawIndex.load(path)

        dsu, contact_pairs, boxes = reconstruct_touching_copper(elements)
        roots = [dsu.find(i) for i in range(len(elements))]
        components = {}
        for i, element in enumerate(elements):
            root = roots[i]
            c = components.setdefault(
                root,
                {"size": 0, "labels": set(), "kinds": Counter(), "edges": []})
            c["size"] += 1
            c["labels"].add(element.net)
            c["kinds"][element.kind] += 1
            c["edges"].append((element.kind, element.primitive_id, element.net))
        for c in components.values():
            c["edges"].sort()
            c["n_labels"] = len(c["labels"])

        index = _index_elements(elements)

        def resolve(kind, primitive_id, key):
            candidate, distance = _resolve_indexed(
                index, kind, primitive_id,
                {"a": detail_dummy["center_a"], "b": detail_dummy["center_b"]}[key],
                detail_dummy[f"net_{key}"])
            return candidate if candidate is not None and distance <= CENTER_MATCH_TOL else None

        detail_dummy = {}
        finding_rows = []
        for finding in findings:
            detail_dummy = finding.detail
            ia = resolve(detail_dummy["kind_a"], detail_dummy["primitive_id_a"], "a")
            ib = resolve(detail_dummy["kind_b"], detail_dummy["primitive_id_b"], "b")
            row = {
                "kind_a": detail_dummy["kind_a"],
                "kind_b": detail_dummy["kind_b"],
                "net_a": detail_dummy["net_a"],
                "net_b": detail_dummy["net_b"],
                "id_a": detail_dummy["primitive_id_a"],
                "id_b": detail_dummy["primitive_id_b"],
                "center_a": detail_dummy["center_a"],
                "center_b": detail_dummy["center_b"],
                "clearance": detail_dummy["clearance"],
                "containment_margin": detail_dummy.get("containment_margin"),
                "tag": detail_dummy.get("tag"),
                "level": detail_dummy.get("level", finding.level),
            }
            if ia is not None:
                row["index_a"] = ia
                row["component_a"] = int(roots[ia])
                row["component_a_size"] = components[roots[ia]]["size"]
                row["component_a_n_labels"] = components[roots[ia]]["n_labels"]
            if ib is not None:
                row["index_b"] = ib
                row["component_b"] = int(roots[ib])
                row["component_b_size"] = components[roots[ib]]["size"]
                row["component_b_n_labels"] = components[roots[ib]]["n_labels"]
            if ia is not None and ib is not None and roots[ia] == roots[ib]:
                row["co_island"] = True
                row["island_n_labels"] = components[roots[ia]]["n_labels"]
                row["island_size"] = components[roots[ia]]["size"]
            else:
                row["co_island"] = False
            if (detail_dummy["kind_a"] == "POUR" and ia is not None
                    and ib is not None):
                row["pour_id"] = elements[ia].primitive_id
                row["foreign_kind"] = elements[ib].kind
                row["foreign_id"] = elements[ib].primitive_id
                row["margin_metric"] = check3._pour_containment_margin(
                    elements[ib], elements[ia])
            elif (detail_dummy["kind_b"] == "POUR" and ib is not None
                    and ia is not None):
                row["pour_id"] = elements[ib].primitive_id
                row["foreign_kind"] = elements[ia].kind
                row["foreign_id"] = elements[ia].primitive_id
                row["margin_metric"] = check3._pour_containment_margin(
                    elements[ia], elements[ib])
            finding_rows.append(row)

        # ---- island inventory -------------------------------------------------
        board_islands = []
        for root, c in sorted(components.items(), key=lambda kv: (-kv[1]["size"], kv[0])):
            hard = [row for row in finding_rows if row.get("co_island")
                    and row.get("component_a") == root]
            row = {
                "board": name,
                "key": island_key(c["edges"], sorted(c["labels"]), c["kinds"], c["size"]),
                "size": c["size"],
                "n_labels": c["n_labels"],
                "labels": sorted(c["labels"]),
                "kinds": dict(c["kinds"]),
                "hard_findings": len(hard),
                "hard_pairs": [
                    {
                        "nets": [f["net_a"], f["net_b"]],
                        "kinds": [f["kind_a"], f["kind_b"]],
                        "clearance": f["clearance"],
                    }
                    for f in hard
                ],
            }
            board_islands.append(row)
            island_rows.append(row)
            all_islands.append(row)
        for row in finding_rows:
            if not row.get("co_island"):
                row["left_component_n_labels"] = row.get("component_a_n_labels")
                row["right_component_n_labels"] = row.get("component_b_n_labels")
                if (row.get("component_a_n_labels") in (None, 1)
                        and row.get("component_b_n_labels") in (None, 1)):
                    row["co_island_class"] = "both_endpoints_single_label_or_unresolved"
                elif (row.get("component_a_n_labels") == 1
                        or row.get("component_b_n_labels") == 1):
                    row["co_island_class"] = "one_endpoint_in_multi_label_island"
                elif (row.get("component_a_n_labels") not in (None, 1)
                        and row.get("component_b_n_labels") not in (None, 1)):
                    row["co_island_class"] = "both_endpoints_in_multi_label_islands"
                else:
                    row["co_island_class"] = "unresolved_component"

        # ---- POUR / POURED audit ---------------------------------------------
        pours = list(raw.records.get("POUR", {}).values())
        poured_records = []
        for rec in iter_records(path):
            if rec.type == "POURED":
                qid = parse_poured_id(str(rec.head.get("id")))
                if qid is not None:
                    poured_records.append((qid, rec.body))

        poured_ids = {qid for qid, _ in poured_records}
        poured_by_id = dict(poured_records)
        fill_polygons = []
        for qid, body in poured_records:
            pf = body.get("pourFill") or []
            fill_polygons.append((len(pf), sum(1 for poly in pf
                                               if isinstance(poly.get("path"), (list, str)))))
        board_islands_pour = []
        for root, c in components.items():
            hard = [r for r in finding_rows if r.get("co_island")
                    and r.get("component_a") == root]
            if c["n_labels"] > 1:
                board_islands_pour.append((root, c, hard))
        board_pour = {
            "pour_records": len(pours),
            "poured_records": len(poured_records),
            "poured_ids_matched_to_pour": len(poured_ids & set(raw.records.get("POUR", {}).keys())),
            "poured_ids": sorted(poured_ids),
            "pour_net_values": sorted({str(p.get("netName", "")) for p in pours}),
            "pour_layers": sorted({p.get("layerId") for p in pours}),
            "pour_types": sorted({json.dumps(p.get("pourType"), sort_keys=True)
                                  for p in pours}),
            "keep_island_values": sorted({repr(p.get("keepIsland")) for p in pours}),
            "pour_width_values": sorted({p.get("width") for p in pours}),
            "pour_top_level_keys": sorted({k for p in pours for k in p}),
            "pourFill_polygon_counts": [n for n, _ in fill_polygons],
            "pourFill_record_count": len(fill_polygons),
            "fill_polygon_count_sum": sum(n for n, _ in fill_polygons),
            "poured_body_keys_top_level": sorted({k for _, b in poured_records for k in b}),
            "poured_fill_keys": sorted({k for _, b in poured_records
                                        for poly in (b.get("pourFill") or [])
                                        for k in poly}),
        }
        hard_pour_margins = [r["margin_metric"] for r in finding_rows
                             if "margin_metric" in r]
        pour_audit[name] = {
            **board_pour,
            "hard_pour_pairs": len(hard_pour_margins),
            "hard_pour_margin_missing": sum(1 for m in hard_pour_margins
                                            if m is None),
            "hard_pour_margin_negative": sum(1 for m in hard_pour_margins
                                             if m is not None and m < 0),
            "hard_pour_margin_0_to_6": sum(1 for m in hard_pour_margins
                                           if m is not None and 0 <= m < 6.0),
            "hard_pour_margin_at_least_6": sum(1 for m in hard_pour_margins
                                               if m is not None and m >= 6.0),
            "hard_pour_foreign_kinds": dict(Counter(
                r.get("foreign_kind") for r in finding_rows
                if "margin_metric" in r)),
            "hard_pour_by_foreign_kind": {
                fk: {
                    "missing": sum(1 for r in finding_rows
                                   if "margin_metric" in r and r.get("foreign_kind") == fk
                                   and r["margin_metric"] is None),
                    "negative": sum(1 for r in finding_rows
                                    if "margin_metric" in r and r.get("foreign_kind") == fk
                                    and r["margin_metric"] is not None
                                    and r["margin_metric"] < 0),
                    "margins_0_6": sum(1 for r in finding_rows
                                       if "margin_metric" in r and r.get("foreign_kind") == fk
                                       and r["margin_metric"] is not None
                                       and 0 <= r["margin_metric"] < 6),
                    "at_least_6": sum(1 for r in finding_rows
                                      if "margin_metric" in r and r.get("foreign_kind") == fk
                                      and r["margin_metric"] is not None
                                      and r["margin_metric"] >= 6),
                }
                for fk in sorted({r.get("foreign_kind") for r in finding_rows
                                  if "margin_metric" in r})
            },
        }

        co = Counter(row.get("island_n_labels") for row in finding_rows if row.get("co_island"))
        non_co = Counter(row.get("co_island_class") for row in finding_rows
                         if not row.get("co_island"))
        boards[name] = {
            "elements": len(elements),
            "findings": len(findings),
            "components": len(components),
            "multi_label_components": sum(1 for c in components.values() if len(c["labels"]) > 1),
            "single_label_components": sum(1 for c in components.values() if len(c["labels"]) == 1),
            "max_labels_in_component": max(c["n_labels"] for c in components.values()),
            "component_label_hist": dict(sorted(Counter(c["n_labels"] for c in components.values()).items())),
            "components_ge_10": sum(1 for c in components.values() if c["size"] >= 10),
            "largest_component": max(c["size"] for c in components.values()),
            "hard_co_island": sum(co.values()),
            "hard_co_island_label_hist": dict(sorted(co.items())),
            "hard_not_co_island_class": dict(sorted(non_co.items())),
            "single_label_component_elements": sum(c["size"] for c in components.values() if c["n_labels"] == 1),
            "multi_label_component_elements": sum(c["size"] for c in components.values() if c["n_labels"] > 1),
        }
        # handy raw arrays inserted into the JSON (keyed per island for audit scripts)
        boards[name]["_islands"] = board_islands
        boards[name]["_findings"] = finding_rows
        print(f"{name}: {len(elements)} elements, {len(components)} islands, "
              f"{len(findings)} HARD, {sum(co.values())} co-island",
              file=sys.stderr, flush=True)

    with (OUT / "hard7_findings.csv").open("w", newline="", encoding="utf-8") as fh:
        fieldnames = ["board", "kind_a", "kind_b", "net_a", "net_b", "id_a", "id_b",
                      "center_a_x", "center_a_y", "center_b_x", "center_b_y",
                      "clearance", "co_island", "island_size", "island_n_labels",
                      "containment_margin", "tag"]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for board_name, board in boards.items():
            for row in board["_findings"]:
                writer.writerow({
                    "board": board_name,
                    "kind_a": row["kind_a"], "kind_b": row["kind_b"],
                    "net_a": row["net_a"], "net_b": row["net_b"],
                    "id_a": row["id_a"], "id_b": row["id_b"],
                    "center_a_x": row["center_a"][0], "center_a_y": row["center_a"][1],
                    "center_b_x": row["center_b"][0], "center_b_y": row["center_b"][1],
                    "clearance": row["clearance"],
                    "co_island": row["co_island"],
                    "island_size": row.get("island_size"),
                    "island_n_labels": row.get("island_n_labels"),
                    "containment_margin": row.get("containment_margin"),
                    "tag": row.get("tag"),
                })

    with (OUT / "hard7_islands.csv").open("w", newline="", encoding="utf-8") as fh:
        fieldnames = ["board", "key", "size", "n_labels", "labels", "kinds",
                      "hard_findings", "hard_pairs"]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in all_islands:
            writer_row = {
                "board": row["board"], "key": row["key"], "size": row["size"],
                "n_labels": row["n_labels"],
                "labels": "|".join(row["labels"]),
                "kinds": json.dumps(row["kinds"], ensure_ascii=False, sort_keys=True),
                "hard_findings": row["hard_findings"],
                "hard_pairs": json.dumps(row["hard_pairs"], ensure_ascii=False),
            }
            writer.writerow(writer_row)

    compact_boards = {}
    for name, board in boards.items():
        compact_boards[name] = {k: v for k, v in board.items() if k not in ("_islands", "_findings")}
    output = {
        "generated_by": "tools/hard7_analysis.py",
        "corpus": str(CORPUS),
        "total_hard": sum(b["findings"] for b in boards.values()),
        "total_islands": len(island_rows),
        "boards": compact_boards,
        "pour_audit": pour_audit,
    }
    (OUT / "hard7_analysis.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({name: {k: v for k, v in b.items()
                              if k not in ("_islands", "_findings")}
                      for name, b in boards.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
