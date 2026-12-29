"""HTML 报告模块测试：生成确定性、关键元素、零外部资源、CLI report 子命令。

运行：``python3 tests/test_report_html.py``（纯 Python runner，仓库不依赖 pytest）。
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import cli
from geotruth.check3 import Polygon, Segment
from geotruth.report_html import (
    build_report,
    collect_board,
    count_levels,
    generate_report,
    normalize_level,
    render_html,
)

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests" / "fixtures" / "pcb_wired" / "PCB2.epcb2"
SIXLAYER = ROOT / "tests" / "fixtures" / "sixlayer" / "fixed-node-6l.epru"

VOID = {"meta", "br", "hr", "img", "input", "link", "area", "base",
        "col", "embed", "source", "track", "wbr"}


@contextlib.contextmanager
def _chdir(path: Path):
    """临时切换工作目录，退出时恢复。"""
    previous = Path.cwd()
    os.chdir(str(path))
    try:
        yield
    finally:
        os.chdir(str(previous))


@contextlib.contextmanager
def _tempdir():
    path = Path(tempfile.mkdtemp(prefix="geotruth-html-"))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


@contextlib.contextmanager
def _stdout():
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        yield buffer


@contextlib.contextmanager
def _stderr():
    buffer = io.StringIO()
    with contextlib.redirect_stderr(buffer):
        yield buffer


class _BalanceChecker(HTMLParser):
    """无头结构校验：标签配对、关键标签计数。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.tags = {}

    def handle_starttag(self, tag, attrs):
        self.tags[tag] = self.tags.get(tag, 0) + 1
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.tags[tag] = self.tags.get(tag, 0) + 1

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"mismatch </{tag}> near {self.stack[-3:]}")
        else:
            self.stack.pop()


def _check_structure(text: str) -> _BalanceChecker:
    checker = _BalanceChecker()
    checker.feed(text)
    checker.close()
    assert not checker.errors, checker.errors
    assert not checker.stack, checker.stack
    assert text.startswith("<!DOCTYPE html>")
    assert text.rstrip().endswith("</html>")
    for tag in ("html", "head", "body", "svg", "table", "style", "script"):
        assert checker.tags.get(tag) == 1, (tag, checker.tags.get(tag))
    return checker


def _assert_no_external(text: str):
    for bad in ("http://", "https://", "<link", "@import", "url(", "src=",
                "xmlns", "//cdn", "<iframe", "<img"):
        assert bad not in text, f"external resource marker found: {bad}"


# ---------- 生成确定性 ----------

def test_demo_report_deterministic():
    a = generate_report(DEMO)
    b = generate_report(DEMO)
    assert a == b
    assert len(a.encode("utf-8")) == 11119, len(a.encode("utf-8"))


def test_sixlayer_report_deterministic():
    a = generate_report(SIXLAYER)
    b = generate_report(SIXLAYER)
    assert a == b
    assert len(a.encode("utf-8")) == 132292, len(a.encode("utf-8"))


def test_committed_samples_reproducible():
    # 样例按 README 命令从仓库根以相对路径生成；file 字段含路径字符串，
    # 确定性比较须用同一路径口径。
    with _chdir(ROOT):
        for fixture, sample in (("tests/fixtures/pcb_wired/PCB2.epcb2", "sample-demo.html"),
                                ("tests/fixtures/sixlayer/fixed-node-6l.epru",
                                 "sample-sixlayer.html")):
            path = ROOT / "reports" / sample
            assert path.exists(), f"missing committed sample {path}"
            assert path.read_text(encoding="utf-8") == generate_report(fixture)


def test_thresholds_change_output_deterministically():
    a = generate_report(SIXLAYER, min_spacing=10.0, pour_clearance=8.0)
    b = generate_report(SIXLAYER, min_spacing=10.0, pour_clearance=8.0)
    assert a == b
    assert "min_spacing = 10.0 mil" in a
    assert "pour_clearance = 8.0 mil" in a


# ---------- 关键元素 ----------

