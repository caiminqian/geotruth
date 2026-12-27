# Round PF Report

Queue H seed step 25: check4 COMPONENT head/body id counted
disclosure. Baseline `b2ec9c5`, code commit `94017bd`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by filename and
staged diff verified before commit.

## Audit: where the COMPONENT id is consumed

One read site in `src/geotruth/check4.py`, previously
`component_id = str(rec.head.get("id", body.get("id", "")))`
in the `kind == "COMPONENT" and doc_type == "PCB"` branch
of `load_pcb`. The value is the `components_raw` dictionary
key, later joined via `designator_attrs.get(component_id)`
against ATTR `parentId` (Designator attribution, string-only
since Round OZ) and via `pad_nets[pad_id]` component
`parts[1]` (string-only since PA) to decide which component
a pad link attaches to. If `component_id` is empty the
record is skipped (`if not component_id: continue`) before
`x`/`y`/`angle`/`mirror` are read.

The old expression had two `str()` defects:
- A present non-string value was silently coerced: int
  `123` -> `"123"` could false-join an ATTR Designator
  `parentId` or PAD_NET component segment for `"123"`;
  `True`/`["c1"]`/`{"x": 1}`/`1.5` similarly became
  distinct keys.
- `rec.head.get("id", body.get("id", ""))` only falls
  through to the body id when the head key is **missing**.
  A head id explicitly `None` became the string `"None"`,
  blocking the body fallback and potentially joining an
  ATTR/PAD_NET link for component `"None"`.

Fixture census: 2 COMPONENT records, both head ids are
strings (`8052bcab54d49116`, `da46aaf6401a214b`), body `id`
absent in both; base count 0 and 2 components.

## Evidence (before fix)

Synthetic PCB records (DOCHEAD PCB, COMPONENT, ATTR
Designator, PAD, PAD_NET) through `load_pcb`:

- Head id int `123` produced component key `"123"` and
  joined ATTR `parentId` and PAD_NET `parts[1]` `"123"`
  (`R1`, pad `p1`, net `GND`) — false-join, no count
  anywhere.
- Head id `None` with body id `"123"` produced key
  `"None"`, did not fall through to body `"123"`; with
  ATTR/PAD_NET `"None"` it joined `"None"` (`R1`/`GND`).
- Head id missing with body id `"123"` produced key
  `"123"` and joined (the only fallback path that worked).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through
unchanged), mirroring the established `malformed_*_inputs`
pattern:

- New `_component_id` helper: legal = string verbatim
  (including `""`); `None`/missing = unset, `""`,
  uncounted; any other present value (bool, int, float,
  list, dict, etc.) increments
  `malformed_check4_component_id_inputs` and returns `""`
  (record skipped).
- Fallback chain at the COMPONENT branch: if the head id
  key is present and its value is not `None`, judge only
  the head id (a malformed head counts once and the body
  id is not read); otherwise (head id missing or `None`)
  judge the body id by the same rule (missing/`None`
  unset/uncounted, present-malformed counted once). A
  present-but-malformed head id never guesses identity
  from the different-namespace body id; a present
  empty-string head id is legal verbatim `""` and also
  does not fall back. Head malformed + body malformed
  counts once (head only). Head `None` + body malformed
  counts once (body).
- Behavior change beyond disclosure, by design: a
  malformed COMPONENT id now skips the record instead of
  false-joining a coerced key or overwriting a real
  component geometry; a `None` head id no longer becomes
  `"None"` or blocks the body fallback. Skipped records
  do not evaluate `x`/`y`/`angle`/`mirror` (so malformed
  position/transform fields on a skipped record stay
  uncounted, mirroring PE/PD); on a legal-id record they
  are consumed and counted as before.
- Dynamic key `malformed_check4_component_id_inputs`
  carried on `PcbModel`, emitted in `check_production`
  result `coverage` only when nonzero.
- Zero-case output byte-identical (see Verification).

## Pin test

`test_malformed_check4_component_id_counted_not_guessed`
in `tests/test_check4.py` (runner count 41 -> 42):

- Base fixture count 0, 2 components with hash ids.
  Fixture mutation head ids -> int `123`: both consumed
  COMPONENT records count, no components remain; head ids
  -> `None` with fixture body ids missing: unset,
  uncounted, components drop.
