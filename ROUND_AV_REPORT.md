# Round AV Report: tighten last detail.get assertions

Baseline: commit 19fd94c (tests/src identical to d295620 at start).
Step 1 baselines rc=0: `python3 tests/test_check1.py` -> 10 passed;
`python3 tests/test_disposition.py` -> 16 passed.
Read via sed ranges only: test_check1.py L55-85, L135-175, L210-240;
test_disposition.py L1-40, L90-115.

Step 2 probe (`/tmp/av_probe.py`, reusing test helpers) actuals:
- (a) missing VCC stub: NET_FLAG_UNATTACHED count=1 (net=VCC,
  x/y=(280.0,300.0), detail={'component_id':'d28a8ade45cd0fed'});
  PIN_UNCONNECTED count=1 (x/y=(280.0,300.0),
  detail={'designator':'R1','part_id':'0603WAF1002T5E.1',
  'component_id':'082aed1b23535510'}).
- (b) shifted wire startX=325: WIRE_ENDPOINT_NEAR_MISS count=1
  (x/y=(325.0,300.0), detail={'wire_id':'502da926e2406f5c',
  'target':[320.0,300.0],'distance':5.0}); PIN_UNCONNECTED count=1
  (x/y=(320.0,300.0), same R1 detail dict as above).
- (c) floating wire: FLOATING_WIRE count=1, detail exactly
  {'wire_ids':['floatwire0000001']}.
- (d) disposition margin-below-keepout: scan findings=1; `'tag' in
  detail` is False (key ABSENT, matches Round AT/AU HARD behavior);
  containment_margin=5.999 (exact repr); disposition=
  'multi_label_island_review'; evidence_tags=
  ['multi_label_copper_island']; level='HARD'; pour_outline_unresolved
  is False. Probe repeated without forcing values.

Step 3 assertions tightened (commit 7db1f21, author caiminqian):
- tests/test_check1.py: replaced all `any(...)` detail.get checks with
  exact count == 1 and direct index assertions on the unique hit;
  flag.detail and pin/nm/pin detail bracketed with exact dicts;
  FLOATING_WIRE detail exact dict equality.
- tests/test_disposition.py: margin == 5.999, `"tag" not in detail`,
  disposition == 'multi_label_island_review', evidence_tags ==
  ['multi_label_copper_island'].

Verification after edits:
- `python3 tests/test_check1.py` -> 10 passed, rc=0.
- `python3 tests/test_disposition.py` -> 16 passed, rc=0.
- `grep -rn "detail.get" tests/` -> 0 matches (rc=1).
- Test counts unchanged 10/16; only these two files run; no src or
  fixture changes; no push.

Next direction beyond the detail.get queue:
1. Audit remaining loose assertions in tests/ (`any(...)`, `in`, count
   bounds) and convert unique-hit findings to exact-count/dict checks,
   plus negative key-absence checks for HARD levels.
2. Shift from key-presence formatting to behavior coverage: malformed
   parse records, inject/check4 error paths, and boundary geometry cases
   not yet exercised by current fixtures.
