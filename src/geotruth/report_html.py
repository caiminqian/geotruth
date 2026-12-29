"""单文件 HTML 报告模块：检查结果 JSON + 板元素几何 → 自包含 HTML。

输入是各 check 模块的 findings 结构（``Finding.to_dict()`` 的列表）：

- check1 / check4：``{kind, message, net, x, y, detail}``，无级别字段，
  按缺陷断言默认归 HARD；
- check2：额外带 ``severity``（error / info），映射为 HARD / INFO；
- check3：``PourFinding`` 带 ``level``（HARD / WARN），且 ``detail.level``
  同值；映射以 ``level`` 优先、``severity`` 次之（见 ``normalize_level``）。

输出为**零外部资源**的单文件 HTML：内嵌 CSS / JS，无 <link>、无外部
<script src>、无图片 / 字体 / @import / url()，甚至不写 SVG xmlns（HTML5
内联 SVG 不需要，避免引入任何 http 字符串）。可直接双击离线打开。

页面结构：

1. 顶部结论卡：HARD / WARN / INFO 计数 + 结论横幅（口径如实：零发现只写
   “本次检查范围内未见异常”，不写“板子干净”）；
2. SVG 板图：焊盘 / 走线 / 过孔 / 铺铜按层着色（图例可点击开关层），
   板框轮廓优先取 PCB 块 OUTLINE 多边形，缺失时回退元素包围盒；
   finding 位置画红圈（可点击），check3 的 detail.center_b（异网元素
   中心）与锚点不同时另画虚线小红圈，两者点击都定位到同一表格行；
3. findings 表格：级别 / 类型 / 网络 / 坐标 / 说明；点击行高亮对应 SVG
   标记，点击标记反向高亮并滚动到行；级别筛选 chips 同步过滤行与标记。

确定性：同一输入（含同一 file 路径字符串）逐字节输出相同——无时间戳、
无随机数、无集合迭代序依赖（层图例按层号数值排序），坐标统一 ``%.3f``。

坐标口径：源文件画布单位（mil；六层 fixture 的 CANVAS 虽声明 unit=mm，
其数值实为 mil，见 check3.py 模块 docstring 的层表与 POUR 外框实测）。
EDA 画布 Y 轴向上，SVG 屏幕 Y 轴向下，渲染时统一取 y → -y 翻转。

走线宽度取源 LINE 记录的 ``width`` 字段（check3 的 Segment 不保留宽度，
本模块按 primitive_id 回查原始记录）；过孔 / 焊盘孔洞不画出（与 check3
“孔洞不从外轮廓挖掉”的保守口径一致，不虚构孔径）。
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path

from . import attribute
from .check3 import (
    DEFAULT_MIN_SPACING,
    DEFAULT_POUR_CLEARANCE,
    Circle,
    Polygon,
    Segment,
    _parse_polyline,
    check_spacing,
    disclose_foreign_lt4_clusters,
    load_elements,
    summarize_dispositions,
    summarize_elements,
    summarize_spacing_bands,
)
from .parse import iter_records

LEVELS = ("HARD", "WARN", "INFO")

_LEVEL_ALIASES = {
    "hard": "HARD", "error": "HARD", "fatal": "HARD", "critical": "HARD",
    "warn": "WARN", "warning": "WARN",
    "info": "INFO", "note": "INFO", "notice": "INFO",
}

# 物理铜层配色（layerId → 颜色）；未列出的铜层按序回退到调色板。
_LAYER_COLORS = {
    1: "#d62728",    # Top
    2: "#1f77b4",    # Bottom
    15: "#2ca02c",   # In1.Cu
    16: "#ff7f0e",   # In2.Cu
    17: "#9467bd",   # In3.Cu
    18: "#17becf",   # In4.Cu
}
_FALLBACK_COLORS = ("#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#aec7e8")
_MULTI_COLOR = "#b8860b"   # 贯穿多层（MULTI 焊盘 / 过孔）
_OUTLINE_COLOR = "#444444"
_BOARD_BG = "#f7f7f2"
_MARK_COLOR = "#e00000"


def normalize_level(finding: dict) -> str:
    """把各 check 的级别词汇统一成 HARD / WARN / INFO。

    优先级：顶层 ``level`` > ``detail.level`` > ``severity`` >
    ``detail.severity``；皆无（check1 / check4）默认 HARD。未知词保守归 HARD。
    """
    detail = finding.get("detail")
    if not isinstance(detail, dict):
        detail = {}
    raw = (finding.get("level") or detail.get("level")
           or finding.get("severity") or detail.get("severity") or "HARD")
    return _LEVEL_ALIASES.get(str(raw).strip().lower(), "HARD")


def count_levels(findings: list[dict]) -> dict[str, int]:
    counts = {level: 0 for level in LEVELS}
    for finding in findings:
        counts[normalize_level(finding)] += 1
    return counts


_LAYER_ID_MALFORMED_KEY = "malformed_report_layer_id_inputs"
_LINE_WIDTH_MALFORMED_KEY = "malformed_report_line_width_inputs"


def _board_finite_number(value: object) -> float | None:
    """渲染层数值严格有限判定（Round QY，与 check1/check2 QS-QX 同口径）。

    合法：有限 JSON 数字（int/float，排除 bool）与可 ``float()`` 解析为
    有限数的数字字符串（数字字符串为既有合法接受行为，保持不变）。
    缺失/``None``/bool/容器/非数字串/NaN/inf（含字符串形态）/溢出大整数
    返回 ``None``，由调用方计数披露并回退/跳过。
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            return None
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
    else:
        return None
    if not math.isfinite(number):
        return None
    return number


