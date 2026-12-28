# Round QL Report

Queue H step 57: check2 PCB `DeviceName` model value
`_model_from_device_name` counted disclosure.
Baseline HEAD `d8e3706`, code commit `b9fa1c7`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests were staged by filename in
`b9fa1c7` with the staged diff verified before
commit, and this report is staged by filename alone
likewise.

## Audit: the PCB DeviceName, coerced into a fabricated model

One helper in `src/geotruth/check2.py`
`_model_from_device_name` (line 1456 at `bf42c89`),
with a single call site in `_load_pcb_components`
(line 1581): inside the per-constructed-component loop,
the value comes from
`body_attrs.get("DeviceName", attrs[component_id].get("DeviceName"))`
(line 1548), where `body_attrs` is the COMPONENT body's
`attrs` dict (non-dict reset to `{}` in place) and
`attrs` is the PCB ATTR bucket keyed by parentId. The
result becomes `_PcbComponent.model`, the PCB
component's model identity: it is the fallback key for
reference lookup (`sym.model` first, then `pcb.model`,
lines 1926-1928 at `bf42c89`), it appears in the
component summary's `model`/`pcb_model` fields and
`unmatched_pcb` entries, and in the `NO_REFERENCE`
message/detail.

The fixture `tests/fixtures/pcb_wired/PCB2.epcb2`
has 2 COMPONENT records whose body `attrs.DeviceName`
are legal JSON-object strings (`{"name":"KT-0603R",...}`
and `{"name":"0603WAF1002T5E",...}`). The helper's
pre-existing legal non-string shapes are the dict
`{"name": ...}` and the JSON-string encoding of one;
a plain string is legal verbatim modulo strip. Before
editing, synthetic probes at `d8e3706` proved the old
behavior:

- Legal forms preserved: `"MODEL"` and `" MODEL "` ->
  `"MODEL"`, legal `"123"`/`"None"` ordinary model
  names; `{"name":"MODEL"}` and
  `'{"name":"MODEL"}'` -> `"MODEL"`;
  `{"name":" MODEL "}` -> `"MODEL"`; a string starting
  `"{"` that fails JSON parsing (e.g. `"{not json"`)
  is returned as a plain string.
- Top-level non-string scalar/list coerced into a
  fabricated model: `123` -> `"123"`, `["X"]` ->
  `"['X']"`, `0` -> `"0"`, `[]` -> `"[]"`, `1.5` ->
  `"1.5"`, in both the body-attrs and ATTR-fallback
  sources; `True`/`False` were silently swallowed to
  no model (`None`).
- A container `name` that was itself malformed was
  coerced one level down by `_as_text`: `{"name":123}`
  -> `"123"`, `{"name":["X"]}` -> `"['X']"`,
  `'{"name":123}'` -> `"123"`,
  `'{"name":["X"]}'` -> `"['X']"`; inner
  `True`/`False`/`null` were swallowed to `None`
  uncounted.
- Unset shapes: no DeviceName -> `None`;
  body-attrs key present with `None`, `""`, or
  whitespace returned `None` and **shadowed** a legal
  `attrs` fallback (no fallback to `attrs`); ATTR
  values `None` are never stored (ATTR branch stores
  only `body.get("value") is not None`); ATTR `""`/
  whitespace are stored but `_as_text` unified them
  to `None`; `{"name":None}`/`{}`/`{"name":""}` and
  JSON `{"name":null}`/`{"name":""}` also `None`.
- Counting point: `components` is a dict keyed by PCB
  component id, so duplicate COMPONENT ids overwrite
  before the construction loop; a duplicate legal
  then malformed yielded the final body's fabricated
  `"123"` and malformed then legal yielded `"LEGAL"`.

## Counting rule, unset semantics, fallback decision

New `_model_from_device_name(value, stats=None)` plus
the inner helper `_device_name_model_text`; the loader
passes `stats`, dynamic key
`malformed_check2_device_name_inputs` (nonzero only,
emitted in `coverage`). cli `check2` is a passthrough
to `check_pin_mapping`, so no cli whitelist or
zero-init entry applies; `check3`/`check_production`
never read `DeviceName`.

- Legal forms are byte-for-byte unchanged modulo the
  existing strip: plain strings keep `_as_text` strip
  (`" MODEL "` -> `"MODEL"`, legal `"123"`/`"None"`
  and `""`/whitespace -> `None`); a string whose strip
  starts with `"{"` and parses to a dict takes inner
  `name` with the same legal-string strip; a top-level
  dict takes inner `name`. Invalid-JSON or non-dict
  strings starting with `"{"` remain plain strings
  returned verbatim (existing behavior). Container
  inner `name` string is stripped by `_as_text`;
  missing/`None`/`""`/whitespace (including `{}` or
  `{"other": ...}` missing name) are unset, uncounted,
  result `None`.
