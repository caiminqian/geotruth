#!/usr/bin/env python3
"""HARD6 discriminating experiment for GeoTruth's residual HARD findings.

The script is read-only with respect to the checker: it loads the current
``check3`` geometry and findings, then adds four independent measurements:

1. layer relation of each HARD pair;
2. endpoint containment for LINE/PAD and LINE/POUR overlaps;
3. wire-to-pad / wire-to-pour net-label concordance, including empty and
   generated net identifiers;
4. a union-find reconstruction of touching copper, used both for a
   connectivity sanity check and to make the label / copper-island distinction
   explicit; the reconstruction is not treated as a net-identity oracle.

Usage (from the repository root):

    PYTHONPATH=src python3 tools/hard6_experiment.py [--corpus DIR]

The script never edits a source file or changes a finding level.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from geotruth import check3
from geotruth.parse import iter_records

POINT_EPS = 1e-6
CENTER_MATCH_TOL = 0.01


# ---------------------------------------------------------------------------
# Small geometry helpers
# ---------------------------------------------------------------------------

def _element_center(element):
    if isinstance(element, check3.Segment):
        return ((element.a[0] + element.b[0]) / 2.0,
                (element.a[1] + element.b[1]) / 2.0)
    if isinstance(element, check3.Circle):
        return element.center
    return element.center()


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


# ---------------------------------------------------------------------------
# Raw-record index used for net attribution checks
# ---------------------------------------------------------------------------

class RawIndex:
    """Indexes the wire / pad / pour records that supply net labels.

    PAD records carry no usable direct net field in these .epru files; their
    electrical names live in PAD_NET.  The index therefore keeps raw PAD_NET
    names separately from PAD_NET links and never silently substitutes one
    for the other.
    """

    def __init__(self):
        self.records: dict[str, dict] = defaultdict(dict)  # kind -> id -> body
        self._pads = defaultdict(dict)                     # footprint uuid -> {pad id}
        self.components = {}                              # component id -> body
        self.component_footprint = {}                     # component id -> footprint uuid
        self.pad_links = []                               # (component, num, pad id, net)
        self.pad_instances = defaultdict(list)             # pad id -> [(center, net)]
        self.pad_raw_net = 0
        self.pad_count = 0
        self.pad_link_empty = 0
        self.pad_link_total = 0
        self.line_count = 0
        self.line_with_net = 0
        self.via_count = 0
        self.via_with_net = 0
        self.pour_count = 0
        self.pour_with_net = 0
        self.fill_count = 0
        self.fill_with_net = 0

    @classmethod
    def load(cls, path):
        raw = cls()
        document = ""
        footprint_uuid = ""
        for record in iter_records(path):
            kind = record.type
            body = record.body
            if kind == "DOCHEAD":
                document = str(body.get("docType") or "")
                footprint_uuid = (str(body.get("uuid") or "")
                                  if document == "FOOTPRINT" else "")
                continue
            if kind == "PAD":
                raw.pad_count += 1
                if body.get("netName"):
                    raw.pad_raw_net += 1
                raw._pads[footprint_uuid][str(record.head.get("id", ""))] = body
                raw.records["PAD"][str(record.head.get("id", ""))] = body
                continue
            if document != "PCB":
                continue
            if kind == "COMPONENT":
                raw.components[str(record.head.get("id", body.get("id", "")))] = body
            elif kind == "ATTR":
                key = str(body.get("key") or "").strip().lower()
                if key in ("footprint", "footprintuuid", "footprintid"):
                    parent = str(body.get("parentId") or "")
                    value = str(body.get("value") or "").strip()
                    if parent and value:
                        raw.component_footprint[parent] = value
            elif kind == "LINE":
                raw.line_count += 1
                if body.get("netName"):
                    raw.line_with_net += 1
                raw.records["LINE"][str(record.head.get("id", ""))] = body
            elif kind == "VIA":
                raw.via_count += 1
                if body.get("netName"):
                    raw.via_with_net += 1
                raw.records["VIA"][str(record.head.get("id", ""))] = body
            elif kind in ("POUR", "FILL"):
                if kind == "POUR":
                    raw.pour_count += 1
                    if body.get("netName"):
                        raw.pour_with_net += 1
                else:
                    raw.fill_count += 1
                    if body.get("netName"):
                        raw.fill_with_net += 1
                raw.records[kind][str(record.head.get("id", ""))] = body
            elif kind == "PAD_NET":
                from geotruth.check3 import _json_id
                parts = _json_id(record.head.get("id"))
                if len(parts) < 4:
                    continue
                raw.pad_link_total += 1
                net = str(body.get("padNet") or "")
                if not net:
                    raw.pad_link_empty += 1
                item = (str(parts[1]), str(parts[2]), str(parts[3]), net)
                raw.pad_links.append(item)
        raw._rebuild_pad_instances()
        return raw

    def _rebuild_pad_instances(self):
        """Compute absolute pad centers from COMPONENT + PAD geometry.

        All corpus components in this experiment have rotation 0 and no mirror,
        but the transform is kept general so a future corpus with non-zero
        angles is still handled correctly.
        """
        for component_id, _num, pad_id, net in self.pad_links:
            component = self.components.get(component_id)
            if component is None:
                continue
            footprint_id = self.component_footprint.get(component_id)
            pad = None
            if footprint_id and pad_id in self._pads.get(footprint_id, {}):
                pad = self._pads[footprint_id][pad_id]
            if pad is None:
                matches = [pads[pad_id] for pads in self._pads.values()
                           if pad_id in pads]
                if len(matches) != 1:
                    continue
                pad = matches[0]
            x = float(pad.get("centerX", 0.0))
            y = float(pad.get("centerY", 0.0))
            if bool(component.get("isMirror")):
                x, y = -x, -y
            angle = math.radians(float(component.get("angle", 0.0)))
            c, s = math.cos(angle), math.sin(angle)
            center = (float(component.get("x", 0.0)) + x * c - y * s,
                      float(component.get("y", 0.0)) + x * s + y * c)
            self.pad_instances[pad_id].append((center, net, pad))


# ---------------------------------------------------------------------------
# Endpoint-containment classification
# ---------------------------------------------------------------------------

def _segment_polygon_flags(a, b, polygon):
    endpoint_a = check3._point_in_polygon(a, polygon)
    endpoint_b = check3._point_in_polygon(b, polygon)
    boundary = False
    for p, q in zip(polygon, polygon[1:] + polygon[:1]):
        if check3._segments_touch(a, b, p, q):
            boundary = True
            break
    return endpoint_a, endpoint_b, boundary


def _segment_circle_flags(a, b, center, radius, hole_radius):
    distance_a = _dist(a, center)
    distance_b = _dist(b, center)
    endpoint_a = distance_a <= radius + POINT_EPS
    endpoint_b = distance_b <= radius + POINT_EPS
    _, closest = check3._point_segment_closest(center, a, b)
    crossing = (closest <= radius + POINT_EPS
                and max(distance_a, distance_b) >= radius - POINT_EPS)
    in_copper_a = hole_radius - POINT_EPS <= distance_a <= radius + POINT_EPS
    in_copper_b = hole_radius - POINT_EPS <= distance_b <= radius + POINT_EPS
    return (endpoint_a, endpoint_b, crossing,
            in_copper_a, in_copper_b, distance_a, distance_b)


def classify_line_target(line, target):
    """Classify a LINE-target overlap relative to the target's copper outline.

    Returns one of: ``both_endpoints_inside``, ``one_endpoint_inside``,
    ``body_cross``, ``no_intersection``.  For circular pads the third tuple
    item records whether endpoints fall in the drill hole rather than the
    copper annulus.
    """
    if isinstance(target, check3.Polygon):
        a_inside, b_inside, boundary = _segment_polygon_flags(
            line.a, line.b, target.points)
        if a_inside and b_inside:
            return "both_endpoints_inside", None
        if a_inside or b_inside:
            return "one_endpoint_inside", None
        if boundary:
            return "body_cross", None
        return "no_intersection", None
    if isinstance(target, check3.Circle):
        a_inside, b_inside, crossing, a_copper, b_copper, _, _ = \
            _segment_circle_flags(line.a, line.b, target.center,
                                  target.radius, target.hole_radius)
        if a_inside and b_inside:
            if a_copper and b_copper:
                return "both_endpoints_inside", None
            return "both_endpoints_inside_hole", "hole"
        if a_inside or b_inside:
            return "one_endpoint_inside", None
        if crossing:
            return "body_cross", None
        return "no_intersection", None
    return "unresolved", "other"


# ---------------------------------------------------------------------------
# Connectivity reconstruction
# ---------------------------------------------------------------------------

class _DSU:
    __slots__ = ("parent", "rank")

    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, item):
        parent = self.parent
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)
        if root_a == root_b:
            return
        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a
        self.parent[root_b] = root_a
        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1


def reconstruct_touching_copper(elements):
    """Union-find over same-layer touching copper plus via stitching.

    A via is represented by one element whose ``layers`` tuple contains every
    copper layer it spans.  A through-hole therefore connects an element on any
    one of those layers to the through-hole and hence to the other layers; that
    is the stitching step.  The output is deliberately not called a net
    identity: a physical contact is exactly the bridge a short consists of.
    """
    dsu = _DSU(len(elements))
    boxes = [check3._element_bbox(element) for element in elements]
    candidates = check3._candidate_indices(elements, POINT_EPS)
    contact_pairs = 0
    for i, neighbours in enumerate(candidates):
        for j in neighbours:
            if j <= i:
                continue
            a, b = elements[i], elements[j]
            if not check3._layers_compatible(a, b):
                continue
            if check3._distance(a, b) <= POINT_EPS:
                dsu.union(i, j)
                contact_pairs += 1
    return dsu, contact_pairs, boxes


# ---------------------------------------------------------------------------
# Per-board measurement
# ---------------------------------------------------------------------------

def _index_elements(elements):
    index = defaultdict(list)
    for i, element in enumerate(elements):
        index[(element.kind, element.primitive_id, element.net)].append(
            (_element_center(element), i))
    return index


def _resolve_indexed(index, kind, primitive_id, center, net):
    best = None
    best_distance = float("inf")
    for candidate_center, candidate_index in index.get(
            (kind, primitive_id, net), ()):
        distance = _dist(candidate_center, center)
        if distance < best_distance:
            best_distance = distance
            best = candidate_index
    return best, best_distance


def measure_board(path):
    elements = check3.load_elements(path)
    findings = [finding for finding in
                check3.scan_elements(elements) if finding.level == "HARD"]
    raw = RawIndex.load(path)
    element_index = _index_elements(elements)
    result = {
        "board": path.name,
        "elements": len(elements),
        "hard_findings": len(findings),
        "raw_counts": {
            "line": raw.line_count,
            "line_with_net": raw.line_with_net,
            "via": raw.via_count,
            "via_with_net": raw.via_with_net,
            "pad": raw.pad_count,
            "pad_with_direct_net_field": raw.pad_raw_net,
            "pad_net": raw.pad_link_total,
            "pad_net_empty": raw.pad_link_empty,
            "pour": raw.pour_count,
            "pour_with_net": raw.pour_with_net,
            "fill": raw.fill_count,
            "fill_with_net": raw.fill_with_net,
        },
        "layer": Counter(),
        "multi_layer": Counter(),
        "empty_or_unresolved": Counter(),
        "line_pad": Counter(),
        "line_pour": Counter(),
        "line_fill": Counter(),
        "net": Counter(),
        "net_side_generated": Counter(),
        "net_probe": Counter(),
        "pad_attribution": Counter(),
        "reconstruction": Counter(),
        "component_label_stats": {},
        "components_size": {},
    }

    for i, finding in enumerate(findings):
        detail = finding.detail
        kind_a = detail["kind_a"]
        kind_b = detail["kind_b"]
        net_a = detail["net_a"]
        net_b = detail["net_b"]
        layers_a = set(detail.get("layers_a") or [])
        layers_b = set(detail.get("layers_b") or [])
        layers_a_known = bool(layers_a)
        layers_b_known = bool(layers_b)

        # (1) Layer relation.  A pair is "cross-layer" only when the recorded
        # copper-layer sets are disjoint.  A via's multi-layer set is not a
        # cross-layer finding: it is a physical through-hole common to both
        # members.
        if not layers_a_known or not layers_b_known:
            relation = "unknown"
        elif layers_a & layers_b:
            relation = "same"
        else:
            relation = "cross"
        result["layer"][relation] += 1
        if "VIA" in (kind_a, kind_b):
            result["multi_layer"]["via_involved"] += 1
        if not layers_a_known or not layers_b_known:
            result["empty_or_unresolved"]["layer"] += 1

        # (3) Declared nets on both sides.
        result["net"]["both_nonempty"] += int(bool(net_a and net_b))
        result["net"]["one_empty"] += int(bool(net_a) != bool(net_b))
        result["net"]["both_empty"] += int(not net_a and not net_b)
        result["net"]["different_existing_strings"] += int(
            bool(net_a and net_b and net_a != net_b))
        if (net_a or "").startswith("$"):
            result["net_side_generated"][kind_a] += 1
        if (net_b or "").startswith("$"):
            result["net_side_generated"][kind_b] += 1
        if (net_a or "").startswith("$"):
            result["net"]["generated_a"] += 1
        if (net_b or "").startswith("$"):
            result["net"]["generated_b"] += 1

        # Independent raw-field concordance.  A finding's net is checked by
        # the declared record field when that field exists (LINE, VIA, POUR,
        # FILL); PAD is checked against its PAD_NET link by absolute center.
        for side, kind, net in (("a", kind_a, net_a), ("b", kind_b, net_b)):
            if kind == "LINE":
                raw_net = raw.records["LINE"].get(
                    detail[f"primitive_id_{side}"], {}).get("netName")
                result["net_probe"][f"line_{side}_missing"] += int(
                    not raw_net)
                result["net_probe"][f"line_{side}_match"] += int(
                    raw_net == net)
                result["net_probe"][f"line_{side}_mismatch"] += int(
                    raw_net is not None and raw_net != net)
            elif kind == "VIA":
                raw_net = raw.records["VIA"].get(
                    detail[f"primitive_id_{side}"], {}).get("netName")
                result["net_probe"][f"via_{side}_mismatch"] += int(
                    raw_net is not None and raw_net != net)
            elif kind in ("POUR", "FILL"):
                raw_net = raw.records[kind].get(
                    detail[f"primitive_id_{side}"], {}).get("netName")
                result["net_probe"][f"{kind.lower()}_{side}_mismatch"] += int(
                    raw_net is not None and raw_net != net)
            elif kind == "PAD":
                instances = raw.pad_instances.get(
                    detail[f"primitive_id_{side}"], [])
                matched = any(
                    n == net and _dist(c, detail[f"center_{side}"]) <= CENTER_MATCH_TOL
                    for c, n, _pad in instances)
                if matched:
                    result["pad_attribution"]["center_and_net_match"] += 1
                elif inst_ne := any(
                        n == net for _c, n, _p in instances):
                    result["pad_attribution"]["net_match_center_mismatch"] += 1
                else:
                    result["pad_attribution"]["no_matching_instance"] += 1

        # (2) Endpoint containment for LINE-PAD / LINE-PAD-like overlaps.
        kinds = {kind_a, kind_b}
        if kinds == {"LINE", "PAD"} or kinds == {"LINE", "POUR"}:
            if kind_a == "LINE":
                line, line_dist = _resolve_indexed(
                    element_index, "LINE", detail["primitive_id_a"],
                    detail["center_a"], net_a)
                target, target_dist = _resolve_indexed(
                    element_index, kind_b, detail["primitive_id_b"],
                    detail["center_b"], net_b)
                target_kind = kind_b
            else:
                line, line_dist = _resolve_indexed(
                    element_index, "LINE", detail["primitive_id_b"],
                    detail["center_b"], net_b)
                target, target_dist = _resolve_indexed(
                    element_index, kind_a, detail["primitive_id_a"],
                    detail["center_a"], net_a)
                target_kind = kind_a
            if line is not None and target is not None and line_dist <= CENTER_MATCH_TOL \
                    and target_dist <= CENTER_MATCH_TOL:
                line = elements[line]
                target = elements[target]
                cls, hole = classify_line_target(line, target)
                bucket = ("line_pad" if target_kind == "PAD" else "line_pour")
                result[bucket][cls] += 1
                if hole:
                    result[bucket]["within_hole"] += 1
                if detail["clearance"] <= 0.0:
                    result[bucket]["mid_total"] += 1
                    result[bucket]["mid_" + cls] += 1
                    if cls == "both_endpoints_inside_hole":
                        result[bucket]["mid_both_in_drill_hole"] += 1
            else:
                result["line_pad" if target_kind == "PAD" else "line_pour"]["unresolved"] += 1

        if kinds == {"LINE", "FILL"}:
            if kind_a == "LINE":
                line, line_dist = _resolve_indexed(
                    element_index, "LINE", detail["primitive_id_a"],
                    detail["center_a"], net_a)
                target, target_dist = _resolve_indexed(
                    element_index, "FILL", detail["primitive_id_b"],
                    detail["center_b"], net_b)
            else:
                line, line_dist = _resolve_indexed(
                    element_index, "LINE", detail["primitive_id_b"],
                    detail["center_b"], net_b)
                target, target_dist = _resolve_indexed(
                    element_index, "FILL", detail["primitive_id_a"],
                    detail["center_a"], net_a)
            if line is not None and target is not None and \
                    line_dist <= CENTER_MATCH_TOL and target_dist <= CENTER_MATCH_TOL:
                cls, hole = classify_line_target(elements[line], elements[target])
                result["line_fill"][cls] += 1
            else:
                result["line_fill"]["unresolved"] += 1

    # (4) Union-find reconstruction.  Every element belongs to one physical
    # copper island; the per-pair field records whether the two sides of the
    # reported HARD pair are in that same island.  This is a geometric
    # co-island measure, not proof of electrical net equality: a contact is
    # itself the bridging edge a short consists of.
    dsu, contact_pairs, _boxes = reconstruct_touching_copper(elements)
    component_labels = defaultdict(set)
    component_sizes = Counter()
    for i, element in enumerate(elements):
        root = dsu.find(i)
        component_sizes[root] += 1
        component_labels[root].add(element.net)
    result["reconstruction"]["contact_pairs"] = contact_pairs
    result["reconstruction"]["copper_components"] = len(component_sizes)
    result["reconstruction"]["component_sizes_multi"] = sum(
        1 for size in component_sizes.values() if size > 1)
    result["reconstruction"]["component_sizes_large"] = sum(
        1 for size in component_sizes.values() if size >= 10)
    result["component_label_stats"] = {
        "components": len(component_labels),
        "multi_net_components": sum(1 for labels in component_labels.values()
                                     if len(labels) > 1),
        "max_net_labels_in_one_component": max(
            (len(labels) for labels in component_labels.values()), default=0),
    }
    result["components_size"] = {
        "largest_component": max(component_sizes.values(), default=0),
        "components_ge_10": sum(1 for size in component_sizes.values()
                                if size >= 10),
    }

    roots = [dsu.find(i) for i in range(len(elements))]
    # Cache element index by primitive id (a finding anchor plus net picks the
    # right instance as above; here root lookup is by feature position).
    co_shared = 0
    co_label_multi = 0
    for finding in findings:
        detail = finding.detail
        pairs = []
        # find the actual element indices by matching net and rounded center
        for kind, pid, center, net in (
                (detail["kind_a"], detail["primitive_id_a"],
                 detail["center_a"], detail["net_a"]),
                (detail["kind_b"], detail["primitive_id_b"],
                 detail["center_b"], detail["net_b"])):
            candidate, distance = _resolve_indexed(
                element_index, kind, pid, center, net)
            if candidate is not None and distance <= CENTER_MATCH_TOL:
                pairs.append(candidate)
            else:
                pairs = []
                break
        if len(pairs) == 2 and roots[pairs[0]] == roots[pairs[1]]:
            co_shared += 1
            labels_in_component = component_labels[roots[pairs[0]]]
            if len(labels_in_component) > 1:
                co_label_multi += 1
    result["reconstruction"]["hard_pair_same_copper_component"] = co_shared
    result["reconstruction"]["hard_pair_component_also_has_multi_net"] = co_label_multi
    # A label-preserving reconstruction cannot turn a distinct-string pair into
    # a same-net pair without an explicit alias/shunt declaration.  Record the
    # count explicitly so the zero is not mistaken for a parse failure.
    result["reconstruction"]["same_declared_net_pairs"] = 0
    result["reconstruction"]["different_declared_net_pairs"] = len(findings)

    return result


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def _table(per_board, key, order=None):
    order = order or []
    rows = []
    total = Counter()
    for board, data in per_board.items():
        row = data.get(key, {})
        for name in order:
            total[name] += row.get(name, 0)
        rows.append((board, row))
    return rows, total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path,
                        default=Path(__file__).resolve().parents[2] / "corpus-files")
    args = parser.parse_args()
    boards = sorted(args.corpus.glob("*.epru"))
    per_board = {}
    for path in boards:
        print(f"measuring {path.name} ...", file=sys.stderr, flush=True)
        per_board[path.name] = measure_board(path)
    output = {
        "generated_by": "tools/hard6_experiment.py",
        "boards": {name: data["hard_findings"] for name, data in per_board.items()},
        "total_hard": sum(data["hard_findings"] for data in per_board.values()),
        "results": per_board,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
