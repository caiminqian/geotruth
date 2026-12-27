# Round PQ Report

Queue H step 36: check3 ATTR `key` counted
disclosure. Baseline `f79e7ed`, code commit
`62cb74d`. No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. (Hand-finished; HEAD
verified unmoved at `f79e7ed` and the working tree
clean apart from the pre-existing reports/logs
before editing, and the zero-case captured before
editing.)

## Audit: the read site and consumption gating

One read site in `src/geotruth/check3.py`
`_load_elements` ATTR branch (line 2073 at
baseline): `key=str(body.get("key") or
"").strip().lower()`, compared against
`footprint`/`footprintuuid`/`footprintid`; a hit
(with a non-empty `parentId`) records `value` in
`component_footprints`, the component ->
footprint-document linkage `_resolve_pad_link`
uses before falling back to anonymous/global-unique
pad resolution.

Proven synthetically before fixing (two FOOTPRINT
docs fp1/fp2 both defining pad `p1` at different
geometry, so without the linkage the pad id is
ambiguous and no element is built; PCB component
c1, ATTR parentId c1 value fp1, PAD_NET c1/1/p1):
legal `"Footprint"`/`" footprint "`/
`"FOOTPRINTUUID"` -> Polygon built; malformed
`123`/`["Footprint"]`/`0`/`False`/`[]` and unset
`None`/`""`/`"Symbol"` -> no element, with no
counter in any case. Truthy malformed coerced
silently (`123` -> `"123"`, `["Footprint"]` ->
`"['footprint']"` after strip/lower) and never
matched, so the linkage was silently dropped;
falsy malformed fell to `""` via `or`, equally
silent. No JSON non-string coerces (after
`strip().lower()`) into the three footprint
names, so malformed can only subtract the
linkage, never fabricate one; dirty-case geometry
is therefore unchanged by the fix — disclosure
only. Rounds PL (`_pad_net_net`), PM (`_net_name`),
PN (`_layer_type`), PO (`_doc_type`) and PP
(`_pad_type`) are the direct precedents and their
semantics are mirrored.

Fixture verified: 29 ATTR records (16 SYMBOL,
6 FOOTPRINT, 7 PCB), all keys legal strings; the
7 PCB-doc records include the 2 `Footprint`
linkage records.

Consumption gating, in read order:

- ATTR records are consumed only in PCB docs (the
  branch requires `doc_type == "PCB"`), so a
  malformed key under a FOOTPRINT/SYMBOL/`""` doc
  head is never read and never counts.
- `parentId` is read before `key` but does not
  gate the key read: an empty/missing parent with
  a malformed key still counts (and records no
  linkage); an empty parent with a legal key
  records no linkage, uncounted.
- `value` is read only when parent and key both
  match, so a malformed key pre-empts the value
  read on the same record (value `fp1` on a
  malformed-key record links nothing). A legal key
  with empty/missing value records no linkage.
- Duplicates count per consumed record; linkage
  is last-wins, and a malformed record does not
  undo an existing linkage (legal then malformed:
  count 1, linkage kept; malformed then legal:
  count 1, linkage set; malformed twice: count 2,
  no linkage).

## Counting rule implemented

New helper `_attr_key(value, stats)` in check3,
used by the one read site, following the
established `malformed_*_inputs` pattern:

- Legal = string, returned verbatim (existing
  strip/lower compare at the read site unchanged,
  so `" Footprint "` still links and `"Symbol"`
  still does not).
- `None`/missing = unset, fallback `""` (no
  linkage), uncounted — exactly today's outcome.
- Present-malformed (int incl. `0`, bool incl.
  `False`/`True`, float, list incl. `[]`, dict) =
  counted once per consumed ATTR record on the
  dynamic key `malformed_check3_attr_key_inputs`,
  fallback `""`, never guessed. Because no
  malformed value could ever coerce into the three
  footprint names, the fallback preserves
  dirty-case geometry bit for bit.
- Surfaced via cli `check3` dynamic keys (added to
  both the stats seed and
  `_add_malformed_transform_keys`), nonzero only.
  Cli loads the file twice but passes stats once
  (to `check_spacing`), so no double count; pinned
  by test.

## Zero-case

Captured before editing and re-verified after:
cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`
`json.dumps(sort_keys=True, ensure_ascii=False)` is
369 bytes, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`,
no malformed key — byte-identical.

## Tests

