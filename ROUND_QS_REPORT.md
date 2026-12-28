# ROUND QS Report — schematic LINE endpoint malformed-input disclosure (`check2`)

Baseline HEAD: `d7a0ae3`. Code+tests commit: `6f10636`.

## 1. Audit (synthetic LINE records, before editing)

Minimal temporary `.esch2` LINE records plus a label component at `(5, 0)`
(`Global Net Name` = `NETX`) and a part component whose pin maps to `(5, 0)`.
A kept segment attaches `NETX` to the pin; an absent segment leaves `net=None`.

| LINE endpoint input | Before QS | After QS |
|---|---|---|
| int / float finite | kept (`NETX`), uncounted | same (byte-identical) |
| numeric strings (`"0"` etc.) | `float()` accepts, kept, uncounted | kept, uncounted (legal-accepted preserved) |
| missing key | `KeyError` silently skipped, no counter | skipped, counted |
| `None` | `TypeError` silently skipped, no counter | skipped, counted |
| bool `True`/`False` | `float(True)=1.0`, `float(False)=0.0`, could attach/keep | rejected, skipped, counted (pin test) |
| list / dict | `TypeError` silently skipped, no counter | skipped, counted |
| non-numeric string / `""` | `ValueError` silently skipped, no counter | skipped, counted |
| `"nan"` / `"inf"` / `"-inf"` / `"Infinity"` | `float()` accepts; NaN inert, `-inf` could attach (`NETX`) | rejected as non-finite, skipped, counted |
| degenerate `start == end` | parsed then dropped, uncounted | same (dropped, uncounted) |

Cite: `src/geotruth/check2.py` LINE branch (line 1721) previously
`try: start = (float(body["startX"]), float(body["startY"])) ... except
(KeyError, TypeError, ValueError): continue` with no counter.

## 2. Counting rule and fallback

New helper `_line_endpoint_coordinate(value)` in `check2.py`:

- finite JSON int/float (bool excluded) -> `float`;
- finite numeric strings (`float(str)` succeeds and result is finite) ->
  accepted unchanged (pre-existing legal acceptance, documented);
- missing / `None` / bool / list / dict / non-numeric string / NaN / ±inf
  (numeric or string form) -> `None`.

LINE branch reads all four endpoints; if any is `None`, the entire LINE is
skipped via the existing `continue` fallback (segment not added to geometry)
and the record is counted **once** in `malformed_check2_line_endpoint_inputs`
(one counter covers missing and malformed; no split needed). Multiple
malformed endpoints on one LINE count once; each bad LINE record counts once.
Degenerate `start == end` after a successful finite parse is still dropped
uncounted. Zero-case: key is not emitted.

## 3. Plumbing

No extra plumbing was needed: `_load_schematic` updates the passed `stats`
dict dynamically (`stats.get(key, 0) + 1`), and `check_pin_mapping` emits
`input_stats` keys into `coverage` only when non-zero
(`**{key: value for key, value in input_stats.items() if value}`).
`cli.check2` returns `check_pin_mapping` directly. Verified zero-case
`coverage` contains no `malformed_check2_line_endpoint_inputs` key.

## 4. Tests and hashes

Added `test_malformed_check2_line_endpoint_counted_not_guessed` in
`tests/test_check2.py`, registered in the plain runner (46 -> 47 check2
tests). Covers legal int/float/numeric-string (segment kept, pin net
`NETX`, `stats == {}`), degenerate uncounted, every malformed category
above (`stats == {key: 1}`, pin net `None`), multi-record counting, and
coverage emission/absence via `check_pin_mapping`.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src`, no pytest):

- `tests/test_check1.py`: `19 check1 tests passed`
- `tests/test_check2.py`: `47 check2 tests passed`
- `tests/test_check3.py`: `51 check3 tests passed`
- `tests/test_check4.py`: `43 check4 tests passed`
- `tests/test_check4_coverage_audit.py`: exit 0

Zero-case byte-identical (`json.dumps(..., sort_keys=True,
ensure_ascii=False)`) before == after:

- `check1("tests/fixtures/demo/P1.esch2")`: 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- `check2("tests/fixtures/demo/P1.esch2", "tests/fixtures/pcb_wired/PCB2.epcb2")`:
  2159 B `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- `check3("tests/fixtures/pcb_wired/PCB2.epcb2")`: 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- `check_production("tests/fixtures/production",
  "tests/fixtures/pcb_wired/PCB2.epcb2")`: 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

Baseline pre-edit capture matched these hashes; post-edit hashes identical.

## 5. Caveats

- Behavior change is limited to malformed non-finite/bool inputs that
  `float()` previously accepted: bool (`True`/`False`) and NaN/inf strings
  (probe showed `-inf` could attach a wire net; `True`/`False` could attach
  segments). They are now rejected, skipped and counted, matching the
  finite-number rule and `_transform_angle` precedent; pinned by test.
- Numeric strings remain legal-accepted and uncounted (no legal-behavior
  change).
- Missing vs malformed share one counter; no separate missing counter.
- Overflowing huge JSON ints (previously uncaught `OverflowError`) return
  `None` and count as malformed.
- No unrelated uncommitted report edits or logs were touched; staged diff
  checked before commit.

## 6. QT proposal

Smallest substantive next site: `check1` `_load` LINE endpoint malformed
disclosure (currently raw `float(b["startX"])` etc. with no finite check,
no guard and no counter; mirror QS strict finite rule plus
`malformed_check1_line_endpoint_inputs` via existing check1/cov
plumbing). Distinct from deferred `float(x/y)` crash-hardening.

Explicitly deferred beyond QS:
- `check2` `float(x/y)` crash-hardening for PIN/COMPONENT/pad coordinates;
- `check1`/`extract` `float(x/y)` crash-hardening.
