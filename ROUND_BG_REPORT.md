# GeoTruth Round BG Report

Baseline: `689433d` (Add Round BF report)
Scope: only the remaining loose assertions audited in Round BF propose-next:
- `tests/test_arc_polyline.py:42` (`len(points) > 3`)
- `tests/test_arc_polyline.py:46` (`midpoint[1] > -5.0`)
- `tests/test_arc_polyline.py:95` (`len(element.points) > 3`)
- `tests/test_report_html.py:120` (`len(a.encode("utf-8")) > 5000`)
- `tests/test_report_html.py:127` (`> 20000`)
- `tests/test_disposition.py:189` (`containment_margin < 6.0`)

No `src/` or other tests touched. No unrelated untracked files staged.

## Baseline verification

Ran sequentially (not in parallel), with `TMPDIR=/dev/shm/geotruth-tmp`:
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest <file> -q`

- `tests/test_arc_polyline.py`: **5 passed**, RC=0
- `tests/test_report_html.py`: **19 passed**, RC=0
- `tests/test_disposition.py`: **16 passed**, RC=0

## Probe evidence (`/dev/shm/geotruth-tmp/probe_bg.py`, two fresh processes, identical output)

- Negative-sweep arc `_parse_polyline([0.0, 0.0, "ARC", -90.0, 10.0, -10.0])`:
  - `len(points) == 19`
  - midpoint `(7.071067811865477, -2.9289321881345263)`
- Loaded ARC pour `load_elements(...)`:
  - `len(element.points) == 19`
- HTML report byte lengths (`generate_report(...)`):
  - demo fixture: `11119` bytes
  - six-layer fixture: `132292` bytes
- Disposition just-below threshold (`b=(90.0, 7.999)`):
  - `containment_margin == 5.999` (float, repr `"5.999"`)

## Changes (commit `b4fdaf4`, author `caiminqian <caiminqian@gmail.com>`)

1. `tests/test_arc_polyline.py`:
   - `len(points) > 3` -> `len(points) == 19, points`.
   - `midpoint[1] > -5.0` -> `midpoint == (7.071067811865477, -2.9289321881345263)`.
   - `len(element.points) > 3` -> `len(element.points) == 19, len(element.points)`.
   - None left as-is: all three are deterministic observed values; the exact
     midpoint assertion also preserves the semantic side-of-chord invariant.
2. `tests/test_report_html.py`:
   - Demo report byte length `> 5000` -> `== 11119`.
   - Six-layer report byte length `> 20000` -> `== 132292`.
   - Both deterministic across two fresh processes; kept clear failure message
     with actual length.
3. `tests/test_disposition.py`:
   - `containment_margin < 6.0` -> `== 5.999`.
   - Deterministic observed float (`repr == "5.999"`); retained the message
     with the actual value.

## Verification (after edits, sequential)

- `tests/test_arc_polyline.py`: **5 passed**, RC=0
- `tests/test_report_html.py`: **19 passed**, RC=0
- `tests/test_disposition.py`: **16 passed**, RC=0

Pass counts unchanged on all three files; no failures.

## Commits

- `b4fdaf4` — Tighten arc_polyline, report_html, disposition assertions to
  exact observed values (those three test files only; no unrelated untracked
  files staged; author `caiminqian <caiminqian@gmail.com>`).
- Report commit follows separately on `ROUND_BG_REPORT.md` (not pushed).

## Propose next

- Re-run a targeted grep audit for remaining loose bounds (`> N`, `< N`,
  `>= ... - 1e-9`, `!=`) in the test suite, deciding each as exact observed
  contract vs. semantic invariant/tolerance.
- Keep the `TMPDIR=/dev/shm/geotruth-tmp` convention for pytest runs to avoid
  spurious ENOSPC from a full default `/tmp` tmpfs.
