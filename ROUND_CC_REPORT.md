# Round CC Report — GeoTruth

## Baseline
- `git log -1` before work: `e3a4bcf Add Round CB report`.
- Target test: `tests/test_sixlayer_v2.py::test_sixlayer_pad_lanes_cover_the_full_copper_stack`
  (L72-86). `all_layer_pads` and `surface_pads` were asserted non-empty by
  truthiness only, then guarded by `all(...)` checks that vacuously pass on
  empty lists.
- Baseline pytest (`TMPDIR=/dev/shm/geotruth-tmp`,
  `/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_sixlayer_v2.py -q`):
  **8 passed in 31.87s**.

## Probe
- Probe replicated the test's filtering on
  `tests/fixtures/sixlayer/fixed-node-6l.epru` via `load_elements`, printing
  `len(all_layer_pads) len(surface_pads)`.
- Ran twice in separate Python processes: both printed `27 37`; `diff` output
  empty (IDENTICAL). Deterministic across processes.

## Changes
- Edited only `tests/test_sixlayer_v2.py`. Kept existing truthiness asserts and
  `all(...)` guards; added after them:
  `assert len(all_layer_pads) == 27` (message reports actual count) and
  `assert len(surface_pads) == 37` (message reports actual count).
- `git diff --stat`: `tests/test_sixlayer_v2.py | 6 ++++++`.

## Verification
- Re-ran the same pytest command after edit: **8 passed in 28.21s** (count
  unchanged, all pass). Tail2 re-verification: **8 passed in 41.82s**.

## Commits
- `af5fb15` — `test(sixlayer): pin pad lane counts exactly`
  (author caiminqian <caiminqian@gmail.com>; code only, only
  `tests/test_sixlayer_v2.py` staged; unrelated untracked files untouched;
  no push).

## Process note
- First CC process and CC tail both died before writing this report; CC tail2
  resumed, re-verified baseline/probe and completed this report.

## New Audit (assertion-strength axis)
- `test_check4.py::test_baseline_reports_consistent_package` L156/L169:
  `assert top_layer["mapping_evidence"]` and
  `assert bottom_layer["mapping_evidence"]` are truthiness-only.
  Probed twice in separate Python processes via `check_production(PRODUCTION, PCB)`:
  outputs identical. `mapping_evidence` is a string, not a container:
  - top: `gerber G04 Layer 'TopLayer' == source LAYER[1].layerName 'Top Layer'`
  - bottom: `gerber G04 Layer 'BottomLayer' == source LAYER[2].layerName 'Bottom Layer'`
- Also scanned not-yet-swept test files (excluding test_kicad,
  test_attribute, test_report, test_inject, test_disposition, test_report_html,
  test_sixlayer_v2) for bare truthiness asserts: only the two check4 L156/L169
  sites (plus helper guard `assert changed` at L105, redundant with `hit == 1`,
  not a finding assertion).

## Proposal for Round CD
- Site: `tests/test_check4.py::test_baseline_reports_consistent_package`
  (L156 and L169). Current assert: `assert top_layer["mapping_evidence"]` /
  `assert bottom_layer["mapping_evidence"]`. Probed exact values: the two
  strings above (deterministic across two processes). Proposed edit: pin
  both strings exactly with failure messages showing actual value.
