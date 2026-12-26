#!/usr/bin/env python3
"""Round B: foreign-net lt4 mil findings clustering ledger (15-board corpus).

Historical generator for the saved pre-dedup 250-finding ledger: do not
rerun it to regenerate that evidence.  Live selection is now 224 distinct
geometric pairs (Round MY emission dedup) and live element counts are
lower after Round OA element-level exact dedup, while the headings below
still hardcode the saved 250; a rerun would overwrite
``docs/FOREIGN_LT4_LEDGER.md`` / ``reports/foreign-lt4-20261220.json``
with mismatched labels.

Read-only with respect to the corpus.  Recomputes the 15 boards with check3's
default thresholds (min_spacing=6.0, pour_clearance=6.0 -- no tuning), selects
the HARD findings with disposition ``foreign_net_hard`` and clearance < 4 mil,
then clusters them by repeated element identity.

Element identity for clustering:
  (board, kind, primitive_id, net, rounded center)
Repeated ("hub") element = element appearing in >= 2 of the 250 findings.
Clusters = connected components of findings under shared element identity.
Geometric pair identity (for duplicate-emission evidence, ignores primitive_id):
  (board, sorted[(kind, net, center, layer, clearance)])

Outputs:
  reports/foreign-lt4-20261220.json
  docs/FOREIGN_LT4_LEDGER.md
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from geotruth import check3

CORPUS = Path('/home/hatch/workspace/jlceda-ai-competition/corpus-files')
ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / 'reports' / 'foreign-lt4-20261220.json'
OUT_MD = ROOT / 'docs' / 'FOREIGN_LT4_LEDGER.md'
MIN_SPACING = 6.0
POUR_CLEARANCE = 6.0
LT4 = 4.0


def elem_key(finding: dict, side: str) -> tuple:
    d = finding['detail']
    return (finding['board'], d[f'kind_{side}'], d[f'primitive_id_{side}'],
            d[f'net_{side}'], tuple(d[f'center_{side}']))


def geom_pair_key(finding: dict) -> tuple:
    d = finding['detail']
    a = (d['kind_a'], d['net_a'], tuple(d['center_a']), d['layer_a'],
         d['clearance'])
    b = (d['kind_b'], d['net_b'], tuple(d['center_b']), d['layer_b'],
         d['clearance'])
    return (finding['board'], tuple(sorted([a, b])))


def fmt_elem(key: tuple) -> str:
    board, kind, pid, net, center = key
    return f"{kind}:{net}@{center[0]},{center[1]}({pid})"


def recompute(corpus: Path):
    findings = []
    board_rows = []
    totals = Counter()
    bands = Counter()
    for path in sorted(corpus.glob('*.epru')):
        elements = check3.load_elements(path)
        raw = check3.scan_elements(elements, MIN_SPACING, POUR_CLEARANCE,
                                   attach_dispositions=False)
        raw_hard = sum(1 for f in raw if f.level == 'HARD')
        island_index = check3.CopperIslandIndex(elements)
        check3.annotate_dispositions(raw, elements, island_index)
        summary = check3.summarize_dispositions(raw)
        band = check3.summarize_spacing_bands(raw)
        levels = Counter(f.level for f in raw)
        disps = summary['dispositions']
        board_rows.append({
            'board': path.name,
            'elements': len(elements),
            'findings': len(raw),
            'raw_hard': raw_hard,
            'dispositioned_hard': summary['dispositioned_hard'],
            'warn': levels.get('WARN', 0),
            'foreign_net_hard': disps.get(check3.DISPOSITION_FOREIGN_NET_HARD, 0),
            'bands': band,
        })
        totals.update({
            'boards': 1, 'elements': len(elements), 'findings': len(raw),
            'raw_hard': raw_hard,
            'dispositioned_hard': summary['dispositioned_hard'],
            'warn': levels.get('WARN', 0),
            'foreign_net_hard': disps.get(
                check3.DISPOSITION_FOREIGN_NET_HARD, 0),
            'multi_label_island_review': disps.get(
                check3.DISPOSITION_MULTI_LABEL_REVIEW, 0),
            'multi_label_island__pour_outline_review': disps.get(
                check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW, 0),
            'short_hard': sum(
                1 for f in raw
                if f.kind == 'FOREIGN_NET_SHORT' and f.level == 'HARD'),
            'short_all': sum(
                1 for f in raw if f.kind == 'FOREIGN_NET_SHORT'),
        })
        bands.update(band)
        for f in raw:
            d = f.detail or {}
            if (d.get('disposition') == check3.DISPOSITION_FOREIGN_NET_HARD
                    and f.level == 'HARD'
                    and float(d.get('clearance', 0.0)) < LT4):
                findings.append({
                    'board': path.name,
                    'finding_kind': f.kind,
                    'level': f.level,
                    'clearance': d['clearance'],
                    'detail': d,
                })
        print(f"{path.name}: hard={raw_hard} foreign={disps.get(
              check3.DISPOSITION_FOREIGN_NET_HARD, 0)} "
              f"lt4={band.get('lt_4_mil', 0)}", flush=True)
    return findings, board_rows, dict(totals), dict(bands)


def cluster_findings(findings):
    n = len(findings)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    owner = defaultdict(list)
    for i, f in enumerate(findings):
        for side in ('a', 'b'):
            owner[elem_key(f, side)].append(i)
    for ids in owner.values():
        for j in ids[1:]:
            union(ids[0], j)
    comps = defaultdict(list)
    for i in range(n):
        comps[find(i)].append(i)

    def cluster_sort_key(ids):
        first = min(
            (findings[i]['board'], findings[i]['clearance'],
             elem_key(findings[i], 'a'), elem_key(findings[i], 'b'))
            for i in ids)
        return (-len(ids), first)

    ordered = sorted(comps.values(), key=cluster_sort_key)
    element_freq = Counter()
    for f in findings:
        for side in ('a', 'b'):
            element_freq[elem_key(f, side)] += 1

    clusters = []
    for ci, ids in enumerate(ordered, 1):
        cid = f"C{ci:03d}"
        board = findings[ids[0]]['board']
        elems = Counter()
        kpairs = Counter()
        cl = []
        nets = Counter()
        gp = Counter()
        for i in ids:
            f = findings[i]
            d = f['detail']
            for side in ('a', 'b'):
                elems[elem_key(f, side)] += 1
                nets[d[f'net_{side}']] += 1
            kpairs[f"{d['kind_a']}-{d['kind_b']}"] += 1
            cl.append(float(d['clearance']))
            gp[geom_pair_key(f)] += 1
        unique_geom = len(gp)
        dup_excess = len(ids) - unique_geom
        hubs = sorted(
            ((e, c) for e, c in elems.items() if element_freq[e] >= 2),
            key=lambda x: (-element_freq[x[0]], fmt_elem(x[0])))
        hub_info = [{
            'kind': e[1], 'primitive_id': e[2], 'net': e[3],
            'center': list(e[4]), 'findings_in_cluster': c,
            'findings_total': element_freq[e],
        } for e, c in hubs]
        # Evidence whether duplicate geometries come from repeated source
        # records (same primitive id) or distinct primitive ids at the same
        # geometry.
        dup_same_pid = 0
        dup_distinct_pid = 0
        for key, mult in gp.items():
            if mult <= 1:
                continue
            pids = set()
            for i in ids:
                if geom_pair_key(findings[i]) == key:
                    d = findings[i]['detail']
                    pids.add((d['primitive_id_a'], d['primitive_id_b']))
            if len(pids) < mult:
                dup_same_pid += 1
            else:
                dup_distinct_pid += 1
        if len(ids) == 1:
            verdict = 'ISOLATED_PAIR'
            verdict_detail = 'single geometric pair; both elements occur once'
        elif dup_excess > 0:
            verdict = 'DUPLICATE_GEOMETRY'
            parts = []
            if dup_same_pid:
                parts.append(f'{dup_same_pid} duplicate-source geometry pair(s)')
            if dup_distinct_pid:
                parts.append(f'{dup_distinct_pid} coincident-id geometry pair(s)')
            verdict_detail = (
                f'{len(ids)} findings collapse to {unique_geom} distinct '
                f'geometries ({dup_excess} excess; {", ".join(parts)})')
        elif len(hubs) == 1:
            verdict = 'SINGLE_HUB_FANOUT'
            h = hubs[0][0]
            verdict_detail = (
                f'single repeated {h[1]} element {h[3]}@({h[4][0]},{h[4][1]}) '
                f'against {len(ids)} distinct partners')
        else:
            verdict = 'MULTI_HUB_CLUSTER'
            verdict_detail = (
                f'{len(hubs)} repeated elements connected through '
                f'{len(ids)} distinct geometric pairs')
        clusters.append({
            'cluster_id': cid,
            'board': board,
            'findings': len(ids),
            'unique_geom_pairs': unique_geom,
            'duplicate_excess': dup_excess,
            'hubs': hub_info,
            'kind_pairs': dict(sorted(kpairs.items())),
            'clearance_min': min(cl), 'clearance_max': max(cl),
            'clearance_median': round(statistics.median(cl), 3),
            'nets': dict(sorted(nets.items())),
            'verdict': verdict,
            'verdict_detail': verdict_detail,
            'finding_indices': ids,
        })
        for i in ids:
            findings[i]['cluster_id'] = cid
            findings[i]['cluster_verdict'] = verdict
    return clusters, element_freq


def build_markdown(findings, clusters, board_rows, totals, bands,
                   element_freq, out_json, out_md):
    multi = [c for c in clusters if c['findings'] > 1]
    isolated = [c for c in clusters if c['findings'] == 1]
    dup_clusters = [c for c in clusters if c['duplicate_excess'] > 0]
    dup_pairs = Counter(geom_pair_key(f) for f in findings)
    lines = []
    add = lines.append
    add('# FOREIGN_LT4_LEDGER — foreign-net <4 mil findings clustering ledger')
    add('')
    add('Date: 2026-12-20')
    add(f'Generator: `tools/foreign_lt4_ledger.py`; machine-readable output: '
        f'`{out_json.relative_to(ROOT)}`.')
    add('')
    add('## Scope and method')
    add('')
    add('- Corpus: 15 real boards from `corpus-files/*.epru`; thresholds kept at '
        'defaults `min_spacing=6.0 mil`, `pour_clearance=6.0 mil` (no tuning).')
    add('- Finding set: HARD findings with `disposition == foreign_net_hard` '
        'and `clearance < 4.0 mil`; band boundaries are reporting-only cut '
        'points in `check3.summarize_spacing_bands`.')
    add('- Element identity (clustering): `(board, kind, primitive_id, net, '
        'center)`. Repeated ("hub") element = element appearing in >= 2 of the '
        'selected findings; a repeat threshold of 2 is a descriptive clustering '
        'rule, not a spacing/verdict threshold.')
    add('- Clusters: connected components of findings under shared element '
        'identity. Cluster IDs are ordered by size descending, then board. '
        'Isolated pairs are single-finding components.')
    add('- Geometric-pair identity ignores `primitive_id` (keeps board, kinds, '
        'nets, centers, layers, clearance) to expose duplicate emissions from '
        'repeated source records or coincident pad ids.')
    add('')
    add('## 1. Recomputed 15-board check3 census')
    add('')
    add('| Metric | Value |')
    add('|---|---:|')
    add(f"| Boards | {totals['boards']} |")
    add(f"| Elements | {totals['elements']} |")
    add(f"| Findings | {totals['findings']} |")
    add(f"| raw HARD / dispositioned HARD | {totals['raw_hard']} / "
        f"{totals['dispositioned_hard']} |")
    add(f"| `foreign_net_hard` | {totals['foreign_net_hard']} |")
    add(f"| `multi_label_island_review` | "
        f"{totals['multi_label_island_review']} |")
    add(f"| `multi_label_island__pour_outline_review` | "
        f"{totals['multi_label_island__pour_outline_review']} |")
    add(f"| WARN (`pour_clearance_assumed_warn`) | {totals['warn']} |")
    add(f"| all-class `FOREIGN_NET_SHORT` (HARD / all) | "
        f"{totals['short_hard']} / {totals['short_all']} |")
    add(f"| foreign bands: `<4` / `4–6` / `>6` | "
        f"{bands.get('lt_4_mil', 0)} / {bands.get('4_to_6_mil', 0)} / "
        f"{bands.get('over_6_mil', 0)} |")
    add(f"| foreign `FOREIGN_NET_SHORT` | {bands.get('foreign_short', 0)} |")
    add(f"| Selected `<4 mil` foreign findings | {len(findings)} |")
    add('')
    add('All selected findings are `SPACING_VIOLATION` with positive clearance '
        f"(min {min(f['clearance'] for f in findings):.3f} mil, max "
        f"{max(f['clearance'] for f in findings):.3f} mil); none is a "
        'zero-clearance contact and no threshold was changed.')
    add('')
    add('### Per-board selected `<4 mil` counts')
    add('')
    add('| Board | foreign_net_hard | <4 mil |')
    add('|---|---:|---:|')
    for row in board_rows:
        add(f"| `{row['board']}` | {row['foreign_net_hard']} | "
            f"{row['bands'].get('lt_4_mil', 0)} |")
    add('')
    add('## 2. Cluster summary')
    add('')
    add(f"- Total clusters: **{len(clusters)}** "
        f"({len(multi)} multi-finding + {len(isolated)} isolated pairs).")
    add(f"- Findings covered by multi-finding clusters: "
        f"**{sum(c['findings'] for c in multi)}**; isolated findings: "
        f"**{len(isolated)}**.")
    add(f"- Distinct elements appearing in the 250 findings: "
        f"**{len(element_freq)}**; repeated elements (>=2 findings): "
        f"**{sum(1 for v in element_freq.values() if v >= 2)}**; "
        f"highest frequency: "
        f"**{max(element_freq.values())}**.")
    add(f"- Distinct geometric pairs (ignoring primitive_id): "
        f"**{len(dup_pairs)}**; **{sum(v - 1 for v in dup_pairs.values() if v > 1)}** "
        f"excess emissions in {sum(1 for v in dup_pairs.values() if v > 1)} "
        f"duplicated geometries; duplicate-affected clusters: "
        f"**{len(dup_clusters)}**.")
    add('')
    add('### Verdict vocabulary (evidence-only; no confirmed-short claim)')
    add('')
    add('- `DUPLICATE_GEOMETRY`: findings collapse to fewer distinct geometric '
        'pairs (repeated source records and/or coincident pad ids); multiplicity '
        'inflates counts, not independent candidates.')
    add('- `SINGLE_HUB_FANOUT`: one repeated element is paired with multiple '
        'distinct partners on the same board; geometry remains positive-clearance '
        'SPACING_VIOLATION under default thresholds.')
    add('- `MULTI_HUB_CLUSTER`: several repeated elements connected through '
        'distinct geometric pairs; no cross-board sharing.')
    add('- `ISOLATED_PAIR`: one geometric pair whose elements each occur once.')
    add('')
    add('### Multi-finding clusters (all, ordered by size)')
    add('')
    add('| Cluster | Board | Findings | Unique geom | Kind pairs | '
        'Clearance mil (min–max) | Hub element(s) [repeats] | Verdict |')
    add('|---|---|---:|---:|---|---|---|---|')
    for c in multi:
        hubs = '; '.join(
            f"{h['kind']}:{h['net']}@{h['center'][0]},{h['center'][1]}"
            f"[{h['findings_in_cluster']}/{h['findings_total']}]"
            for h in c['hubs'][:2])
        if len(c['hubs']) > 2:
            hubs += f" (+{len(c['hubs']) - 2} more)"
        add(f"| {c['cluster_id']} | `{c['board']}` | {c['findings']} | "
            f"{c['unique_geom_pairs']} | {', '.join(c['kind_pairs'])} | "
            f"{c['clearance_min']:.3f}–{c['clearance_max']:.3f} | {hubs} | "
            f"**{c['verdict']}** — {c['verdict_detail']} |")
    add('')
    add('## 3. Duplicate-geometry evidence (excess emissions)')
    add('')
    add('| Board | Multiplicity | Geometry pair (kind:net@center) | '
        'Clearance mil | primitive_id evidence |')
    add('|---|---:|---|---:|---|')
    for key, mult in sorted(dup_pairs.items(), key=lambda kv: (-kv[1], kv[0])):
        if mult <= 1:
            continue
        board, pair = key
        desc = []
        for k, net, center, _layer, _cl in pair:
            desc.append(f'{k}:{net}@{center[0]},{center[1]}')
        matching = [f for f in findings if geom_pair_key(f) == key]
        pids = sorted({
            (f['detail']['primitive_id_a'], f['detail']['primitive_id_b'])
            for f in matching})
        same_pid = len(pids) < mult
        ev = 'repeated source records (same primitive_id pair)' if same_pid \
            else f'{len(pids)} distinct primitive_id pairs at identical geometry'
        add(f"| `{board}` | {mult}x | {' vs '.join(desc)} | "
            f"{pair[0][4]:.3f} | {ev} |")
    add('')
    add('## 4. Isolated-pair aggregate (69 single-finding pairs)')
    add('')
    agg = Counter()
    rng = {}
    for c in isolated:
        f = findings[c['finding_indices'][0]]
        d = f['detail']
        k = (f['board'], f"{d['kind_a']}-{d['kind_b']}")
        agg[k] += 1
        lo, hi = rng.get(k, (f['clearance'], f['clearance']))
        rng[k] = (min(lo, f['clearance']), max(hi, f['clearance']))
    add('| Board | Kind pair | Count | Clearance mil (min–max) |')
    add('|---|---|---:|---|')
    for (board, kp), cnt in sorted(agg.items()):
        lo, hi = rng[(board, kp)]
        add(f'| `{board}` | {kp} | {cnt} | {lo:.3f}–{hi:.3f} |')
    add('')
    add('## 5. Full 250-finding ledger')
    add('')
    add('Sorted by cluster ID then clearance. `clearance` is the copper-envelope '
        'distance stored by check3 (3 decimals); all rows are HARD '
        '`foreign_net_hard` `SPACING_VIOLATION`.')
    add('')
    add('| # | Cluster | Board | A (kind:net@center [primitive]) | '
        'B (kind:net@center [primitive]) | Clearance | Verdict |')
    add('|---:|---|---|---|---|---:|---|')
    ordered_findings = sorted(
        findings,
        key=lambda f: (f['cluster_id'], f['clearance'], f['board'],
                       f['detail']['primitive_id_a'],
                       f['detail']['primitive_id_b']))
    for i, f in enumerate(ordered_findings, 1):
        d = f['detail']
        a = (f"{d['kind_a']}:{d['net_a']}@{d['center_a'][0]},"
             f"{d['center_a'][1]} [{d['primitive_id_a']}]")
        b = (f"{d['kind_b']}:{d['net_b']}@{d['center_b'][0]},"
             f"{d['center_b'][1]} [{d['primitive_id_b']}]")
        add(f"| {i} | {f['cluster_id']} | `{f['board']}` | {a} | {b} | "
            f"{f['clearance']:.3f} | {f['cluster_verdict']} |")
    add('')
    add('## 6. Boundaries')
    add('')
    add('- No threshold tuning: `min_spacing=6.0`, `pour_clearance=6.0`, and the '
        '`<4 mil` cut are unchanged reporting/selection rules only.')
    add('- All 250 findings are positive-clearance `SPACING_VIOLATION`; '
        '`confirmed short` remains 0 and this ledger does not upgrade any '
        'finding to confirmed.')
    add('- Clustering is board-local (no cross-board element sharing); duplicate '
        'geometry is reported as count-inflation evidence, not used to delete '
        'or downgrade findings.')
    add('- `FOREIGN_NET_SHORT` remains 0 inside `foreign_net_hard`; all-class '
        'SHORT 8,719 HARD comes from other disposition classes (unchanged).')
    add('')
    out_md.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    payload = {
        'date': '2026-12-20',
        'generated_by': 'tools/foreign_lt4_ledger.py',
        'parameters': {
            'min_spacing_mil': MIN_SPACING,
            'pour_clearance_mil': POUR_CLEARANCE,
            'selection': 'level=HARD, disposition=foreign_net_hard, clearance<4.0',
            'cluster_hub_min_findings': 2,
        },
        'totals': totals,
        'bands': bands,
        'selected_findings': len(findings),
        'boards': board_rows,
        'cluster_summary': {
            'clusters': len(clusters),
            'multi_finding_clusters': len(multi),
            'isolated_pairs': len(isolated),
            'findings_in_multi_clusters': sum(c['findings'] for c in multi),
            'distinct_elements': len(element_freq),
            'repeated_elements': sum(
                1 for v in element_freq.values() if v >= 2),
            'distinct_geom_pairs': len(dup_pairs),
            'duplicate_excess_findings': sum(
                v - 1 for v in dup_pairs.values() if v > 1),
            'duplicate_geom_pairs': sum(
                1 for v in dup_pairs.values() if v > 1),
        },
        'clusters': [{k: v for k, v in c.items()
                      if k != 'finding_indices'} for c in clusters],
        'findings': [{
            'cluster_id': f['cluster_id'],
            'cluster_verdict': f['cluster_verdict'],
            'board': f['board'],
            'finding_kind': f['finding_kind'],
            'level': f['level'],
            'clearance': f['clearance'],
            'kind_a': f['detail']['kind_a'],
            'primitive_id_a': f['detail']['primitive_id_a'],
            'net_a': f['detail']['net_a'],
            'layer_a': f['detail']['layer_a'],
            'center_a': f['detail']['center_a'],
            'kind_b': f['detail']['kind_b'],
            'primitive_id_b': f['detail']['primitive_id_b'],
            'net_b': f['detail']['net_b'],
            'layer_b': f['detail']['layer_b'],
            'center_b': f['detail']['center_b'],
            'disposition': f['detail']['disposition'],
            'disposition_rule': f['detail']['disposition_rule'],
        } for f in ordered_findings],
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                        encoding='utf-8')


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--corpus', type=Path, default=CORPUS)
    parser.add_argument('--out-json', type=Path, default=OUT_JSON)
    parser.add_argument('--out-md', type=Path, default=OUT_MD)
    args = parser.parse_args()
    findings, board_rows, totals, bands = recompute(args.corpus)
    clusters, element_freq = cluster_findings(findings)
    build_markdown(findings, clusters, board_rows, totals, bands,
                   element_freq, args.out_json, args.out_md)
    print(f"selected={len(findings)} totals={totals} bands={bands}")
    print(f"clusters={len(clusters)} wrote {args.out_json} and {args.out_md}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
