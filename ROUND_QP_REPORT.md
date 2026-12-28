# Round QP — `placements()` COMPONENT `partId` strict coercion disclosure

Baseline HEAD: `c4accdf` (Round QO report). Code commit: `9532dff`.
Scope: `src/geotruth/extract.py` `placements()` single `partId` read
site, `src/geotruth/cli.py` `scan()` zero-init + dynamic whitelist,
`tests/test_check1.py` pin tests.

## 1. Audit (single read site)

`src/geotruth/extract.py` `placements()` previously built each
`Placement` with:

```python
part_id=str(b.get("partId", "")),
```

on every `COMPONENT` record that has `x`/`y` (and passes the existing
COMPONENT gate). This is the public placement table consumed by
`cli.scan` and tests. Old behavior on synthetic records:
`partId: 123` -> `"123"`; `partId: true` -> `"True"`;
`partId: null` -> `"None"` (`get` returns `None`, then `str(None)`),
which collides with a legal string `partId="None"`; missing -> `""`;
list/dict/float -> repr string; falsy malformed `0`/`False`/`[]`/`{}`
also silently became strings with no disclosure.

## 2. Counting rule implemented

New helper `_placement_part_id(value, stats)` in `extract.py`
(single read site):

- legal JSON string: returned **verbatim** (no strip; `" padded "`
  and legal empty string `""` pass through unchanged, uncounted);
- missing (`b.get("partId", "")` yields `""`) or explicit `None`:
  unset, returns `""`, **not counted**;
- present non-string (int, float, bool, list, dict — including falsy
  `0`, `False`, `[]`, `{}`): **counted once per placement record**
  in `malformed_placement_part_id_inputs`, returns `""`, never guessed;
- `stats=None` callers remain supported (no exception, still returns
  the same fallback `""`).

Zero malformed inputs therefore leave the placement table identical
to before (all legal/missing/None cases unchanged), and only malformed
non-string `partId` values change behavior (old coerced string removed,
now `""` + disclosure).

## 3. Dynamic counter and `cli.scan` threading

- `cli._add_malformed_transform_keys` whitelist extended with
  `malformed_placement_part_id_inputs`; existing `if stats.get(key)`
  gate means the key appears in output **only when non-zero**.
- `cli.scan()` stats zero-init extended with
  `malformed_placement_part_id_inputs: 0`; `placements(p, stats)`
  increments it through the existing stats path.
- `cli.check1()` zero-init was **not** extended with the placement key.
  Justification: `cli.check1` calls `check_connectivity()` which reads
  records through `check1._load` (strict coercion audited in QO), not
  `extract.placements()`; `placements()` is unreachable from the
  check1 path, so the counter cannot surface there. A pin test asserts
  `malformed_placement_part_id_inputs` is absent from `cli.check1`
  output even on a file whose COMPONENT `partId` is malformed, while
  `cli.scan` reports it.
- `cli.scan` output on the zero-case fixture has no malformed keys.

## 4. Pin tests added (`tests/test_check1.py`, plain runner)

- `test_qp_placement_part_id_strict_coercion`: legal string `"P1"`,
  `" padded "`, `""`, missing, explicit `None` all uncounted and
  verbatim/`""`; loops over malformed `123`, `True`, `False`, `0`,
  `[1]`, `{"a": 1}`, `1.5`, asserts two malformed records count 2 and
  both placements' `part_id == ""`; also checks `stats=None`.
- `test_qp_scan_dynamic_key_and_check1_unaffected`: synthetic records
  with `partId` string / `123` / `False` / `[1]` / `None` / missing
  yield scan counter 3, placement part_ids `["P1", "", "", "", "", ""]`,
  no placement key in `cli.check1` output; zero-malformed synthetic
  file omits the dynamic key from `cli.scan`.
- Existing `test_qo_cli_dynamic_keys_and_scan_unaffected` updated to
  expect `malformed_placement_part_id_inputs == 1` on its synthetic
  `partId=456` scan (and still asserts no other malformed key leaks
  into scan output).
- Both new tests registered in the plain-runner `__main__` block
  (message updated to `19 check1 tests passed`).

## 5. Zero-case byte-identical verification

Re-verified after the code commit with `json.dumps(sort_keys=True,
ensure_ascii=False)` and `PYTHONPATH=src`:

- `check1("tests/fixtures/demo/P1.esch2")`: 56 B,
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- `check2("tests/fixtures/demo/P1.esch2",
  "tests/fixtures/pcb_wired/PCB2.epcb2")`: 2159 B,
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- `check3("tests/fixtures/pcb_wired/PCB2.epcb2")`: 369 B,
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- `check4("tests/fixtures/production",
  "tests/fixtures/pcb_wired/PCB2.epcb2")`: 5233 B,
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
- `scan("tests/fixtures/demo/P1.esch2")`: 801 B,
  `83f8fdd8ce6ac17312ff774edfa662df5c756fed1ad54c744d42b9154d865936`

All five match the pre-QP / prompt values; no `malformed_*` key is
present in any zero-case output.

## 6. Test results

Run with `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src`:

- `tests/test_check1.py` (plain runner): `19 check1 tests passed`
  (pytest also 19 passed in 0.92s).
- `tests/test_check2.py`: `42 check2 tests passed`.
- `tests/test_check3.py`: `51 check3 tests passed`.
- `tests/test_check4.py`: `42 check4 tests passed`.

Caveat: overall suite 19/20 test files pass; `tests/test_report_html.py`
exceeds the 120s timeout. It is untouched by Round QP (no edits to
report_html or its inputs) and was not chased here.

## 7. QQ proposal

Smallest remaining raw-JSON `str()` read site with the same coercion
shape: `src/geotruth/check4.py` line ~1869 in the ATTR branch:

```python
key = str(body.get("key", ""))
if key == "Designator":
```

`body.get("key")` is raw record JSON; present non-string values are
silently coerced (no counter) before the `== "Designator"` comparison.
Behavioral impact is disclosure-only — under Python `str()` no JSON
non-string becomes exactly `"Designator"` — but it is the last such
raw-body coercion in check4's ATTR handling and matches the
check1/check2 ATTR `key` strict rule (`str` verbatim, missing/None
uncounted, present non-string counted once, fallback `""`). Proposed
counter name: `malformed_check4_attr_key_inputs`; zero-case
byte-identical (checked against the four `check4` / `coverage` hashes).
Plumbing follows existing `malformed_check4_attr_parent_id_inputs`:
`TransformStats` field, per-file stats zero-init, model/output
`coverage` non-zero-only emission (no `cli._add_malformed...`
whitelist needed for the check4 path).

Deferred beyond QP (explicitly out of scope here):
- schematic `partId` four sites in `check2` (ATTR Symbol-model key,
  ATTR `pin_attrs` key, PIN `partId`, COMPONENT `partId` — one field,
  four sites);
- `check2` `float(x/y)` crash-hardening;
- `check1`/`extract` `float(x/y)` crash-hardening.