def _board_layer_id(value: object) -> int | None:
    """层号严格判定：有限数字/数字字符串后取整（保持 int(float()) 口径）。"""
    number = _board_finite_number(value)
    if number is None:
        return None
    return int(number)


def collect_board(path: str | Path, elements: list | None = None,
                  stats: dict[str, int] | None = None) -> dict:
    """收集渲染所需的板几何：元素、板框、走线宽度、层名。

    ``elements`` 可传入已加载的 ``load_elements`` 结果避免重复解析。
    板框只认 PCB 块 ``layerId=11``（OUTLINE）的 POLY；封装丝印 POLY 不算。
    渲染层 LAYER/POLY ``layerId`` 与 LINE ``width`` 严格有限判定（Round QY）：
    畸形值不猜几何，回退/跳过并逐记录计数一次（``stats`` 动态键，
    空 body 墓碑跳过不计数）。
    """
    path = Path(path)
    if elements is None:
        elements = load_elements(path)
    outline: tuple | None = None
    line_widths: dict[str, float] = {}
    layer_names: dict[int, str] = {}
    copper_ids: set[int] = set()
    unit = "mil"
    doc_type = ""
    for rec in iter_records(path):
        kind = rec.type
        body = rec.body
        if kind == "DOCHEAD":
            doc_type = str(body.get("docType", ""))
            continue
        if doc_type != "PCB":
            continue
        if kind in ("LAYER", "LINE", "POLY") and not body:
            # 空 body 为删除墓碑：跳过不计数（既有行为保持）。
            continue
        if kind == "LAYER":
            # 层号在 head id 的 JSON 列表末位（与 check3 同口径），
            # body 通常没有 layerId 字段。
            layer_id = None
            refs = rec.head.get("id")
            if isinstance(refs, str) and refs.startswith("["):
                try:
                    parsed = json.loads(refs)
                    if isinstance(parsed, list) and parsed:
                        # Round RA：与 QY 严格有限判定同口径（排除 bool/
                        # None/非数字串/NaN/inf/溢出大整数；有限数字与数字
                        # 字符串保持 int(float()) 取整），畸形并计入层号计数。
                        layer_id = _board_layer_id(parsed[-1])
                except (json.JSONDecodeError, TypeError, ValueError):
                    layer_id = None
            if layer_id is None:
                layer_id = _board_layer_id(body.get("layerId"))
                if layer_id is None:
                    if stats is not None:
                        stats[_LAYER_ID_MALFORMED_KEY] = \
                            stats.get(_LAYER_ID_MALFORMED_KEY, 0) + 1
                    continue
            layer_names[layer_id] = str(body.get("layerName") or f"Layer {layer_id}")
            if str(body.get("layerType") or "") in ("TOP", "BOTTOM", "SIGNAL"):
                copper_ids.add(layer_id)
        elif kind == "LINE":
            pid = str(rec.head.get("id", ""))
            width = _board_finite_number(body.get("width"))
            if width is None:
                if stats is not None:
                    stats[_LINE_WIDTH_MALFORMED_KEY] = \
                        stats.get(_LINE_WIDTH_MALFORMED_KEY, 0) + 1
                width = 0.0
            if pid and math.isfinite(width) and width > 0:
                line_widths[pid] = width
        elif kind == "POLY" and outline is None:
            layer_id = _board_layer_id(body.get("layerId"))
            if layer_id is None:
                if stats is not None:
                    stats[_LAYER_ID_MALFORMED_KEY] = \
                        stats.get(_LAYER_ID_MALFORMED_KEY, 0) + 1
                continue
            if layer_id == 11 or str(body.get("polyType") or "") == "BOARD_OUTLINE":
                poly = _parse_polyline(body.get("path"))
                if poly and len(poly) >= 3:
                    outline = tuple(poly)
        elif kind == "CANVAS":
            raw_unit = str(body.get("unit") or "")
            if raw_unit:
                unit = raw_unit
    return {
        "elements": elements,
        "outline": outline,
        "line_widths": line_widths,
        "layer_names": layer_names,
        "copper_ids": tuple(sorted(copper_ids)),
        "unit": unit,
    }


