# ROUND QT Report — check1 LINE endpoint malformed-input disclosure

Baseline HEAD: `2228cbc`. Code+tests commit: `86310f2`.
Queue H step 65. Implementation landed by the dispatched QT run; that run
and its finish-only relaunch both died silently before committing, so the
coordinator independently verified (below) and committed the unchanged
three-file diff plus this report.

## 1. Audit

Site: `src/geotruth/check1.py` `_load` LINE branch, previously
`a=(float(b["startX"]), float(b["startY"])), b=(float(b["endX"]),
float(b["endY"]))` — raw `float()`, no guard, no counter. Malformed
endpoints either crashed the load (`KeyError`/`TypeError`/`ValueError` on
missing/`None`/list/dict/non-numeric string) or were silently accepted
(bool as 1.0/0.0, `"nan"`/`"inf"` as non-finite geometry). Mirrors the
Round QS rule in `check2.py`.

## 2. Counting rule and fallback

New helper `_line_endpoint_coordinate(value)` in `check1.py`:

- finite JSON int/float (bool excluded) -> `float`;
- finite numeric strings -> accepted unchanged (pre-existing legal
  acceptance, matching QS);
- missing / `None` / bool / list / dict / non-numeric string / NaN /
  ±inf / overflowing huge int -> `None`.

The LINE branch reads `lineGroup` first (preserving the existing
`malformed_check1_line_group_inputs` read order), then all four endpoints.
If any endpoint is `None`, the whole LINE is skipped (segment not added to
geometry — converting the previous crash into a counted skip, the intended
hardening) and counted **once** per skipped LINE record in
`malformed_check1_line_endpoint_inputs`, emitted non-zero-only through the
existing check1 stats plumbing in `cli.py`. Degenerate `start == end`
keeps current check1 behavior: segment kept, uncounted (pin-tested).

## 3. Tests and zero-case hashes

New pin test `test_qt_line_endpoint_inputs_counted_not_guessed` in
`tests/test_check1.py`, registered in the plain runner. Coordinator
independently re-ran all plain runners (TMPDIR under
`~/workspace/jlceda-ai-competition/tmp_verify`, `PYTHONPATH=src`):
test_check1 20 passed, test_check2 47, test_check3 51, test_check4 43.

Zero-case outputs byte-identical to the prompt values, no malformed keys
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

- Numeric-string endpoints remain legal-accepted (documented, QS-consistent);
  tightening that is a separate policy decision.
- Only the check1 LINE endpoint site is hardened this round.

## 5. QU proposal

Step 66: `check2.py` raw `float(body["x"])`/`float(body["y"])` coordinate
sites (PIN/COMPONENT placements, lines ~1751/1774) — same crash-or-silent-
accept class; strict finite validation with counted disclosure, legal
inputs byte-identical. Deferred after QU: check2 pad `centerX/centerY` and
`x/y` default-0.0 sites (~1919/1958), check1 `float(b["x"])` sites
(~420/453), extract.py `float(b["x"])` (~102).