def test_demo_key_elements():
    text = generate_report(DEMO)
    checker = _check_structure(text)
    _assert_no_external(text)
    # 7 条走线、1 个过孔、4 个矩形焊盘（与 check3 元素盘点一致）
    assert checker.tags.get("line") == 7
    assert checker.tags.get("circle") == 1, checker.tags.get("circle")
    assert checker.tags.get("polygon") == 4, checker.tags.get("polygon")
    # 零发现：三张级别卡都是 0，结论为 OK 口径
    assert '<div class="n">0</div>' in text
    assert "verdict-OK" in text
    assert "本次检查范围内未见异常" in text
    assert "本次检查未发现异常项" in text  # 空表占位行
    assert 'id="board-svg"' in text and "viewBox=" in text


def test_sixlayer_key_elements():
    result, text = build_report(SIXLAYER)
    checker = _check_structure(text)
    _assert_no_external(text)
    findings = result["findings"]
    assert len(findings) == 64
    assert count_levels(findings) == {"HARD": 0, "WARN": 64, "INFO": 0}
    # 表格行数 = findings 数（+1 表头行）
    assert checker.tags.get("tr") == 65
    assert text.count('class="frow"') == 64
    # 每条 finding 一个锚点红圈 + 一个 center_b 虚线圈（本板全部不同）
    assert text.count('class="mark"') == 64
    assert text.count('class="mark mark-b"') == 64
    # 结论卡与横幅
    assert "verdict-WARN" in text
    assert '<div class="card card-WARN"><div class="n">64</div>' in text
    # 板框与铺铜、层图例
    assert 'id="board-outline"' in text
    assert text.count("<polygon") == 49, text.count("<polygon")  # 板框 + 4 POUR + 矩形焊盘
    for name in ("In1.Cu (GND)", "In2.Cu (Power)", "In4.Cu (GND)",
                 "多层贯穿 (MULTI)"):
        assert name in text, name
    # 层分组（15/16/18/1/multi）与交互 JS 在位
    for key in ("1", "15", "16", "18", "multi"):
        assert f'<g class="cu" data-layer="{key}">' in text
    assert "addEventListener" in text
    assert "scrollIntoView" in text


def test_marker_and_row_share_idx():
    _, text = build_report(SIXLAYER)
    for idx in (0, 31, 63):
        assert f'id="frow-{idx}" data-idx="{idx}"' in text
        assert f'class="mark" data-idx="{idx}"' in text


def test_findings_table_exposes_attribution_candidates_evidence_and_action():
    result, text = build_report(SIXLAYER)
    assert "归因候选 · 证据 ID · 动作" in text
    assert len(result["findings"]) == 64, (
        f"expected 64 findings, got {len(result['findings'])}"
    )
    assert text.count('<td class="attrib">') == len(result["findings"])
    assert text.count('<ul class="attrib">') == len(result["findings"])
    # 每条 finding 的候选/证据标签都在自己的行内；不能靠全文件计数代替。
    for idx in range(len(result["findings"])):
        start = text.index(f'id="frow-{idx}"')
        end = text.index('</tr>', start)
        row = text[start:end]
        assert 'class="attrib"' in row
        assert 'class="acause"' in row
        assert 'class="aact"' in row
    assert "foreign_net_contact" in text
    assert "ev-geometry" in text and "ev-nets" in text
    assert "multi_net_copper_island" in text
    assert "inspect_geometry" in text and "verify_net_declaration" in text


def test_attribution_for_missing_detail_degrades_without_raising():
    result = {"file": "x.epcb2", "findings": [
        {"kind": "FOREIGN_NET_SHORT", "message": "无字段",
         "net": "GND", "x": 1.0, "y": 2.0, "detail": {}},
    ]}
    text = render_html(result)
    _check_structure(text)
    _assert_no_external(text)
    assert "unmatched_finding_shape" in text
    assert "escalate_to_human" in text
    assert "证据不足" not in text
    assert 'class="acause"' in text
    assert 'class="aact"' in text


# ---------- 级别归一（check1/2/3/4 词汇） ----------