def _layer_key(element) -> str:
    """元素归属的渲染层键：单层为层号字符串，贯穿多层为 "multi"。"""
    layers = getattr(element, "layers", ()) or ()
    if len(layers) == 1:
        return str(layers[0])
    if len(layers) > 1:
        return "multi"
    layer = getattr(element, "layer", None)
    return str(layer) if layer is not None else "multi"


def _layer_color(key: str, copper_ids: tuple[int, ...]) -> str:
    if key == "multi":
        return _MULTI_COLOR
    try:
        layer_id = int(key)
    except ValueError:
        return _MULTI_COLOR
    if layer_id in _LAYER_COLORS:
        return _LAYER_COLORS[layer_id]
    if layer_id in copper_ids:
        idx = copper_ids.index(layer_id) % len(_FALLBACK_COLORS)
        return _FALLBACK_COLORS[idx]
    return _MULTI_COLOR


def _element_points(element) -> list[tuple[float, float]]:
    if isinstance(element, Segment):
        return [element.a, element.b]
    if isinstance(element, Circle):
        cx, cy = element.center
        r = element.radius
        return [(cx - r, cy - r), (cx + r, cy + r)]
    if isinstance(element, Polygon):
        return list(element.points)
    return []


def _finding_points(finding: dict) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    x, y = finding.get("x"), finding.get("y")
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        pts.append((float(x), float(y)))
    detail = finding.get("detail")
    if not isinstance(detail, dict):
        detail = {}
    for key in ("center_a", "center_b"):
        c = detail.get(key)
        if (isinstance(c, (list, tuple)) and len(c) == 2
                and all(isinstance(v, (int, float)) for v in c)):
            pts.append((float(c[0]), float(c[1])))
    return pts


def _bbox(board: dict | None, findings: list[dict]) -> tuple[float, float, float, float]:
    pts: list[tuple[float, float]] = []
    if board:
        if board.get("outline"):
            pts.extend(board["outline"])
        for element in board.get("elements", []):
            pts.extend(_element_points(element))
    for finding in findings:
        pts.extend(_finding_points(finding))
    if not pts:
        return (0.0, 0.0, 100.0, 100.0)
    x0 = min(p[0] for p in pts)
    x1 = max(p[0] for p in pts)
    y0 = min(p[1] for p in pts)
    y1 = max(p[1] for p in pts)
    span = max(x1 - x0, y1 - y0, 1e-3)
    pad = span * 0.06
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


def _fmt(value: float) -> str:
    return f"{value:.3f}"


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _svg_element(element, board: dict, span: float) -> str:
    key = _layer_key(element)
    color = _layer_color(key, board["copper_ids"])
    thin = max(span * 0.0012, 1e-3)
    if isinstance(element, Segment):
        width = board["line_widths"].get(element.primitive_id, span * 0.004)
        return (f'<line x1="{_fmt(element.a[0])}" y1="{_fmt(-element.a[1])}" '
                f'x2="{_fmt(element.b[0])}" y2="{_fmt(-element.b[1])}" '
                f'stroke="{color}" stroke-width="{_fmt(width)}" '
                f'stroke-linecap="round"><title>{_esc(element.kind)} '
                f'{_esc(element.primitive_id)} net={_esc(element.net)}</title></line>')
    if isinstance(element, Circle):
        cx, cy = element.center
        return (f'<circle cx="{_fmt(cx)}" cy="{_fmt(-cy)}" r="{_fmt(element.radius)}" '
                f'fill="{color}" fill-opacity="0.9" stroke="#222222" '
                f'stroke-width="{_fmt(thin)}"><title>{_esc(element.kind)} '
                f'{_esc(element.primitive_id)} net={_esc(element.net)}</title></circle>')
    if isinstance(element, Polygon):
        pts = " ".join(f"{_fmt(x)},{_fmt(-y)}" for x, y in element.points)
        if element.kind == "POUR":
            return (f'<polygon points="{pts}" fill="{color}" fill-opacity="0.22" '
                    f'stroke="{color}" stroke-width="{_fmt(thin)}">'
                    f'<title>POUR {_esc(element.primitive_id)} '
                    f'net={_esc(element.net)}</title></polygon>')
        return (f'<polygon points="{pts}" fill="{color}" fill-opacity="0.9" '
                f'stroke="#222222" stroke-width="{_fmt(thin)}">'
                f'<title>{_esc(element.kind)} {_esc(element.primitive_id)} '
                f'net={_esc(element.net)}</title></polygon>')
    return ""


