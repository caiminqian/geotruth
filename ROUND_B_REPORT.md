# Round B Report — foreign-net `<4 mil` findings clustering ledger

Date: 2026-12-20
Baseline: `589ea5d` (Round A docs audit/commit)
Scope: recompute all 15 corpus boards via `check3` defaults, extract the
250 `foreign_net_hard` HARD findings with clearance `<4 mil`, cluster them by
high-frequency (repeated) elements, and produce an evidence ledger plus cluster
verdicts. No threshold tuning and no finding-level changes.

## 1. Deliverables

| Artifact | Purpose |
|---|---|
| `docs/FOREIGN_LT4_LEDGER.md` | Human-readable ledger: recomputed census, cluster summary, cluster verdict table, duplicate-geometry evidence, isolated-pair aggregate, full 250-finding table. |
| `reports/foreign-lt4-20261220.json` | Machine-readable result: census, bands, cluster metadata, all 250 findings with `cluster_id` / `cluster_verdict`. |
| `tools/foreign_lt4_ledger.py` | Reproducible generator (read-only on corpus; defaults `min_spacing=6.0`, `pour_clearance=6.0`). |
| `ROUND_B_REPORT.md` | This report. |

Reproduction command:

```bash
PYTHONPATH=src python3 tools/foreign_lt4_ledger.py
```

The script re-ran all 15 boards from `corpus-files/*.epru` and reproduced the
copper-envelope totals: 51,776 elements, 41,292 findings, raw/dispositioned
HARD 24,100, `foreign_net_hard` 2,377, WARN 17,192, foreign bands
`<4 mil` 250 / `4–6 mil` 2,127 / `>6 mil` 0, foreign `FOREIGN_NET_SHORT` 0.
All 250 selected findings are positive-clearance `SPACING_VIOLATION`
(clearance 0.001–3.993 mil), not zero-clearance contacts.

## 2. Clustering method (descriptive, not a threshold)

- Element identity: `(board, kind, primitive_id, net, center)`.
- Repeated ("hub") element: appears in ≥2 of the 250 findings (repeat threshold
  2 is a clustering rule only; `min_spacing`/`pour_clearance` unchanged).
- Clusters: connected components of findings sharing an element; cluster IDs
  ordered by size descending then board.
- Duplicate-geometry check ignores `primitive_id` and keeps board, kinds, nets,
  centers, layers, and clearance.

## 3. Cluster results and verdicts

- **125 clusters** total:
  - **56 multi-finding clusters** covering **181 findings**: 38
    `SINGLE_HUB_FANOUT`, 11 `DUPLICATE_GEOMETRY`, 7 `MULTI_HUB_CLUSTER`.
  - **69 isolated single-finding pairs** (`ISOLATED_PAIR`).
- **355 distinct elements**; 80 repeated elements (≥2 findings); highest
  frequency is 18 (one POUR element).
- **224 distinct geometric pairs** (ignoring `primitive_id`): 26 excess
  emissions across 16 duplicated geometries. Duplicate emission inflates raw
  finding counts; those copies are not independent geometry candidates.

### Largest / notable clusters (evidence)

| Cluster | Board | Findings (unique geom) | Evidence | Verdict |
|---|---|---:|---|---|
| C001 | cooleasy-pico2 | 18 (18) | One `POUR 3V3@(1315.005,417.724)` against 18 distinct PAD partners; clearance tight 3.279–3.289 mil | `SINGLE_HUB_FANOUT` |
| C002 | candis-esp32s31-6L | 13 (13) | One `POUR VCC_3V3_MAIN@(723.056,609.192)` against 13 GND vias; clearance 0.606–2.980 mil | `SINGLE_HUB_FANOUT` |
| C003 | gd32e230 | 8 (2) | 8 findings collapse to 2 geometries (4× source-record duplication); PAD 3V3 vs two lines | `DUPLICATE_GEOMETRY` |
| C004 | bk7258-4L | 6 (3) | 6 findings collapse to 3 geometries; coincident duplicate PAD `P33` ids at same center/net vs vias | `DUPLICATE_GEOMETRY` |
| C005 | bk7258-4L | 6 (3) | 6 findings collapse to 3 geometries; coincident duplicate PAD ids vs LINE/PAD | `DUPLICATE_GEOMETRY` |
| C006 | candis-esp32s31-6L | 5 (5) | Two repeated local PAD hubs (`$14N62` and `FLASH_CLK`) plus lines; bounded local geometry | `MULTI_HUB_CLUSTER` |
| C007 | liangshanpai-skystar | 5 (5) | One `POUR GND@(-884.749,1375.266)` against 5 lines; clearance 0.706–3.226 mil | `SINGLE_HUB_FANOUT` |
| C008–C010 | gd32e230 | 4 each (1 each) | Each is one geometric pair emitted 4× from duplicated source records | `DUPLICATE_GEOMETRY` |

The remaining multi-finding clusters are listed in
`docs/FOREIGN_LT4_LEDGER.md` §2; isolated pairs are aggregated by board and
kind pair in §4 and listed individually in the full ledger §5.

### Duplicate-emission evidence

- `gd32e230.epru` loads 1,062 elements but only 541 distinct element records
  (521 duplicated records). Its 20 `<4 mil` findings are 5 geometric pairs ×4
  = **15 excess findings** (clusters C003, C008, C009, C010).
- `bk7258-4L.epru` has 8 pairs of distinct pad `primitive_id`s at identical
  center/net/layer (e.g. P33, P25, P28, P22, P26, P52, P54, GND), producing
  11 duplicated geometric pairs = **11 excess findings** (clusters C004, C005,
  C023, C025–C028).
- Combined: 250 emitted findings → 224 distinct geometries. Reporting this
  duplication does not delete or downgrade any finding; counts remain as
  emitted by `check3`.

## 4. Boundaries

- **No threshold tuning**: `min_spacing=6.0 mil`, `pour_clearance=6.0 mil`,
  and the `<4 mil` report band are unchanged; no source/corpus edits.
- **No confirmed-short upgrade**: all 250 are positive-clearance
  `SPACING_VIOLATION` under `foreign_net_hard`; `confirmed short` remains 0.
  Cluster verdicts are evidence classes (fan-out / multi-hub / duplicate
  emission / isolated pair), not confirmed defects.
- **No cross-board sharing**: every cluster is board-local.
- **Counts not rewritten**: the ledger preserves all 250 findings and adds
  duplicate-geometry evidence alongside them.

## 5. Tests

All 17 `tests/test_*.py` scripts were run with the pure Python runner
(`PYTHONPATH=src python3 <test>`): all exited 0 (144 `def test_*` functions),
including the new `<4 mil` band/check3 tests.

## 6. Commit

Committed `tools/foreign_lt4_ledger.py`, `reports/foreign-lt4-20261220.json`,
`docs/FOREIGN_LT4_LEDGER.md`, and this report with author
`caiminqian <caiminqian@gmail.com>`; no push.