def test_normalize_level_vocabulary():
    # check1 / check4：无级别字段 → HARD
    assert normalize_level({"kind": "K", "message": "m"}) == "HARD"
    # check2：severity error / info
    assert normalize_level({"severity": "error"}) == "HARD"
    assert normalize_level({"severity": "info"}) == "INFO"
    # check3：level 优先于 severity；detail.level 兜底
    assert normalize_level({"level": "WARN", "severity": "error"}) == "WARN"
    assert normalize_level({"detail": {"level": "WARN"}}) == "WARN"
    assert normalize_level({"severity": "warning"}) == "WARN"
    # 未知词保守归 HARD
    assert normalize_level({"level": "weird"}) == "HARD"


def test_render_generic_findings_without_board():
    result = {
        "file": "x.esch2",
        "findings": [
            {"kind": "PIN_UNCONNECTED", "message": "p", "net": "VCC",
             "x": 1.0, "y": 2.0, "detail": {}},
            {"kind": "NO_REFERENCE", "message": "i", "severity": "info",
             "net": None, "x": None, "y": None, "detail": {}},
        ],
    }
    text = render_html(result)
    _check_structure(text)
    _assert_no_external(text)
    assert '<div class="card card-HARD"><div class="n">1</div>' in text
    assert '<div class="card card-INFO"><div class="n">1</div>' in text
    # 无坐标的 finding 不画标记，坐标列为占位符
    assert text.count('class="mark"') == 1
    assert '<td class="coord">—</td>' in text


def test_message_html_escaped():
    evil = '<script>alert("x")</script> & <b>bold</b>'
    result = {"file": "b.epcb2",
              "findings": [{"kind": "K", "message": evil, "net": "<GND>",
                            "x": 0.0, "y": 0.0, "detail": {}}]}
    text = render_html(result)
    assert evil not in text
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in text
    assert "&lt;GND&gt;" in text
    # 唯一的 <script> 是内嵌交互脚本，不是注入
    assert text.count("<script>") == 1


def test_empty_findings_render():
    text = render_html({"file": "empty.epcb2", "findings": []})
    _check_structure(text)
    _assert_no_external(text)
    assert "verdict-OK" in text


# ---------- 板几何收集 ----------

