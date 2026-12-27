# Round PO Report

Queue H step 34: check3 DOCHEAD body `docType`
counted disclosure. Baseline `e31c78b`, code commit
`f800c1a`. No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. (Hand-finished after the
dispatched worker died silently with no edits; HEAD
was verified unmoved at `e31c78b` before editing, and
the zero-case was captured before editing.)

## Audit: the read site and consumption gating

One read site in `src/geotruth/check3.py`
`_load_elements` (line 1979 at baseline, the first
read in the loader):
`doc_type=str(body.get("docType",""))`, then
`doc_uuid=str(body.get("uuid") or "") if
doc_type=="FOOTPRINT" else ""`. `doc_type` is the
master gate for every following record: only `"PCB"`
reaches the LAYER/LINE/VIA/POLY branches and
COMPONENT/ATTR handling; only `"FOOTPRINT"` buckets
PAD definitions under `doc_uuid` (all other PAD
definitions fall into the anonymous/unqualified
bucket regardless of doc type).

Proven synthetically before fixing (DOCHEAD with
varying `docType` + `uuid="fp1"`, probe LAYER/LINE
plus a PAD later linked from a PCB component):
legal `"PCB"` -> LINE and PAD consumed; legal
`"FOOTPRINT"`/`"SYMBOL"`/`"DEVICE"`/`""`/`" PCB"`/
`"pcb"` and unset `None`/missing -> LINE gated out,
PAD resolved via the anonymous bucket; malformed
`123`/`0`/`True`/`False`/`1.5`/`["PCB"]`/`[]`/
`{"t": "PCB"}` -> exactly the gated-out outcome,
with no counter in any case. This site has no `or`,
so explicit `null` coerced to `"None"` (not `""`),
`123` to `"123"`, `["PCB"]` to `"['PCB']"` — the
whole document silently gated out or its pads
anonymous, and every downstream counter stayed
silent because nothing downstream was consumed. No
JSON non-string coerces to `"PCB"` or `"FOOTPRINT"`,
so malformed can only subtract consumption, never
fabricate it; dirty-case geometry is therefore
unchanged by the fix — disclosure only. Rounds PL
(`_pad_net_net`), PM (`_net_name`) and PN
(`_layer_type`) are the direct precedents and their
semantics are mirrored.

Fixture verified: 7 DOCHEAD records — 2 SYMBOL,
2 FOOTPRINT, 2 DEVICE, 1 PCB — all legal strings.

Consumption gating, in read order:

- Every DOCHEAD record is consumed (it is the gate
  itself; there is no gate above it), so every
  present-malformed `docType` counts, wherever it
  appears in the file.
- `uuid` is read only when `doc_type=="FOOTPRINT"`,
  so a malformed `docType` pre-empts the uuid read
  on the same record: its PAD definitions fall into
  the anonymous bucket even when a well-formed uuid
  is present. Pinned with a same-id PAD collision
  (footprint pad at x=0 vs anonymous pad at x=100):
  legal FOOTPRINT resolves the x=0 pad via the
  fp1 bucket; malformed/`""`/`None`/missing resolve
  the x=100 anonymous pad, geometry identical.
- Duplicates count per consumed record; doc state
  is last-wins both ways (PCB then malformed gates
  the following document; malformed then legal PCB
  recovers consumption for the later document only,
  earlier records stay gated out).
- Downstream malformed fields inside a gated-out
  document (LAYER `layerType`, LINE `netName`/
  `width`) are never read and never count; only
  the `docType` itself counts. Pinned by test.

## Counting rule implemented

New helper `_doc_type(value, stats)` in check3, used
by the one read site, following the established
`malformed_*_inputs` pattern:

- Legal = string, returned verbatim (no strip;
  `"PCB"`/`"FOOTPRINT"` gate exactly as today, other
  legal types like SYMBOL/DEVICE are normal and
  uncounted; `" PCB"` and `"pcb"` stay non-PCB, as
  today).
- `None`/missing = unset, fallback `""` (gated out /
  anonymous bucket), uncounted. Note today's `"None"`
  coercion was equally non-PCB/non-FOOTPRINT, so
  geometry is unchanged — pinned against both the
  `""` and malformed geometry signatures.
- Present-malformed (int incl. `0`, bool incl.
  `False`/`True`, float, list incl. `[]`, dict) =
  counted once per consumed DOCHEAD record on the
  dynamic key `malformed_check3_doc_type_inputs`,
  fallback `""`, never guessed. Because no malformed
  value could ever coerce into `"PCB"`/`"FOOTPRINT"`,
  the fallback preserves dirty-case geometry bit for
  bit.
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