def _render_svg(result: dict, board: dict | None, findings: list[dict]) -> str:
    x0, y0, x1, y1 = _bbox(board, findings)
    w, h = x1 - x0, y1 - y0
    span = max(w, h)
    parts: list[str] = [
        f'<svg id="board-svg" viewBox="{_fmt(x0)} {_fmt(-y1)} {_fmt(w)} {_fmt(h)}" '
        f'preserveAspectRatio="xMidYMid meet" role="img" '
        f'aria-label="PCB board geometry with finding markers">',
        f'<rect x="{_fmt(x0)}" y="{_fmt(-y1)}" width="{_fmt(w)}" '
        f'height="{_fmt(h)}" fill="#ffffff"/>',
    ]
    if board and board.get("outline"):
        pts = " ".join(f"{_fmt(x)},{_fmt(-y)}" for x, y in board["outline"])
        parts.append(f'<polygon id="board-outline" points="{pts}" '
                     f'fill="{_BOARD_BG}" stroke="{_OUTLINE_COLOR}" '
                     f'stroke-width="{_fmt(span * 0.004)}"/>')
    else:
        parts.append(f'<rect x="{_fmt(x0)}" y="{_fmt(-y1)}" width="{_fmt(w)}" '
                     f'height="{_fmt(h)}" fill="{_BOARD_BG}"/>')
    if board:
        # 铺铜在底层、走线居中、焊盘 / 过孔在上，按层分组供开关。
        order = {"POUR": 0, "LINE": 1, "PAD": 2, "VIA": 3}
        grouped: dict[str, list[str]] = {}
        for element in sorted(board["elements"],
                              key=lambda e: order.get(getattr(e, "kind", ""), 9)):
            grouped.setdefault(_layer_key(element), []).append(
                _svg_element(element, board, span))
        for key in sorted(grouped, key=lambda k: (k == "multi", k)):
            parts.append(f'<g class="cu" data-layer="{_esc(key)}">')
            parts.extend(grouped[key])
            parts.append("</g>")
    # finding 红圈标记（可点击）；center_b 与锚点不同时补虚线小圈。
    mark_r = span * 0.014
    mark_sw = max(mark_r * 0.18, span * 0.0015)
    parts.append('<g id="marks">')
    for idx, finding in enumerate(findings):
        level = normalize_level(finding)
        x, y = finding.get("x"), finding.get("y")
        label = (f'F{idx + 1} {finding.get("kind", "")} '
                 f'{finding.get("net") or ""}').strip()
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            parts.append(
                f'<circle class="mark" data-idx="{idx}" data-level="{level}" '
                f'cx="{_fmt(float(x))}" cy="{_fmt(-float(y))}" r="{_fmt(mark_r)}" '
                f'fill="rgba(224,0,0,0.06)" stroke="{_MARK_COLOR}" '
                f'stroke-width="{_fmt(mark_sw)}"><title>{_esc(label)}</title></circle>')
        detail = finding.get("detail")
        if not isinstance(detail, dict):
            detail = {}
        cb = detail.get("center_b")
        if (isinstance(cb, (list, tuple)) and len(cb) == 2
                and all(isinstance(v, (int, float)) for v in cb)
                and isinstance(x, (int, float)) and isinstance(y, (int, float))
                and (abs(cb[0] - x) > 0.01 or abs(cb[1] - y) > 0.01)):
            parts.append(
                f'<circle class="mark mark-b" data-idx="{idx}" data-level="{level}" '
                f'cx="{_fmt(float(cb[0]))}" cy="{_fmt(-float(cb[1]))}" '
                f'r="{_fmt(mark_r * 0.55)}" fill="none" stroke="{_MARK_COLOR}" '
                f'stroke-width="{_fmt(mark_sw * 0.8)}" '
                f'stroke-dasharray="{_fmt(mark_r * 0.3)} {_fmt(mark_r * 0.2)}">'
                f'<title>{_esc(label)} (foreign element center)</title></circle>')
    parts.append("</g></svg>")
    return "".join(parts)


