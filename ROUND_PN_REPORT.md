# Round PN Report

Queue H step 33: check3 LAYER body `layerType`
counted disclosure. Baseline `3c2d61b`, code commit
`534e674`. No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. (Hand-finished after the
dispatched worker died silently ~1 min in, after the
zero-case capture, with no edits; HEAD was verified
unmoved at `3c2d61b` before editing.)

## Audit: the read site and consumption gating

One read site in `src/geotruth/check3.py`
`_load_elements` (line 2040 at baseline), PCB-doc
LAYER branch only:
`layer_type=str(body.get("layerType") or "")`, then
`layer_types[layer_id] = layer_type` and
`if layer_type in ("TOP", "BOTTOM", "SIGNAL"):
copper_ids.add(layer_id)`. `copper_ids` gates
POLY/POUR/FILL admission (`layer_i not in copper_ids`
drops the element), LINE layer sets, and VIA/PAD
layer coverage. (`layer_types` itself is written but
never read elsewhere in the module — a dead store;
the assignment is kept for a minimal diff, and the
fallback `""` only changes what that unread dict
holds for truthy-malformed values.)

Proven synthetically before fixing (PCB doc, one
LAYER id 1 with varying `layerType`, probe POLY +
LINE on layer 1 and one VIA): legal `TOP`/`BOTTOM`/
`SIGNAL` -> POLY admitted, LINE layers `(1,)`, VIA
layers `(1,)`; legal non-copper `SILK`/`""` and
unset `None`/missing -> POLY dropped, LINE/VIA
layers `()`; malformed `123`/`0`/`False`/`True`/
`1.5`/`["TOP"]`/`{"t": "TOP"}` -> exactly the
non-copper outcome, with no counter in any case.
Truthy malformed coerced to non-copper labels
(`123` -> `"123"`, `["TOP"]` -> `"['TOP']"`), falsy
malformed `0`/`False` collapsed to `""` — a layer
silently lost copper status and its elements dropped
or lost layer attribution, uncounted. No JSON
non-string coerces to `TOP`/`BOTTOM`/`SIGNAL`, so
malformed can only subtract copper, never fabricate
it; dirty-case geometry is therefore unchanged by
the fix — disclosure only. Round PL (`_pad_net_net`)
and PM (`_net_name`) are the direct precedents and
their semantics are mirrored.

Consumption gating, in read order:

- PCB-doc gate: the LAYER branch sits below
  `if doc_type != "PCB": continue`; a LAYER record in
  a FOOTPRINT/SYMBOL (or any non-PCB) document is
  never read and never counts. Verified in the
  fixture: 109 FOOTPRINT vs 60 PCB LAYER records
  (169 total); only the 60 PCB records are consumed.
  All 60 PCB `layerType` values are legal strings
  (1 TOP, 1 BOTTOM, 32 SIGNAL, 26 non-copper types).
- `layer_id` resolution precedes the `layerType`
  read: head refs (`["LAYER",<id>]`) win and body
  `layerId` is not read at all; only the fallback
  path (head refs missing/unparseable) consumes body
  `layerId` via `_layer_id(..., unset=0, fallback=0)`.
  So a record malformed in both body `layerId`
  (fallback path only) and `layerType` counts both
  keys once each (`malformed_layer_id_inputs` +
  `malformed_check3_layer_type_inputs`, layer_id
  falls back to 0); with head refs present, junk body
  `layerId` stays uncounted while malformed
  `layerType` still counts. No masking either way:
  the `layerType` read is unconditional within the
  branch, after layer_id resolution.
- Duplicates count per consumed record.
  `copper_ids` only ever adds: a legal copper record
  followed by a malformed record with the same id
  counts the malformed record and keeps copper
  status; malformed-then-legal counts once and the
  layer becomes copper.

## Counting rule implemented

New helper `_layer_type(value, stats)` in check3,
used by the one read site, following the established
`malformed_*_inputs` pattern:

- Legal = string, returned verbatim (no strip;
  copper iff in the existing `TOP`/`BOTTOM`/`SIGNAL`
  set, exactly as today; non-copper legal types like
  `TOP_SILK` are normal and uncounted; `" TOP"` and
  `"top"` stay non-copper, as today).
- `None`/missing = unset, fallback `""` (non-copper),
  uncounted — exactly as before.
- Present-malformed (int incl. `0`, bool incl.
  `False`/`True`, float, list incl. `[]`, dict) =
  counted once per consumed PCB LAYER record on the
  dynamic key `malformed_check3_layer_type_inputs`,
  fallback `""` (non-copper), never guessed. Note
  `0`/`False` are present-malformed here, not unset —
  the old `or ""` collapse is exactly what is being
  disclosed. Because no malformed value could ever
  coerce into the copper set, the fallback preserves
  dirty-case geometry bit for bit.
- Surfaced via cli `check3` dynamic keys (added to
  both the stats seed and
  `_add_malformed_transform_keys`), nonzero only.
  Cli loads the file twice but passes stats once (to
  `check_spacing`), so no double count; pinned by
  test.

## Zero-case

Captured before editing and re-verified after:
cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`
`json.dumps(sort_keys=True, ensure_ascii=False)` is
369 bytes, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`,
no malformed key — byte-identical.

