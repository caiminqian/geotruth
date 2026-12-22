# Round CD Report — GeoTruth

## Baseline
- `git log -1 --oneline` before work: `e9f698c Add Round CC report`.
- Baseline single test (`TMPDIR=/dev/shm/geotruth-tmp`,
  `/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest
  tests/test_check4.py::test_baseline_reports_consistent_package -q`):
  **1 passed in 0.11s**.
- Target asserts were `tests/test_check4.py` L156 `assert
  top_layer["mapping_evidence"]` and L169 `assert bottom_layer["mapping_evidence"]`
  (truthiness only).

## Probe
- Probed `check_production(tests/fixtures/production,
  tests/fixtures/pcb_wired/PCB2.epcb2)` twice in separate Python processes;
  both outputs identical (`diff` empty).
- Exact strings confirmed matching the Coordinator's values:
  - top: `gerber G04 Layer 'TopLayer' == source LAYER[1].layerName 'Top Layer'`
  - bottom: `gerber G04 Layer 'BottomLayer' == source LAYER[2].layerName 'Bottom Layer'`
- No discrepancy; proceeded to edit.

## Changes
- Edited only `tests/test_check4.py`: replaced the two truthiness asserts with
  exact string equality asserts on `mapping_evidence`, each with a failure
  message showing the actual value (`top_layer["mapping_evidence"]` /
  `bottom_layer["mapping_evidence"]`). All other asserts unchanged.
- `git diff --stat`: `tests/test_check4.py | 8 ++++++--` (1 file changed,
  6 insertions(+), 2 deletions(-)).

## Verification
- Single test after edit: **1 passed in 0.16s**.
- Full file (`pytest tests/test_check4.py -q`): **23 passed in 0.33s**.
- Both with `TMPDIR=/dev/shm/geotruth-tmp` and the srs-server venv python.

## Commits
- `ecaf406` — `test(check4): pin mapping_evidence strings exactly`
  (author caiminqian <caiminqian@gmail.com>; only `tests/test_check4.py`
  staged/committed; untracked files untouched; no push).
- Report committed separately after writing (`Add Round CD report`); no push.

## New Audit (assertion-strength axis)
- Not-yet-swept files scanned (excluding previously swept test_kicad,
  test_attribute, test_report, test_inject, test_disposition, test_report_html,
  test_sixlayer_v2): test_arc_polyline, test_check1, test_check2, test_check3,
  test_check4, test_demo_fixture, test_golden, test_pad_geometry,
  test_pad_hole_geometry, test_pad_zero_copper, test_pour_semantics,
  test_transform_matrix.
- Grep for bare truthiness / vacuous all() / len()>0 asserts on findings-like
  data found one remaining site: `tests/test_check1.py` L112.
- Site: `tests/test_check1.py::test_duplicate_vcc_flag_creates_islands` L112:
  current assert `assert hits and hits[0].net == "VCC", f"实际发现：{findings}"`.
  This is a truthiness guard on findings-like `hits` (no exact hit count pinned;
  extra hits would pass). Probe replicated the test's mutation and ran twice
  in separate Python processes; outputs identical:
  - `kinds == ['SAME_NET_DISCONNECTED_ISLANDS']`
  - `len(hits) == 1`
  - hit nets `['VCC']`
- Other scanned files pin exact counts, exact kind lists, or full detail dicts;
  no other findings-like bare truthiness / vacuous all() site found.
  (`test_check4.py` L105 `assert changed` is a helper guard redundant with
  `hit == 1`, already noted in Round CC; L454 `all(...)` is preceded by
  `len == 1` on both lists, so non-vacuous.)

## Proposal for Round CE
- Concrete site: `tests/test_check1.py`
  `test_duplicate_vcc_flag_creates_islands` L112.
- Current assert: `assert hits and hits[0].net == "VCC",
  f"实际发现：{findings}"`.
- Probed exact value: `len(hits) == 1` (and only finding kind is
  `['SAME_NET_DISCONNECTED_ISLANDS']`, net `'VCC'`), identical across two
  separate processes.
- Suggested change: replace with exact count/equality pin, e.g.
  `assert len(hits) == 1, findings` plus existing `hits[0].net == "VCC"`
  (or pin `_kinds(findings) == ["SAME_NET_DISCONNECTED_ISLANDS"]`), with
  failure message showing actual value. Keep all other asserts.