- Unset shapes per source: body-attrs key absent falls
  back to `attrs`; body-attrs key present with `None`/
  `""`/whitespace shadows the `attrs` fallback exactly
  as before and is uncounted `None`; `attrs` `None`
  is never stored; `attrs` `""`/whitespace is stored
  but unset `None`, uncounted. `attrs` duplicate keys
  overwrite at ingestion, so only the final value is
  judged at construction.
- Present-malformed is counted once at that one key and
  falls back to `None` (model-less), never guessed:
  top-level int (incl. `0`), bool (`True`/`False`, now
  counted though the outcome was already `None`),
  float, list (incl. `[]`), and any non-string inner
  `name` (int/bool/float/list/dict) in either a
  top-level dict or a JSON-object string. Inner
  malformed counts **once at the same key**, not twice
  and not at a separate key: outer and inner share one
  read-site key and each constructed component adds at
  most one. A string starting `"{"` with broken JSON
  is legal plain text, not counted as malformed.
- Fallback `None` is the unset shape itself: the
  helper's return type is `str | None`, legal `""`
  already maps to `None`, and a PCB model-less component
  is exactly what the reference fallback and summary
  fields expect. `""` would differ in shape from unset
  while behaving identically through truthiness gates
  (`sym.model or pcb.model`, `pcb.model or ""`), so
  `None` is used. There is no fallback chain from a
  present-malformed body value to `attrs`, and no
  revival of a shadowed source.
- Counting unit is per **PCB component constructed**
  from the `components` dict (instantiation read point,
  QE/QF/QG precedent), not per record: duplicate
  COMPONENT ids overwrite in `components` before
  construction, so only the final body is read once
  (earlier overwritten malformed uncounted; two
  malformed duplicate records count once); component
  records dropped by falsy/invalid `_pcb_record_id` are
  never constructed; orphan `attrs[component_id]`
  with no COMPONENT is never read; duplicate ATTR
  records leave only the final stored value. Unmatched
  PCB components (no schematic designator) are still
  constructed and counted. Same file as both params:
  the schematic loader never reads `DeviceName`, so
  only the PCB-side constructed reads count.

## Consequence direction

Reference lookup is schematic-first:
`references_by_model.get(sym.model or "")`, then
`references_by_model.get(pcb.model or "")`. Dismantling
a fabricated PCB model leaves the PCB side model-less,
so lookup falls to the schematic model only:

- If the schematic model is in the reference table,
  the reference is still found via the schematic model;
  only the component summary's `pcb_model` changes from
  the fabricated literal to `None` (findings and
  reference stats unchanged).
- If the schematic model is absent or not in the table,
  the old fabricated PCB model could match a reference
  row whose model literally equalled the coerced form
  (`123` -> `"123"`); after dismantling, lookup misses
  and emits the info-level `NO_REFERENCE` finding.
  `pcb_model`/`reference_model` become `None`, and
  `unmatched_pcb` model becomes `None`.