def _render_legend(board: dict | None) -> str:
    if not board:
        return ""
    counts: dict[str, int] = {}
    for element in board["elements"]:
        key = _layer_key(element)
        counts[key] = counts.get(key, 0) + 1
    items: list[str] = []
    keys = sorted(counts, key=lambda k: (k == "multi", int(k) if k != "multi" else 0))
    for key in keys:
        color = _layer_color(key, board["copper_ids"])
        if key == "multi":
            name = "多层贯穿 (MULTI)"
        else:
            layer_id = int(key)
            name = board["layer_names"].get(layer_id, f"Layer {layer_id}")
            name = f"{name} (id {layer_id})"
        items.append(
            f'<button type="button" class="lg-item" data-layer="{_esc(key)}">'
            f'<span class="sw" style="background:{color}"></span>'
            f'{_esc(name)} <span class="cnt">{counts[key]}</span></button>')
    if board.get("outline"):
        items.append(f'<span class="lg-static"><span class="sw" '
                     f'style="background:{_OUTLINE_COLOR}"></span>板框 (OUTLINE)</span>')
    return ('<div class="legend" id="legend">'
            '<span class="lg-title">图层（点击开关）：</span>'
            + "".join(items) + "</div>")


def _render_attribution(finding: dict) -> str:
    """在表格行内显示该 finding 的候选原因、evidence id 与动作。

    归因模块的输出只用于解释；本函数不会回写 ``finding``，也不改变 level。
    即使外部 finding 的字段形状异常（例如 detail 是字符串），也要让报告本身
    保持可用，因此边界处把异常降级为“证据不足”。
    """

    try:
        tree = attribute.attribute_finding(finding)
        leaves = tree.candidate_leaves()
    except (AttributeError, TypeError, ValueError):
        return '<span class="aunavail">证据不足，未能稳定归因</span>'
    if not leaves:
        return '<span class="aunavail">证据不足，未能稳定归因</span>'

    items: list[str] = []
    for leaf in leaves:
        evidence = ", ".join(leaf.evidence_ids) or "—"
        action = getattr(leaf.action, "value", leaf.action)
        action_text = str(action) if action is not None else "—"
        items.append(
            '<li>'
            f'<span class="acause">{_esc(leaf.cause_id)}</span>'
            f'<span class="aclaim">{_esc(leaf.claim)}</span>'
            f'<span class="aev">证据 {_esc(evidence)}</span>'
            f'<span class="aact">→ {_esc(action_text)}</span>'
            '</li>'
        )
    return '<ul class="attrib">' + "".join(items) + '</ul>'


def _render_table(findings: list[dict]) -> str:
    rows: list[str] = []
    for idx, finding in enumerate(findings):
        level = normalize_level(finding)
        x, y = finding.get("x"), finding.get("y")
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            coord = f"{_fmt(float(x))}, {_fmt(float(y))}"
        else:
            coord = "—"
        net = finding.get("net") or "—"
        rows.append(
            f'<tr class="frow" id="frow-{idx}" data-idx="{idx}" data-level="{level}">'
            f'<td class="num">{idx + 1}</td>'
            f'<td><span class="lvl lvl-{level}">{level}</span></td>'
            f'<td class="kind">{_esc(finding.get("kind", ""))}</td>'
            f'<td>{_esc(net)}</td>'
            f'<td class="coord">{_esc(coord)}</td>'
            f'<td class="msg">{_esc(finding.get("message", ""))}</td>'
            f'<td class="attrib">{_render_attribution(finding)}</td></tr>')
    if not rows:
        rows.append('<tr class="empty"><td colspan="7">本次检查未发现异常项'
                    '（仅限该检查覆盖的口径，不代表整板无缺陷）。</td></tr>')
    return ('<div class="tablewrap"><table id="findings-table">'
            "<thead><tr><th>#</th><th>级别</th><th>类型</th><th>网络</th>"
            "<th>坐标 (mil)</th><th>说明</th><th>归因候选 · 证据 ID · 动作</th>"
            "</tr></thead>"
            "<tbody>" + "".join(rows) + "</tbody></table></div>")


