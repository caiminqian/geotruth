# Round A Report — audit of copper-envelope documentation sync

Date: 2026-12-20
Baseline commit: `87dbf11` (`feat(check3): report foreign-net spacing bands`)
Scope: audit the 4 uncommitted Round A documentation files, verify the quoted
15-board numbers against a fresh `check3` recomputation, and commit them.

## 1. Audited files

| File | Round A change |
|---|---|
| `README.md` | Acceptance summary moved to the 2026-12-20 15-board copper-envelope caliber, with the foreign SHORT qualifier and test count. |
| `docs/ACCEPTANCE.md` | v3 acceptance table: data basis `reports/corpus15-20261219-copper-envelope.json`, 24,100 HARD, foreign band counts, threshold statement. |
| `docs/ADJUDICATION.md` | 2026-12-20 note: 15-board copper-envelope totals, disposition split, band counts, foreign SHORT qualifier. |
| `ENVELOPE_REPORT.md` | Final LINE copper-envelope report: distance model, POUR width-once rule, regression tests, 15-board rerun table, boundary notes. |

## 2. Number verification (fresh recomputation from `corpus-files/*.epru`)

Command pattern: load all 15 boards with `check3.load_elements`, run
`scan_elements(..., min_spacing=6.0, pour_clearance=6.0,
attach_dispositions=False)`, annotate dispositions with
`CopperIslandIndex` + `annotate_dispositions`, then count with
`summarize_dispositions` and `summarize_spacing_bands`.

| Metric | Documented | Recomputed | Match |
|---|---:|---:|---|
| Boards | 15 | 15 | yes |
| Elements | 51,776 | 51,776 | yes |
| Findings | 41,292 | 41,292 | yes |
| raw HARD / dispositioned HARD | 24,100 / 24,100 | 24,100 / 24,100 | yes |
| `foreign_net_hard` | 2,377 | 2,377 | yes |
| `multi_label_island_review` | 19,798 | 19,798 | yes |
| `multi_label_island__pour_outline_review` | 1,925 | 1,925 | yes |
| `pour_clearance_assumed_warn` (WARN) | 17,192 | 17,192 | yes |
| foreign band `<4 mil` | 250 | 250 | yes |
| foreign band `4–6 mil` | 2,127 | 2,127 | yes |
| foreign band `>6 mil` | 0 | 0 | yes |
| foreign class `FOREIGN_NET_SHORT` | 0 | 0 | yes |
| all-class `FOREIGN_NET_SHORT` | 25,911 | 25,911 | yes |
| all-class HARD `FOREIGN_NET_SHORT` | 8,719 | 8,719 | yes |

The three disposition columns sum to 24,100 and the 250 / 2,127 bands sum to
2,377. Per-board counts in `ENVELOPE_REPORT.md` §4 match the 15-board totals.

## 3. Test verification

All 17 `tests/test_*.py` scripts were run one by one with the pure Python
runner (`PYTHONPATH=src python3 <test>`); each exited 0, and the 17 files
contain 144 `def test_*` functions. This matches the count documented in
`docs/ACCEPTANCE.md`.

## 4. Audit notes

- The 4 docs quote only verified counts; no wording change was required.
- The band boundaries `<4.0` and `[4.0, 6.0]` match
  `check3.summarize_spacing_bands`; the rounding case (stored `6.0` included in
  the design-rule band) is stated explicitly in the docs.
- No threshold was changed (`min_spacing=6.0`, `pour_clearance=6.0`).
- Next-round mining idea (carried into Round B): inspect the 250 foreign
  `<4 mil` findings, cluster them by repeated elements, and check whether
  repeated source geometry inflates finding multiplicity (e.g. gd32e230
  duplicate records observed during recomputation).

## 5. Commit

Committed the 4 audited doc files plus this report (no push).

## 6. Retry2 close-out

- Commit `9d624fa` fixed stale path references in `ENVELOPE_REPORT.md` and
  `docs/ADJUDICATION.md` to point at `reports/corpus15-20261219-copper-envelope.json`
  (previously pointed at the older `reports/corpus15-20261219-envelope.json`).
- Test result reconfirmed on this checkout: all 17 scripts exit 0 (144 test
  functions); local environment has no `pytest`.
- Open items: Round B `lt4` ledger (250 foreign `<4 mil` findings) is pending and
  was not started in this run.