def test_collect_board_outline_and_widths():
    board = collect_board(SIXLAYER)
    assert board["outline"] is not None
    xs = [p[0] for p in board["outline"]]
    assert min(xs) == 0.0 and max(xs) == 3543.309  # 90mm 板框（mil）
    assert board["copper_ids"] == (1, 2, 15, 16, 17, 18)
    assert board["layer_names"][15] == "In1.Cu (GND)"
    six_scalars = {k: v for k, v in board.items() if k != "elements"}
    assert six_scalars == {
        "outline": ((0.0, 0.0), (0.0, 3543.309),
                    (3543.309, 3543.309), (3543.309, 0.0)),
        "line_widths": {},
        "layer_names": {
            1: "Top Layer", 2: "Bottom Layer",
            3: "Top Silkscreen Layer", 4: "Bottom Silkscreen Layer",
            5: "Top Solder Mask Layer", 6: "Bottom Solder Mask Layer",
            7: "Top Paste Mask Layer", 8: "Bottom Paste Mask Layer",
            9: "Top Assembly Layer", 10: "Bottom Assembly Layer",
            11: "Board Outline Layer", 12: "Multi-Layer",
            13: "Document Layer", 14: "Mechanical Layer",
            15: "In1.Cu (GND)", 16: "In2.Cu (Power)",
            17: "In3.Cu", 18: "In4.Cu (GND)",
            361: "Dielectric 1", 362: "Dielectric 2",
            363: "Dielectric 3", 364: "Dielectric 4",
            365: "Dielectric 5",
        },
        "copper_ids": (1, 2, 15, 16, 17, 18),
        "unit": "mm",
    }
    assert set(board) == set(six_scalars) | {"elements"}
    assert len(board["elements"]) == 68
    assert board["elements"][0] == Polygon(
        net="GND",
        points=((39.3701, 39.3701), (39.3701, 3503.9389),
                (3503.9389, 3503.9389), (3503.9389, 39.3701)),
        layer=15, primitive_id="e33", kind="POUR", layers=(15,),
    )
    assert board["elements"][-1] == Polygon(
        net="GND",
        points=((2068.89875, 135.82685), (2104.33185, 135.82685),
                (2104.33185, 179.13395), (2068.89875, 179.13395)),
        layer=1, primitive_id="e2", kind="PAD", layers=(1,),
    )
    demo = collect_board(DEMO)
    assert demo["outline"] is None  # Demo 无板框，回退包围盒
    assert len(demo["line_widths"]) == 7
    assert all(w == 10.0 for w in demo["line_widths"].values())
    demo_scalars = {k: v for k, v in demo.items() if k != "elements"}
    assert demo_scalars == {
        "outline": None,
        "line_widths": {
            "aea348dcead51a73": 10.0, "41e89457aba326d9": 10.0,
            "eac46fcae6f8a8f5": 10.0, "135d43e0da851640": 10.0,
            "9818c327e7b39094": 10.0, "2d70ba12e580effd": 10.0,
            "7a3077466510ddd9": 10.0,
        },
        "layer_names": {
            1: "Top Layer", 2: "Bottom Layer",
            3: "Top Silkscreen Layer", 4: "Bottom Silkscreen Layer",
            5: "Top Solder Mask Layer", 6: "Bottom Solder Mask Layer",
            7: "Top Paste Mask Layer", 8: "Bottom Paste Mask Layer",
            9: "Top Assembly Layer", 10: "Bottom Assembly Layer",
            11: "Board Outline Layer", 12: "Multi-Layer",
            13: "Document Layer", 14: "Mechanical Layer",
            15: "Inner1", 16: "Inner2", 17: "Inner3", 18: "Inner4",
            19: "Inner5", 20: "Inner6", 21: "Inner7", 22: "Inner8",
            23: "Inner9", 24: "Inner10", 25: "Inner11", 26: "Inner12",
            27: "Inner13", 28: "Inner14", 29: "Inner15", 30: "Inner16",
            31: "Inner17", 32: "Inner18", 33: "Inner19", 34: "Inner20",
            35: "Inner21", 36: "Inner22", 37: "Inner23", 38: "Inner24",
            39: "Inner25", 40: "Inner26", 41: "Inner27", 42: "Inner28",
            43: "Inner29", 44: "Inner30", 45: "Inner31", 46: "Inner32",
            47: "Hole Layer", 48: "Component Shape Layer",
            49: "Component Marking Layer", 50: "Pin Soldering Layer",
            51: "Pin Floating Layer", 52: "Component Model Layer",
            53: "3D Shell Outline Layer", 54: "3D Top Layer",
            55: "3D Bottom Layer", 56: "Drill Drawing Layer",
            57: "Ratline Layer", 58: "Top Stiffener Layer",
            59: "Bottom Stiffener Layer", 361: "Dielectric1",
        },
        "copper_ids": (1, 2, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25,
                       26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38,
                       39, 40, 41, 42, 43, 44, 45, 46),
        "unit": "mil",
    }
    assert set(demo) == set(demo_scalars) | {"elements"}
    assert len(demo["elements"]) == 12
    assert demo["elements"][0] == Segment(
        net="VCC", a=(27.9, -229.4), b=(10.0, -229.4),
        layer=1, primitive_id="aea348dcead51a73", kind="LINE",
        layers=(1,), width=10.0,
    )
    assert demo["elements"][-1] == Polygon(
        net="VCC",
        points=((11.995499999999998, -246.4574), (43.7465, -246.4574),
                (43.7465, -212.4414), (11.995499999999998, -212.4414)),
        layer=1, primitive_id="e8", kind="PAD", layers=(1,),
    )


# ---------- CLI report 子命令 ----------

def test_cli_report_writes_file():
    with _tempdir() as tmp, _stdout() as out:
        path = tmp / "sub" / "r.html"
        rc = cli.main(["report", str(DEMO), "-o", str(path)])
        assert rc == 0
        assert path.exists()
        text = path.read_text(encoding="utf-8")
        _check_structure(text)
        _assert_no_external(text)
        summary = json.loads(out.getvalue())
        assert summary["findings"] == 0
        assert summary["hard"] == 0 and summary["warn"] == 0
        assert summary["bytes"] == path.stat().st_size


