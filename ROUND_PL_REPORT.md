# Round PL Report

Queue H step 31: check3 PAD_NET body `padNet` counted
disclosure — the last coerced field of the record,
closing the PI/PJ/PK/PL PAD_NET family. Baseline
`3c9d8e7`, code commit `d176c80`. No push. Pre-existing
modified reports and untracked logs untouched; code/tests
staged by filename and staged diff verified before
commit. (Hand-finished after the dispatched worker died
silently having captured only the zero-case; HEAD was
verified unmoved at `3c9d8e7` before editing.)

## Audit: the read site and consumption gating

One read site in `src/geotruth/check3.py` `_load_elements`
(line 1974 at baseline), inside the non-empty-pad_id gate:
`net=str(body.get("padNet") or "")`, landing in
`_PadLink.net`, the pad's net label at expansion
(`_pad_element`), which decides spacing attribution
against foreign-net elements.

Proven synthetically before fixing (legal component/pad
join, varying only `padNet`): truthy malformed values
coerced into net names — `123` -> PAD on net `"123"`,
`True` -> `"True"`, `["NET1"]` -> `"['NET1']"`,
`{"n": 1}` -> `"{'n': 1}"`, `1.5` -> `"1.5"` — each able
to false-join a real net of that literal name; falsy
malformed `0`/`False` collapsed to `""` exactly like
`None`/missing/`""`; no counter existed in any case.
Check4 Round OW (`_pad_net`, key
`malformed_check4_pad_net_inputs`) is the direct
precedent and its semantics are mirrored.

Consumption gating, in read order:

- PCB-doc gate: PAD_NET sits below
  `if doc_type != "PCB": continue`; a PAD_NET in a
  FOOTPRINT (or any non-PCB) document is never read.
- `len(parts) >= 4` on the parsed head id; short or
  unparseable head ids are skipped before any field
  read.
- Pad_id gate (Round PJ): `parts[3]` is evaluated
  first; malformed/empty/`None` pad_id drops the link
  before component_id (PK), number (PI), and body
  `padNet` are read. Only consumed links — legal
  non-empty pad_id — read `padNet`, so only they can
  count it. This is the same masking direction PJ
  pinned over the number segment and PK over the
  component segment.
- Consumed records append to `pad_links` (duplicates
  included; exact-duplicate elements deduped only at
  the end). Expansion later skips empty-`net` links
  (`if not link.net: continue`) before
  `_resolve_pad_link`, so an empty/malformed-fallback
  net means the pad never enters geometry — but the
  record was still consumed at load time and counts,
  mirroring PG/PH/PI/PJ/PK loader-consumption counting.
  Unknown-component and unresolved-pad links likewise
  count: consumption is decided at the read, not by
  downstream resolution success.

Evaluation order vs the neighbouring counters: PJ
pad_id first (pre-empts PL counting, above); then PK
component_id, PI number, and PL padNet are independent
fields of one consumed record — none masks another, and
all three can count once each on the same record. No
counter double-counts: each field is read exactly once
per consumed record.

## Counting rule implemented

New helper `_pad_net_net(value, stats)` in check3,
following the established `malformed_*_inputs` pattern:

- Legal = string, returned verbatim (no strip; `" NET1 "`
  stays a distinct net).
- `None`/missing = unset, fallback `""`, uncounted —
  indistinguishable from before, link skipped at
  expansion as today.
- Present-malformed (int incl. `0`, bool incl. `False`,
  float, list incl. `[]`, dict) = counted once per
  consumed record on dynamic key
  `malformed_check3_padnet_pad_net_inputs`, fallback
  `""`, never guessed/coerced. Note `0`/`False` are
  present-malformed here, not unset — the old `or ""`
  collapse is exactly what is being disclosed. The
  fallback `""` skips the link at expansion, so a
  truthy-malformed padNet no longer false-joins the
  literal coerced net name; the pad drops out of
  geometry instead (disclosed trade-off, same as OW).
- Surfaced via cli `check3` dynamic keys (added to both
  the stats seed and `_add_malformed_transform_keys`),
  nonzero only. Cli loads the file twice but passes
  stats once (to `check_spacing`), so no double count;
  pinned by test.

## Zero-case

Captured before editing and re-verified after:
cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`
`json.dumps(sort_keys=True, ensure_ascii=False)` is
369 bytes, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`,
no malformed key — byte-identical.

## Tests

New `test_malformed_check3_padnet_pad_net_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 39 -> 40), pinning: legal verbatim incl.
unstripped `" NET1 "` and legal `""`; `None`/missing
unset uncounted; present-malformed `123/999/True/False/
0/1.5/["NET1"]/[]/{"net": "NET1"}` each counted once
with no element (no false-join); duplicates count per
record (2), malformed+legal duplicate resolves with
count 1; non-PCB and short-head-id records uncounted;
PJ gate order (malformed pad_id counts PJ only,
`None`/`""` pad_id counts neither); PI+PK+PL all
malformed on one record count once each; unknown
component still counts PL; real-fixture mutation (all
4 PAD_NET padNet = `123` -> count 4, geometry identical
to the `padNet=""` fallback mutation, neighbour keys
absent); cli clean has no key, dirty counts 2 with no
double count from the double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
python3 tests/xxx.py`, no pytest), all RC=0:
`test_check3.py` 40 passed, `test_check2.py` 25 passed,
`test_check4.py` 42 passed.

## Caveats

- The fallback drops the pad from geometry rather than
  guessing its net; a board whose exporter wrote
  numeric padNet values loses those pads from spacing
  findings, now disclosed by the counter instead of
  silently mislabelled.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged, same as all
  prior check3 `malformed_*` keys.
- Remaining `str(... or "")` coercion sites in the
  check3/check2 loaders (grep after this round):
  check3 ATTR `parentId`/`key`/`value` (1922-1925),
  DOCHEAD `uuid` (1900), LAYER `layerType` (1999),
  LINE/VIA/POLY `netName` (2019/2039/2053); check2 ATTR
  `key` (312), head/body `id` (331/338/455/459),
  `partId` (370). The detail-dict sites (check3
  ~510-860) read internally generated findings, not
  source records, and are not disclosure candidates.

## Next (PM proposal)

Queue H step 32: check3 LINE/VIA/POLY-POUR-FILL body
`netName` counted disclosure — the same field read at
three sites in `src/geotruth/check3.py`
(`net=str(body.get("netName") or "")`, lines
2019/2039/2053 at this baseline), each gated by
`if not net: continue`. Truthy malformed values coerce
into net names (`123` -> `"123"`) that can false-join a
real net in spacing findings; falsy malformed
`0`/`False` collapse to `""` and drop the element
uncounted. Apply the PL/OW rule: legal = string
verbatim; `None`/missing unset uncounted (element
skipped as today); present-malformed counted once per
consumed record on dynamic key
`malformed_check3_net_name_inputs` only when nonzero,
fallback `""` (element skipped, never guessed). Decide
and pin whether one shared counter covers all three
kinds (recommended: yes — one field, one key, one
helper) and that counting happens at the `netName`
read, before downstream geometry gates (degenerate
LINE, non-positive VIA diameter, non-copper POLY
layer), so consumed-but-dropped elements still count;
pin interaction with the existing LINE/VIA/POLY
malformed counters (endpoint/width/diameter/layer_id/
path), which are only reached for legal-net records.
Zero-case byte-identical check against the check3
fixture output (369 bytes, sha256 above).