New `test_malformed_check3_attr_key_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 44 -> 45), pinning on the
two-footprint board above: legal
`Footprint`/`footprint`/`FOOTPRINT`/
`" Footprint "`/`FootprintUUID`/`footprintuuid`/
`" FootPrintId\t"` link and build the fp1 pad,
uncounted; other legal strings `""`/`Symbol`/
`Designator`/`FootprintX`/`foot print` verbatim
no linkage, uncounted; `None`/missing unset
uncounted with geometry identical to the `""`
case; present-malformed
`123/0/True/False/1.5/["Footprint"]/[]/{"k":
"Footprint"}` each counted once, geometry
identical to the legal `""` case (value `fp1`
pre-empted, never read); empty/missing `parentId`
does not gate the key read (malformed still
counts, legal records no linkage); legal key with
empty/missing value records no linkage;
duplicates count per record (malformed+legal and
legal+malformed: count 1, linkage present;
malformed+malformed: count 2, none; legal fp1
then legal fp2: last-wins fp2 geometry);
doc-type gating (malformed ATTR under
FOOTPRINT/SYMBOL/`""` heads never counts, legal
PCB linkage unaffected); real-fixture mutation
(all 29 ATTR `key` = `123` -> count exactly 7,
the PCB-doc records only, geometry identical to
the `key=""` fallback mutation and to the `None`
mutation, None uncounted); cli clean has no key,
dirty counts 2 (synthetic) / 7 (fixture) with no
double count from the double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check3.py` 45 passed,
`test_check2.py` 25 passed, `test_check4.py` 42
passed.

## Caveats

- Disclosure only: a board whose exporter wrote
  numeric/list ATTR keys still loses those
  components' footprint linkage (pads fall back
  to anonymous/global-unique resolution, or are
  dropped when the pad id is ambiguous), now
  counted instead of silent. Guessing a key name
  from a malformed value would risk fabricating
  a linkage.
- The counter does not split by which linkage
  was lost; a malformed key carries no reliable
  signal of the intended attribute name, and
  non-footprint attributes (Symbol/Designator/…)
  are equally invisible to check3 either way.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged, same as
  all prior check3 `malformed_*` keys.
- Remaining `str(... or "")` / silent-coercion
  sites in the check3/check2 loaders (grep after
  this round, line numbers at `62cb74d`): check3
  DOCHEAD `uuid` (2088), COMPONENT head `id`
  (2091), ATTR `parentId`/`value` (2110/2113), PAD
  primitive-id (2118), PAD `plated`
  `bool(body.get("plated", True))` (2161), element
  primitive-id `str(rec.head.get("id", ""))`
  (2224/2239/2257); check2 ATTR `key` (312),
  `partId` (326/332 no-`or`, 370), head `id`
  (331/338), component/pad `id` (455/459), model
  `Symbol` lookup (379). The detail-dict sites
  (check3 ~510-860) read internally generated
  findings, not source records, and are not
  disclosure candidates.

## Next (PR proposal)

Queue H step 37: check2 ATTR `key` counted
disclosure — the smallest substantive remaining
site (`src/geotruth/check2.py` line 312 at this
baseline, `key = str(body.get("key") or "")`, the
exact mirror of this round in the schematic
loader). The key is compared against `"Symbol"`
(symbol-model linkage) and the pin keys
`"Pin Number"`/`"Pin Name"` (pin attribute
linkage), and stored as the attribute-dict key;
a malformed truthy key coerces silently (`123`
-> `"123"`, `["Symbol"]` -> `"['Symbol']"`) and
never matches, so the symbol/pin linkage is
silently dropped, uncounted. No JSON non-string
coerces into `Symbol`/`Pin Number`/`Pin Name`,
so malformed can only subtract linkage, never
fabricate it — disclosure-only, mirroring
PL/PM/PN/PO/PP/PQ, surfaced on a dynamic
`malformed_check2_attr_key_inputs` key via the
coverage stats (the `malformed_check2_pad_num_inputs`
precedent). Audit points for that round: check2
consumes ATTR in every doc type (no PCB gate),
`parentId`/`partId`/`value` gating differs per
consumer branch, and the coerced key is also an
`attrs` dict key, so the `""` fallback must be
pinned against downstream attribute lookups (a
malformed record must not overwrite a legal
same-name attribute). Alternatives considered
and deferred: check3 PAD `plated` (2161) is
substantive (`"false"` -> `True` fabricates a
plated through-hole, `None` -> `False` today) but
its unset/fallback semantics change geometry and
need their own audit, like the join keys
(DOCHEAD `uuid`, ATTR `parentId`/`value`,
COMPONENT/PAD head `id`, check2 `partId`), where
a strict `""` fallback changes join semantics;
element primitive-id (2224/2239/2257) is
label-only in findings detail — smaller but not
substantive.
