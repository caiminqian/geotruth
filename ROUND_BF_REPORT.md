# GeoTruth Round BF Report

Baseline: `4a24438` (Add Round BE report)
Scope: tighten only the audited loose assertions/messages in three test files:
- `tests/test_arc_polyline.py:29-37` (`len(points) > 3`, failure message `posts`)
- `tests/test_sixlayer_v2.py:139,150` (`assert a != b`, `margin >= DEFAULT_POUR_CLEARANCE - 1e-9`)
- `tests/test_inject.py:175` (`generator_seed` inequality)

No `src/` or other test files touched. No unrelated untracked files staged.

## Baseline verification

Command (each file sequential, same venv; no parallel reruns):
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest <file> -q`

- `tests/test_arc_polyline.py`: **5 passed**, RC=0
- `tests/test_inject.py`: **11 passed**, RC=0
- `tests/test_sixlayer_v2.py`: **8 passed**, RC=0

Note: the first `test_sixlayer_v2.py` run hit `OSError: [Errno 28] No space
left on device` in `/tmp` (3 temp-file writes failed) because the 512 MB
`/tmp` tmpfs was populated by unrelated files; the 5 non-temp-file tests
passed. Re-running with `TMPDIR=/dev/shm/geotruth-tmp` gave **8 passed**, RC=0.
All subsequent baseline/verification runs used that `TMPDIR`. No unrelated
files were removed.

## Probe evidence (`/dev/shm/geotruth-tmp/probe_bf.py`, two fresh processes, identical output)

- `test_arc_polyline.py` `_parse_polyline([0.0, 0.0, "ARC", 90.0, 10.0, 10.0])`:
  - `len(points) == 19` (deterministic both runs)
  - midpoint `(7.071067811865477, 2.9289321881345263)`
  - `distance == 2.5121479338940403e-15`
- `test_sixlayer_v2.py` `check_spacing(FIXTURE)` (64 findings):
  - exact observed ordered `(net_a, net_b)` pair set has 35 pairs:
    `("3V3", {5V,GND,GPIO17,GPIO2,SCL,SDA})`,
    `("5V", {GND,GPIO11..GPIO16,GPIO18,GPIO21,GPIO6,SPK_N,SPK_P})`,
    `("GND", {3V3,5V,GPIO11..GPIO18,GPIO2,GPIO21,GPIO6,SCL,SDA,SPK_N,SPK_P})`;
    identical across both runs.
  - margins: 23 distinct deterministic values, min `11.417` (one finding),
    max `865.749`, rest `111.417..765.748`; the `>= 6.0 - 1e-9` gate is a
    threshold invariant, not a single exact value.
- `test_inject.py` `inject_all(..., seed=10/11)`:
  - `(manifest_a["generator_seed"], manifest_b["generator_seed"]) == (10, 11)`
    (both `int`, deterministic).

## Changes (commit `12a6b66`, author `caiminqian <caiminqian@gmail.com>`)

1. `tests/test_arc_polyline.py`:
   - Split the combined guard into `assert points is not None, points` and
     `assert len(points) == 19, points` (exact observed length; message stays
     safe when `points` is `None`).
   - Fixed failure-message typo `assert distance < 1e-6, posts` ->
     `assert distance < 1e-6, points` (previously NameError on failure).
   - Left `distance < 1e-6` as a tolerance: observed `2.5121479e-15` is a
     trigonometric rounding residual, not a stable contract; exact equality
     would pin libm/platform rounding while the semantic invariant is the
     midpoint tolerance.
2. `tests/test_sixlayer_v2.py`:
   - Added `EXPECTED_NET_PAIRS` (exact 35-pair observed set) and replaced
     `assert a != b` in the finding loop with
     `assert (a, b) in EXPECTED_NET_PAIRS, (a, b)`, plus a final
     `assert net_pairs == EXPECTED_NET_PAIRS, net_pairs` (exact pair set;
     also implies no same-net pair).
   - Left `margin >= DEFAULT_POUR_CLEARANCE - 1e-9` as-is: semantic
     invariant tying the WARN anti-pad assumption to the default keepout;
     observed margins are 23 distinct values `11.417..865.749`, so there is
     no single exact margin, and pinning the geometry-derived set would lose
     the keepout invariant.
3. `tests/test_inject.py`:
   - Replaced
     `assert manifest_a["generator_seed"] != manifest_b["generator_seed"]`
     with `seeds = (manifest_a["generator_seed"], manifest_b["generator_seed"])`
     and `assert seeds == (10, 11), seeds` (exact deterministic pair).

Left as-is summary: arc `distance < 1e-6` (rounding-residual tolerance) and
sixlayer `margin >= DEFAULT_POUR_CLEARANCE - 1e-9` (threshold semantic
invariant; multiple observed margins).

## Verification after edits

Same sequential per-file command with `TMPDIR=/dev/shm/geotruth-tmp`:

- `tests/test_arc_polyline.py`: **5 passed**, RC=0
- `tests/test_inject.py`: **11 passed**, RC=0
- `tests/test_sixlayer_v2.py`: **8 passed**, RC=0

Pass counts unchanged on all three files; no failures.

## Commits

- `12a6b66` — Tighten arc_polyline, sixlayer_v2, inject assertions to exact
  observed values (those three test files only; no unrelated untracked files
  staged; author `caiminqian <caiminqian@gmail.com>`).
- Report commit follows separately on `ROUND_BF_REPORT.md` (not pushed).

## Propose next

- Audit remaining loose assertions in `tests/test_arc_polyline.py:40`
  (`len(points) > 3` on the negative-sweep arc), still inside the same file
  but outside this round's stated scope; likely exact observed length too.
- Continue small grep audit for `> N`, `!=`, `>= ... - 1e-9` patterns in
  remaining test files, tightening only deterministic contract values and
  documenting semantic-invariant exclusions.
- Consider a tiny test-runner note that these tests create temp `.epru` files
  in `TMPDIR`; default `/tmp` tmpfs can be full in this sandbox, so
  `TMPDIR=/dev/shm/...` avoids spurious ENOSPC failures.