New `test_malformed_check3_doc_type_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 42 -> 43), pinning: legal `"PCB"`
consumed uncounted; legal non-PCB
`FOOTPRINT`/`SYMBOL`/`DEVICE`/`""`/`" PCB"`/`"pcb"`
verbatim gated out uncounted; `None`/missing unset
uncounted with geometry identical to `""`;
present-malformed `123/0/True/False/1.5/["PCB"]/[]/
{"t": "PCB"}` each counted once, gated out, geometry
identical to the legal `""` case; downstream
counters (layer_type/net_name/line_width) silent
inside a malformed-gated document; duplicates count
per record (2) and last-wins both ways; recovery
(malformed then legal PCB: only the later LINE
consumed, count 1); FOOTPRINT bucket / uuid
pre-emption collision (legal FOOTPRINT resolves the
bucketed x=0 pad, malformed `123/0/False/
["FOOTPRINT"]` and `""`/`None`/missing resolve the
anonymous x=100 pad with identical geometry,
malformed counted once, unset uncounted);
real-fixture mutation (all 7 DOCHEAD = `123` -> count
7, geometry identical to the `docType=""` fallback
mutation and to the `None` mutation, None
uncounted); cli clean has no key, dirty counts 2
(synthetic) / 7 (fixture) with no double count from
the double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check3.py` 43 passed,
`test_check2.py` 25 passed, `test_check4.py` 42
passed.

## Caveats

- Disclosure only: a board whose exporter wrote
  numeric `docType` values still loses the whole
  document's consumption (PCB geometry gated out,
  footprint pads anonymous), now counted instead of
  silent. Guessing a doc type from a malformed value
  would risk fabricating consumption.
- The counter does not split by what the document
  would have been (PCB vs FOOTPRINT vs other);
  per-type attribution is not warranted for one
  field with one rule, and the malformed value
  itself carries no reliable type signal.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged, same as all
  prior check3 `malformed_*` keys.
- Remaining `str(... or "")` / silent-coercion sites
  in the check3/check2 loaders (grep after this
  round, line numbers at `f800c1a`): check3 DOCHEAD
  `uuid` (2014), COMPONENT head `id` (2017), ATTR
  `parentId`/`key`/`value` (2036-2039), PAD
  primitive-id (2044), PAD `defaultPad.padType`
  shape (2092), element primitive-id
  `str(rec.head.get("id", ""))` (2150/2165/2183);
  check2 ATTR `key` (312), `partId` (326/332 no-`or`,
  370), head `id` (331/338), component/pad `id`
  (455/459). The detail-dict sites (check3 ~510-860)
  read internally generated findings, not source
  records, and are not disclosure candidates.

## Next (PP proposal)

Queue H step 35: check3 PAD `defaultPad.padType`
shape counted disclosure — the smallest substantive
remaining site (`src/geotruth/check3.py` line 2092
at this baseline,
`shape=str(default_pad.get("padType", ""))`, no
`or`). `_PadDef.shape` is compared (upper-cased)
against `RECT`/`ELLIPSE`/`ROUND` in
`_pad_is_copper_free` and the pad polygon builder,
deciding rectangle/ellipse outline vs the
conservative fallback outline. Malformed values
coerce silently (`123` -> `"123"`, explicit `null`
-> `"None"`, `["RECT"]` -> `"['RECT']"`): the pad
silently loses its declared outline class,
uncounted. No JSON non-string coerces (after
`upper()`) to `RECT`/`ELLIPSE`/`ROUND`, so malformed
can only subtract the outline class, never fabricate
one — disclosure-only, dirty geometry unchanged,
exactly mirroring PN/PO. Apply the PL/PM/PN/PO rule:
legal = string verbatim; missing unset uncounted
(fallback `""` as today); `None` unset uncounted
(today's `"None"` is equally non-special, geometry
unchanged — pin it); present-malformed counted once
per consumed PAD record on dynamic key
`malformed_check3_pad_type_inputs` only when
nonzero, fallback `""`. Pin gating: the PAD branch
skips empty primitive-id records before the read,
and a non-dict `defaultPad` is replaced by `{}` so
its `padType` is never read — neither counts;
duplicate PAD records count per consumed record
(same-id overwrite does not undo consumption);
PAD records are consumed in every doc type (bucket
choice does not gate the read), so FOOTPRINT and
anonymous pads count alike. Zero-case byte-identical
check against the check3 fixture output (369 bytes,
sha256 above). Alternatives considered and deferred:
DOCHEAD `uuid` (2014) is a join key — malformed
`123` -> `"123"` can false-join an ATTR footprint
value `"123"` today, so a strict `""` fallback
changes join semantics (anonymous bucket) and needs
its own audit, like ATTR footprint linkage and
COMPONENT/PAD head `id`; element primitive-id
(2150/2165/2183) is label-only in findings detail —
smaller but not substantive; check2 `partId` coerces
consistently across its read sites today, so a
strict fallback risks false-joining distinct parts
on `""` — a bigger design question than one
disclosure round.
