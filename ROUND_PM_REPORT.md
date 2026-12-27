# Round PM Report

Queue H step 32: check3 LINE/VIA/POLY-POUR-FILL body
`netName` counted disclosure — one field at three read
sites, one shared counter. Baseline `4a35a9b`, code
commit `c42c906`. No push. Pre-existing modified
reports and untracked logs untouched; code/tests
staged by filename and staged diff verified before
commit. (Hand-finished after the dispatched worker
died silently with no edits; HEAD was verified
unmoved at `4a35a9b` before editing.)

## Audit: the read sites and consumption gating

Three read sites in `src/geotruth/check3.py`
`_load_elements` (lines 2019/2039/2053 at baseline):
LINE, VIA, and the shared POLY/POUR/FILL branch, each
`net=str(body.get("netName") or "")` followed by
`if not net: continue`. The net label lands in
`Segment`/`Circle`/`Polygon.net` and decides spacing
attribution against foreign-net elements.

Proven synthetically before fixing (valid geometry
per kind, varying only `netName`, all five kinds):
truthy malformed values coerced into net names —
`123` -> element on net `"123"`, `True` -> `"True"`,
`1.5` -> `"1.5"`, `["NET1"]` -> `"['NET1']"`,
`{"n": 1}` -> `"{'n': 1}"` — each able to false-join
a real net of that literal name; falsy malformed
`0`/`False`/`[]` collapsed to `""` exactly like
`None`/missing/`""` and dropped the element; no
counter existed in any case. Check4 Round OS
(`_net_name`, key `malformed_check4_net_name_inputs`)
and Round PL (`_pad_net_net`) are the direct
precedents and their semantics are mirrored.

Consumption gating, in read order:

- PCB-doc gate: all three branches sit below
  `if doc_type != "PCB": continue`; a LINE/VIA/POLY
  record in a FOOTPRINT/SYMBOL (or any non-PCB)
  document is never read and never counts. In the
  fixture this gates out 30 of 51 netName-carrying
  records (12 FOOTPRINT POLY + 12 FOOTPRINT FILL +
  6 SYMBOL POLY); only the 18 PCB LINE + 3 PCB VIA
  records are consumed.
- The `netName` read is the first field read in each
  branch, before every downstream geometry gate:
  LINE endpoints then the degenerate (`a == b`) drop,
  then layerId/width; VIA diameter then the
  non-positive drop, then center; POLY layerId then
  the non-copper drop, then path. Counting therefore
  happens at consumption: a malformed netName counts
  and the record is skipped before any downstream
  field is read, and a legal-net record dropped by a
  downstream gate was still consumed (legal values
  simply never count).
- Downstream malformed counters (LINE endpoint/width,
  VIA diameter/center, POLY layer_id/path) are only
  reached for legal non-empty-net records, in their
  existing order: degenerate LINE pre-empts
  layerId/width, malformed endpoints fall back
  degenerate and likewise pre-empt width;
  non-positive or malformed VIA diameter pre-empts
  center; non-copper or malformed POLY layerId
  pre-empts path. A malformed netName on the same
  record pre-empts all of them.
- Duplicates count per consumed record; exact-
  duplicate elements deduped at the end do not undo
  consumption.

## Counting rule implemented

New shared helper `_net_name(value, stats)` in
check3, used by all three sites, following the
established `malformed_*_inputs` pattern:

- Legal = string, returned verbatim (no strip;
  `" NET1 "` stays a distinct net).
- `None`/missing = unset, fallback `""`, uncounted —
  element skipped exactly as before.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict) = counted
  once per consumed record on the one shared dynamic
  key `malformed_check3_net_name_inputs` (one field,
  one key, one helper — kinds sum), fallback `""`,
  never guessed/coerced. Note `0`/`False` are
  present-malformed here, not unset — the old
  `or ""` collapse is exactly what is being
  disclosed. The fallback `""` trips `if not net`,
  so a truthy-malformed netName no longer false-joins
  the literal coerced net name; the element drops out
  of geometry instead (disclosed trade-off, same as
  PL/OW).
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

