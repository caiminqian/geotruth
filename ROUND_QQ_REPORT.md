# Round QQ — `check4` ATTR `key` strict coercion disclosure

Baseline HEAD: `90a819b` (Round QP report). Code commit: `a688fd1`.
Scope: `src/geotruth/check4.py` ATTR branch `key` read site,
TransformStats / per-file stats / PcbModel / `_coverage` plumbing,
`tests/test_check4.py` pin test.

## 1. Audit (single read site)

`src/geotruth/check4.py` `load_pcb()` ATTR branch previously read:

```python
key = str(body.get("key", ""))
if key == "Designator":
```

`body.get("key")` is raw record JSON; present non-string values were
silently coerced before the exact comparison, with no disclosure
counter. Synthetic proof on minimal temp records before the fix:
`key=0/123/True/[]/{}` -> distinct strings (`"0"`/`"123"`/`"True"`/
`"[]"`/`"{}"`), `key=None` -> `"None"`, missing -> `""`; none equal
`"Designator"`, all left `malformed_check4_attr_key_inputs` absent and
the designator unjoined. Legal `key="Designator"` attached `R1` to
`comp1` and its pad and was the only case producing a join.

## 2. Counting rule implemented

New helper `_attr_key(value, stats)` in `check4.py`, matching the
established check1/check2 ATTR `key` rule (`check2._attr_key`):

- legal JSON string: returned **verbatim** (no strip; `"Designator"`
  still the only key that reads `parentId`/`value`);
- missing or explicit `None`: treated as unset, returns `""`,
  **not counted**;
- present non-string (int, float, bool, list, dict — including falsy
  `0`, `False`, `[]`, `{}`): **counted once per ATTR record read at
  this site** in `malformed_check4_attr_key_inputs`, fallback `""`,
  never guessed;
- `stats=None` still supported (same fallback, no exception).

The ATTR branch calls `_attr_key(body.get("key"), transform_stats)`
for every ATTR record; there is no doc-type gate or prior branch gate
before the key read, so each ATTR record with a malformed key counts
once (duplicates included). Non-Designator records still read and
count their key, but their `parentId`/`value` remain unread (existing
gate semantics unchanged). No JSON non-string coerces to
`"Designator"`, so malformed keys only lose a join, never create one;
output is unchanged and the change is disclosure-only.

## 3. Plumbing (follows `malformed_check4_attr_parent_id_inputs`)

- `TransformStats` field `malformed_check4_attr_key_inputs: int = 0`
  with the round comment.
- `load_pcb()` `transform_stats` zero-init includes the new key;
  `PcbModel(...)` construction threads it through.
- `_coverage()` keyword argument added and emits the coverage key only
  when non-zero (`if malformed_check4_attr_key_inputs:`), preserving
  zero-case schema.
- `check_production()` passes `model.malformed_check4_attr_key_inputs`
  into `_coverage()`.
- No `cli` whitelist change is needed or made: `cli.check4()` calls
  `check_production()` and returns its report directly; the
  `_add_malformed_transform_keys` whitelist lives only on the
  check1/check3/scan paths. Verified by test: clean coverage omits the
  key; `check_production` and `cli.check4` both report `1` on the same
  mutated fixture.

## 4. Pin tests added (`tests/test_check4.py`, plain runner)

`test_malformed_check4_attr_key_counted_not_guessed` covers:

- fixture (`PCB`): base counter 0 and unchanged state; legal
  non-Designator keys (`"Value"`, `" Designator "`) verbatim,
  uncounted, R1 unjoined; `None`/missing uncounted with the same
  state; malformed keys `123`, `True`, `1.5`, `["Designator"]`,
  `{"x": 1}`, NaN, `0`, `False`, `[]`, `{}` counted once each with
  designator handling unchanged (state identical to unset);
- per-record counting: all 29 ATTR keys malformed -> counter 29, no
  join; 23 non-Designator records malformed -> counter 23, state
  identical to base;
- synthetic boards: legal/unset/malformed `key` on an ATTR joining
  `comp1`; legal `"Designator"` still reads malformed `parentId`
  (parent counter 1, key 0); malformed key stays a pure gate
  (`parentId`/`value` counters stay 0); duplicates and multiple
  malformed records count per record; non-PCB doc and pre-DOCHEAD
  ATTR records still counted;
- coverage: key absent on clean input, non-zero only on mutation,
  equal count via `check_production` and `cli.check4`.

The test is auto-registered by the existing plain-runner `__main__`
scan of `test_*` globals.

## 5. Zero-case byte-identical verification

Pre-edit and post-edit hashes (json.dumps sort_keys=True,
ensure_ascii=False; `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`,
`PYTHONPATH=src`), all identical:

- `check1("tests/fixtures/demo/P1.esch2")`: 56 B,
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- `check2("tests/fixtures/demo/P1.esch2",
  "tests/fixtures/pcb_wired/PCB2.epcb2")`: 2159 B,
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- `check3("tests/fixtures/pcb_wired/PCB2.epcb2")`: 369 B,
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- `check_production("tests/fixtures/production",
  "tests/fixtures/pcb_wired/PCB2.epcb2")`: 5233 B,
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

No malformed key appears in any zero-case output.

## 6. Test results

Run with `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src` (plain runners, no pytest):

- `tests/test_check4.py`: `43 check4 tests passed`
- `tests/test_check1.py`: `19 check1 tests passed`
- `tests/test_check2.py`: `42 check2 tests passed`
- `tests/test_check3.py`: `51 check3 tests passed`
- `tests/test_check4_coverage_audit.py`: exits 0 (no runner output)

## 7. Caveats

- Disclosure-only: no legal input or existing designator/pad output
  changes; malformed keys previously never joined and still do not.
- Counting is per ATTR record at this site, including records that
  later fail to join (no component match) or are discarded by
  `setdefault`, consistent with the read-site rule; non-ATTR records
  are not counted.
- The fixture count assertion (29 ATTR / 23 non-Designator) depends on
  the existing `PCB2.epcb2` fixture; if the fixture changes, update
  those constants.
- Deferred crash-hardening items below are untouched.

## 8. QR proposal

Smallest substantive next site: schematic `partId` four read sites in
`check2` (ATTR Symbol-model key, ATTR `pin_attrs` key, PIN `partId`,
COMPONENT `partId` — one field, four sites), applying the same strict
string / None-missing uncounted / present non-string counted +
fallback rule with a shared `_check2_*` helper or per-site counters as
the existing check2 conventions require.

Explicitly deferred beyond QQ:
- schematic `partId` four sites in `check2` (next above);
- `check2` `float(x/y)` crash-hardening;
- `check1`/`extract` `float(x/y)` crash-hardening.
