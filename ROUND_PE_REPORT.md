# Round PE Report

Queue H seed step 24: check4 PAD head/body id counted
disclosure. Baseline `ce5e490`, code commit `f3ebc80`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by filename and
staged diff verified before commit.

## Audit: where the PAD id is consumed

One read site in `src/geotruth/check4.py`, previously
`pad_id = str(rec.head.get("id", body.get("id", "")))`
in the `PAD` branch of `load_pcb`. The value is the
`pads_raw` dictionary key, later joined via
`pad_nets.get(pad_id)` against the PAD_NET pad segment
`parts[3]` (string-only since Round PB) to decide which
PAD geometry a pad link attaches to. If `pad_id` is
empty the record is skipped (`if not pad_id: continue`)
before `defaultPad` / `num` / `layerId` are read.

The old expression had two `str()` defects:
- A present non-string value was silently coerced:
  int `123` -> `"123"` could false-join a PAD_NET link
  for pad `"123"`; `True`/`["e15"]`/`{"x": 1}`/`1.5`
  similarly became distinct keys.
- `rec.head.get("id", body.get("id", ""))` only falls
  through to the body id when the head key is
  **missing**. A head id explicitly `None` became the
  string `"None"`, blocking the body fallback and
  potentially joining a PAD_NET link for pad `"None"`.

The `PAD` branch has no `doc_type` gate (pre-existing
semantics, unchanged): PAD records in non-PCB docs and
before any `DOCHEAD` are consumed the same way.
Fixture census: 4 PAD records, all head ids strings
(`e7`, `e8`, `e15`, `e16`), body `id` absent in all
four; base count 0 and 4 pads.

## Evidence (before fix)

Synthetic PAD records through `load_pcb` with a
COMPONENT + ATTR Designator + PAD_NET link:

- Head id int `123` produced pad `pad_id="123"` and
  joined PAD_NET `"123"` (`VCC`) — false-join, no
  count anywhere.
- Head id `None` with body id `"e15"` produced
  `pad_id="None"`, joined PAD_NET `"None"` (`X`), and
  did not fall through to body `"e15"` (whose link
  `GND` was missed).
- Head id missing with body id `"e15"` produced
  `pad_id="e15"` and joined `GND` (the only fallback
  path that worked).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates
to `check_production`, so the coverage key flows
through unchanged), mirroring the established
`malformed_*_inputs` pattern:

- New `_pad_id` helper: legal = string verbatim
  (including `""`); `None`/missing = unset, `""`,
  uncounted; any other present value (bool, int,
  float, list, dict, etc.) increments
  `malformed_check4_pad_id_inputs` and returns `""`
  (record skipped).
- Fallback chain at the PAD branch: if the head id key
  is present and its value is not `None`, judge only
  the head id (a malformed head counts once and the
  body id is not read); otherwise (head id missing or
  `None`) judge the body id by the same rule (missing/
  `None` unset/uncounted, present-malformed counted
  once). A present-but-malformed head id never guesses
  identity from the different-namespace body id; a
  present empty-string head id is legal verbatim `""`
  and also does not fall back. Head malformed + body
  malformed counts once (head only). Head `None` + body
  malformed counts once (body).
- Behavior change beyond disclosure, by design: a
  malformed PAD id now skips the record instead of
  false-joining a coerced key or overwriting a real
  pad geometry; a `None` head id no longer becomes
  `"None"` or blocks the body fallback. Skipped
  records do not evaluate `num`/`layerId`/pad
  geometry fields (so malformed `num`/`layerId` on a
  skipped record stay uncounted, mirroring ATTR
  parentId); on a legal-id record they are consumed
  and counted as before. PAD branch still has no
  `doc_type` gate; duplicates each count per consumed
  record, last legal write wins.