def test_cli_report_sixlayer_summary():
    with _tempdir() as tmp, _stdout() as out:
        path = tmp / "six.html"
        rc = cli.main(["report", str(SIXLAYER), "--output", str(path),
                       "--min-spacing", "10"])
        assert rc == 0
        summary = json.loads(out.getvalue())
        assert summary["findings"] == 64
        assert summary["warn"] == 64 and summary["hard"] == 0
        assert summary == {
            "file": str(SIXLAYER),
            "output": str(path),
            "bytes": 132293,
            "findings": 64,
            "hard": 0,
            "warn": 64,
            "info": 0,
        }
        assert path.stat().st_size == 132293


def test_cli_report_bad_usage():
    with _stderr():
        assert cli.main(["report"]) == 2
        assert cli.main(["report", str(DEMO)]) == 2  # 缺 -o
        assert cli.main(["report", str(DEMO), "-o"]) == 2
        assert cli.main(["report", str(DEMO), "-o", "x.html",
                         "--min-spacing", "abc"]) == 2


def test_cli_report_missing_board():
    with _tempdir() as tmp, _stderr():
        rc = cli.main(["report", str(tmp / "nope.epcb2"),
                       "-o", str(tmp / "r.html")])
        assert rc == 1


def test_cli_usage_lists_report():
    with _stderr() as err:
        assert cli.main([]) == 2
        assert "geotruth report <file.epcb2> -o out.html" in err.getvalue()


