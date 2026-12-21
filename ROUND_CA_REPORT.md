# Round CA Report — Pin KiCad accident findings exactly

## 1. Baseline

- `git log -1 --oneline` at start: `fb7eb79 Add Round BZ report`.
- Test site: `tests/test_kicad.py::test_accident_board_reports_foreign_net_short`
  (L152). It only asserted `findings` non-empty, `shorts` non-empty,
  and all short levels `HARD`.
- Baseline pytest (`TMPDIR=/dev/shm/geotruth-tmp`,
  `/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest`):
  `tests/test_kicad.py -q` -> **11 passed**.

## 2. Probe (two separate Python processes)

Probed `kicad.check_kicad_pcb(ACCIDENT)` twice in separate processes:

- run 1 == run 2 byte-identical JSON:
  - `[(f.kind, f.level) for f in findings]` =
    `[('SPACING_VIOLATION','HARD'), ('FOREIGN_NET_SHORT','HARD')]`
  - `len(shorts) == 1`
  - exact short tuples list =
    `[('3V3','GND','pad:J1-4P-TH-2.54:1','segment:4','PAD','LINE')]`
    (net_a, net_b, primitive_id_a, primitive_id_b, kind_a, kind_b).

Deterministic, so pinning was safe.

## 3. Changes

Only `tests/test_kicad.py` touched (+15 lines). Kept existing asserts and added:
- exact `[(f.kind, f.level) for f in findings]` list pin with actual value
  in failure message;
- `assert len(shorts) == 1, len(shorts)`;
- exact tuple list pin (6 fields) with actual value in failure message;
- existing `assert findings` / `assert shorts` / HARD checks and crossing
  checks left intact.

## 4. Verification

- Re-ran same command after edit: `tests/test_kicad.py -q` -> **11 passed**
  (count unchanged from baseline), all pass.
- Diff stat before report commit: `tests/test_kicad.py | 15 +++++++++++++++`,
  1 file changed.

## 5. Commits

- `bc3f320` — author `caiminqian <caiminqian@gmail.com>` —
  `test(kicad): pin accident findings exactly` (code only; staged only
  `tests/test_kicad.py`, unrelated untracked files left alone). No push.
- Report commit added separately at end (`Add Round CA report`). No push.

## 6. New Audit: assertion-strength axis

Scanned two files not yet swept on this axis: `tests/test_disposition.py`
and `tests/test_report_html.py`.

- `tests/test_report_html.py`: no weak filtered-list site found; assertions
  pin exact counts/tags/bytes (e.g. L173 `len(findings) == 64`, L120/127 byte
  lengths, L309 all==10.0 over len==7).
- `tests/test_disposition.py`: one weak site at L305-323
  `test_seeded_foreign_short_is_still_hard`:
  - `shorts` is pinned `len(shorts) == 5`, but inside loop
    `relevant = [finding ...]` is only `assert relevant, case.case_id`
    (non-empty), plus all-level/all-disposition checks.

Probe (two separate processes, `inject_all(FixtureSet.from_repo(ROOT),
temp workspace)`, identical JSON):
- case_id -> len(relevant):
  `foreign_short-01`: 4, `02`: 2, `03`: 3, `04`: 2, `05`: 2 (total 13);
  all entries `('FOREIGN_NET_SHORT','HARD')`, all dispositions
  `multi_label_island_review`.

## 7. Proposal for Round CB

Concrete site: `tests/test_disposition.py`
`test_seeded_foreign_short_is_still_hard` (L321).
Current assert: `assert relevant, case.case_id` (only non-empty).
Probed exact value: per-case `len(relevant)` ==
`{"foreign_short-01": 4, "foreign_short-02": 2, "foreign_short-03": 3,
"foreign_short-04": 2, "foreign_short-05": 2}` (total 13), all
`FOREIGN_NET_SHORT`/`HARD` with disposition `multi_label_island_review`.
Proposal: replace/augment with exact per-case count pin (with actual count
in failure message), and optionally exact tuple list of relevant findings;
deterministic across two separate processes.