## Tests

New `test_malformed_check3_layer_type_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 41 -> 42), pinning with POLY/LINE/VIA
probe elements on layer 1: legal copper
`TOP`/`BOTTOM`/`SIGNAL` verbatim (copper, uncounted);
legal non-copper `TOP_SILK`/`OUTLINE`/`""`/`" TOP"`/
`"top"` verbatim (non-copper, uncounted);
`None`/missing unset uncounted; present-malformed
`123/0/True/False/1.5/["TOP"]/[]/{"t": "TOP"}` each
counted once with geometry identical to the legal
`""` case; duplicates count per record (2), and
`copper_ids` add-only order both ways (legal-then-
malformed keeps copper with count 1, malformed-then-
legal becomes copper with count 1); non-PCB
(FOOTPRINT) LAYER records uncounted; layerId
interaction both ways — head refs present + junk
body `layerId` + malformed `layerType` counts
layer_type only, fallback path both-malformed counts
both keys once each, fallback legal body `layerId`
resolves the id with malformed `layerType` counted
and legal `TOP` copper uncounted; real-fixture
mutation (all 169 LAYER records = `123` -> count 60,
only PCB-doc records consumed, geometry identical to
the `layerType=""` fallback mutation); cli clean has
no key, dirty counts 2 (synthetic) / 60 (fixture)
with no double count from the double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check3.py` 42 passed,
`test_check2.py` 25 passed, `test_check4.py` 42
passed.

## Caveats

- Disclosure only: a board whose exporter wrote
  numeric `layerType` values still loses those
  layers' copper status (POLY/POUR/FILL dropped,
  LINE/VIA/PAD layer attribution lost), now counted
  instead of silent. Guessing a layer type from a
  malformed value would risk fabricating copper.
- The counter does not split by layer id or by
  whether the layer was otherwise copper; per-layer
  attribution is not warranted for one field with
  one rule.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged, same as all
  prior check3 `malformed_*` keys.
- Remaining `str(... or "")` / silent-coercion sites
  in the check3/check2 loaders (grep after this
  round, line numbers at `534e674`): check3 DOCHEAD
  `docType` (1979, no `or`) and `uuid` (1980),
  COMPONENT head `id` (1983), ATTR
  `parentId`/`key`/`value` (2002-2005), PAD
  primitive-id (2010), PAD `defaultPad.padType`
  shape (2058), element primitive-id
  `str(rec.head.get("id", ""))` (2116/2131/2149);
  check2 ATTR `key` (312), `partId` (326/332 no-`or`,
  370), head `id` (331/338), component/pad `id`
  (455/459). The detail-dict sites (check3 ~510-860)
  read internally generated findings, not source
  records, and are not disclosure candidates.

## Next (PO proposal)

Queue H step 34: check3 DOCHEAD body `docType`
counted disclosure — the smallest substantive
remaining site (`src/geotruth/check3.py` line 1979
at this baseline, `doc_type=str(body.get("docType",
""))`, the first read in `_load_elements`).
`doc_type` is the master gate for every following
record: only `"PCB"` reaches the LAYER/LINE/VIA/
POLY branches and COMPONENT/ATTR handling, only
`"FOOTPRINT"` buckets PAD definitions under
`doc_uuid`. Malformed values coerce silently
(`123` -> `"123"`, explicit `null` -> `"None"` —
this site has no `or`, so `None` does not even
collapse to `""` — `["PCB"]` -> `"['PCB']"`): the
whole document is gated out or its pads fall into
the anonymous bucket, uncounted, and every
downstream counter stays silent because nothing is
consumed. No JSON non-string coerces to `"PCB"` or
`"FOOTPRINT"`, so malformed can only subtract
consumption, never fabricate it — disclosure-only,
dirty geometry unchanged, exactly mirroring PN.
(Fixture: 7 DOCHEAD records — 2 SYMBOL, 2 FOOTPRINT,
2 DEVICE, 1 PCB — all legal strings.) Apply the
PL/PM/PN rule: legal = string verbatim; missing
unset uncounted (fallback `""` as today); `None`
unset uncounted per the established rule (today's
`"None"` is equally non-PCB/non-FOOTPRINT, so
geometry is unchanged — pin it); present-malformed
counted once per consumed DOCHEAD record on dynamic
key `malformed_check3_doc_type_inputs` only when
nonzero, fallback `""`. Pin gating: `uuid` is read
only when `doc_type == "FOOTPRINT"`, so malformed
`docType` pre-empts the uuid read on the same
record; repeated DOCHEAD records count per record
with last-wins doc state; a malformed DOCHEAD
followed by a legal PCB DOCHEAD recovers consumption
for the later document only. Zero-case
byte-identical check against the check3 fixture
output (369 bytes, sha256 above). Alternatives
considered and deferred: element primitive-id
(2116/2131/2149) is label-only in findings detail —
smaller but not substantive; ATTR footprint linkage
and COMPONENT/PAD head `id` are join keys where a
`""` fallback changes join semantics and needs its
own audit; check2 `partId` coerces consistently
across its read sites today, so a strict fallback
risks false-joining distinct parts on `""` — a
bigger design question than one disclosure round.