def _write_board_records(directory: Path, recs) -> Path:
    lines = []
    for head, body in recs:
        lines.append(json.dumps(head, ensure_ascii=False) + "||" +
                     json.dumps(body, ensure_ascii=False) + "|")
    path = directory / "probe.epcb2"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_qy_board_numeric_inputs_counted_not_guessed():
    # Round QY：report_html collect_board 三处 try 内 float() 站点
    # （LAYER/POLY layerId、LINE width）严格有限判定：有限数字与
    # 数字字符串合法接受；bool/缺失/None/容器/非数字串/NaN/inf/
    # 溢出大整数计数披露并回退或跳过；空 body 墓碑跳过不计数。
    layer_key = "malformed_report_layer_id_inputs"
    width_key = "malformed_report_line_width_inputs"
    doc = ({"type": "DOCHEAD"}, {"docType": "PCB"})

    def collect(recs):
        with _tempdir() as tmp:
            path = _write_board_records(tmp, recs)
            st = {}
            board = collect_board(path, elements=[], stats=st)
            return board, st

    # 合法输入：int/float/数字字符串保持接受，不计数。
    board, st = collect(
        [doc] +
        [({"type": "LAYER", "id": f"L{i}"}, body) for i, body in enumerate([
            {"layerId": 3, "layerName": "Three"},
            {"layerId": 4.9, "layerName": "Four"},
            {"layerId": "5", "layerName": "Five"},
            {"layerId": "6.7", "layerName": "Six"},
        ])] +
        [({"type": "LINE", "id": "w1"}, {"width": 10}),
         ({"type": "LINE", "id": "w2"}, {"width": "2.5"}),
         ({"type": "LINE", "id": "w3"}, {"width": 3.5})] +
        [({"type": "POLY", "id": "p1"},
          {"layerId": 11, "path": [0, 0, "L", 0, 10, 10, 10, 10, 0, 0, 0],
           "polyType": "BOARD_OUTLINE"}),
         ({"type": "POLY", "id": "p2"},
          {"layerId": "11", "path": [0, 0, "L", 0, 20, 20, 20, 20, 0, 0, 0],
           "polyType": "BOARD_OUTLINE"})])
    assert board["layer_names"][3] == "Three"
    assert board["layer_names"][6] == "Six"
    assert board["line_widths"] == {"w1": 10.0, "w2": 2.5, "w3": 3.5}
    assert board["outline"] is not None
    assert st == {}, st

    # 空 body 墓碑：跳过不计数（LAYER/LINE/POLY）。
    board, st = collect([
        doc,
        ({"type": "LAYER", "id": "x"}, {}),
        ({"type": "LINE", "id": "w1"}, {}),
        ({"type": "POLY", "id": "p1"}, {}),
    ])
    assert board["layer_names"] == {} and board["line_widths"] == {}
    assert board["outline"] is None and st == {}, (board, st)

    # 畸形 layerId：LAYER/POLY 均计数一次并跳过。
    bad_nums = [None, True, False, [], {}, "abc", "", "nan", "inf",
                "-inf", 10 ** 400]
    for bad in bad_nums:
        board, st = collect([doc,
            ({"type": "LAYER", "id": "L1"},
             {"layerId": bad, "layerName": "Bad"})])
        assert board["layer_names"] == {}, (bad, board["layer_names"])
        assert st == {layer_key: 1}, (bad, st)

        board, st = collect([doc,
            ({"type": "POLY", "id": "p1"},
             {"layerId": bad, "path": [0, 0, "L", 0, 10, 10, 10, 10, 0, 0, 0],
              "polyType": "BOARD_OUTLINE"})])
        assert board["outline"] is None, (bad, board["outline"])
        assert st == {layer_key: 1}, (bad, st)

    # 非空 body 但缺失 layerId / width：计入畸形（与 QX 缺失坐标一致）。
    board, st = collect([doc,
        ({"type": "LAYER", "id": "L1"}, {"layerName": "NoId"}),
        ({"type": "POLY", "id": "p1"},
         {"path": [0, 0, "L", 0, 10, 10, 10, 10, 0, 0, 0],
          "polyType": "BOARD_OUTLINE"})])
    assert board["layer_names"] == {} and board["outline"] is None
    assert st == {layer_key: 2}, st

    # 畸形 width：LINE 计数一次，回退 0.0（不入 line_widths）。
    for bad in bad_nums:
        board, st = collect([doc,
            ({"type": "LINE", "id": "w1"}, {"width": bad})])
        assert board["line_widths"] == {}, (bad, board["line_widths"])
        assert st == {width_key: 1}, (bad, st)
    board, st = collect([doc, ({"type": "LINE", "id": "w1"}, {"other": 1})])
    assert board["line_widths"] == {} and st == {width_key: 1}, st

    # 多条混合逐条计数，合法记录保留；stats 缺省不抛错。
    recs = [
        doc,
        ({"type": "LAYER", "id": "L1"}, {"layerId": 1, "layerName": "Ok"}),
        ({"type": "LAYER", "id": "L2"}, {"layerId": True}),
        ({"type": "LINE", "id": "w1"}, {"width": "inf"}),
        ({"type": "LINE", "id": "w2"}, {"width": 5}),
        ({"type": "POLY", "id": "p1"},
         {"layerId": 10 ** 400, "polyType": "BOARD_OUTLINE"}),
    ]
    board, st = collect(recs)
    assert board["layer_names"] == {1: "Ok"}
    assert board["line_widths"] == {"w2": 5.0}
    assert st == {layer_key: 2, width_key: 1}, st
    with _tempdir() as tmp:
        path = _write_board_records(tmp, recs)
        board = collect_board(path, elements=[])
        assert board["line_widths"] == {"w2": 5.0}

    # build_report 管线：零畸形不出现动态键；非零才带计数键。
    result, _ = build_report(DEMO)
    assert layer_key not in result and width_key not in result
    with _tempdir() as tmp:
        path = _write_board_records(tmp, recs)
        bad_result, _ = build_report(path)
        assert bad_result.get(layer_key) == 2, bad_result.keys()
        assert bad_result.get(width_key) == 1, bad_result.keys()