- Synthetic legal head string joins ATTR parentId and
  PAD_NET component segment; missing/`None` head falls
  through to legal body string both ways; missing/`None`
  head + missing/`None` body unset/uncounted/skipped;
  empty-string head legal verbatim skipped without body
  fallback.
- Malformed head (bool, int, float, list, dict, 0,
  False, `[]`) counted once, skipped, legal body not
  guessed; malformed body under missing/`None` head
  counted once; head malformed + body malformed count
  once; head `None` + body malformed count once.
- False-join blocked for every coerced id pair
  (`123`/`"123"`, `True`/`"True"`, `0`/`"0"`,
  `1.5`/`"1.5"`, list, dict) on both ATTR parentId and
  PAD_NET component segment while legal strings still
  join; `None` head no longer joins `"None"`.
- Duplicates: malformed skipped cannot overwrite a legal
  component record in either order, each consumed
  malformed counts; legal duplicate last write wins
  (`center_mil` updated, no count).
- Double-malformed with COMPONENT `x`/`y`: skipped record
  leaves both uncounted; legal-id record counts each once
  and component/pad join.
- PCB-doc gate: COMPONENT in non-PCB doc and pre-DOCHEAD
  COMPONENT records are unconsumed and stay uncounted;
  legal PCB record still joins.
- Coverage key absent on clean input, `2` on the int
  fixture mutation; cli `check4` same count.

## Verification

- `python3 tests/test_check4.py`: 42 passed.
- `python3 tests/test_check3.py`: 35 passed.
- `python3 tests/test_check3_dedup.py`: 12 passed.
- Zero case:
  `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`,
  `json.dumps(sort_keys=True, ensure_ascii=False)`
  stays 5233 bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
  no malformed key in coverage. Verified before and
  after the change.

## Caveats

- COMPONENT is `doc_type == "PCB"` gated (pre-existing
  semantics, unchanged): non-PCB and pre-DOCHEAD COMPONENT
  records are not consumed and stay uncounted even when
  their ids are malformed.
- A malformed head id on a record with a legal body id is
  deliberately not rescued by the body id (different
  namespace, no guessing), so one COMPONENT record with a
  legal body id is dropped and counted once; same caveat
  as PE for PAD.
- Present empty-string head id is a legal string and does
  not fall through to the body id; only missing/`None`
  head falls through.
- A malformed COMPONENT id on a record whose `x`/`y`/
  `angle`/`mirror` are also malformed counts only the id:
  the record is skipped before those fields are consumed,
  so those counters are lower bounds on malformed values
  in skipped records by the established consumed-field
  rule.
- Legal-but-implausible string ids (e.g. `"None"`, weird
  whitespace) are accepted verbatim as before; only
  type-shape is judged.
- Remaining unguarded `str()` parses: check4 `load_pcb`
  ATTR `key` (pure gate — no non-string JSON value
  `str()`-coerces to `"Designator"`, disclosure value
  low); plus check2/check3 `num`, check1/check2/inject
  Designator, check3 `plated=bool(...)`/`netName`/
  `docType`/`layerType`, and report_html `layerName`/
  `layerType`.

## Next (PG proposal)

Queue H seed step 26: check3 PAD body `num` counted
disclosure — the smallest substantive remaining item from
the PE caveat list (check4 ATTR `key` is smaller but a
low-value pure gate, while `num` is a silently coerced
output field). Single read site in `src/geotruth/check3.py`
`_load_elements`: `number=str(body.get("num", ""))` on the
PAD branch; int `123` -> `"123"` and bool/None/list/dict
become distinct strings in `_PadDef.number` with no
disclosure. Apply the same `malformed_*_inputs` pattern:
legal = string verbatim; missing/`None` unset (inspect
current default `""` semantics); present-malformed counted
once per consumed PAD record on a dynamic coverage key only
when nonzero; zero-case byte-identical check. Note the
parallel check2 PAD `_as_text(body.get("num"))` site
(`src/geotruth/check2.py`) accepts non-string non-bool
values via `str()` and would need the same rule in the same
or a follow-up round.
