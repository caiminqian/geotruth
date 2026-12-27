# Round OJ Report — queue H seed step 3: VIA center/diameter

Baseline `283ef19`. opencode died silently again (started 2026-12-27
00:17 UTC, log stopped mid-grep, no edits, no commit, HEAD
unchanged); this round was completed manually. No push from the
round itself. Pre-existing modified reports (EQ/ES/EX/FL/HS/IA/JE)
and untracked logs/briefs untouched; files staged by name only.

## Selected item and evidence

Queue H seed step 3 per the OI proposal: residual silent `_float`
fields, next family check3 VIA `centerX`/`centerY` and
`viaDiameter`.

Synthetic proof before the fix (fixture PCB2, 3 VIA records of
which only 1 carries `netName` and enters geometry; baseline 12
elements): center `"1000"` produced geometry identical to legal
numeric 1000, `True` identical to numeric 1, `"junk"`/NaN
identical to numeric 0; diameter `"1000"` identical to legal
1000, `True` identical to numeric 1, `"junk"`/NaN identical to
numeric 0 (12 → 11 elements, the netted VIA dropped) — in all
cases stats stayed
`{malformed_rotation_inputs: 0, malformed_mirror_inputs: 0}` and
the cli result carried no malformed key. Legal numeric 1000
(center and diameter) also changed geometry (control: the fields
are consumed).

## Fix

`src/geotruth/check3.py`: VIA `centerX`/`centerY` now go through
`_via_center`, `viaDiameter` through `_via_diameter` — the same
strict rule as OI pad size/hole (finite JSON number, non-bool;
`None` = unset, uncounted). Malformed values fall back to the
existing default 0.0 and are counted per field under separate
lazily-created keys: `malformed_via_center_inputs` and
`malformed_via_diameter_inputs`. The VIA branch now checks
`netName` before reading diameter/center, so netless VIA records
(which never enter geometry) are not counted; a malformed
diameter falls back to 0 and the VIA is skipped before its center
is read, so the center is not counted in that case (existing
chain semantics). `src/geotruth/cli.py`: check3 stats carry both
keys; the dynamic-key disclosure emits each only when nonzero,
single-counted despite the double load. Legal inputs:
findings/verdicts unchanged.

Pin: `test_malformed_via_center_and_diameter_counted_not_guessed`
in `tests/test_check3.py` — `"1000"`/`True`/`"junk"`/NaN on both
center fields count 2 (1 netted VIA × centerX/centerY) with
geometry equal to legal center 0 and no diameter key; the same
values on diameter count 1 with geometry equal to legal diameter
0 (11 elements) and no center key; `None` uncounted with no new
keys; legal 1000 changes geometry (center and diameter) and
counts nothing; cli keys absent on clean input, center equals 2
(not 4) and diameter equals 1 (not 2) on malformed input.

Code commit `14395da`
(`fix(check3): count malformed VIA center/diameter instead of
silent _float fallback`).

## Zero case and tests (exact)

- Zero case: cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2`,
  `json.dumps(sort_keys=True)`, 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  — byte-identical to baseline.
- `python3 tests/test_check3.py`: 32 passed (31 baseline + 1 OJ pin).
- `python3 tests/test_check3_dedup.py`: 12 passed.
- `python3 tests/test_check4.py`: 23 passed (unmodified).
- `tools/foreign_lt4_ledger.py` not rerun (per instruction).

## Caveats

Fallback to 0.0 is the retained existing default, now disclosed
by count rather than silent; for diameter that drops the VIA, and
whether to drop such VIAs remains a decision for the user (same
caveat family as NT–OI). Counting covers only VIAs that enter
geometry (netted, and for center also diameter-positive). Other
`_float` fields still fall back silently: LINE start/end points
and width, and the path/arc token parses; check4 has its own
`_float` reads of PAD center/size/hole fields and was out of
scope this round.

## Next round OK proposal

Continue queue H seed step 4: the next residual silent `_float`
family — LINE `startX`/`startY`/`endX`/`endY` and `width` — same
counted-disclosure pattern: synthetic proof before fix, pin in
`tests/test_check3.py`, zero-case byte-identical, no
findings/verdict change on legal inputs. Path/arc tokens and
check4 PAD fields remain later families, one at a time.
