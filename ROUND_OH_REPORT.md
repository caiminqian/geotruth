# Round OH Report — queue H seed step 1: PAD centerX/centerY

Baseline `f43d831`. opencode died silently (no edits, no commit, HEAD
unchanged); this round was completed manually. No push. Pre-existing
modified reports (EQ/ES/EX/FL/HS/IA/JE) and untracked logs/briefs
untouched; files staged by name only.

## Selected item and evidence

Queue H seed step 1 per the OG proposal: residual silent `_float`
fields, first family check3 PAD `centerX`/`centerY`. Pad center is
footprint-local placement, so a malformed value silently moves the
pad and therefore clearance findings.

Synthetic proof before the fix (fixture PCB2, 4 PADs, both
`centerX`/`centerY` mutated): `"1000"`/`"-1000"` produced geometry
identical to legal numeric 1000/−1000 (silently accepted),
`True`/`True` identical to numeric 1/1 (accepted as 1 mil),
`"junk"`/`"junk"` and NaN/NaN identical to numeric 0/0 — in all
cases stats stayed
`{malformed_rotation_inputs: 0, malformed_mirror_inputs: 0}` and the
cli result carried no malformed key. Legal numeric 1000/−1000 also
changed geometry (control: the fields are actually consumed).

## Fix

`src/geotruth/check3.py`: PAD `centerX`/`centerY` now go through
`_pad_center`, the same strict rule as transform angles, OE's
`padAngle`, and OF's COMPONENT x/y (finite JSON number, non-bool;
`None` = unset, uncounted). Malformed values fall back to the
existing default 0.0 and are counted per coordinate under the
separate key `malformed_pad_center_inputs` (lazily created, so
zero-malformed stats/output gain no new key). `src/geotruth/cli.py`:
check3 stats carry the key; the dynamic-key disclosure emits it only
when nonzero, single-counted despite the double load. Legal inputs:
findings/verdicts unchanged.

Pin: `test_malformed_pad_center_counted_not_guessed` in
`tests/test_check3.py` — `"1000"`/`True`/`"junk"`/NaN on both
coordinates each count 8 (4 PADs × centerX/centerY) with geometry
equal to legal centerX=0/centerY=0 and rotation count 0;
centerX-only malformed counts 4; `None` uncounted with no new key;
legal 1000/−1000 changes geometry and counts nothing; cli key absent
on clean input and equals 8 (not 16) on malformed input.

Code commit `e2d737b`
(`fix(check3): count malformed PAD centerX/centerY instead of silent
_float fallback`).

## Zero case and tests (exact)

- Zero case: cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2`,
  `json.dumps(sort_keys=True)`, 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  — measured before and after the fix, byte-identical to baseline.
- `python3 tests/test_check3.py`: 30 passed (29 baseline + 1 OH pin).
- `python3 tests/test_check3_dedup.py`: 12 passed.
- `python3 tests/test_check4.py`: 23 passed (unmodified).
- `tools/foreign_lt4_ledger.py` not rerun (per instruction).

## Caveats

Fallback to 0.0 is the retained existing default, now disclosed by
count rather than silent; whether to drop such pads remains a
decision for the user (same caveat family as NT–OF). Counting is per
coordinate as loaded (PAD records only, matching where the geometry
is built). Other `_float` fields still fall back silently: pad
`defaultPad` width/height, hole width/height, VIA `centerX`/
`centerY` and `viaDiameter`, LINE start/end points and width, and
the path/arc token parses. check4 does not read PAD centers, so no
check4 change was needed.

## Next round OI proposal

Continue queue H seed step 2: the next residual silent `_float`
family — pad widths (`defaultPad` width/height, with hole
width/height as the same family if the step stays small) — same
counted-disclosure pattern: synthetic proof before fix, pin in
`tests/test_check3.py`, zero-case byte-identical, no
findings/verdict change on legal inputs. VIA center/diameter and
LINE endpoints/width remain later families, one at a time.
