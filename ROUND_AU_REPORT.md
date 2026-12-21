# Round AU Report — tighten sixlayer v2 detail assertions

Baseline: commit 30ba6ff. `python3 tests/test_sixlayer_v2.py` -> rc=0, 8 tests
(unchanged after edits; runner prints no count, `grep -c "^def test_"` = 8).

Step 1/2 probe (`/tmp/au_probe.py`, reusing test helpers):
- default fixture: total=64, WARN=64, HARD=0. All WARN detail carry both
  `tag='pour-clearance-assumed'` and `pour_clearance_assumed=True`; keys
  present in 64/64.
- cut-through-centre (e36 left edge 2527.1668): total=64, HARD=1, WARN=63.
- intrudes (2500.0): total=64, HARD=1, WARN=63.
- margin-below (2486.0): total=64, HARD=1, WARN=63.

Probe on HARD findings (all three cases):
- HARD detail key-set omits `tag`, `pour_clearance_assumed` and
  `assumed_keepout_mil` entirely (present=0/1); `.get` returns None only
  because the keys are ABSENT (matches Round AT finding: tag ABSENT, not
  present-None). WARN findings keep both keys at 63/63.
- cut-through-centre: HARD nets=(3V3,5V), prims=(e36,e1), clearance=0.0,
  containment_margin=None.
- intrudes: HARD nets=(3V3,5V), prims=(e36,e1), clearance=0.0,
  containment_margin=None.
- margin-below: HARD nets=(3V3,5V), prims=(e36,e1), clearance=0.0,
  containment_margin=5.734 (check3 rounds margin/clearance to 3 decimals;
  repeat runs bit-identical, so values are exact-reproducible).

Assertions changed in tests/test_sixlayer_v2.py (commit 865a72e):
- zero `detail.get` remain in the file (was L116,117,146,171,172,190).
- WARN all-finding checks now bracket both keys exactly:
  `f.detail["tag"] == "pour-clearance-assumed"`,
  `f.detail["pour_clearance_assumed"] is True`.
- HARD decisive findings assert keys ABSENT:
  `assert "tag" not in finding.detail`,
  `assert "pour_clearance_assumed" not in ...`.
- cut-through test: `assert len(hard) == 1` replaces loose `assert hard` and
  `assert any(...)`; direct checks on hard[0] nets/prims + absent keys.
- intrudes test: clearance tightened from `<= 1e-6` to `== 0.0`.
- margin-below test: containment_margin tightened from interval
  `0 < m < DEFAULT_POUR_CLEARANCE` to `== 5.734`.

Remaining detail.get queue (grep -rn detail.get tests src tools -> 115):
- tests: test_check1.py L79 (designator), L149 (target), L235 (wire_ids);
  test_disposition.py L109 (`detail.get("tag") is None`, likely needs the same
  absent-vs-present-None distinction verified by probe).
- src: attribute.py 29, check3.py 23, report_html.py 4 (internal optional
  reads; not test assertions).
- tools: 55 occurrences (not assertions).
Run only tests/test_sixlayer_v2.py: rc=0 after edits. No push; no src/fixture
changes.

Proposed next: Round AV probe test_disposition.py L109 tag-absent semantics,
then tighten tests/test_check1.py L79/L149/L235 loose optional reads.