def test_ra_layer_head_id_strict_finite_and_counted():
    # Round RA：LAYER head id JSON 列表末位解析与 QY 严格有限判定同口径。
    # 有限 int/float/数字字符串接受（int(float()) 取整）；bool/缺失/None/
    # 非数字串/NaN/inf/溢出大整数一律拒绝并并入既有层号畸形计数，不抛错。
    layer_key = "malformed_report_layer_id_inputs"
    doc = ({"type": "DOCHEAD"}, {"docType": "PCB"})

    def collect(head_id_marker, body=None):
        if body is None:
            body = {"layerName": "Head"}
        head = {"type": "LAYER"}
        if head_id_marker is not _MISSING:
            head["id"] = head_id_marker
        with _tempdir() as tmp:
            path = _write_board_records(tmp, [doc, (head, body)])
            st = {}
            board = collect_board(path, elements=[], stats=st)
            return board, st

    _MISSING = object()

    # 合法 head id：有限数字与数字字符串，取整口径 int(float()) 保持。
    for marker, expected in [
        ("[10]", 10), ("[4.9]", 4), ('["5.5"]', 5), ("[-3]", -3),
    ]:
        board, st = collect(marker)
        assert board["layer_names"] == {expected: "Head"}, (marker, board)
        assert st == {}, (marker, st)

    # 畸形 head id：逐条拒绝、不抛错、层跳过、并入既有计数键。
    bad_markers = [
        "[true]", "[false]", "[null]", '["abc"]', "[NaN]",
        "[Infinity]", "[-Infinity]", '["inf"]', '["-inf"]',
        "[1" + "0" * 400 + "]",
        "[1e999]", "", "[", "[]", "[1, null]",
    ]
    for marker in bad_markers:
        board, st = collect(marker)
        assert board["layer_names"] == {}, (marker[:30], board["layer_names"])
        assert st == {layer_key: 1}, (marker[:30], st)

    # 缺失 head id（无 id 键）同样计入既有计数键。
    board, st = collect(_MISSING)
    assert board["layer_names"] == {} and st == {layer_key: 1}, st

    # head 畸形但 body layerId 合法：回退 body，不计数。
    board, st = collect("[Infinity]", {"layerId": 7, "layerName": "Fallback"})
    assert board["layer_names"] == {7: "Fallback"} and st == {}, (board, st)

    # build_report 管线：head 畸形计入既有键，不新增键。
    with _tempdir() as tmp:
        path = _write_board_records(tmp, [
            doc,
            ({"type": "LAYER", "id": "[1" + "0" * 400 + "]"}, {"layerName": "Huge"}),
            ({"type": "LAYER", "id": '["inf"]'}, {"layerName": "Inf"}),
            ({"type": "LAYER", "id": "[true]"}, {"layerName": "Bool"}),
        ])
        result, _ = build_report(path)
    assert result.get(layer_key) == 3, result.keys()


def test_tg_render_html_malformed_inputs():
    """Round TG：畸形 result/findings 不裸崩，注入仍转义。"""
    from geotruth.report_html import render_html
    for bad in ("abc", None, 42, {"findings": "abc"},
                {"findings": ["x", 42, None]},
                {"findings": [{"level": "HARD", "kind": "X",
                                "message": "m", "detail": "junk"}]},
                {"element_counts": "junk", "findings": []}):
        html = render_html(bad)
        assert html.startswith("<!DOCTYPE html>"), bad
    html = render_html({"findings": [{
        "level": '"><svg onload=alert(1)>', "kind": "X",
        "message": "<script>alert(1)</script>"}]})
    assert "<script>alert(1)</script>" not in html
    assert "<svg onload" not in html


def test_ti_injection_surfaces_escaped():
    # Round TI：report_html 注入面复核。kind/message/detail
    # 网络名/路径/title/source_path 全字段转义，属性上下文
    # 引号与 javascript: 伪协议不得原样进 HTML。
    result = {
        "file": 'x" onerror="alert(8)',
        "title": "</title><script>alert(9)</script>",
        "findings": [{
            "kind": "K<script>alert(1)</script>",
            "severity": "HARD",
            "message": '"><img src=x onerror=alert(2)>',
            "net": 'A" onmouseover="alert(3)',
            "x": 0.0, "y": 0.0,
            "detail": {"url": "javascript:alert(7)",
                       "path": "</script><script>alert(6)</script>"},
        }],
    }
    text = render_html(result)
    for probe in ("<script>alert(1)", "<img src=x onerror",
                  'onmouseover="alert(3)', 'onerror="alert(8)',
                  "</title><script>alert(9)", "javascript:alert(7)",
                  "<script>alert(6)"):
        assert probe not in text, probe
    assert text.count("<script>") == 1