- Legal PCB models still serve as the fallback when the
  schematic model misses, unchanged.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`,
no malformed key in any output — byte-identical:

- cli `check2('tests/fixtures/demo/P1.esch2',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 2159
  bytes, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`.
- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.
- cli `check4('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`
  (check_production): 5233 bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`.

## Tests

New `test_malformed_check2_device_name_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 39 -> 40), pinning:

- direct helper legal forms (`"MODEL"`, spaced strip,
  legal `"123"`/`"None"`, dict/JSON dict inner name
  strip, invalid-JSON `"{not json"`), unset forms
  (`None`, `""`, whitespace, `{}`, missing/None/empty
  inner name, `{"other":...}`, JSON null/empty),
  and every malformed top-level/inner shape (`123`,
  `["X"]`, `0`, `[]`, `True`, `False`, `1.5`, dict or
  JSON inner int/list/bool/nested dict) yielding
  `None` with exactly `{malformed_check2_device_name_inputs: 1}`;
- loader source shapes: body-attrs JSON/dict legal,
  `attrs` fallback legal, `None`/`""`/whitespace
  unset uncounted in both sources, body-attrs key
  present with `None`/`""`/whitespace shadows legal
  `attrs`, ATTR `None` never stored (and does not clear
  a prior legal value), body/attrs malformed counted 1,
  legal body shadows malformed `attrs` uncounted,
  malformed body shadows legal `attrs`,
  non-dict body attrs clears to `{}` and falls back,
  ATTR overwrite semantics (malformed->legal
  uncounted, legal->malformed counted 1, two malformed
  final value counted 1);
- counting point: duplicate COMPONENT ids final body
  only (bad->legal 0, legal->bad 1, bad->bad 1);
  orphan ATTR uncounted; unmatched PCB component
  still constructed and counted (`coverage` key 1,
  matched 0, one `unmatched_pcb`);
- real-fixture mutation: both COMPONENT DeviceName
  values to `123` -> key 2; clean and cli clean have
  no key; cli dirty has key 2; `None`/`""`/whitespace
  and inner-malformed mutations normalized identical to
  `123` mutation modulo the key; same dirty file as
  both params counts 2 once (PCB side only);
- consequence: with fake reference model `"123"`,
  legal D1 DeviceName `'{"name":"123"}'` matches it
  (no `NO_REFERENCE`, `pcb_model`/`reference_model`
  `"123"`), malformed D1 `{"name":123}` counts 1 and
  emits `NO_REFERENCE` for D1 with both models `None`;
  with schematic model `KT-0603R` in the reference
  table, legal and malformed runs both resolve
  `reference_model` `KT-0603R` with no errors, only
  `pcb_model` changes from `"123"` to `None`.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 40 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change.

## Caveats

- A PCB component whose exporter wrote a malformed
  `DeviceName` (numeric/list/bool, or a dict/JSON
  object with malformed inner `name`) now has no model
  on the PCB side. Any reference lookup that previously
  succeeded only through the coerced PCB literal becomes
  `NO_REFERENCE` (info), and `pcb_model`/unmatched model
  outputs become `None`. The counter names the exporter
  bug; the fix is a string `DeviceName`/inner `name`.
- Bool DeviceNames were already swallowed to no model;
  they now also count. An exporter writing `true`/
  `false` placeholders sees the counter where before
  there was silence (outcome unchanged).
- A dict/JSON object with missing/`None`/empty
  `name`, or a dict lacking `name` entirely, is treated
  as unset (uncounted `None`), not present-malformed;
  malformed nested `name` is counted once and never
  recursed into a second level.
- A plain string starting `"{"` that is not valid JSON
  object text remains a legal plain model name returned
  verbatim (uncounted), preserving the old behavior.
- The counter is per constructed PCB component, not an
  exporter-record census: overwritten duplicate
  COMPONENT ids, dropped component ids, overwritten
  ATTR values, orphan ATTR buckets, and shadowed
  `attrs` values are uncounted; unmatched constructed
  components are counted; outer vs inner malformed share
  one key and one count.
- `body_attrs` non-dict reset to `{}` and its fallback
  to `attrs` is existing behavior and is not counted
  here (separate un-surfaced shape); shadowing by an
  unset body key is preserved and not revived.
- Only the PCB loader reads `DeviceName`; passing the
  same dirty file as both parameters counts the PCB
  constructed reads once.

## Next (QM proposal)

Queue H step 58: check2 PCB pad net values
(`PAD.netName` and `PAD_NET.padNet`) counted disclosure —
the smallest substantive next silent-coercion site.
At `bf42c89` two sites in `_load_pcb_components` feed
one pad net field: PAD `net` is
`_as_text(body.get("netName"))` at line 1524, and
PAD_NET link net is `_as_text(body.get("padNet")) or ""`
at line 1539, combined at consumption by
`net = (link[2] if link else None) or pad["net"] or None`.
Both `_as_text` calls currently coerce top-level
non-string scalar/list (`123` -> `"123"`, `["GND"]` ->
`"['GND']"`, `0` -> `"0"`, `[]` -> `"[]"`) into a
fabricated pad net and silently swallow `True`/`False`
to unset, with no disclosure; the `or` chain then does
truthiness fallback (PAD_NET `padNet` preferred, empty/
unset falls to PAD `netName`, both empty -> `None`).
The QM audit must re-derive per-source unset shapes
(PAD `netName` missing/`None`/`""`/whitespace ->
`None`; PAD_NET `padNet` missing/`None`/`""`/whitespace
-> `""` which also shadows PAD net via `or`), the
counting point (per consumed pad in constructed PCB
component vs per PAD/PAD_NET record; duplicate PAD id
overwrites `pad_defs`, duplicate PAD_NET link id
overwrites `pad_links`, orphan/unconsumed entries
unread), and the consequence direction (pad net feeds
`PIN_NET_COLLAPSE` equality, polarity network class
for `POLARITY_NET_SUSPECT`, and `pcb_pads` summary
`net`). Apply the established rule: legal strings
verbatim modulo existing strip, unset uncounted with
justified fallback, present malformed counted once at
a new dynamic key (e.g. `malformed_check2_pcb_pad_net_inputs`,
decide single key vs per-source split by side/storage
precedent) and never guessed, preserving the existing
PAD_NET-over-PAD fallback order and zero-case bytes.

Deferred beyond QM: schematic `partId` coercions at
`bf42c89` — ATTR Symbol-model key line 1350, ATTR
`pin_attrs` key line 1356, PIN `partId` line 1364,
COMPONENT `partId` line 1408 (one field, four sites,
a bigger round); check2 `float(x/y)` raises instead of
coercing (crash-hardening, not silent disclosure).