- Key `malformed_check4_pad_id_inputs` carried on
  `PcbModel`, emitted in `check_production` result
  `coverage` only when nonzero.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_pad_id_counted_not_guessed` in
`tests/test_check4.py` (runner count 40 -> 41):

- Base fixture count 0, 4 pads with ids e7/e8/e15/e16.
  Fixture mutation head ids -> int `123`: all 4 count,
  no pads remain; head ids -> `None` with fixture body
  ids missing: unset, uncounted, no pads.
- Synthetic legal head string joins; missing/`None`
  head falls through to legal body string both ways;
  missing/`None` head + missing/`None` body unset/
  uncounted/skipped; empty-string head legal verbatim
  skipped without body fallback.
- Malformed head (bool, int, float, list, dict, 0,
  False, `[]`) counted once, skipped, legal body not
  guessed; malformed body under missing/`None` head
  counted once; head malformed + body malformed count
  once; head `None` + body malformed count once.
- False-join blocked for every coerced id pair
  (`123`/`"123"`, `True`/`"True"`, `0`/`"0"`,
  `1.5`/`"1.5"`, list, dict) while legal strings still
  join; `None` head no longer joins `"None"`.
- Duplicates: malformed skipped cannot overwrite a
  legal pad record in either order, each consumed
  malformed counts; legal duplicate last write wins.
- Double-malformed with PAD `num`/`layerId`: skipped
  record leaves both uncounted; legal-id record counts
  each once and pad joins. No doc gate: FOOTPRINT and
  pre-DOCHEAD PAD records consumed and counted.
- Coverage key absent on clean input, `4` on the int
  fixture mutation; cli `check4` same count.

## Verification

- `python3 tests/test_check4.py`: 41 passed.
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

- The PAD branch still has no `doc_type` gate:
  non-PCB/pre-DOCHEAD PAD records feed `pads_raw` and
  count on malformed ids, unchanged semantics. PAD_NET
  links remain PCB-gated, so non-PCB pads generally do
  not produce PadSource rows; whether non-PCB PAD
  records should be admitted at all is a separate,
  larger question, not touched here.
- A malformed head id on a record with a legal body id
  is deliberately not rescued by the body id (different
  namespace, no guessing), so one PAD record with a
  legal body id is dropped and counted once. This
  follows the PD recommendation; if the body id is ever
  intended to be a same-record alias rather than a
  fallback, a future round should decide it explicitly.
- Present empty-string head id is a legal string and
  does not fall through to the body id (same as the old
  `.get` semantics); only missing/`None` head falls
  through.
- A malformed PAD id on a record whose fields are also
  malformed counts only the id: the record is skipped
  before `num`/`layerId`/pad geometry are consumed, so
  those counters are lower bounds on malformed values in
  skipped records by the established consumed-field
  rule.
- Legal-but-implausible string ids (e.g. `"None"`,
  weird whitespace) are accepted verbatim as before;
  only type-shape is judged.
- Remaining unguarded `str()` parses in check4
  `load_pcb`: COMPONENT head/body `id`, ATTR `key`
  (pure gate — no non-string JSON value
  `str()`-coerces to `"Designator"`, disclosure value
  low), plus check2/check3 `num`, check1/check2/inject
  Designator, check3 `plated=bool(...)`/`netName`/
  `docType`/`layerType`, and report_html `layerName`/
  `layerType`.

## Next (PF proposal)

Queue H seed step 25: check4 COMPONENT head/body `id`
counted disclosure — the natural PF after PE and the
smallest remaining substantive `load_pcb` step per the
PD proposal. One read site (`str(rec.head.get("id",
body.get("id", "")))` in the PCB-gated COMPONENT
branch); the value is the `components_raw` key joined
against ATTR `parentId` (Designator attribution) and
the PAD_NET component segment `parts[1]` (string-only
since PA), so int `123` -> `"123"` can false-join those
keys and a `None` head id -> `"None"` blocks body-id
fallback. Fixture: 2 COMPONENT records, head ids are
hashes (`8052bcab54d49116`, `da46aaf6401a214b`), body
`id` absent in both. Apply the same PE fallback rule:
legal = string verbatim; missing/`None` head falls
through to body id (string-judged); present-malformed
head counted once per consumed PCB COMPONENT record,
fallback `""` (record skipped), no guessing from body
id; dynamic coverage key
`malformed_check4_component_id_inputs` only when
nonzero; zero-case byte-identical check. Note COMPONENT
is PCB-doc gated, so unconsumed non-PCB/pre-DOCHEAD
records stay uncounted.
