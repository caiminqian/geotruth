# GeoTruth Round BB Report

Baseline: `012cff1` (Add Round BA report)
Scope: tighten loose existence-only assertions in exactly five test files:
`tests/test_arc_polyline.py`, `tests/test_pad_hole_geometry.py`,
`tests/test_demo_fixture.py`, `tests/test_golden.py`,
`tests/test_pad_zero_copper.py`.

## Baseline verification

Command:
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_arc_polyline.py tests/test_pad_hole_geometry.py tests/test_demo_fixture.py tests/test_golden.py tests/test_pad_zero_copper.py -q`

Result: **25 passed in 1.33s, RC=0**.

Grep `assert .* in \|assert .*\.get(` on the five files returned 8 lines:
1. `tests/test_arc_polyline.py:109`
2. `tests/test_pad_hole_geometry.py:135`
3. `tests/test_demo_fixture.py:18`
4. `tests/test_demo_fixture.py:19`
5. `tests/test_golden.py:67`
6. `tests/test_golden.py:77`
7. `tests/test_pad_zero_copper.py:97`
8. `tests/test_pad_zero_copper.py:136`

## Probe evidence (`/tmp/probe_bb.py`, observed, not guessed)

- `tests/fixtures/demo/P1.esch2` inventory: `DOCHEAD=14`, `WIRE=3`.
- `cli.check4(production, pcb_wired)["summary"]` exact dict:
  `total_findings=0`, `bom_device_missing=0`, `bom_device_extra=0`,
  `pickplace_device_missing=0`, `pickplace_device_extra=0`,
  `pickplace_position_deviation=0`, `gerber_pad_missing=0`,
  `gerber_pad_extra=0`, `drill_hole_missing=0`, `drill_hole_extra=0`.
- Pad-hole polygon-in-drill case: `len(findings)=1`,
  kinds `["SPACING_VIOLATION"]` only (`level=HARD`, clearance `2.929`).
- Zero-copper ellipse/rect pads: loaded elements are exactly
  `[LINE('line0', 'SIG')]`, PAD filtered list is `[]`.
- `cli.check3(pcb_wired, min_spacing=10.0)` findings Counter:
  `{"SPACING_VIOLATION": 1}`.
- skystar corpus available: `e1995` pour count `1` (`AGND`, layer 2, 53 points).

## Changes (commit `fb968d3`, author `caiminqian <caiminqian@gmail.com>`)

- `tests/test_demo_fixture.py:18`:
  `assert inv.get("DOCHEAD", 0) >= 1`
  -> `assert inv["DOCHEAD"] == 14, inv` (exact observed count, key presence enforced).
- `tests/test_demo_fixture.py:19`:
  `assert inv.get("WIRE", 0) == 3`
  -> `assert inv["WIRE"] == 3, inv` (value was already exact; direct indexing
  removes the silent default).
- `tests/test_golden.py:77`:
  `assert all(value == 0 for value in result["summary"].values())`
  -> exact equality against the full 10-key observed summary dict, with
  `result["summary"]` failure message.
- `tests/test_pad_hole_geometry.py:135`:
  `assert not [f for f in findings if f.kind == "FOREIGN_NET_SHORT"], findings`
  -> `assert [f.kind for f in findings] == ["SPACING_VIOLATION"], findings`
  (exact count and observed value set).

## Left as-is (already exact)

- `tests/test_arc_polyline.py:109`: `assert len(pours) == 1` already asserts
  exact count 1; adjacent assertions check `net == "AGND"`, `layer == 2`,
  `len(points) >= 50`. Grep matched `for e in elements` in the message only.
- `tests/test_golden.py:67`: `Counter(...) == Counter({"SPACING_VIOLATION": 1})`
  already asserts exact count and value set. Grep matched `for finding in ...`.
- `tests/test_pad_zero_copper.py:97` and `:136`:
  `[e for e in load_elements(path) if e.kind == "PAD"] == []` already asserts
  exact empty filtered list. Grep matched `for e in load_elements(...)`.

## Verification after edits

Same five-file pytest command: **25 passed in 0.89s, RC=0** (count unchanged).

## Commits

- `fb968d3` — Tighten loose existence-only assertions in five test files
  (3 modified test files only; untracked workspace artifacts untouched).
- Report commit follows separately on `ROUND_BB_REPORT.md`.

## Propose next

Probe remaining test files for `.get(` defaults and `>= 0` / `>= 1` count
assertions in small batches, converting only genuinely loose checks to exact
observed values with failure messages, keeping per-round commits scoped to
tests.