New `test_malformed_check3_net_name_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 40 -> 41), pinning: legal verbatim incl.
unstripped `" NET1 "` and legal `""` for all five
kinds (LINE/VIA/POLY/POUR/FILL); `None`/missing unset
uncounted per kind; present-malformed `123/999/True/
False/0/1.5/["NET1"]/[]/{"net": "NET1"}` each counted
once with no element per kind; explicit no-false-join
(malformed `123`/`True` beside real nets `"123"`/
`"True"` join nothing); one shared counter summing
across kinds (5); duplicates count per record (2),
malformed+legal duplicate resolves with count 1;
non-PCB (FOOTPRINT) records of all kinds uncounted;
downstream interaction both ways — malformed netName
plus malformed endpoint/width/diameter/center/
layer_id/path counts the net name only, and legal-net
downstream gates keep their order (degenerate LINE
pre-empts layer/width, malformed endpoints count 4
and pre-empt width, non-positive/malformed VIA
diameter pre-empts center, non-copper/malformed POLY
layer pre-empts path, copper+malformed path token
counts path); real-fixture mutation (all 51
netName-carrying records = `123` -> count 21, only
PCB LINE/VIA consumed, geometry identical to the
`netName=""` fallback mutation, downstream neighbour
keys absent); cli clean has no key, dirty counts 2
(synthetic) / 21 (fixture) with no double count from
the double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
python3 tests/xxx.py`, no pytest), all RC=0:
`test_check3.py` 41 passed, `test_check2.py` 25
passed, `test_check4.py` 42 passed.

## Caveats

- The fallback drops the element from geometry rather
  than guessing its net; a board whose exporter wrote
  numeric netName values loses those elements from
  spacing findings, now disclosed by the counter
  instead of silently mislabelled.
- The shared key does not split by kind; per-kind
  attribution would need separate keys and is not
  warranted for one field with one rule.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged, same as all
  prior check3 `malformed_*` keys.
- Remaining `str(... or "")` / silent-coercion sites
  in the check3/check2 loaders (grep after this
  round, line numbers at `c42c906`): check3 DOCHEAD
  `docType` (1940, no `or`) and `uuid` (1941),
  COMPONENT/PAD head `id` (1944/1971), ATTR
  `parentId`/`key`/`value` (1963-1966), LAYER
  `layerType` (2040), element primitive-id
  `str(rec.head.get("id", ""))` (2077/2092/2110);
  check2 ATTR `key` (312), `partId` (326/332 no-`or`,
  370), head/body `id` (331/338/455/459). The
  detail-dict sites (check3 ~510-860) read internally
  generated findings, not source records, and are not
  disclosure candidates.

## Next (PN proposal)

Queue H step 33: check3 LAYER body `layerType`
counted disclosure — the smallest substantive
remaining site (`src/geotruth/check3.py` line 2040 at
this baseline, `layer_type=str(body.get("layerType")
or "")`, PCB-doc LAYER branch only). `layerType`
decides copper membership (`TOP`/`BOTTOM`/`SIGNAL`
enter `copper_ids`), which gates POLY/POUR/FILL
admission and LINE/VIA/PAD layer sets. Truthy
malformed values coerce to non-copper labels
(`123` -> `"123"`, `["TOP"]` -> `"['TOP']"`) and
falsy malformed `0`/`False` collapse to `""` — a
layer silently loses copper status and its elements
drop or lose layer attribution, uncounted. (No JSON
non-string coerces to `TOP`/`BOTTOM`/`SIGNAL`, so
malformed can only subtract copper, never fabricate
it; dirty-case geometry is therefore unchanged by
the fix — disclosure only.) Apply the PL/PM rule:
legal = string verbatim (any string, copper or not —
non-copper legal types like silk are normal);
`None`/missing unset uncounted (fallback `""`,
non-copper as today); present-malformed counted once
per consumed PCB LAYER record on dynamic key
`malformed_check3_layer_type_inputs` only when
nonzero, fallback `""`. Pin gating: non-PCB LAYER
records uncounted (109 FOOTPRINT LAYER records in
the fixture vs 60 PCB), counting at the `layerType`
read after layer_id resolution so a record malformed
in both body `layerId` (fallback path only; head
refs pre-empt it) and `layerType` counts both keys
once each, and duplicate LAYER records count per
record even though `copper_ids` only ever adds.
Zero-case byte-identical check against the check3
fixture output (369 bytes, sha256 above).
