# ROUND QU Report — check2 PIN/COMPONENT coordinate malformed-input disclosure

Baseline HEAD: `ab74f27`. Code+tests commit: `a34ef1e`.
Queue H step 66. Three dispatched QU attempts died silently (the third
after landing the `check2.py` implementation uncommitted); the
coordinator verified, corrected one rule (empty-body tombstones, below),
added the pin test, updated six pre-existing gate expectations, and
committed.

## 1. Audit

Sites: `src/geotruth/check2.py` `_load_schematic` PIN/COMPONENT
placement reads, previously gated only on `"x" in body and "y" in body`
with raw `float(body["x"])` at construction. Missing x/y was skipped
uncounted; `None`/list/dict crashed `TypeError`, non-numeric strings
`ValueError`, huge ints `OverflowError`; bool and `"nan"`/`"inf"` were
silently accepted as geometry. Same class as QS (check2 LINE) / QT
(check1 LINE).

## 2. Counting rule and fallback

PIN and COMPONENT `x`/`y` reuse the QS `_line_endpoint_coordinate`
strict finite rule: finite int/float (bool excluded) and finite numeric
strings are legal, uncounted, byte-identical. A non-empty record whose
x or y fails is skipped (not added to geometry — crash-to-counted-skip
hardening) and counted once per record in
`malformed_check2_pin_coordinate_inputs` /
`malformed_check2_component_coordinate_inputs`, emitted non-zero-only
through the existing check2 coverage plumbing.

Empty-body records are deletion tombstones (the real demo fixture
carries 42 empty ATTR and 1 empty COMPONENT) and are skipped uncounted;
counting them initially broke the zero-case baseline (check2 2159 B →
2210 B) and was corrected before commit. A tombstone later given a body
id becomes a non-empty coordinate-less record and is counted (pinned in
the schematic id test).

Six pre-existing gate expectations that asserted missing-x/y records
were silent now assert the coordinate counter (symbol lookup,
designator, global net name, pin number, pin name, pin/component
partId tests); the fields under test remain unread/uncounted behind the
coordinate gate.

## 3. Tests and zero-case hashes

New pin test
`test_malformed_check2_pin_component_coordinate_counted_not_guessed`
(legal int/float/numeric-string, empty-body tombstone, ten malformed
shapes per site incl. huge int, coverage pass-through), registered in
the plain runner. Coordinator re-ran all plain runners
(`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`,
`PYTHONPATH=src`): test_check1 20 passed, test_check2 48, test_check3
51, test_check4 43.

Zero-case outputs byte-identical to baseline, no malformed keys
(`json.dumps(sort_keys=True, ensure_ascii=False)`):

- check1 demo: 56 B, sha256
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo: 2159 B, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2: 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production: 5233 B, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## 4. Caveats

- Numeric-string coordinates remain legal-accepted (QS/QT-consistent).
- Only the schematic PIN/COMPONENT placement sites are hardened.

## 5. QV proposal

Step 67: check2 pad `centerX`/`centerY` and `x`/`y` default-0.0 sites
(~1919/1958) — same crash-or-silent-accept class; strict finite
validation with counted disclosure, legal inputs byte-identical.
Deferred after QV: check1 `float(b["x"])` sites (~420/453), extract.py
`float(b["x"])` (~102).