_CSS = """
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI","Noto Sans CJK SC",sans-serif;
 background:#eef0f3;color:#1c1e21;font-size:14px;line-height:1.5}
.page{max-width:1200px;margin:0 auto;padding:16px}
h1{font-size:20px;margin:0 0 4px}
.meta{color:#555;font-size:12px;word-break:break-all;margin-bottom:12px}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.card{flex:1;min-width:140px;background:#fff;border-radius:10px;padding:12px 16px;
 border:1px solid #d8dbe0;border-top:4px solid #999}
.card .n{font-size:30px;font-weight:700}
.card .t{font-size:12px;color:#555;letter-spacing:.08em}
.card-HARD{border-top-color:#c0392b}.card-HARD .n{color:#c0392b}
.card-WARN{border-top-color:#e67e22}.card-WARN .n{color:#e67e22}
.card-INFO{border-top-color:#2980b9}.card-INFO .n{color:#2980b9}
.card-TOTAL{border-top-color:#555}
.verdict{padding:10px 14px;border-radius:8px;margin-bottom:14px;font-weight:600}
.verdict-HARD{background:#fdecea;color:#922b21;border:1px solid #f5b7b1}
.verdict-WARN{background:#fef5e7;color:#9c640c;border:1px solid #f8c471}
.verdict-OK{background:#eafaf1;color:#1e8449;border:1px solid #a9dfbf}
.panel{background:#fff;border:1px solid #d8dbe0;border-radius:10px;padding:12px;margin-bottom:14px}
.legend{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px;font-size:12px}
.lg-title{color:#555}
.lg-item{display:inline-flex;align-items:center;gap:5px;border:1px solid #c8ccd2;
 background:#fff;border-radius:14px;padding:3px 10px;cursor:pointer;font-size:12px}
.lg-item.off{opacity:.4;text-decoration:line-through}
.lg-static{display:inline-flex;align-items:center;gap:5px;color:#555}
.sw{display:inline-block;width:11px;height:11px;border-radius:3px}
.cnt{color:#777}
.filters{display:flex;gap:8px;margin-bottom:8px;font-size:12px;align-items:center}
.lvl-chip{border:1px solid #c8ccd2;background:#fff;border-radius:14px;padding:3px 12px;
 cursor:pointer;font-weight:600}
.lvl-chip.off{opacity:.4;text-decoration:line-through}
.chip-HARD{color:#c0392b}.chip-WARN{color:#e67e22}.chip-INFO{color:#2980b9}
#board-svg{width:100%;height:auto;max-height:72vh;display:block;border:1px solid #e3e6ea;
 border-radius:6px;background:#fff}
.mark{cursor:pointer}
.mark:hover{fill:rgba(224,0,0,0.18)}
.mark.active{fill:rgba(224,0,0,0.30);filter:drop-shadow(0 0 5px rgba(224,0,0,.9));
 animation:pulse .9s ease-in-out infinite alternate}
@keyframes pulse{from{opacity:1}to{opacity:.45}}
.hidden{display:none}
.tablewrap{max-height:52vh;overflow:auto;border:1px solid #e3e6ea;border-radius:6px}
table{border-collapse:collapse;width:100%;font-size:13px}
thead th{position:sticky;top:0;background:#f4f5f7;text-align:left;padding:7px 9px;
 border-bottom:2px solid #d8dbe0;white-space:nowrap;z-index:1}
tbody td{padding:6px 9px;border-bottom:1px solid #eceef1;vertical-align:top}
tr.frow{cursor:pointer}
tr.frow:hover{background:#f6f8fa}
tr.frow.active{background:#fff3cd;outline:2px solid #e00000;outline-offset:-2px}
td.num{color:#888;white-space:nowrap}
td.coord{white-space:nowrap;font-variant-numeric:tabular-nums}
td.kind{white-space:nowrap;font-family:ui-monospace,Consolas,monospace;font-size:12px}
td.msg{min-width:280px}
.lvl{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:700;color:#fff}
.lvl-HARD{background:#c0392b}.lvl-WARN{background:#e67e22}.lvl-INFO{background:#2980b9}
tr.empty td{color:#555;padding:14px}
td.attrib{min-width:300px;max-width:460px}
ul.attrib{margin:0;padding-left:16px}
ul.attrib li{margin:2px 0}
.acause{font-family:ui-monospace,Consolas,monospace;font-size:11px;
 font-weight:700;color:#7a4b00}
.aclaim{color:#333}
.aev{display:block;margin-top:1px;font-family:ui-monospace,Consolas,monospace;
 font-size:11px;color:#555;word-break:break-word}
.aact{display:inline-block;margin-top:2px;padding:0 7px;border-radius:8px;
 background:#eef2f7;color:#34495e;font-size:11px;white-space:nowrap}
.aunavail{color:#8a5a00}
.tablenote{color:#555;font-size:12px;margin:8px 0 0}
footer{color:#666;font-size:12px;margin-top:4px}
"""

_JS = """
(function(){
"use strict";
function all(sel){return Array.prototype.slice.call(document.querySelectorAll(sel));}
function activate(idx,scrollTable){
  all(".active").forEach(function(el){el.classList.remove("active");});
  all('[data-idx="'+idx+'"]').forEach(function(el){el.classList.add("active");});
  if(scrollTable){
    var row=document.getElementById("frow-"+idx);
    if(row){row.scrollIntoView({block:"nearest"});}
  }
}
all(".mark").forEach(function(m){
  m.addEventListener("click",function(){activate(this.getAttribute("data-idx"),true);});
});
all("tr.frow").forEach(function(r){
  r.addEventListener("click",function(){activate(this.getAttribute("data-idx"),false);});
});
all(".lg-item").forEach(function(b){
  b.addEventListener("click",function(){
    var key=this.getAttribute("data-layer");
    var off=this.classList.toggle("off");
    all('g.cu[data-layer="'+key+'"]').forEach(function(g){
      g.classList.toggle("hidden",off);
    });
  });
});
all(".lvl-chip").forEach(function(b){
  b.addEventListener("click",function(){
    var lvl=this.getAttribute("data-level");
    var off=this.classList.toggle("off");
    all('.frow[data-level="'+lvl+'"],.mark[data-level="'+lvl+'"]').forEach(function(el){
      el.classList.toggle("hidden",off);
    });
  });
});
})();
"""