def test_tk_cli_report_output_path_guards():
    # Round TK：cli report 输出面横扫。-o 指向输入本身此前
    # rc=0 覆盖源工程；重复 -o 静默后写胜；"-o -" 静默建
    # 名为 "-" 的文件。现同文件拒绝 rc=1、重复/"-" 用法
    # 错误 rc=2；正常输出原子写且不留 .tmp。
    with _tempdir() as tmp:
        src = tmp / "board.epcb2"
        shutil.copyfile(DEMO, src)
        before = src.read_bytes()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = cli.main(["report", str(src), "-o", str(src)])
        assert rc == 1 and src.read_bytes() == before, (rc, err.getvalue())
        link = tmp / "link.html"
        link.symlink_to(src)
        with contextlib.redirect_stderr(io.StringIO()):
            rc = cli.main(["report", str(src), "-o", str(link)])
        assert rc == 1 and src.read_bytes() == before, rc
        for argv in (["report", str(src), "-o", str(tmp / "a.html"),
                      "-o", str(tmp / "b.html")],
                     ["report", str(src), "-o", "-"],
                     ["report", str(src), "--output=-"]):
            with _chdir(tmp), contextlib.redirect_stderr(io.StringIO()):
                assert cli.main(argv) == 2, argv
            assert not (tmp / "-").exists()
        out = tmp / "sub" / "r.html"
        with _stdout():
            rc = cli.main(["report", str(src), "-o", str(out)])
        assert rc == 0 and out.read_text(encoding="utf-8").startswith(
            "<!DOCTYPE html>"), rc
        assert not (tmp / "sub" / "r.html.tmp").exists()



def test_tl_cli_report_tmp_symlink_not_followed():
    # Round TL（TK 交叉残留）：固定 "<out>.tmp" 可被预置
    # 符号链接劫持写穿目标；现 mkstemp 唯一临时名。
    with _tempdir() as tmp:
        src = tmp / "board.epcb2"
        shutil.copyfile(DEMO, src)
        victim = tmp / "victim.txt"
        victim.write_text("ORIGINAL", encoding="utf-8")
        out = tmp / "r.html"
        (tmp / "r.html.tmp").symlink_to(victim)
        with _stdout():
            rc = cli.main(["report", str(src), "-o", str(out)])
        assert rc == 0, rc
        assert victim.read_text(encoding="utf-8") == "ORIGINAL"
        assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_tm_cli_report_permissions_follow_umask():
    # Round TM（TL 交叉残留）：mkstemp 恒 0600，replace 后
    # 报告权限此前被收紧；现按 umask 恢复为 0666 & ~umask。
    with _tempdir() as tmp:
        src = tmp / "board.epcb2"
        shutil.copyfile(DEMO, src)
        out = tmp / "r.html"
        old_umask = os.umask(0o022)
        try:
            with _stdout():
                rc = cli.main(["report", str(src), "-o", str(out)])
        finally:
            os.umask(old_umask)
        assert rc == 0, rc
        assert oct(out.stat().st_mode & 0o777) == "0o644", \
            oct(out.stat().st_mode & 0o777)
        # Round TN/TO（TM 交叉残留）：无 os.fchmod 的
        # 平台（Windows）跳过权限恢复，报告照常产出不
        # 整份失败。mock raising=False 使无 fchmod 平台
        # 上测试本身亦可运行。
        from unittest import mock
        with mock.patch.object(os, "fchmod", raising=False):
            with _stdout():
                rc = cli.main(["report", str(src), "-o", str(out)])
        assert rc == 0 and out.exists(), rc


if __name__ == "__main__":
    import traceback

    failures = 0
    for name, function in sorted(globals().items()):
        if name.startswith("test_") and callable(function):
            try:
                function()
                print(f"PASS {name}")
            except Exception:
                failures += 1
                print(f"FAIL {name}")
                traceback.print_exc()
    if failures:
        raise SystemExit(1)
