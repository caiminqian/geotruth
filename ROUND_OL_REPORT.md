# Round OL Report — queue H seed step 5: check3 polyline path/ARC tokens

Baseline `6006cb7`. No push. Pre-existing modified reports and
untracked logs/briefs untouched; files staged by name only.
`tools/foreign_lt4_ledger.py` not rerun. Code+test commit `f63a421`.

## Selected item and evidence

Queue H seed step 5 per the OK proposal: residual silent `_float`
fields, next family check3 `_parse_polyline` path/ARC tokens.
Confirmed exact token positions in `src/geotruth/check3.py`:
initial point (`raw[i]`, `raw[i+1]`); `L` pair after the token;
`ARC`/`CARC` angle (`raw[i+1]`) and endpoint (`raw[i+2]`, `raw[i+3]`);
implicit numeric pairs (`token`, `raw[i+1]`); `R` shortcut
`raw[1]..raw[5]` (x,y,w,h,rot). `L`/`ARC`/`CARC` read via `_float`;
`R` used raw `float()` inside try/except.

Synthetic fixture (minimal PCB with LAYER 15 TOP and one POUR
`netName="A"`, `layerId=15`, path variants), baseline `6006cb7`,
mutating a numeric token to `"1000"`/`True`/`"junk"`/NaN:
`L` x `"1000"` produced x=1000, `True` produced x=1, `"junk"`/NaN
produced x=0; ARC angle/endpoint and initial tokens behaved the same
with no malformed key in any stats/output. On `R`, `"1000"`/`True`
were accepted as numbers, `"junk"` rejected the path (None), and NaN
was accepted into geometry (`Polygon` with NaN coordinates). On an
implicit pair, `True` was accepted as 1, while `"1000"`/`"junk"`/NaN
truncated/fallback with no count. Legal nonzero tokens changed
geometry (control: fields are consumed).

## Fix

`src/geotruth/check3.py`: added `_polyline_token` (delegating to the
existing strict `_transform_angle` check; finite non-bool JSON number
only, `None` = unset uncounted, malformed counted and falls back to
the existing default 0.0) and routed every numeric token read in
`_parse_polyline` through it, passing optional `stats`. `_parse_polyline`
now receives `stats` only after the existing `netName` nonempty and
copper-layer filters, so only records entering geometry parsing are
counted. Each raw token is judged once, so count is per malformed
token and not per arc sample. Counted-disclosure key is lazily
created: `malformed_path_token_inputs`. `src/geotruth/cli.py`: key
added to the dynamic-key emitter (nonzero only) and the check3 stats
seed; stats still passed to `check_spacing` only, so the double load
single-counts. `R` tokens now use the strict helper (shares the same
key). Implicit coordinate pairs now judge both tokens strictly too
(malformed string tokens are disclosed and fall back to 0.0 rather
than silently truncating); `C` still stops and incomplete `L`/`ARC`
still break before reading absent tokens.

Pin test `test_malformed_path_tokens_counted_not_guessed` in
`tests/test_check3.py`, registered in the `__main__` runner, printed
count bumped 33 → 34. It pins: all four malformed values on every
numeric position of a token path (initial, L pairs, ARC angle/end),
R's five tokens, and implicit pairs equal the legal-zero geometry
with count 1 per token; all-token malformed counts 9 (token path) and
5 (R); `None` uncounted with no new key and geometry equal legal 0;
empty-net/non-copper records uncounted; clean cli has no key; cli
nonzero output single-counts (1 and 9, not 2 and 18).

## Zero case and exact counts

- Zero case: cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2`,
  `json.dumps(sort_keys=True)`, 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  — byte-identical before and after the fix. Legal
  inputs: findings/verdicts unchanged.
- `tests/test_check3.py`: **34 check3 tests passed** (baseline 33).
- `tests/test_check3_dedup.py`: **12 check3 dedup tests passed**.
- `tests/test_check4.py`: **23 check4 tests passed**.

## Caveats

- Malformed `R` tokens now fall back to 0.0 per token (previously
  `"junk"` rejected the whole `R` path and NaN passed into geometry);
  geometry changes only for malformed input, while disclosure is new.
- Unknown/unsupported non-command string tokens in an implicit
  coordinate position are now counted as malformed and fall back to
  0.0 instead of silently stopping the path; legal `L`/`ARC`/`CARC`/`C`
  streams are unchanged.
- `C` still stops without reading remaining tokens; incomplete
  `L`/`ARC` tails break before reading absent tokens (not counted).
- Residual silent `_float` reads remain out of scope: LINE/POLY
  `layerId`, and check4 PAD center/size/hole fields.

## Next round OM proposal

Queue H seed step 6: check4 PAD center/size/hole fields (or LINE/POLY
`layerId` in check3). Either is one small counted-disclosure step;
check4 PAD fields continues the residual `_float` sweep into the
other checker while `layerId` stays inside check3.