def render_html(result: dict, board: dict | None = None, *,
                title: str | None = None) -> str:
    """把检查结果 JSON（findings 结构）+ 板几何渲染成自包含 HTML 字符串。

    ``result`` 至少含 ``findings``（各 check 的 to_dict 列表）；``file`` /
    ``min_spacing`` / ``pour_clearance`` / ``element_counts`` 存在时展示。
    ``board`` 为 ``collect_board`` 的输出；缺省时只渲染标记与表格。
    """
    # 畸形 result/findings 不裸崩（Round TG）：非 dict result
    # 按空结果、非 list findings 按空、非 dict finding 跳过；
    # 合法输入路径逐字不变。
    if not isinstance(result, dict):
        result = {}
    raw_findings = result.get("findings")
    findings = [f for f in raw_findings if isinstance(f, dict)] \
        if isinstance(raw_findings, list) else []
    counts = count_levels(findings)
    total = len(findings)
    file_label = str(result.get("file") or result.get("pcb")
                     or result.get("schematic") or result.get("production_dir") or "")
    if title is None:
        name = Path(file_label).name if file_label else "board"
        title = f"GeoTruth 检查报告 — {name}"
    if counts["HARD"]:
        verdict_cls, verdict = "verdict-HARD", (
            f"结论：存在 {counts['HARD']} 项 HARD 缺陷断言，须修复后复查。")
    elif counts["WARN"]:
        verdict_cls, verdict = "verdict-WARN", (
            f"结论：无 HARD 断言；{counts['WARN']} 项 WARN 待人工复核"
            "（含 POUR keepout 假定，非最终铜皮短路断言）。")
    else:
        verdict_cls, verdict = "verdict-OK", (
            "结论：本次检查范围内未见异常（零发现仅限该检查覆盖口径，"
            "不代表整板无缺陷）。")
    meta_bits = [f"源文件：{_esc(file_label or '（未提供）')}"]
    if "min_spacing" in result:
        meta_bits.append(f"min_spacing = {_esc(result['min_spacing'])} mil")
    if "pour_clearance" in result:
        meta_bits.append(f"pour_clearance = {_esc(result['pour_clearance'])} mil")
    if isinstance(result.get("element_counts"), dict) \
            and result["element_counts"]:
        counts_txt = ", ".join(f"{k}×{v}" for k, v in
                               sorted(result["element_counts"].items()))
        meta_bits.append(f"几何元素：{_esc(result.get('elements', '?'))}（{_esc(counts_txt)}）")
    if board:
        meta_bits.append(f"铜层：{_esc(', '.join(str(i) for i in board['copper_ids']) or '无')}")
    cards = "".join(
        f'<div class="card card-{level}"><div class="n">{counts[level]}</div>'
        f'<div class="t">{level}</div></div>' for level in LEVELS)
    cards += (f'<div class="card card-TOTAL"><div class="n">{total}</div>'
              f'<div class="t">FINDINGS 合计</div></div>')
    chips = "".join(
        f'<button type="button" class="lvl-chip chip-{level}" data-level="{level}">'
        f'{level} {counts[level]}</button>' for level in LEVELS)
    svg = _render_svg(result, board, findings)
    legend = _render_legend(board)
    table = _render_table(findings)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_esc(title)}</title>\n<style>{_CSS}</style>\n</head>\n<body>\n"
        '<div class="page">\n'
        f"<h1>{_esc(title)}</h1>\n"
        f'<div class="meta">{" ｜ ".join(meta_bits)}</div>\n'
        f'<div class="cards">{cards}</div>\n'
        f'<div class="verdict {verdict_cls}">{_esc(verdict)}</div>\n'
        '<div class="panel">\n'
        f"{legend}\n"
        f'<div class="filters"><span>级别筛选：</span>{chips}</div>\n'
        f"{svg}\n"
        '<div class="meta">红圈 = finding 锚点（可点击定位表格行）；'
        '虚线小圈 = detail.center_b 异网元素中心（与锚点不同时画出）。'
        'Y 轴已翻转为屏幕坐标；坐标单位 mil。走线宽度取源记录 width；'
        '孔洞不画出（与 check③ 保守口径一致）。</div>\n'
        "</div>\n"
        '<div class="panel">\n'
        f"{table}\n"
        '<p class="tablenote">归因列只展示从现有 finding 字段派生的候选和调查动作，'
        '不改变行级别；“escalate_to_human”表示仍需人工/编辑器证据，'
        '不等于已确认根因。</p>\n'
        "</div>\n"
        "<footer>由 geotruth.report_html 渲染（自包含单文件，零外部资源，"
        "输出确定可复现）。几何发现按检查③口径：POUR 为声明铜包络，"
        "完整包络内 PAD/VIA/LINE 轴心包络重叠按假定 keepout 降为 WARN，"
        "不是对编辑器最终铜皮已短路的断言；详见 check3.py 模块说明。</footer>\n"
        "</div>\n"
        f"<script>{_JS}</script>\n"
        "</body>\n</html>\n"
    )


def build_report(board_path: str | Path,
                 min_spacing: float = DEFAULT_MIN_SPACING,
                 pour_clearance: float = DEFAULT_POUR_CLEARANCE
                 ) -> tuple[dict, str]:
    """对一份 PCB 源文件跑 check3 并渲染，返回 (结果 JSON, HTML 文本)。

    结果 JSON 与 ``cli.check3`` 的输出结构一致。
    """
    path = Path(board_path)
    if path.suffix.lower() == ".kicad_pcb":
        # KiCad 路由（Round UT）：report 此前落入
        # 记录解析，整板静默零元素零 finding、HTML
        # 报「未见异常」（与 cli check3 US 前同类）。
        # 现走 kicad 直解进同一判定，结果 schema
        # 与 cli.check3 KiCad 分支一致，板几何按
        # mil 元素/层名/铜层 id 组装渲染。
        from .kicad import MIL_PER_MM, \
            ZONE_DISCLOSURE_KEYS, check_board, \
            parse_kicad_pcb, summarize_board
        kboard = parse_kicad_pcb(path)
        elements = kboard.to_check3_elements()
        findings = check_board(
            kboard, min_spacing, pour_clearance)
        disposition = summarize_dispositions(findings)
        result = {
            "file": str(path),
            "min_spacing": min_spacing,
            "pour_clearance": pour_clearance,
            "elements": len(elements),
            "element_counts": summarize_elements(elements),
            "raw_hard": disposition["raw_hard"],
            "dispositioned_hard":
                disposition["dispositioned_hard"],
            "hard_downgrades": disposition["hard_downgrades"],
            "disposition_counts": disposition["dispositions"],
            "spacing_bands": summarize_spacing_bands(findings),
            "findings": [f.to_dict() for f in findings],
        }
        disclose_foreign_lt4_clusters(result, findings)
        board_summary = summarize_board(kboard)
        for key in ZONE_DISCLOSURE_KEYS:
            if key in board_summary:
                result[key] = board_summary[key]
        board = {
            "elements": elements,
            "outline": None,
            "line_widths": {
                trace.identifier: trace.width_mm * MIL_PER_MM
                for trace in kboard.traces},
            "layer_names": {
                layer.id: layer.name
                for layer in kboard.layers},
            "copper_ids": tuple(sorted(
                kboard.copper_layer_ids)),
            "unit": "mil",
        }
        return result, render_html(result, board)
    elements = load_elements(path)
    findings = check_spacing(path, min_spacing, pour_clearance)
    disposition = summarize_dispositions(findings)
    result = {
        "file": str(path),
        "min_spacing": min_spacing,
        "pour_clearance": pour_clearance,
        "elements": len(elements),
        "element_counts": summarize_elements(elements),
        "raw_hard": disposition["raw_hard"],
        "dispositioned_hard": disposition["dispositioned_hard"],
        "hard_downgrades": disposition["hard_downgrades"],
        "disposition_counts": disposition["dispositions"],
        "spacing_bands": summarize_spacing_bands(findings),
        "findings": [f.to_dict() for f in findings],
    }
    disclose_foreign_lt4_clusters(result, findings)
    board_stats: dict[str, int] = {}
    board = collect_board(path, elements=elements, stats=board_stats)
    # 动态畸形键零计数不出现，零畸形结果与严格化前逐字节一致。
    result.update(board_stats)
    return result, render_html(result, board)


def generate_report(board_path: str | Path,
                    min_spacing: float = DEFAULT_MIN_SPACING,
                    pour_clearance: float = DEFAULT_POUR_CLEARANCE) -> str:
    """``build_report`` 的便捷封装：只返回 HTML 文本。"""
    return build_report(board_path, min_spacing, pour_clearance)[1]
