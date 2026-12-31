"""KiCad 7 PCB 源文件直解器（``.kicad_pcb``）。

本模块负责把 KiCad 7 的 ``(kicad_pcb ...)`` S-表达式源文件还原成可判定几何：
每个加网络焊盘（``pad``）转成 check3 的 ``Circle`` / ``Polygon``，每条走线
（``segment``）转成 check3 的 ``Segment``。

坐标单位统一为 mm（KiCad 源文件单位）；对外 :meth:`KicadBoard.to_check3_elements`
再按 ``39.37007874015748 mil/mm`` 转成 check3 的 mil 坐标。

## 源文件与坐标口径

这份语料的 `.kicad_pcb` 均为 20211014 版本：``(footprint ...)`` 内的 pad
使用绝对板面坐标（``at`` 值直接等于焊盘在板上的位置），足迹级别的 ``at``
只记录参考原点/中心，**不能在目标坐标上再相加一次**。例如 accident 版的
``J1-4P-TH-2.54`` 足迹 ``at 33.81 6.0``，pad 1 的 ``at 30.000 6.000``；
KiCad 的原生渲染语义会再加一次足迹原点，得到 63.81 mm（板外）。本模块保留
``Pad.footprint_at`` / ``Pad.footprint_angle`` 字段如实记录该信息，但几何坐标
采用文件中写出的焊盘 ``at`` 值（与 fpc-review-status.md 中评审团队“按文件所写
坐标”核对的口径一致）。后续若语料改为真正的 KiCad 局部坐标，需要显式切换
坐标模式，不能静默混用。解析器不会自行“修正”该差异。

## 覆盖范围

- ``(footprint ...)`` 内的 ``pad``：rect（矩形）、circle / oval（正圆）；
  ``drill`` 仅记录，按 check3 既有保守口径不从外轮廓挖洞。
- ``segment``：直线段，含宽度；``net`` 缺失或 net 0 时跳过。
- ``via``：圆形过孔（本批语料没有；解析能力保留供别处复用）。
- ``zone``（Round TP）：``filled_polygon`` 是已填充铜皮，
  按 kind ``FILL`` 进异网判定（不走 POUR 意图降级）；
  无填充结果时 ``polygon`` 外框按 kind ``POUR`` 意图口径；
  ``(fill no)`` 不产铜；``keepout`` 区按限制项判
  ``KEEPOUT_VIOLATION``。``gr_rect`` / ``gr_line`` /
  ``gr_text`` / ``fp_line`` / ``fp_text`` 不进铜判定
  （Edge.Cuts 板框段除外，Round VS/VT 绑定供
  铜边距判定；Edge.Cuts 上文字标注计
  board_edge_text_count 披露、板框未闭合端点
  计 board_edge_open_endpoint_count，Round VU；
  Edge.Cuts dimension 标注计
  board_edge_dimension_count、板框真交叉计
  board_edge_self_intersection_count，Round
  VV；板框重复段/共线重叠段计
  board_edge_duplicate_segment_count /
  board_edge_collinear_overlap_count，Round
  VW；Edge.Cuts 段 stroke width 非零计
  board_edge_nonzero_stroke_count，Round
  VX；Edge.Cuts 段 fill 非 none 计
  board_edge_non_none_fill_count，Round
  VY；Edge.Cuts gr_text/fp_text/dimension
  未知子节点计 board_edge_unknown_count，
  Round WA）。pad 级 solder_mask_margin /
  solder_paste_margin（/ratio）逐焊盘绑定
  披露（Round VW），footprint 级同名默认
  声明绑定、逐焊盘覆盖仲裁（Round VX），
  开窗/钢网几何未建模只解析披露不判定。
- ``arc``（Round TQ）：圆弧走线三点采样折线进判定；
  ``dimension`` 等非铜标注不进判定。
- 规则面（Round TR/TS）：netclass ``clearance`` /
  ``diff_pair_gap``（仅差分对两网）/ pad 级
  ``(clearance)`` 入间距对阈值，footprint 级
  ``(clearance)`` 为全焊盘默认、逐焊盘覆盖
  仲裁（Round VY）；netclass
  ``track_width`` / ``diff_pair_width`` 判走线线宽；
  zone ``connect_pads`` 间隙判 POUR 假定余量降级。
- 口径边界（Round TQ，TO 交叉残留明示）：B.Cu 封装
  镜像按局部 y 取负后叠加旋转（未经独立语料验证
  KiCad 翻转轴语义）；custom pad 的 ``gr_rect``
  不区分 filled/unfilled，一律按外框加半宽外扩；
  ``anchor circle`` 按短边半径圆、``rect`` 按外接
  矩形，图元铜皮另行叠加。三者均为保守包络口径，
  不宣称与 KiCad 渲染逐像素一致。

``to_check3_elements`` 默认 ``track_width="centerline"``，即 check3 文档中
“以线中心线计算最小间距”的原生口径；KiCad 文件还带 ``width``。可选
``track_width="envelope"`` 把每条走线展开成包含半宽的矩形 ``Polygon``，
以便用同一套几何函数判断**铜包络**是否真的重叠；它不是阈值调优，而是把
KiCad 记录里的宽度纳入几何。两种口径的差异必须在结论中分别写明。
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence, Union

MIL_PER_MM = 39.37007874015748
"""mm → mil；check3 的几何原语统一使用 mil。"""

CENTRELINE_TRACKS = "centerline"
COPPER_TRACKS = "copper"

# 坐标/尺寸/角度入口界（Round TF，与 check1/2/3/extract 的
# 1e9 钳制同口径）：有限超大值（1e308mm）转 mil 时溢出
# inf 进 check3 几何崩溃（NaN 转 int），负尺寸静默缩
# 小铜包络漏报；超界/负尺寸整元素跳过、负 drill 回退
# None、超界角回退 0，不猜几何。
_VALUE_BOUND = 1e9

# custom pad anchor 合法集（Round WX，WW 交叉残留抽常量）：
# 首 options 绑定与非首 options 值核查共用，防两处漂移。
_CUSTOM_ANCHOR_SHAPES = ("rect", "circle", "oval")

# model rotate 分量界（Round XH，XI 抽命名常量，XH 交叉
# 残留）：只认 [-360, 360] 度。口径明示：这是未归一声明
# 的披露界、非归一判定——720 度与 0 度几何等价但非
# KiCad 写出形态，照计披露 unknown，不做取模归一后放行。
_MODEL_ROTATE_LIMIT_DEG = 360

# 板框标注 at 角度界（Round YB）：同 model rotate
# 只认 [-360, 360] 度，未归一声明照计披露
# unknown、不取模放行（口径同上）。dimension
# orientation 角度界（Round YC）同此常量。
_ANNOTATION_AT_ANGLE_LIMIT_DEG = 360

# model 路径 Windows 保留设备名集与上标数字归一
# （Round XQ，XR 交叉残留提模块级）：上标只认
# ¹²³（U+00B9/U+00B2/U+00B3，Win32 保留名判
# 定认此三字），⁴（U+2074）等其它上标不归一、
# 不计保留账。
_MODEL_RESERVED_SEGMENTS = (
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)})
_MODEL_SUPERSCRIPT_DIGITS = {
    "\u00b9": "1", "\u00b2": "2", "\u00b3": "3"}

# model 路径 Windows 非法字符集（Round XS）：Win32 文件名
# 禁用 <>:"|?*；冒号另有协议/盘符账分账，不入此集。
# 段首竖线口径（Round YZ）：管道式段首 |a.step 已由此
# 集逐字计一（段内竖线同计、多竖线逐字计），不并入
# 段首字符合并账防双计；全角竖线合法。段首双引号口径
# （Round ZD）：引号式段首 "a.step 同由此集逐字计一
# （段内双引号同计、多双引号逐字计），不并入段首字
# 符合并账防双计；全角/弯引号合法。
# 段首冒号口径（Round ZF）：协议/盘符式段
# 首 :a.step 同由余冒号账逐个计一（首冒号
# 为 scheme/盘符时扣除入协议/盘符账、余冒
# 号逐字计，段内冒号同计），不并入段首字
# 符合并账防双计；全角冒号合法。段首小于
# 号口径（Round ZG）：重定向式段首 <a.step
# 同由此集逐字计一（段内小于号同计、多小
# 于号逐字计），不并入段首字符合并账防双
# 计；全角小于号合法。段首大于
# 号口径（Round ZH）：重定向式段首 >a.step
# 同由此集逐字计一（段内大于号同计、多大
# 于号逐字计），不并入段首字符合并账防双
# 计；全角大于号合法。段首问
# 号口径（Round ZI）：glob 单字符式段首
# ?a.step 同由此集逐字计一（段内问号同
# 计、多问号逐字计），不并入段首字符合
# 并账防双计；全角问号合法。段首星
# 号口径（Round ZJ）：glob 通配式段首
# *a.step 同由此集逐字计一（段内星号同
# 计、多星号逐字计），不并入段首字符合
# 并账防双计；全角星号合法。
_MODEL_ILLEGAL_CHARS = '<>"|?*'

# model 路径变量名字符集（Round YC，YB 交叉残留抽常量）：
# ${NAME} 本体判定与相邻变量 } 前邻接豁免共用同一名字
# 字符集（ASCII 字母数字下划线），防两处正则漂移致豁免
# 宽于/窄于本体；数字首名口径明示（YW，Qwen
# YB-YC 批残留）：${9}/${9FOO} 数字首名同属合法
# 变量形态零计（字符集含数字、不收窄为字母
# 起），与 %VAR% 名首须字母/下划线分账不混；
# %VAR% 环境变量名（Unicode 字母/下划线
# 起、词字符/连字符续，XW 口径）闭合/未闭合/相邻判定
# 三处共用同一常量。Unicode 模式明示（YD，YC 交叉残
# 留）：str 正则默认 Unicode 模式、未加 re.ASCII，
# \w/[^\W\d] 按 Unicode 词字符判定（中文/café 名同
# 计），与 ${NAME} 的 ASCII 字符集分账不混。
_MODEL_DOLLAR_VAR_NAME = r"[A-Za-z0-9_]+"
_MODEL_ENV_VAR_NAME = r"[^\W\d][\w-]*"
# %VAR% 前邻接 % 豁免正则预编译（YX，YW 交叉
# 残留）：有效变量闭合 % 结尾判定逐 model 路
# 径多次调用，预编译常量免每处拼串重编译，
# 名字字符集与本体共用 _MODEL_ENV_VAR_NAME
# 不漂移。
_MODEL_ENV_VAR_CLOSED_RE = re.compile(
    "%(" + _MODEL_ENV_VAR_NAME + ")%$")


def _size_mm(value: object) -> float | None:
    """尺寸只认有限、非负、界内数；畸形返回 None。

    bool 显式拒绝（Round TG，TF 交叉残留）：float(True)=1.0
    此前被当 1mm 尺寸静默入几何，与全仓 bool 非数字口径一致。
    非数值约定明示（Round WX，WW 交叉残留）：list/dict/None
    等非数值对象与非数值字符串一律返回 None 不抛错（调用方
    据 None 计畸形披露）；数值字符串照常解析（sexpr 原子皆
    字符串），nan/inf 经有限性检查返回 None。
    """
    if isinstance(value, bool):
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0 or number > _VALUE_BOUND:
        return None
    return number


def _signed_mm(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or abs(number) > _VALUE_BOUND:
        return None
    return number


class _QuotedStr(str):
    """引号字符串 token 标记（ACH 残差）。

    tokenizer 此前剥引号，引号数字形
    base64 块 (data "1234") 与裸数值
    (data 1234) 解析后不可分。子类保持
    str 等值/哈希/JSON 语义不变，仅供
    披露口径区分引号/裸两形态。
    """


def _image_unknown(node: Sequence) -> int:
    # image 子树披露（ABZ 残差，ABU-ABY
    # 网页席 DeepSeek）：image 为真实 PCB
    # 顶层节入白名单后整棵子树静默接受，
    # bogus 子节点/畸形槽零信号。现逐子
    # 节点核：合法形态 (at x y [angle])/
    # (layer "名")/(scale 正数)/(uuid
    # "名")/(data "串"...)/(locked
    # yes|no) 零计不收紧（缺子节点不
    # 计，同既有 (image (at 0 0)) pin），
    # 未知子节点/裸原子逐个计一，重复
    # 子节点计一且内部照核，畸形槽计一、
    # 多余 token 逐个计；裸 (image) 无载
    # 荷计一。入 root_unknown 账，非
    # finding、不建模位图几何。
    if len(node) < 2:
        return 1
    unknown = 0
    seen: set[str] = set()
    for child in node[1:]:
        if not isinstance(child, list) or not child:
            unknown += 1
            continue
        name = str(child[0])
        vals = child[1:]
        if name in seen:
            unknown += 1
        seen.add(name)
        if name == "at":
            # 多余 token 逐个计（ACD，
            # ABZ-ACC 网页席 DeepSeek
            # 残差）：此前 len 不在
            # (2,3) 折叠计一，(at 0 0
            # 45 x y) 两多余只计一。
            # 现前三槽畸形/缺槽计一，
            # 第四起逐个计。
            # 坐标与角度独立检查（ACH，
            # ACD-ACG 网页席 Qwen 残差）：
            # 此前 elif 使坐标畸形吞角度
            # 超圈，(at bogus 0 720) 只计
            # 一。现坐标槽（前二）畸形/
            # 缺槽计一，角度槽畸形或超
            # 一整圈 [-360, 360] 独立计一
            # （ACE），组合叠加，多余
            # token 逐个计。
            if len(vals) < 2 or any(
                    _signed_mm(v) is None
                    for v in vals[:2]):
                unknown += 1
            if len(vals) >= 3:
                _ang = _signed_mm(vals[2])
                if _ang is None or abs(_ang) > \
                        _ANNOTATION_AT_ANGLE_LIMIT_DEG:
                    unknown += 1
            unknown += max(0, len(vals) - 3)
        elif name == "layer":
            if not vals or not isinstance(
                    vals[0], str) \
                    or not vals[0].strip() \
                    or _signed_mm(vals[0]) \
                    is not None:
                unknown += 1
            unknown += max(0, len(vals) - 1)
        elif name == "scale":
            scale = _signed_mm(vals[0]) \
                if vals else None
            if not vals or scale is None \
                    or scale <= 0:
                unknown += 1
            unknown += max(0, len(vals) - 1)
        elif name == "uuid":
            if not vals or not isinstance(
                    vals[0], str) \
                    or not vals[0].strip() \
                    or _signed_mm(vals[0]) \
                    is not None:
                unknown += 1
            unknown += max(0, len(vals) - 1)
        elif name == "data":
            if not vals:
                unknown += 1
            # data token 口径修正（ACH，
            # ACD-ACG 网页席 DeepSeek+
            # 玻尔残差）：tokenizer 以
            # _QuotedStr 保留引号标记，
            # 引号数字形 base64 块
            # (data "1234") 零计，裸数值
            # token (data 42 43) 逐个计
            # 二；嵌套列表 token 逐个计。
            # 引号垃圾计一（ACK，ACH-ACJ
            # 网页席 Qwen 残差）：此前引号
            # 串内容不核，(data "")/(data
            # " ")/(data "!!!!") 静默零计。
            # 现 data token 须为引号 base64
            # 字母表非空串，空/空白/表外
            # 字符逐个计；裸原子（数值或
            # 非数值）逐个计，嵌套列表逐
            # 个计。
            # 纯填充计一（ACO，ACK-ACN
            # 网页席 DeepSeek 残差）：空
            # (data) 零 token 已计一（pin
            # 落地）；(data "=")/(data
            # "====") 纯填充无数据静默零
            # 计。现 token 须为 base64 字
            # 母表非空串加尾随至多两填充
            # （中置/超量填充逐个计）；
            # (data "A") 单字母作分块残片
            # 口径零计（既有 "ab"/"cd" 分
            # 块 pin 同口径，不要求单 token
            # 长度为四的倍数）。
            # 嵌套列表逐叶计（ACP，
            # ACK-ACN 网页席 Qwen 残差）：
            # 此前嵌套列表 token 折叠计
            # 一，(data ("a" "b" "c")) 三
            # token 只计一，与逐 token 口
            # 径不符。现嵌套列表逐叶计
            # （空嵌套列表计一、深嵌套递
            # 归逐叶），叶 token 不因内容
            # 合法 base64 而豁免。
            # 递归深度封顶（ACT，ACO-ACQ
            # 网页席 Qwen 残差）：深嵌套
            # 此前递归逐叶在约五百层
            # RecursionError 崩溃。现迭代
            # 栈遍历，嵌套深度超 64 的子
            # 树降级计一（披露不静默、不
            # 崩溃），封顶内逐叶口径不变。
            def _data_bad(v: object) -> int:
                total = 0
                stack = [(v, False, 0)]
                while stack:
                    node, nested, depth = stack.pop()
                    if isinstance(node, list):
                        if not node or depth > 64:
                            total += 1
                        else:
                            stack.extend(
                                (x, True, depth + 1)
                                for x in node)
                    elif nested:
                        total += 1
                    elif not (isinstance(
                            node, _QuotedStr)
                            and re.fullmatch(
                                r"[A-Za-z0-9+/]+={0,2}",
                                node)):
                        total += 1
                return total
            unknown += sum(
                _data_bad(v) for v in vals)
        elif name == "locked":
            # 缺值计一（ACD，ABZ-ACC
            # 网页席 DeepSeek 残差）：
            # 此前 (locked) 空节点
            # 静默零计。
            if not vals or str(vals[0]) not in (
                    "yes", "no"):
                unknown += 1
            unknown += max(0, len(vals) - 1)
        else:
            unknown += 1
    return unknown


def _angle_deg(value: object) -> float:
    """角度只认有限界内数；畸形回退 0（双角相加防 inf）。

    bool 同 _size_mm 显式拒绝（Round TG），不猜 1°。"""
    if isinstance(value, bool):
        return 0.0
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return 0.0
    if not math.isfinite(number) or abs(number) > _VALUE_BOUND:
        return 0.0
    return number


# ---------------------------------------------------------------------------
# 基础几何记录（单位 mm）
# ---------------------------------------------------------------------------


def oval_stadium_points(width_mm, height_mm):
    # oval 胶囊采样（Round UR 口径，VN 抽
    # 共用）：半圆弧步数按弦高 ≤0.02mil
    # 自适应、每半圆封顶 4096 步；小半径
    # 维持 8 步。shape oval 焊盘与 custom
    # anchor oval 共用同一构造；VO 提升模块
    # 级供 pin 直测（此前嵌套闭包不可达）。
    half_w, half_h = width_mm / 2.0, height_mm / 2.0
    radius = min(half_w, half_h)
    radius_mil = radius * MIL_PER_MM
    arc_steps = 8
    if radius_mil > 0.02:
        seg_rad = 2.0 * math.acos(
            max(-1.0, 1.0 - 0.02 / radius_mil))
        if seg_rad > 0.0:
            arc_steps = max(
                arc_steps, int(math.ceil(
                    math.pi / seg_rad)))
    arc_steps = min(arc_steps, 4096)
    points = []
    if width_mm > height_mm:
        offset = half_w - radius
        for i in range(arc_steps + 1):
            angle = -math.pi / 2 + i * (
                math.pi / arc_steps)
            points.append((
                offset + radius * math.cos(angle),
                radius * math.sin(angle)))
        for i in range(arc_steps + 1):
            angle = math.pi / 2 + i * (
                math.pi / arc_steps)
            points.append((
                -offset + radius * math.cos(angle),
                radius * math.sin(angle)))
    else:
        offset = half_h - radius
        for i in range(arc_steps + 1):
            angle = i * (math.pi / arc_steps)
            points.append((
                radius * math.cos(angle),
                offset + radius * math.sin(angle)))
        for i in range(arc_steps + 1):
            angle = math.pi + i * (
                math.pi / arc_steps)
            points.append((
                radius * math.cos(angle),
                -offset + radius * math.sin(angle)))
    return points


@dataclass(frozen=True)
class Point:
    """KiCad 源文件中的毫米坐标。"""

    x: float
    y: float

    def as_tuple(self) -> tuple[float, float]:
        return (self.x, self.y)


@dataclass(frozen=True)
class KiCadLayer:
    """``(layers ...)`` 表里的一行：id、名称、种类。"""

    id: int
    name: str
    kind: str

    @property
    def is_copper(self) -> bool:
        return self.kind == "signal" or self.name.endswith(".Cu")


@dataclass(frozen=True)
class CustomPrimitive:
    """custom 焊盘图元（坐标 mm，相对焊盘中心）。"""

    kind: str
    points: tuple[Point, ...] = ()
    width_mm: float = 0.0
    center: Point | None = None
    radius_mm: float = 0.0
    # 填充声明（Round UW）：gr_poly (fill none)
    # 只有描边铜，此前整多边形按实心入判定，
    # 凹口/内腔幻影铜假 HARD。缺省 True 保持
    # 既有构造口径（无 fill 声明按实心）。
    fill: bool = True


@dataclass(frozen=True)
class Pad:
    """``(pad ...)`` 记录。

    ``at`` 是源文件中焊盘 ``(at x y)`` 直接写出的坐标；``size`` 是
    ``(w h)``（mm）；``net`` / ``net_number`` 来自 ``(net ...)`` 表。
    ``copper_layer_ids`` 只列出实际覆盖的物理铜层，mask/silk/paste 层不混入。
    """

    id: str
    shape: str
    at: Point
    size: tuple[float, float]
    drill: float | None = None
    # oval 长圆孔（Round VZ）：(drill oval w h
    # [(offset x y)]) 此前 _size_mm("oval")
    # 为 None 整孔静默消失——孔距/孔铜距/环宽
    # 判定全假绿。现 (w, h) mm 绑定入模（与
    # 圆孔 drill 互斥），offset 为焊盘本地坐标
    # 孔心偏移（圆孔同认），入孔表/环宽判定。
    drill_oval: tuple[float, float] | None = None
    drill_offset: Point | None = None
    net: str | None = None
    net_number: int | None = None
    layer_names: tuple[str, ...] = ()
    copper_layer_ids: tuple[int, ...] = ()
    copper_layer_names: tuple[str, ...] = ()
    footprint: str | None = None
    footprint_at: Point | None = None
    footprint_angle: float = 0.0
    pad_angle: float = 0.0
    # 封装变体（Round TO）：B.Cu 镜像、roundrect 圆角
    # 比、trapezoid rect_delta、custom 锚点与图元。
    footprint_mirrored: bool = False
    roundrect_ratio: float | None = None
    rect_delta: tuple[float, float] | None = None
    custom_anchor: str = "rect"
    custom_primitives: tuple[CustomPrimitive, ...] = ()
    # padstack 多层焊盘（Round TR）：逐层 (层名, 形状,
    # (w, h) mm) 覆盖；此前整段忽略、每层都按基础
    # size 判，F.Cu 小焊盘被 B.Cu 大尺寸冒充假报
    # SHORT（反之漏报）。未列层回退基础形状/尺寸。
    padstack_layers: tuple[
        tuple[str, str, tuple[float, float]], ...] = ()
    # pad 级 clearance 覆盖（Round TS）：(clearance mm)
    # 此前整段忽略、只按全局/netclass 判，声明 0.3mm
    # 的焊盘 0.2mm 边距假绿。None 表示未声明/畸形
    # 不猜，口径不变。Round VY 起为覆盖仲裁后有
    # 效值：逐焊盘声明（含零）在场胜，缺失/畸形
    # 无合法声明时继承 footprint 级默认；畸形/重
    # 复/多余 token 逐项计 pad_clearance_unknown_count
    # 首合法胜（此前首声明畸形阻断后续合法、重复
    # 静默首胜零信号）。
    clearance_mm: float | None = None
    # 封装位号（Round UT）：(fp_text reference "U1")
    # / (property "Reference" "U1") 此前整段忽略，
    # cli scan/check4 对 .kicad_pcb 无位号可对账
    # （源器件静默为零、BOM/PnP 全报 EXTRA）。
    # 现首个非空字符串入表，缺失为 None 不猜。
    reference: str | None = None
    # 所属 footprint 序号（Round UU）：check2 PCB
    # 侧按位号配对时，同位号多实例/无位号封装的
    # 焊盘此前只能按 reference 归组、重复位号两
    # 实例焊盘会并成一组。现解析期记录实例序号，
    # 合成构造缺省 -1（未归属，不猜）。
    footprint_index: int = -1
    # 焊盘类型（Round VR）：(pad "1" smd|thru_hole|
    # connect|np_thru_hole ...) 此前只用于无层
    # 通孔回退、本身不入模，未知类型 token 静默
    # 按几何入判定。现绑定 pad_type 供 attr 安装
    # 类型对账，未知类型计
    # footprint_unknown_pad_type_count。
    pad_type: str = ""
    # 逐焊盘阻焊/钢网余量声明（Round VW）：
    # (solder_mask_margin mm) /
    # (solder_paste_margin mm) /
    # (solder_paste_margin_ratio 比值) 此前整段
    # 忽略，声明开窗收缩/钢网内缩的焊盘与未
    # 声明不可区分，畸形/重复声明零信号。现
    # 带符号绑定（负值合法：开窗小于焊盘/钢
    # 网内缩），None 为未声明/畸形不猜；畸形
    # /重复/多余 token 逐项计
    # pad_margin_unknown_count，首合法胜。开
    # 窗/钢网几何未建模，只解析披露不判定
    # （同 setup 阻焊声明口径，Round VV）。
    solder_mask_margin_mm: float | None = None
    solder_paste_margin_mm: float | None = None
    solder_paste_margin_ratio: float | None = None

    @property
    def number(self) -> str:
        """KiCad pad id 在电气语义上就是引脚号；保留别名便于调用方。"""
        return self.id

    @property
    def connected(self) -> bool:
        return bool(self.net)


@dataclass(frozen=True)
class Trace:
    """``(segment ...)`` 直线走线（mm）。"""

    start: Point
    end: Point
    width_mm: float
    net: str
    net_number: int | None
    layer: str
    layer_id: int | None
    identifier: str = ""

    @property
    def length_mm(self) -> float:
        return math.hypot(self.end.x - self.start.x,
                          self.end.y - self.start.y)


@dataclass(frozen=True)
class Via:
    """``(via ...)`` 圆形过孔。"""

    center: Point
    diameter_mm: float
    net: str
    net_number: int
    layer_names: tuple[str, ...] = ()
    copper_layer_ids: tuple[int, ...] = ()
    drill_mm: float | None = None
    # via 类型（Round VQ）：(via micro|blind|buried
    # ...) 标量 token 此前整段忽略，micro via 按
    # via_dia/via_drill 判定（声明 microvia_* 更
    # 小时假 HARD、更大时假绿）。缺省通孔为空串，
    # 未知标量计 via_unknown_type_count 不猜类型。
    via_type: str = ""


def _split_keyhole_ring(
        ring: tuple[Point, ...]) -> list[tuple[Point, ...]]:
    """filled_polygon keyhole 环分解（Round TU）。

    KiCad 带洞填充以单环 keyhole 形态写出：外环
    经桥段进洞环再返回，桥端点在环内重复。此前
    整环按单多边形判，桥段成幻影铜边（落洞内
    异网元素到桥段距离可假报间距/接触），洞环
    语义只靠奇偶规则勉强成立。现按重复点切分
    子环，调用方按包含深度分类外环/洞环（与
    check3 多环 path 同口径）。无重复点的普通环
    原样返回一环。
    """
    loops: list[tuple[Point, ...]] = []
    stack: list[Point] = []
    for point in ring:
        if point in stack:
            index = stack.index(point)
            loop = tuple(stack[index:])
            if len(loop) >= 3:
                loops.append(loop)
            stack = stack[:index + 1]
        else:
            stack.append(point)
    if len(stack) >= 3:
        loops.append(tuple(stack))
    return loops or [ring]


@dataclass(frozen=True)
class Zone:
    """``(zone ...)`` 记录（Round TP）。

    ``filled`` 为 ``(layer_name, points_mm)`` 已填充铜皮环；
    ``outline`` 为声明外框；``keepout`` 为限制项集合
    （tracks/vias/pads/copperpour/footprints 中
    not_allowed 者）；``fill`` 为 False 时不产铜。
    """

    net: str | None = None
    net_number: int | None = None
    layer_names: tuple[str, ...] = ()
    outline: tuple[Point, ...] = ()
    filled: tuple[tuple[str, tuple[Point, ...]], ...] = ()
    keepout: frozenset = frozenset()
    fill: bool = True
    # connect_pads clearance（Round TS）：zone 声明的
    # 焊盘间隙（mm）。POUR 外框内异网焊盘的假定
    # anti-pad 余量此前恒按全局 pour_clearance 判：
    # 声明 0.5mm 时余量 15.7mil 误降 WARN（假绿）、
    # 声明 0.05mm 时余量 3.9mil 误报 HARD。None
    # 表示未声明/畸形不猜，口径不变；filled 实际
    # 铜皮不适用（已是填充结果）。
    connect_pads_clearance_mm: float | None = None
    # thermal 规则（Round TT）：(fill yes (thermal_gap)
    # (thermal_bridge_width)) 与 zone (min_thickness)。
    # thermal_gap 是同网焊盘热焊盘间隙，不改异网
    # anti-pad 余量口径（connect_pads clearance）；
    # bridge 窄于 min_thickness 时辐条不生成、连接
    # 意图失效，判 THERMAL_BRIDGE_WIDTH_VIOLATION。
    thermal_gap_mm: float | None = None
    thermal_bridge_width_mm: float | None = None
    min_thickness_mm: float | None = None
    # zone 优先级（Round TU）：(priority N) 此前
    # 整段忽略，异网 zone 外框重叠一律 HARD——
    # KiCad fill 按优先级裁决、高者胜出低者被
    # 切，重叠外框是正常意图。缺省 0，畸形不猜
    # 回退 0；判定降级在 check3.scan_elements。
    priority: int = 0
    # hatch/island/smoothing 声明（Round UP）：
    # 此前只验形态计数、不入 Zone，priority 降
    # 级 detail 披露 connect/thermal/min_thickness
    # 却漏 fill 侧声明——island_removal_mode 决定
    # 孤岛铜去留、smoothing/radius 改填充轮廓，
    # 裁决后铜形无从归因。现合法首声明入表供
    # 逐侧披露，畸形不猜（计数口径不变），判定
    # 仍按 filled 实际铜/hatch 显示口径不变。
    hatch_style: str | None = None
    hatch_pitch_mm: float | None = None
    island_removal_mode: int | None = None
    island_area_min_mm2: float | None = None
    smoothing: str | None = None
    smoothing_radius_mm: float | None = None
    # filled_areas_thickness/attr 声明（Round
    # UQ）：同 UP 口径此前只验形态计数、不入
    # Zone，priority 降级 detail 漏披露——
    # filled_areas_thickness 决定填充区厚度
    # 呈现、attr teardrop type 决定泪滴适用
    # 对象，裁决后无从归因。现合法首声明入
    # 表供逐侧披露，畸形不猜（计数口径不
    # 变），判定仍按 filled 实际铜不变。
    filled_areas_thickness: bool | None = None
    teardrop_type: str | None = None
    # name/locked/uuid meta 声明（Round UR）：
    # 同 UP/UQ 口径此前只验形态计数、不入
    # Zone，priority 降级 detail 漏披露——
    # name 是裁决对象的人读标识、locked 决定
    # fill 是否随优先级重裁（锁定区不重填）、
    # uuid 是跨版本追踪键，裁决后无从归因。
    # 现合法首声明入表供逐侧披露，畸形不猜
    # （计数口径不变），判定不变。
    name: str | None = None
    locked: bool | None = None
    uuid: str | None = None
    # 未知层/未知 keepout 限制逐区声明（Round
    # UW）：此前只有板级计数，priority 降级与
    # KEEPOUT_VIOLATION detail 无从归因裁决对
    # 象声明了哪些不存在的层（该层裁决整段缺
    # 席）、keepout 拼写错误限制被丢弃后剩余
    # 限制集是否完整。现逐区入表供 detail 逐
    # 侧披露，计数口径不变，只披露不改判。
    unknown_layer_names: tuple[str, ...] = ()
    keepout_unknown_restrictions: tuple[str, ...] = ()
    # 未知 fill/connect_pads 形态逐区计数（Round
    # UX）：同 UW 未知层口径，此前只有板级
    # zone_unknown_fill_count/zone_unknown_
    # connect_pads_count，priority 降级 detail
    # 无从归因裁决对象本身声明是否畸形（未知
    # fill 当 yes 有铜、畸形 connect clearance
    # 回退全局余量）。现逐区入表（解析期板级
    # 计数差分），detail 非零才披露；connect_
    # pads_mode 为首声明合法模式（yes/no/
    # thru_hole_only），畸形/未声明 None 不猜，
    # 判定口径不变（模式不改 clearance 口径）。
    unknown_fill_count: int = 0
    unknown_connect_pads_count: int = 0
    connect_pads_mode: str | None = None
    # 未知 polygon/filled_polygon 形态逐区计数
    # （Round UY）：同 UX fill/connect 口径，此前
    # 只有板级 zone_unknown_polygon_count，
    # priority 降级 detail 无从归因裁决对象的
    # 外框/填充环是否被畸形点/重复 polygon/缺
    # layer 改写。现逐区入表（解析期板级计数
    # 差分，含未知 zone 子节点），detail 非零
    # 才披露，只披露不改判。
    unknown_polygon_count: int = 0
    # 未知 keepout 形态逐区计数（Round UZ）：同
    # UY polygon 口径，此前逐区只有未知限制名
    # 集（UW），重复 keepout 子节点/空 keepout/
    # 同名重复/多余项只有板级计数，priority 降
    # 级 detail 无从归因裁决对象的限制集完整
    # 性。现逐区入表（解析期板级计数差分），
    # detail 非零才披露，只披露不改判。
    unknown_keepout_count: int = 0


@dataclass(frozen=True)
class FootprintPlacement:
    """``(footprint ...)`` 放置记录（Round UT，mm）。

    无焊盘封装此前无任何记录，cli scan 放置表与
    check4 源器件对 .kicad_pcb 静默为零。现逐
    footprint 记录位号/封装名/原点/角度/镜像，
    位号缺失为 None 不猜。
    """

    reference: str | None
    name: str
    at: Point
    angle: float = 0.0
    mirrored: bool = False
    layer: str = ""
    # 器件值/型号（Round UU）：(fp_text value ...)
    # / (property "Value" ...) 首个非空字符串，
    # 供 check2 PCB 侧型号对账；封装名是封装而非
    # 型号，不冒充。缺失为 None 不猜。
    value: str | None = None
    # 装配属性（Round VQ）：(attr smd dnp
    # exclude_from_bom exclude_from_pos_files)
    # 此前整段忽略，check4 对 DNP/排除 BOM 器件
    # 照报 BOM_DEVICE_MISSING、排除坐标器件照报
    # PICKPLACE_DEVICE_MISSING（假 HARD 方向）。
    # 现逐 token 绑定，未知/重复 token 计
    # footprint_unknown_attr_count 披露。
    dnp: bool = False
    exclude_from_bom: bool = False
    exclude_from_pos_files: bool = False
    # 安装类型声明（Round VR）：(attr smd) /
    # (attr through_hole) 此前只认 token 不绑定，
    # 与 pad type 双向不一致（声明 smd 全通孔
    # 焊盘、声明 through_hole 全贴片焊盘）零信
    # 号，BOM 装配类型归因无从核对。现绑定
    # mount_type，未声明/双 token 冲突为 None
    # 不猜；不一致逐 footprint 计
    # footprint_mount_type_mismatch_count 披露
    # （只披露不报 finding：混合焊盘封装合法）。
    mount_type: str | None = None
    # 容忍声明（Round VS）：(attr
    # allow_soldermask_bridges
    # allow_missing_courtyard) 此前只认 token
    # 不绑定——封装声明允许阻焊桥/缺失庭院
    # 时 scan 放置表与对账归因全不可见，误读
    # 为未声明。现逐 token 绑定，scan 动态
    # 披露（非默认才入表，同 VQ 装配标志）。
    allow_soldermask_bridges: bool = False
    allow_missing_courtyard: bool = False
    # footprint 级余量默认声明（Round VX）：
    # (solder_mask_margin mm) /
    # (solder_paste_margin mm) /
    # (solder_paste_margin_ratio 比值) 写在
    # footprint 节点为全焊盘默认，逐焊盘同名
    # 声明覆盖。此前整段忽略：默认开窗收缩
    # 的封装与未声明不可区分、无覆盖焊盘余
    # 量静默为 None、畸形/重复零信号。现带
    # 符号绑定（负值合法），None 为未声明/
    # 畸形不猜；畸形/重复/多余 token 逐项计
    # footprint_margin_unknown_count，首合
    # 法胜。焊盘有效值 = 逐焊盘声明（在场）
    # 否则 footprint 默认（同 KiCad 继承语
    # 义）；开窗/钢网几何未建模只披露不判定。
    solder_mask_margin_mm: float | None = None
    solder_paste_margin_mm: float | None = None
    solder_paste_margin_ratio: float | None = None
    # footprint 级 clearance 默认声明（Round
    # VY）：(clearance mm) 写在 footprint 节点
    # 为全焊盘默认间隙，逐焊盘同名声明覆盖。
    # 此前整段忽略：默认 0.3mm 的封装焊盘
    # 0.2mm 边距只按全局 6mil 判假绿、畸形
    # 重复零信号。现非负绑定（零合法），
    # None 为未声明/畸形不猜；畸形/重复/多
    # 余 token 逐项计
    # footprint_clearance_unknown_count，首
    # 合法胜。焊盘有效值入 Pad.clearance_mm
    # 照常入间距对阈值判定（同 pad 级口径）。
    clearance_mm: float | None = None
    # 3D model 路径保留（Round ABP 残留）：
    # 首个 (model "path" ...) 字符串原样
    # 绑定，scan 放置表动态披露；此前只
    # 计披露账、路径本身不保留，合法零计
    # 与整段未解析不可区分。默认 None，
    # 首合法胜绑定（缺槽/列表槽畸形不阻
    # 断后续合法节点），无合法节点为
    # None 不猜，重复 model 披露账口径
    # 不变（逐个判）。
    model: str | None = None


@dataclass
class KicadBoard:
    """一块 PCB 的直解结果（source units: mm）。"""

    pads: tuple[Pad, ...] = ()
    footprints: tuple[FootprintPlacement, ...] = ()
    traces: tuple[Trace, ...] = ()
    vias: tuple[Via, ...] = ()
    zones: tuple[Zone, ...] = ()
    layers: tuple[KiCadLayer, ...] = ()
    nets: dict[int, str] = field(default_factory=dict)
    # netclass 间距（Round TR）：网名 -> clearance
    # (mil)。此前 (net_class ...) 整段忽略、只按全
    # 局 6 mil 判，高压网 0.3mm 规则下 7.9 mil 间
    # 距假绿。无 netclass 时为空、口径不变。
    net_clearances: dict[str, float] = field(
        default_factory=dict)
    # netclass 差分/线宽规则（Round TS，mil）：此前
    # diff_pair_gap/diff_pair_width/track_width 整段
    # 忽略——差分对 0.2mm 间距在 0.3mm gap 规则下
    # 假绿、0.1mm 走线在 0.25mm 线宽规则下假绿。
    # diff_pair_* 只绑定同类内互为差分对（_P/_N、
    # +/- 后缀）的网；track_width 绑定全部 add_net。
    # 无声明时为空、口径不变。
    net_diff_pair_gaps: dict[str, float] = field(
        default_factory=dict)
    net_track_widths: dict[str, float] = field(
        default_factory=dict)
    net_diff_pair_widths: dict[str, float] = field(
        default_factory=dict)
    # netclass via 规则（Round TT，mil）：via_dia /
    # via_drill 此前整段忽略，小于声明的过孔/钻孔
    # 假绿。无声明时为空、口径不变。
    net_via_dias: dict[str, float] = field(
        default_factory=dict)
    net_via_drills: dict[str, float] = field(
        default_factory=dict)
    # netclass microvia 规则（Round VQ，mil）：
    # microvia_dia/microvia_drill（旧版 uvia_*）
    # 此前计 unknown 不绑定，micro via 按 via_*
    # 判定双向误判。现同 via_* 口径绑定（零值
    # 畸形、dia<drill 组合计数、跨类冲突精确归
    # 因），只判 micro 类型 via。
    net_microvia_dias: dict[str, float] = field(
        default_factory=dict)
    net_microvia_drills: dict[str, float] = field(
        default_factory=dict)
    # padstack 未识别列明层计数（Round TT，TR 交叉
    # 残留）：层名非 "*.Cu" 且不在铜层表/焊盘层内
    # 者此前静默回退基础尺寸，现计数披露。
    padstack_unrecognized_layer_count: int = 0
    # padstack 内部必备槽未知计数（Round WW）：
    # layer 条目缺名/shape/size、值槽畸形、
    # 重复/多余/未知子节点此前整段静默跳过，
    # 逐层铜形声明与实际绑定偏差无信号。现
    # 逐项计本账，绑定口径不变（首 padstack、
    # 首 shape/size 胜）。
    padstack_unknown_count: int = 0
    # zone 规则多处冲突声明计数（Round TU，TT 交
    # 叉残留）：thermal_gap/thermal_bridge_width/
    # min_thickness 在 fill/connect_pads/zone 直挂
    # 多处声明且值不一致时此前静默取首个，违规
    # 判定无从归因。现逐规则计冲突披露，取值优
    # 先级不变（fill > connect_pads > zone 直挂，
    # min_thickness 仍 zone 直挂为准）。
    zone_rule_conflict_count: int = 0
    # 陈旧/不一致 filled_polygon 计数（Round TV）：
    # filled 与声明不一致时此前静默按 filled 判或
    # 整区消失——filled 层不在 zone 层内（改层未
    # 重填，铜判到错层）、filled 点落 outline 外
    # （改外框未重填）、fill no/keepout/无网 zone
    # 残留 filled 被忽略、filled 层未知整区无元素
    # 且 outline 意图不回退。现逐 zone 计披露（每
    # 区至多一），filled 仍按实际铜皮判（Gerber
    # 按存储填充出图）；filled 全部不可用且外框
    # 可用时回退 POUR 意图口径，不整区消失。
    # to_check3_elements 计算并赋值，check_board
    # 调用后可读；无不一致时为 0、口径不变。
    stale_zone_fill_count: int = 0
    # filled/outline 面积比不一致计数（Round TW）：
    # 点包含与层一致之外，filled 净面积与 outline
    # 意图面积比此前零披露——outline 100mm² 只填
    # 1mm²（改外框未重填/填充大部失效）时外框内
    # 异网元素零 finding 且无任何信号；重复/重叠
    # filled 岛面积和超 outline 亦然。现逐 zone
    # 按声明层算 filled 净面积（外环减洞环）与
    # outline 面积比，任一声明层比值 <0.5（含该
    # 层无 filled）或 >1 时逐 zone 计一。仅披露
    # 不改判定：障碍避让可使合法填充比偏低，计
    # 数供归因不作违规。to_check3_elements 计算
    # 赋值，一致时为 0。
    zone_fill_area_mismatch_count: int = 0
    # 逐 zone 陈旧/面积不一致标记（Round UU）：
    # 上两计数是板级汇总，priority 降级 detail
    # 此前无从归因裁决对象本身是否陈旧/面积不
    # 一致（filled 层已披露、但点落外框外/面积
    # 比异常不可见）。现 to_check3_elements 同
    # 步逐 zone 标记（与 zones 同序），priority
    # detail 逐侧披露真值；计数口径不变。
    zone_stale_fill_flags: tuple[bool, ...] = ()
    zone_fill_area_mismatch_flags: tuple[bool, ...] = ()
    # 逐 zone 岛重叠/自交标记（Round UV）：同 UU
    # 口径，板级计数此前无从归因到 priority 裁
    # 决对象——重叠岛/自交环的 filled 铜形本身
    # 不可靠时降级 WARN 对象不可见。to_check3_
    # elements 同步标记（与 zones 同序），detail
    # 逐侧披露真值；计数口径不变。
    zone_fill_island_overlap_flags: tuple[bool, ...] = ()
    zone_fill_self_intersecting_flags: tuple[bool, ...] = ()
    # filled 岛间重叠/自交环计数（Round TX）：同一
    # zone 同层多个 filled_polygon 岛部分重叠此前
    # 零披露——异网元素落重叠区逐岛各报一条重复
    # HARD，面积比又双计重叠区可掩盖 mismatch。
    # 现逐对计重叠披露（判定按并集铜不变，finding
    # 以 zone 共享 primitive_id 去重）；重复岛跨
    # filled 条目去重不再双计面积。自交（bowtie）
    # filled 环鞋带面积不可靠、奇偶判定照常，逐
    # 环计自交披露。to_check3_elements 计算赋值。
    zone_fill_island_overlap_count: int = 0
    zone_fill_self_intersecting_count: int = 0
    # 畸形 zone priority 计数（Round TV，TU 交
    # 叉残留）：KiCad priority 为非负整数，负
    # 值此前原样保留并参与优先级裁决（与 0
    # 不同而降 WARN，掩盖同优先级 HARD）；现
    # 负值/非整数回退 0 并逐 zone 计数披露。
    # 重复/空/多余项形态（Round UH）此前静默
    # 首胜或忽略，同逐项计数，判定仍首声明胜。
    malformed_zone_priority_count: int = 0
    # keepout 未知限制项/zone 未知层名计数（Round
    # UA）：限制项名不在 tracks/vias/pads/copperpour/
    # footprints 内或取值非 allowed/not_allowed 时
    # 此前静默丢弃——拼写错误使整个 keepout 区零
    # finding 且无信号；zone 声明层名不在层表内
    # （非 "*.Cu"）同理整区不可见。现逐项计数披
    # 露，判定口径不变（不猜测未知项语义）。
    # 重复 keepout 子节点（Round UH）此前只取
    # 首个、后续限制整段丢失（vias 限制不可
    # 见）；现限制取并集，重复子节点/空 keepout/
    # 限制项多余项/同名限制重复逐项计数。
    keepout_unknown_restriction_count: int = 0
    zone_unknown_layer_count: int = 0
    # zone 未知 fill/connect_pads 形态计数（Round
    # UB）：fill 取值非 yes/no、重复 fill/connect_pads
    # 子节点、未知嵌套项、connect_pads 模式非
    # yes/no/thru_hole_only、clearance 缺值/畸形/重复
    # 此前全静默——fill 未知值当 yes、畸形 clearance
    # 回退全局余量，判定无从归因。现逐项计数披露，
    # 判定口径不变（未知 fill 保守按有铜、首声明胜）。
    zone_unknown_fill_count: int = 0
    zone_unknown_connect_pads_count: int = 0
    # zone hatch 未应用形态计数（Round UC）：zone
    # 级 (hatch style pitch) 此前整段忽略，未知
    # style/畸形 pitch/重复声明全静默；fill 子项
    # smoothing/island_removal_mode/island_area_
    # min/radius 此前只认名字不验取值（未知值同
    # 样静默）。现逐项计数披露，判定口径不变
    # （hatch 只影响编辑器显示、island/smoothing
    # 不改 filled 实际铜判定）。
    zone_unknown_hatch_count: int = 0
    # zone 未知 outline/polygon 形态计数（Round
    # UD）：未知 zone 子节点（如 outline 误拼
    # polygon）、重复 polygon/pts、polygon 多余
    # 子节点、畸形 xy 点、polygon/filled 环点数
    # <3、filled 缺 layer 此前全静默——外框整区
    # 消失或形状被悄悄改写，判定无从归因。现逐
    # 项计数披露，判定口径不变（首 polygon 胜、
    # 畸形点丢弃、filled 层回退 zone 首层）。
    zone_unknown_polygon_count: int = 0
    # zone 未知 net/layer 子节点形态计数（Round
    # UE）：重复 net/net_name/layer/layers（首胜）、
    # net 与 net_name 名冲突、net id 不在网表/缺
    # 值/多余项、layer 与 layers 并存（合并）、
    # 层名重复、layer/layers 缺值/空/多余项、无
    # net 无 layer 此前全静默——第二声明被吞、
    # 并存合并扩层，判定无从归因。现逐项计数披
    # 露，判定口径不变（首声明胜、layer+layers
    # 合并、net 名优先于 net_name）。正常形态
    # (net id) + (net_name 同名) 不计数。
    zone_unknown_net_layer_count: int = 0
    # zone 未知 name/uuid/locked/min_thickness 形态
    # 计数（Round UF）：四子节点此前只认名字不验取
    # 值——重复声明首胜、缺值/多余项、locked 未知
    # 值、min_thickness 畸形（回退 None 失去热焊盘
    # 桥宽判定依据）全静默。现逐项计数披露，判定
    # 口径不变（首声明胜、畸形 min_thickness 不
    # 猜）；(locked)/(locked yes)/(locked no) 与
    # 空 name 均为合法形态不计数。
    zone_unknown_meta_count: int = 0
    # zone 未知 filled_areas_thickness/attr/clearance
    # 子节点形态计数（Round UG）：三子节点此前只认
    # 名字不验取值——重复首胜、缺值/多余项、
    # filled_areas_thickness 非 yes/no、attr 裸标量/
    # 未知嵌套项、直挂 clearance 畸形全静默。现逐
    # 项计数披露；直挂 clearance 合法值此前整段忽
    # 略（anti-pad 余量恒按全局口径假降 WARN），现
    # connect_pads 未声明时作回退余量、与 connect
    # 声明冲突计 zone_rule_conflict。attr 只验结构
    # （teardrop/type 形态），不猜 type 取值集。
    zone_unknown_attr_count: int = 0
    # 位号双形态冲突计数（Round UU，UT 交叉残
    # 留）：fp_text reference 与 property
    # "Reference" 值不一致时此前首个静默胜、
    # 对账位号无从归因。现逐冲突声明计数披露，
    # 首声明胜口径不变；同值重复不计。计数口
    # 径（Round UV，UU 交叉残留注明）：同形态
    # 重复异值（fp_text 两条/property 两条）与
    # 跨形态异值同计，每条后续异值声明计一
    # （三声明两异值计二）；比较为 strip 后精
    # 确相等、大小写敏感（U1 与 u1 计冲突，
    # 首声明原样胜出不 casefold 归一）。
    footprint_reference_conflict_count: int = 0
    # footprint property 冲突计数（Round VK）：
    # PCB 侧 Value 双形态/重复异值此前首个静默
    # 胜（位号已有冲突计数、型号没有，check2
    # MODEL_MISMATCH 依据无从归因），封装名带
    # 首尾空白原样入表致封装对账误报，property
    # Footprint/Datasheet 重复异值整段忽略。现
    # 逐冲突声明计数（首声明胜、名去空白绑定），
    # 入披露白名单。
    footprint_property_conflict_count: int = 0
    # footprint attr 未知形态计数（Round VQ）：
    # (attr ...) 未知 token、重复 token/attr 节
    # 点、列表形态项此前整段忽略，dnp/排除标志
    # 是否生效无从归因。现逐项计数入披露白名
    # 单，合法 token 照常绑定。
    footprint_unknown_attr_count: int = 0
    # via 类型未知 token 计数（Round VQ）：(via
    # <token> ...) 非 blind/buried/micro 标量此
    # 前静默忽略、按通孔判定。现逐个计数披露，
    # 不猜类型（仍按通孔 via_* 判定）。
    via_unknown_type_count: int = 0
    # via drill 声明畸形计数（Round WA）：
    # (drill d) 重复/畸形/多余 token/offset/
    # 未知子节点与旧式 (size d d2) 第二值冲突
    # 此前全静默——畸形首声明阻断后续合法钻孔
    # 整孔消失（孔距/孔铜距/环宽假绿）。现首
    # 合法胜逐项计数入披露白名单；offset 非
    # via 规范形态只计数披露、钻孔值照常绑定
    # 于 via 中心不猜孔位偏移。
    via_drill_unknown_count: int = 0
    # via layers 声明畸形计数（Round WB）：
    # (layers ...) 重复节点只取首个、空 layers/
    # 未知层/非铜层/畸形 token 此前整段静默
    # 回退全铜层判定（盲孔声明错层扩成通孔、
    # 声明与判定层集偏差无信号）。现首合法节
    # 点胜逐项计数入披露白名单；无合法层名时
    # 回退全铜口径不变（保守判定+计数披露），
    # 缺 layers 节点为旧式通孔不计数。
    via_layers_unknown_count: int = 0
    # via net 声明畸形计数（Round WI）：(net
    # id "name") 此前只取首节点——重复静默、
    # 畸形首节点阻断后续合法整 via 消失（铜
    # 元素/孔判定假绿）、小数/负 id 经 float
    # 截断静默改写网归属、未知 id 绑幻影网
    # 或无名整条消失全零信号。现首合法 id
    # 胜逐项计数入披露白名单（同 WH pad net
    # 口径）；畸形 id 不绑定不阻断后续合法，
    # 重复计一且内部照核，未知 id 计一内联
    # 名照绑，缺节点计一（via 须连网，不同
    # pad 未连接合法形态），net 0 空名合法绑
    # 定后按空名口径丢弃不计数；多余 token/
    # 内联名冲突/空白形态计 netclass unknown
    # 同账不叠加。
    via_net_unknown_count: int = 0
    # via at/size 声明畸形计数（Round WL）：
    # (at x y)/(size d [d2]) 此前只取首节点
    # ——重复静默、畸形首节点阻断后续合法整
    # via 消失（铜/孔判定假绿）、多余 token/
    # 缺节点零信号。现首合法胜逐项计数入披
    # 露白名单（同 WF/WG pad at/size 口径）；
    # size 直径槽畸形计 via_size 账，重复节
    # 点/多余 token/第二值（钻孔）仍计
    # via_drill 账分账不叠加。
    via_at_unknown_count: int = 0
    via_size_unknown_count: int = 0
    # via 未知子节点计数（Round WO）：合法附
    # 属（at/size/drill/layers/net/uuid/
    # locked/tstamp/free）之外的子节点与空
    # 节点此前整段静默，uuid/locked/tstamp/
    # free 值槽畸形亦零信号（同 WN trace 口
    # 径，via 漏扩）——via 声明与实际绑定偏
    # 差无从归因，整 via 丢弃时未知类型 token
    # 亦静默。现逐项计数入披露白名单，绑定
    # 口径不变；裸标量仍计 via_unknown_type
    # 账不叠加，类型仲裁先于丢弃执行。
    via_unknown_count: int = 0
    # segment/arc net 声明畸形计数（Round
    # WJ）：走线 (net id "name") 此前只取首节
    # 点——重复静默、畸形首节点阻断后续合法
    # 整条走线消失（铜判定假绿）、小数/负 id
    # 经 float 截断静默改写网归属、未知 id 绑
    # 幻影网或无名整条消失、缺节点整条消失
    # 全零信号。现首合法 id 胜逐项计数入披露
    # 白名单（同 WH/WI pad/via net 口径）；畸
    # 形 id 不绑定不阻断后续合法，重复计一且
    # 内部照核，未知 id 计一内联名照绑，缺节
    # 点计一（走线须连网），net 0 空名合法绑
    # 定后按空名口径丢弃不计数；多余 token/
    # 内联名冲突/空白形态计 netclass unknown
    # 同账不叠加。
    trace_net_unknown_count: int = 0
    # segment/arc width/layer 声明畸形计数
    # （Round WK）：走线 (width w)/(layer
    # "F.Cu") 此前只取首节点——重复静默、畸
    # 形首节点阻断后续合法整条走线消失（铜
    # 判定假绿）、多余 token/缺节点零信号，
    # layer 经 str() 强转、空白层名不绑、未
    # 知层整条消失、非铜层（Edge.Cuts）反照
    # 绑成走线入判定。现首合法胜逐项计数入
    # 披露白名单（同 WJ trace net 口径）；畸
    # 形不绑定不阻断后续合法，重复计一且内
    # 部照核，缺节点计一，空白层名去空白绑
    # 定计一，未知/非铜层名计一不绑不猜。
    trace_width_unknown_count: int = 0
    trace_layer_unknown_count: int = 0
    # segment/arc start/end/mid 声明畸形计数
    # （Round WM）：走线端点/弧中点此前只取
    # 首节点经 _coord 解析——重复静默、畸形
    # 首节点阻断后续合法整条走线消失（铜判
    # 定假绿）、多余 token/缺节点零信号。现
    # 首合法胜逐项计数入披露白名单（同 WL
    # via at 口径）；坐标分量缺失/畸形/超界
    # 逐槽计且不阻断后续合法，多余 token 逐
    # 个计，重复计一且内部照核，缺节点计一
    # （segment 须 start/end、arc 另须 mid）。
    trace_point_unknown_count: int = 0
    # segment/arc 未知子节点计数（Round WN）：
    # 合法附属（start/end/mid/width/layer/
    # net/uuid/locked/tstamp）之外的子节点与
    # 裸标量此前整段静默——走线声明与实际绑
    # 定偏差无从归因。现逐项计数入披露白名
    # 单，绑定口径不变；uuid/locked/tstamp
    # 值槽畸形/多余 token 同账逐项计。
    trace_unknown_count: int = 0
    # footprint 焊盘畸形丢弃计数（Round VK）：
    # pad size 缺维/负值/畸形或 at 畸形时整焊盘
    # （含 custom anchor rect + gr_line 舌形铜）
    # 静默消失零信号。现逐丢弃焊盘计数披露，
    # 不猜几何口径不变。
    malformed_footprint_pad_count: int = 0
    # custom gr_poly 畸形点计数（Round UX，UW
    # 交叉残留）：畸形 xy 整图元丢弃此前零计
    # 数，舌形铜消失无信号。现逐畸形点计数，
    # 入 ZONE_DISCLOSURE_KEYS 白名单供 cli
    # scan/check3 动态披露，判定口径不变。
    custom_primitive_malformed_point_count: int = 0
    # custom 未知 anchor/图元形态计数（Round
    # UY）：(anchor bogus) 此前静默按 rect、
    # 未知图元 kind（如未来 gr_*）整图元静默
    # 丢弃、重复 options/anchor 首胜全无信号
    # ——锚点铜形/舌形铜消失无从归因。现逐项
    # 计数入披露白名单，判定口径不变（未知
    # anchor 回退 rect、未知图元不猜几何）。
    custom_primitive_unknown_count: int = 0
    # netclass 未知/畸形形态计数（Round UZ）：
    # 规则值畸形（此前整项静默跳过、高压间隙
    # 规则消失假绿）、重复规则（首畸形阻断后
    # 续合法）、未知子节点（含未应用 uvia_*）、
    # add_net 畸形/重复/网名不在网表此前全静
    # 默。现逐项计数入披露白名单；规则取首个
    # 合法值（畸形不阻断后续合法，保守方向），
    # 其余判定口径不变。逐网归因供 priority
    # detail 逐侧披露（zone 网所属类声明畸形
    # 时裁决间隙依据不可见）。
    netclass_unknown_count: int = 0
    netclass_unknown_by_net: dict[str, int] = field(
        default_factory=dict)
    # board setup 全局设计规则（Round VR，mil）：
    # (setup (min_clearance ..) (min_track_width ..)
    # (min_via_diameter ..) (min_via_drill ..)) 此前
    # 整段忽略——声明 0.3mm 间隙下 7.9mil 间距、
    # 0.25mm 线宽下 0.1mm 走线、0.6/0.3mm via 下
    # 0.4/0.2mm 过孔全假绿。现绑定入判定：间隙
    # 入对阈值取大、线宽/via 入 required 取大
    # （micro via 不受 min_via 约束，同 VQ 分流
    # 口径）；未声明 None 口径不变。畸形/重复/
    # 尺寸类零值/dia<drill 计 board_setup_
    # unknown_count（min_clearance 零合法同 VC）。
    setup_min_clearance: float | None = None
    setup_min_track_width: float | None = None
    setup_min_via_diameter: float | None = None
    setup_min_via_drill: float | None = None
    # setup microvia/铜到板边规则（Round VS，
    # mil）：(min_microvia_diameter ..)
    # (min_microvia_drill ..)
    # (min_copper_edge_clearance ..) 此前不在
    # VR 四规则名单、整段静默忽略——声明
    # 0.5/0.25mm microvia 下 0.3/0.1mm 微孔、
    # 声明 0.5mm 铜边距下焊盘压板边全假绿。
    # 现绑定入判定：microvia 入 micro via
    # required 取大（通孔不受约束，同 VQ
    # 分流反向）；铜边距按 Edge.Cuts 板框段
    # 与铜元素距离判定（POUR 外框意图不判、
    # FILL 实铜照判），零声明合法同
    # min_clearance。板框畸形/声明边距却无
    # 板框段计 board_edge_unknown_count。
    setup_min_microvia_diameter: float | None = None
    setup_min_microvia_drill: float | None = None
    setup_min_copper_edge_clearance: float | None = None
    # setup 孔距/孔铜距规则（Round VT，mil）：
    # (min_hole_to_hole ..) (min_hole_clearance ..)
    # 此前不在 VS 七规则名单整段静默——声明
    # 0.5mm 孔距下孔边距 0.2mm、声明 0.5mm
    # 孔铜距下异网走线贴孔边全假绿。现绑定
    # 入判定：孔边到孔边（pad/via 钻孔）小于
    # 声明报 HOLE_TO_HOLE_VIOLATION；孔边到
    # 异网铜（POUR 外框不判、FILL 照判，同
    # 铜边距口径）小于声明报
    # HOLE_CLEARANCE_VIOLATION。同网铜（孔自
    # 身焊盘环）不判。零声明合法同
    # min_clearance。oval drill 胶囊入孔表
    # （Round VZ，长轴段+短边半径精确距离，
    # 不猜等效圆）。
    setup_min_hole_to_hole: float | None = None
    setup_min_hole_clearance: float | None = None
    # setup 环宽规则（Round VU，mil）：
    # (min_annular_width ..) 此前不在 VT 九规则
    # 名单整段静默——声明 0.15mm 环宽下 via
    # 外径 0.6/钻孔 0.5（环宽 0.05）、焊盘
    # 1.0/钻孔 0.8（环宽 0.1）全假绿。现绑定
    # 入判定：via 环宽=(外径-钻孔)/2、通孔
    # 焊盘环宽=(短边-钻孔)/2（padstack 逐层
    # 取最小短边，保守口径），小于声明报
    # ANNULAR_WIDTH_VIOLATION；NPTH 无铜环、
    # custom 锚点尺寸非铜外廓不判。零声明
    # 合法同 min_clearance。
    setup_min_annular_width: float | None = None
    # setup 阻焊声明（Round VV，mil）：(setup
    # (pad_to_mask_clearance ..)
    # (solder_mask_min_width ..)) 此前不在 VU
    # 十规则名单整段静默——真实 fixture 声明
    # pad_to_mask_clearance 0 亦无从归因，畸
    # 形/重复声明零信号。现同口径绑定解析披
    # 露（pad_to_mask_clearance 负值合法：
    # 阻焊开窗小于焊盘；零合法；solder_mask_
    # min_width 非负零合法），畸形/重复/多余
    # token 逐项计 board_setup_unknown_count
    # 首合法胜。阻焊开窗几何未建模，只解析披
    # 露不判定（同 allow_* 绑定口径），scan
    # 非零动态披露、零声明不虚构键。
    setup_pad_to_mask_clearance: float | None = None
    setup_solder_mask_min_width: float | None = None
    board_setup_unknown_count: int = 0
    # Edge.Cuts 板框段（Round VS，mm）：顶层
    # gr_line/gr_rect/gr_arc/gr_circle/gr_poly
    # 此前整段忽略，板边几何不可见。现逐段
    # 绑定（弧/圆采样同 _arc_sample_points
    # 弦高口径）；gr_curve 贝塞尔不猜、畸形
    # 点逐项计 board_edge_unknown_count 入
    # 披露白名单。非 Edge.Cuts 图形不计数。
    board_edge_segments: tuple[
        tuple[Point, Point], ...] = ()
    board_edge_unknown_count: int = 0
    # 未知根节点披露（Round ABP 残留，
    # ABL-ABO 网页批 Qwen F2）：根级未知
    # 名节点（裸或带载荷）此前整段零信
    # 号，现逐个计 root_unknown_count
    # 披露（不猜语义）；已知根名白名单
    # 内节点口径不变，fp_* 根级错位仍入
    # board_edge_unknown 账不双计。
    root_unknown_count: int = 0
    # 板框完整性披露（Round VU）：Edge.Cuts
    # 段表此前只供铜边距判定，板框缺一边
    # （三边矩形）/段端点悬空整段静默——
    # 铜边距对缺失边无从判定却零信号。现
    # 按端点度数奇偶计数未闭合端点（闭合
    # 环/多环挖孔全偶度为零；单段槽孔两端
    # 亦计，只披露不报 finding 不猜意图）。
    # Edge.Cuts 上 gr_text/fp_text 文字标注
    # 非板框几何此前静默忽略，逐条计
    # board_edge_text_count 披露（标注不入
    # 段表、不参与闭合判定）。
    board_edge_open_endpoint_count: int = 0
    board_edge_text_count: int = 0
    # dimension 标注与板框自交披露（Round
    # VV）：Edge.Cuts 上 dimension 尺寸标注
    # 此前整段静默（嵌套 gr_text 亦不计数），
    # 与板框段混写时完整性无从归因，逐条计
    # board_edge_dimension_count（非
    # Edge.Cuts 标注不计数，不入段表）。板框
    # 段真交叉（bowtie 自交环/双环相交）端
    # 点度数全偶、未闭合计数为零，此前与完
    # 好闭合环不可区分；现逐对计真交叉点
    # board_edge_self_intersection_count（交
    # 点在两段内部才计，端点相接/共线重叠
    # 不计不猜），只披露不报 finding。
    board_edge_dimension_count: int = 0
    board_edge_self_intersection_count: int = 0
    # 板框重复/共线重叠段披露（Round VW）：
    # 整框复制一份时端点全偶、自交为零，与
    # 完好单环不可区分；单边重复/共线部分
    # 重叠只表现为未闭合端点，归因误导（误
    # 读为缺边）。现逐段计完全重复的冗余份
    # 数 board_edge_duplicate_segment_count，
    # 去重后逐对计共线正长度重叠
    # board_edge_collinear_overlap_count（端
    # 点相接/延续不计），只披露不报 finding，
    # 段表与铜边距判定不变。
    board_edge_duplicate_segment_count: int = 0
    board_edge_collinear_overlap_count: int = 0
    # 逐焊盘余量声明计数（Round VW）：绑定成
    # 功的声明焊盘数（含零声明，声明在场即
    # 披露）与畸形/重复/多余 token 逐项计数，
    # 入披露白名单动态入 summary/scan。
    pad_solder_mask_margin_count: int = 0
    pad_solder_paste_margin_count: int = 0
    pad_solder_paste_margin_ratio_count: int = 0
    pad_margin_unknown_count: int = 0
    # footprint 级余量默认声明计数（Round
    # VX）：绑定成功的声明 footprint 数（含
    # 零声明）与畸形/重复/多余 token 逐项
    # 计数，入披露白名单。pad_*_count 口径
    # 为有效值在场焊盘数（逐焊盘声明或继
    # 承 footprint 默认，Round VX 起）。
    footprint_solder_mask_margin_count: int = 0
    footprint_solder_paste_margin_count: int = 0
    footprint_solder_paste_margin_ratio_count: int = 0
    footprint_margin_unknown_count: int = 0
    # 板框段 stroke width 非零计数（Round
    # VX）：Edge.Cuts 图元 (stroke (width
    # W)) / 旧式 (width W) W 非零时切割线
    # 中心与板边口径含糊（KiCad 要求板框宽
    # 度为零），此前整段忽略零信号。现逐图
    # 元计 board_edge_nonzero_stroke_count
    # 披露（段表仍按中心线绑定、判定不变），
    # 畸形/重复 width 逐项计
    # board_edge_unknown_count 首合法胜。
    board_edge_nonzero_stroke_count: int = 0
    # roundrect_rratio 畸形计数（Round VX）：
    # 比值超 [0, 0.5] 此前整焊盘铜静默消失
    # （假绿方向）、重复/多余 token/畸形值
    # 静默首胜或回退默认零信号。现逐项计
    # pad_roundrect_ratio_unknown_count，首
    # 合法胜，无合法声明回退 KiCad 默认
    # 0.25 照常产铜不猜消失。
    pad_roundrect_ratio_unknown_count: int = 0
    # clearance 声明计数（Round VY）：footprint
    # 级默认绑定成功声明数（含零）与畸形/重
    # 复/多余 token 逐项计数；pad_clearance_
    # count 为有效值在场焊盘数——含继承
    # footprint 默认的焊盘（Round VZ，VY 交
    # 叉残留再明示：非逐焊盘声明数，声明数
    # 看 footprint/pad unknown 与 scan 有效值
    # 表），与逐焊盘畸形/重复逐项计数，入披
    # 露白名单动态入 summary/scan。
    footprint_clearance_count: int = 0
    footprint_clearance_unknown_count: int = 0
    pad_clearance_count: int = 0
    pad_clearance_unknown_count: int = 0
    # pad layers 声明畸形计数（Round WC）：
    # (layers ...) 此前只取首节点、token 原样
    # str() 入表——重复节点静默丢弃，空节点
    # 阻断后续合法致整焊盘铜消失，未知层/
    # 非铜-only/空白层名/畸形 token 全静默丢
    # 铜或回退全铜（smd 焊盘消失、thru_hole
    # 扩层判定均无信号）。现首合法节点胜逐
    # 项计数入披露白名单；已知非铜层（F.Paste
    # /F.Mask/*.Mask 等标准名）为 pad 合法声
    # 明不计数，无铜层声明计一不阻断后续合
    # 法，缺节点 thru_hole 旧式不计数、非
    # thru_hole 缺节点计一（铜消失披露）。
    pad_layers_unknown_count: int = 0
    # footprint layer 声明畸形计数（Round
    # WD）：(layer ...) 此前只取首节点原样
    # str() 绑定——重复节点静默丢弃，空首节
    # 点阻断后续合法致 layer 为空，空白
    # " B.Cu " 不判镜像（pad/fp 板框变换错
    # 侧）、未知/非铜层名照绑、数值 token
    # 强转、多余 token 静默、缺节点零信号。
    # 现首合法铜层名胜逐项计数入披露白名
    # 单；畸形/未知/非铜不绑定不阻断后续合
    # 法，空白去空白绑定并计数，缺节点计一。
    footprint_layer_unknown_count: int = 0
    # footprint at 声明畸形计数（Round WE）：
    # (at x y [angle]) 此前只取首节点——重复
    # 节点静默丢弃，畸形首节点阻断后续合法
    # 致原点回退 (0,0)（整封装几何错位假
    # 绿），畸形角度静默回 0，多余 token/
    # 缺节点/缺分量零信号。现首合法坐标胜逐
    # 项计数入披露白名单；畸形坐标不绑定不
    # 阻断后续合法，畸形角度计一角度回 0
    # 坐标照绑，重复节点计一且内部逐项照
    # 核，缺节点计一原点 (0,0) 不猜。
    footprint_at_unknown_count: int = 0
    # footprint 原点回退计数（Round WM，
    # Discovery Qwen3.8-Flash 席 B7）：缺 at
    # 节点或全畸形无合法坐标时原点 (0,0) 是
    # 捏造位置（整封装几何错位），此前只混
    # 在 footprint_at_unknown 逐项计数里无
    # 法分离「偏差披露」与「位置捏造」。现
    # 逐无合法 at 的 footprint 计
    # footprint_at_missing_count 分离披露，
    # 原点回退口径不变。
    footprint_at_missing_count: int = 0
    # pad at 声明畸形计数（Round WF）：
    # (at x y [angle]) 此前只取首节点——重复
    # 节点静默丢弃，畸形首节点阻断后续合法
    # 致整焊盘铜消失（malformed pad 只计一、
    # 位置声明偏差不可归因），畸形角度静默
    # 回 0，多余 token/缺节点/缺分量零信号。
    # 现首合法坐标胜逐项计数入披露白名单；
    # 畸形坐标不绑定不阻断后续合法，畸形角
    # 度计一角度回 0 坐标照绑，重复节点计
    # 一且内部逐项照核，缺节点计一且无合法
    # 坐标时整焊盘仍按 malformed 丢弃不猜。
    pad_at_unknown_count: int = 0
    # pad size 声明畸形计数（Round WG）：
    # (size w h) 此前只取首节点——重复节点静
    # 默丢弃，畸形首节点阻断后续合法致整焊
    # 盘铜消失（malformed pad 只计一、尺寸声
    # 明偏差不可归因），多余 token/缺节点/缺
    # 分量/负值零信号。现首合法双分量胜逐项
    # 计数入披露白名单；畸形分量不绑定不阻
    # 断后续合法，重复节点计一且内部逐项照
    # 核，缺节点计一且无合法尺寸时整焊盘仍
    # 按 malformed 丢弃不猜（零尺寸同既有
    # _size_mm 非负口径合法绑定）。
    pad_size_unknown_count: int = 0
    # pad net 声明畸形计数（Round WH）：
    # (net id "name") 此前只取首节点——重复
    # 节点静默丢弃，畸形首节点阻断后续合法
    # 致焊盘网名成 None（异网短路/间距判定
    # 按无网铜处理假绿），畸形 id（非数/小
    # 数截断/负值）静默绑定或消失，未知 id
    # 绑幻影网/无名成 None 全零信号。现首合
    # 法 id 胜逐项计数入披露白名单；畸形 id
    # 不绑定不阻断后续合法，重复节点计一且
    # 内部照核，未知 id 计一（内联名照绑保
    # 守入判定），缺节点为未连接焊盘合法形
    # 态不计数（同 net 0 空名口径）；多余
    # token/内联名冲突/空白形态已计 netclass
    # unknown 同账不叠加。
    pad_net_unknown_count: int = 0
    # 无铜焊盘丢弃计数（Round WM，Discovery
    # Qwen3.8-Flash 席 B6）：layers 只声明非
    # 铜/未知层或 smd 缺 layers 时 layer_ids
    # 为空整焊盘丢弃，此前无专用计数（只有
    # pad_layers_unknown 逐项偏差，丢弃本身
    # 不可归因）。现逐丢弃焊盘计
    # pad_no_copper_count 披露，丢弃口径不
    # 变（无铜层不猜铜）。
    pad_no_copper_count: int = 0
    # 板框段 fill 非 none 计数（Round VY）：
    # Edge.Cuts 图元 (fill solid) 时切割轮廓
    # 与填充面口径含糊（KiCad 板框应为
    # fill none），此前整段忽略零信号。现逐
    # 图元计 board_edge_non_none_fill_count
    # 披露（段表仍按轮廓绑定、判定不变），
    # 畸形/重复 fill 逐项计
    # board_edge_unknown_count 首合法胜。
    board_edge_non_none_fill_count: int = 0
    # trapezoid rect_delta 畸形计数（Round
    # VY）：缺分量/非数/多余 token/重复声明
    # 此前静默回退矩形或首胜零信号（外扩舌
    # 形铜消失/幻影角铜无从归因），|dx| 超
    # 焊盘宽或 |dy| 超高时四边形自交亦静默。
    # 现逐项计 pad_rect_delta_unknown_count，
    # 首合法胜；超范围数值照常绑定产铜（铜
    # 包络不猜消失），拆独立计数键
    # pad_rect_delta_out_of_range_count 披露
    # （Round VZ，VY 交叉残留：与畸形 unknown
    # 分账，绑定成功不算 unknown），无合法
    # 声明回退矩形。
    pad_rect_delta_unknown_count: int = 0
    pad_rect_delta_out_of_range_count: int = 0
    # pad drill 声明计数（Round VZ）：oval 长
    # 圆孔绑定成功焊盘数，与 drill 畸形/重复/
    # 多余 token/未知形态逐项计数，入披露白
    # 名单动态入 summary/scan。圆孔 drill 此
    # 前畸形/重复/offset 全静默同账。
    pad_oval_drill_count: int = 0
    pad_drill_unknown_count: int = 0
    # pad 未知子节点计数（Round WP）：layers/
    # net/at/size/drill 等仲裁只核已知节点，
    # 未知附属子节点、裸标量、空节点与
    # uuid/locked/tstamp 值槽畸形此前整段静
    # 默（WN/WO 只扩 segment/arc/via）。现逐
    # 项计 pad_unknown_count 入披露白名单，
    # 已知节点重复/畸形已在各自仲裁账计不叠
    # 加，绑定口径不变；仲裁先于整焊盘丢弃，
    # 丢弃时偏差仍有信号。
    pad_unknown_count: int = 0
    # footprint 未知子节点计数（Round WQ）：
    # at/layer/property/attr/pad/margins/
    # clearance 等仲裁只核已知节点，未知附
    # 属子节点、裸标量、空节点与 uuid/
    # locked/tstamp 值槽畸形此前整段静默
    # （WN/WO/WP 只扩 segment/arc/via/
    # pad）。现逐项计 footprint_unknown_
    # count 入披露白名单，已知节点重复/畸
    # 形已在各自仲裁账计不叠加，绑定口径
    # 不变。
    footprint_unknown_count: int = 0
    # attr 安装类型与 pad type 不一致计数（Round
    # VR）：声明 smd 含 thru_hole 电镀焊盘、或
    # 声明 through_hole 只有 smd/connect 焊盘无
    # 通孔者逐 footprint 计一，只披露不报
    # finding（混合封装/NPTH 定位孔合法不计）。
    footprint_mount_type_mismatch_count: int = 0
    # 未知 pad type token 计数（Round VR）：类型
    # 不在 smd/thru_hole/connect/np_thru_hole 内
    # 此前静默按几何入判定，逐焊盘计数披露。
    footprint_unknown_pad_type_count: int = 0
    # 非法 UTF-8 解码替换计数（Round AAB 残留，
    # Discovery XN-XO Qwen/DeepSeek 席同指）：
    # 读取器 errors=replace 把非法字节/CESU-8
    # 代理字节静默替换为 U+FFFD（类别 So 不入
    # 路径账），路径声明静默变异零计数。现逐
    # 替换计本账入披露白名单，字面 U+FFFD 合法
    # 不计（原始字节 EF BF BD 区分），判定口径
    # 不变。Cs 孤代理经 UTF-8 解码不可达、只以
    # CESU-8 字节形态入本账。
    decode_replacement_count: int = 0
    version: str = ""
    generator: str = ""

    # `segments` 是界面习惯叫法；Trace 是本模块的内部命名，避免与
    # check3.Segment 混淆。
    @property
    def segments(self) -> tuple[Trace, ...]:
        return self.traces

    @property
    def copper_layer_ids(self) -> tuple[int, ...]:
        return tuple(layer.id for layer in self.layers if layer.is_copper)

    @property
    def copper_layer_names(self) -> tuple[str, ...]:
        return tuple(layer.name for layer in self.layers if layer.is_copper)

    def nets_used(self) -> tuple[str, ...]:
        return tuple(sorted({t.net for t in self.traces if t.net}
                             | {p.net for p in self.pads if p.net}))

    def to_check3_elements(self, track_width: str = CENTRELINE_TRACKS) -> list:
        """把板子转成 check3 的几何元素列表。

        ``track_width="centerline"``（默认）：走线为 ``Segment``，与
        check3 对 .epcb2 走线的既有建模一致，判定的是中心线间距；
        ``track_width="copper"``（别名 ``"envelope"``）：走线为
        ``Polygon``，四角外扩半宽，判定的是铜包络的实际重叠。
        两种口径都只使用 check3 的 ``scan_elements``，不另写一套短路规则。
        """
        if track_width not in (CENTRELINE_TRACKS, COPPER_TRACKS, "envelope"):
            raise ValueError(
                "track_width 必须是 'centerline' 或 'copper'/'envelope'")
        from .check3 import Circle as Check3Circle
        from .check3 import Polygon as Check3Polygon
        from .check3 import Segment as Check3Segment

        elements = []

        def transform(pad, point):
            x, y = point
            if pad.footprint_mirrored:
                y = -y
            angle = pad.pad_angle + pad.footprint_angle
            if abs(angle) > 1e-12:
                rad = math.radians(angle)
                cos_r, sin_r = math.cos(rad), math.sin(rad)
                x, y = (x * cos_r - y * sin_r,
                        x * sin_r + y * cos_r)
            return (pad.at.x * MIL_PER_MM + x * MIL_PER_MM,
                    pad.at.y * MIL_PER_MM + y * MIL_PER_MM)

        def add_polygon(pad, points, primitive, layer_ids=None):
            if len(points) < 3 or not all(
                    math.isfinite(axis)
                    for point in points for axis in point):
                return
            ids = tuple(layer_ids or pad.copper_layer_ids)
            elements.append(Check3Polygon(
                pad.net,
                tuple(transform(pad, point) for point in points),
                ids[0], primitive, "PAD", ids))

        def add_circle(pad, center, radius, primitive,
                       layer_ids=None, hole_radius=0.0):
            if radius > 0 and math.isfinite(radius):
                ids = tuple(layer_ids or pad.copper_layer_ids)
                elements.append(Check3Circle(
                    pad.net, transform(pad, center),
                    radius * MIL_PER_MM,
                    ids[0], primitive, "PAD", ids,
                    hole_radius=max(
                        0.0, hole_radius) * MIL_PER_MM))

        def line_rectangle(start, end, width):
            half = width / 2.0
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = math.hypot(dx, dy)
            if length == 0:
                return [(start[0] - half, start[1] - half),
                        (start[0] + half, start[1] - half),
                        (start[0] + half, start[1] + half),
                        (start[0] - half, start[1] + half)]
            nx, ny = -dy / length * half, dx / length * half
            return [(start[0] + nx, start[1] + ny),
                    (end[0] + nx, end[1] + ny),
                    (end[0] - nx, end[1] - ny),
                    (start[0] - nx, start[1] - ny)]

        layer_id_by_name_emit = {
            layer.name: layer.id for layer in self.layers
            if layer.is_copper}

        for pad in self.pads:
            # net=None 下游口径明示（Round WM
            # B10）：未连接焊盘（缺 net 节点或
            # net 0 空名）铜不入 check3 元素，
            # 与异网走线重叠亦不报 finding——
            # 无网铜无异网归属可判，判定口径
            # 不变，pin 锁定（见 WM 测试）。
            if not pad.connected or not pad.copper_layer_ids:
                continue
            primitive = f"pad:{pad.footprint or ''}:{pad.id}"

            def emit(shape, width_mm, height_mm, layer_ids,
                     pad=pad, primitive=primitive):
                if not all(math.isfinite(value) and value >= 0
                           for value in (width_mm, height_mm)):
                    return
                if shape != "custom" and (
                        width_mm == 0 or height_mm == 0):
                    return
                # custom 锚点零尺寸（Round VH）：锚点
                # 只是 custom 焊盘的参考形状，铜由
                # 图元定义；此前 size 任一维为 0 整
                # pad 图元全丢、异网舌尖落图元铜
                # 假绿。现零锚点只跳锚点本身（下方
                # rect/circle 退化不产铜），图元照
                # 常入判定。
                half_w, half_h = width_mm / 2.0, height_mm / 2.0
                primitive = f"pad:{pad.footprint or ''}:{pad.id}"
                rect = [(-half_w, -half_h), (half_w, -half_h),
                        (half_w, half_h), (-half_w, half_h)]
                if shape == "rect":
                    add_polygon(pad, rect, primitive, layer_ids)
                elif shape == "circle":
                    add_circle(pad, (0.0, 0.0),
                               min(half_w, half_h), primitive, layer_ids)
                elif shape == "oval":
                    if abs(width_mm - height_mm) <= 1e-9:
                        add_circle(pad, (0.0, 0.0), half_w, primitive, layer_ids)
                    else:
                        add_polygon(
                            pad,
                            oval_stadium_points(
                                width_mm, height_mm),
                            primitive, layer_ids)
                elif shape == "roundrect":
                    ratio = 0.25 if pad.roundrect_ratio is None \
                        else pad.roundrect_ratio
                    if math.isfinite(ratio) and 0 <= ratio <= 0.5:
                        radius = min(width_mm, height_mm) * ratio
                        if radius == 0:
                            add_polygon(pad, rect, primitive, layer_ids)
                        else:
                            # 角弧采样步数按弦高上限自适
                            # 应（Round UQ）：此前每角固
                            # 定 5 点（22.5° 步），弦切
                            # 内缩 radius*(1-cos11.25°)
                            # ——半径 25mil 时约 0.48mil，
                            # 环形圆舌形 gap 对密集采样
                            # 偏大同量级，间距阈值附近
                            # 可假绿。同椭圆/ARC 口径弦
                            # 高 ≤0.02mil、每角封顶
                            # 2048 步；小半径维持 4 步。
                            radius_mil = radius * MIL_PER_MM
                            corner_steps = 4
                            if radius_mil > 0.02:
                                seg_rad = 2.0 * math.acos(
                                    max(-1.0, 1.0
                                        - 0.02 / radius_mil))
                                if seg_rad > 0.0:
                                    corner_steps = max(
                                        corner_steps, int(
                                            math.ceil(
                                                (math.pi / 2.0)
                                                / seg_rad)))
                            corner_steps = min(
                                corner_steps, 2048)
                            points = []
                            for cx, cy, start in (
                                    (half_w - radius, -half_h + radius,
                                     -math.pi / 2),
                                    (half_w - radius, half_h - radius, 0),
                                    (-half_w + radius, half_h - radius,
                                     math.pi / 2),
                                    (-half_w + radius, -half_h + radius,
                                     math.pi)):
                                for i in range(
                                        corner_steps + 1):
                                    angle = start + i * (
                                        math.pi / 2.0
                                        / corner_steps)
                                    points.append((
                                        cx + radius * math.cos(angle),
                                        cy + radius * math.sin(angle)))
                            add_polygon(pad, points, primitive, layer_ids)
                elif shape == "trapezoid":
                    dx, dy = pad.rect_delta or (0.0, 0.0)
                    if all(math.isfinite(value) for value in (dx, dy)):
                        # rect_delta 口径（Round TO）：dx 使
                        # 上边内收/下边外扩各 dx/2，dy 使
                        # 右边内收/左边外扩各 dy/2；镜像与
                        # 旋转在 transform 统一施加。
                        add_polygon(pad, [
                            (-half_w - dx / 2, -half_h - dy / 2),
                            (half_w + dx / 2, -half_h + dy / 2),
                            (half_w - dx / 2, half_h - dy / 2),
                            (-half_w + dx / 2, half_h + dy / 2),
                        ], primitive, layer_ids)
                elif shape == "custom":
                    if pad.custom_anchor == "circle":
                        # circle 零锚点显式守卫（Round
                        # VI，VH 交叉残留）：任一维为
                        # 0 时锚点不产铜（此前靠 add_
                        # circle 半径>0 隐式跳过），图
                        # 元照常入判定，同 rect 口径。
                        if half_w > 0 and half_h > 0:
                            add_circle(
                                pad, (0.0, 0.0),
                                min(half_w, half_h),
                                primitive, layer_ids)
                    elif pad.custom_anchor == "oval":
                        # anchor oval（Round VN）：此前
                        # (anchor oval) 计 unknown 并回
                        # 退 rect，锚点四角幻影铜使舌
                        # 尖 gap 低估（假 HARD 方向）。
                        # 现按 oval 胶囊构造（同 shape
                        # oval 采样口径）；任一维为 0
                        # 锚点不产铜、图元照常，同
                        # rect/circle 零锚点口径；等宽
                        # 高退化为圆。
                        if half_w > 0 and half_h > 0:
                            if abs(width_mm
                                   - height_mm) <= 1e-9:
                                add_circle(
                                    pad, (0.0, 0.0), half_w,
                                    primitive, layer_ids)
                            else:
                                add_polygon(
                                    pad,
                                    oval_stadium_points(
                                        width_mm, height_mm),
                                    primitive, layer_ids)
                    elif half_w > 0 and half_h > 0:
                        add_polygon(pad, rect, primitive, layer_ids)
                    for item in pad.custom_primitives:
                        pts = [(point.x, point.y)
                               for point in item.points]
                        if item.kind == "gr_line" and len(pts) == 2 \
                                and item.width_mm > 0:
                            add_polygon(pad, line_rectangle(
                                pts[0], pts[1], item.width_mm),
                                primitive, layer_ids)
                            # 圆端帽（Round UT）：矩形为
                            # 平头帽，KiCad 描边端点为
                            # 半宽圆盘——舌尖指向环形
                            # 圆时 gap 偏大至半宽量级、
                            # 阈值附近可假绿。两端补圆
                            # 盘（精确圆元素，无采样）。
                            for cap in pts:
                                add_circle(
                                    pad, cap,
                                    item.width_mm / 2.0,
                                    primitive, layer_ids)
                        elif item.kind == "gr_rect" and len(pts) == 2:
                            grow = item.width_mm / 2.0
                            x1, x2 = sorted((pts[0][0], pts[1][0]))
                            y1, y2 = sorted((pts[0][1], pts[1][1]))
                            if not item.fill:
                                # (fill none) 只描边（Round
                                # UX）：同 UW gr_poly 口径，
                                # 此前整矩形实心入判定、
                                # 内腔幻影铜假 HARD（舌形
                                # 元素落腔内/环形圆舌尖伸
                                # 入腔内归因误导）。现四边
                                # 矩形+四角圆盘（圆 join），
                                # 退化线/点矩形同成胶囊/
                                # 圆盘；零宽无描边无填充
                                # 不产铜。fill solid 口径
                                # 不变。
                                if item.width_mm > 0:
                                    corners = [
                                        (x1, y1), (x2, y1),
                                        (x2, y2), (x1, y2)]
                                    for i in range(4):
                                        start = corners[i]
                                        end = corners[
                                            (i + 1) % 4]
                                        if start != end:
                                            add_polygon(
                                                pad,
                                                line_rectangle(
                                                    start, end,
                                                    item.width_mm),
                                                primitive,
                                                layer_ids)
                                        add_circle(
                                            pad, start, grow,
                                            primitive,
                                            layer_ids)
                            elif grow <= 0:
                                add_polygon(pad, [
                                    (x1, y1), (x2, y1),
                                    (x2, y2), (x1, y2)],
                                    primitive, layer_ids)
                            else:
                                # 圆角外框（Round UU）：描边
                                # 半宽外扩此前方角，角点距
                                # 真铜圆 join 达 grow·(√2−1)
                                # ——舌尖角对环形圆 gap 低估
                                # 同量级、margin 归因误导
                                # （假 HARD 方向）。现外框
                                # 四角按半径 grow 圆弧采样
                                # （弦高 ≤0.02mil、每角封顶
                                # 2048 步，同 roundrect 口
                                # 径）；退化线/点矩形同成胶
                                # 囊/圆盘。filled/unfilled
                                # 不区分的保守包络口径不变。
                                grow_mil = grow * MIL_PER_MM
                                corner_steps = 4
                                if grow_mil > 0.02:
                                    seg_rad = 2.0 * math.acos(
                                        max(-1.0, 1.0
                                            - 0.02 / grow_mil))
                                    if seg_rad > 0.0:
                                        corner_steps = max(
                                            corner_steps, int(
                                                math.ceil(
                                                    (math.pi / 2.0)
                                                    / seg_rad)))
                                corner_steps = min(
                                    corner_steps, 2048)
                                points = []
                                for cx, cy, start in (
                                        (x2, y1, -math.pi / 2),
                                        (x2, y2, 0.0),
                                        (x1, y2, math.pi / 2),
                                        (x1, y1, math.pi)):
                                    for i in range(
                                            corner_steps + 1):
                                        angle = start + i * (
                                            math.pi / 2.0
                                            / corner_steps)
                                        points.append((
                                            cx + grow
                                            * math.cos(angle),
                                            cy + grow
                                            * math.sin(angle)))
                                add_polygon(
                                    pad, points, primitive,
                                    layer_ids)
                        elif item.kind == "gr_circle" \
                                and item.center is not None:
                            # (fill none) 只描边（Round
                            # UX）：同 UW gr_poly 口径，
                            # 此前整圆盘实心入判定、环
                            # 内腔幻影铜假 HARD。现环形
                            # 圆元素（外半径+半宽、洞半
                            # 径 max(0, 半径-半宽)，check3
                            # hole_radius 精确判定无采
                            # 样）；描边吞没圆心时洞为
                            # 零退回实心盘，零宽 fill
                            # none 无铜不产元素。fill
                            # solid 口径不变。
                            if item.fill:
                                add_circle(
                                    pad,
                                    (item.center.x,
                                     item.center.y),
                                    item.radius_mm
                                    + item.width_mm / 2.0,
                                    primitive, layer_ids)
                            elif item.width_mm > 0:
                                add_circle(
                                    pad,
                                    (item.center.x,
                                     item.center.y),
                                    item.radius_mm
                                    + item.width_mm / 2.0,
                                    primitive, layer_ids,
                                    hole_radius=max(
                                        0.0,
                                        item.radius_mm
                                        - item.width_mm
                                        / 2.0))
                        elif item.kind == "gr_poly" and len(pts) == 1 \
                                and item.width_mm > 0:
                            # 单点描边圆盘（Round UW）。
                            add_circle(
                                pad, pts[0],
                                item.width_mm / 2.0,
                                primitive, layer_ids)
                        elif item.kind == "gr_poly" and len(pts) >= 2:
                            # (fill none) 只描边（Round UW）：
                            # 此前整多边形实心入判定，内
                            # 腔幻影铜假 HARD；2 点退化按
                            # 线段描边（边矩形+端帽），不
                            # 闭合回程重复计铜。
                            if len(pts) >= 3 and item.fill:
                                add_polygon(
                                    pad, pts, primitive, layer_ids)
                            if item.width_mm > 0:
                                edge_count = len(pts) \
                                    if len(pts) >= 3 else 1
                                for i in range(edge_count):
                                    start = pts[i]
                                    add_polygon(pad, line_rectangle(
                                        start, pts[(i + 1) % len(pts)],
                                        item.width_mm), primitive, layer_ids)
                                    # 圆拐角（Round UT）：边矩
                                    # 形平头拼接在凸顶点外侧
                                    # 留缺口，描边圆 join 为
                                    # 半宽圆盘——舌尖顶点 gap
                                    # 偏大可假绿。逐顶点补圆
                                    # 盘，同 gr_line 端帽口径。
                                    add_circle(
                                        pad, start,
                                        item.width_mm / 2.0,
                                        primitive, layer_ids)
                                if len(pts) == 2:
                                    add_circle(
                                        pad, pts[1],
                                        item.width_mm / 2.0,
                                        primitive, layer_ids)
                        elif item.kind == "gr_arc" and len(pts) == 3 \
                                and (item.width_mm > 0
                                     or item.fill):
                            start, mid, end = pts
                            # 圆端帽（Round UV）：弧段矩形
                            # 平头帽，KiCad 描边端点为半
                            # 宽圆盘——舌尖沿切向指向环
                            # 形圆时 gap 偏大至半宽量级
                            # （合成：真 8mil 判 12.99），
                            # 同 gr_line 端帽口径两端补
                            # 精确圆盘。共线退化此前整弧
                            # 无元素、铜皮静默消失，现按
                            # 直段矩形+端帽判。
                            d = 2 * (start[0] * (mid[1] - end[1])
                                     + mid[0] * (end[1] - start[1])
                                     + end[0] * (start[1] - mid[1]))
                            if abs(d) > 1e-12:
                                if item.width_mm > 0:
                                    for cap in (start, end):
                                        add_circle(
                                            pad, cap,
                                            item.width_mm / 2.0,
                                            primitive, layer_ids)
                                ux = ((start[0] ** 2 + start[1] ** 2)
                                      * (mid[1] - end[1])
                                      + (mid[0] ** 2 + mid[1] ** 2)
                                      * (end[1] - start[1])
                                      + (end[0] ** 2 + end[1] ** 2)
                                      * (start[1] - mid[1])) / d
                                uy = ((start[0] ** 2 + start[1] ** 2)
                                      * (end[0] - mid[0])
                                      + (mid[0] ** 2 + mid[1] ** 2)
                                      * (start[0] - end[0])
                                      + (end[0] ** 2 + end[1] ** 2)
                                      * (mid[0] - start[0])) / d
                                angles = [
                                    math.atan2(point[1] - uy,
                                               point[0] - ux)
                                    for point in pts]
                                sweep = angles[2] - angles[0]
                                mid_sweep = angles[1] - angles[0]
                                while sweep <= -math.pi:
                                    sweep += 2 * math.pi
                                while sweep > math.pi:
                                    sweep -= 2 * math.pi
                                while mid_sweep <= -math.pi:
                                    mid_sweep += 2 * math.pi
                                while mid_sweep > math.pi:
                                    mid_sweep -= 2 * math.pi
                                # mid 须落在弧上（Round
                                # VG）：此前只处理 sweep
                                # 与 mid_sweep 异号，mid
                                # 超出 sweep 同号（如
                                # start 0/mid 180/end 90，
                                # 真弧为反向 270 大弧）
                                # 时按小弧采样，扇区/描
                                # 边整象限错位、舌尖落
                                # 真扇区判正间隙假绿且
                                # 小弧区幻影铜。现异号或
                                # |mid|>|sweep| 均绕反向
                                # 大弧。
                                if sweep and mid_sweep and (
                                        (sweep > 0)
                                        != (mid_sweep > 0)
                                        or abs(mid_sweep)
                                        > abs(sweep)):
                                    sweep += 2 * math.pi \
                                        if sweep < 0 else -2 * math.pi
                                radius = math.hypot(
                                    start[0] - ux, start[1] - uy)
                                # 弧采样步数按弦高上限自
                                # 适应（Round US）：此前固
                                # 定 16 步，半径 25mil 半
                                # 圆弦切内缩约 0.12mil、整
                                # 圆约 0.48mil，环形圆舌
                                # 形 gap 偏大同量级、阈值
                                # 附近可假绿。同 oval/
                                # roundrect 口径弦高
                                # ≤0.02mil、封顶 8192 步；
                                # 小半径维持 16 步。
                                # 弦高按外半径计（Round
                                # UV）：矩形外边半径为
                                # radius+半宽，只按中心线
                                # 半径算步数时外边弦切内
                                # 缩按比例放大、宽描边小
                                # 半径时超 0.02mil 上限。
                                radius_mil = (
                                    radius + item.width_mm / 2.0) \
                                    * MIL_PER_MM
                                arc_steps = 16
                                if radius_mil > 0.02:
                                    seg_rad = 2.0 * math.acos(
                                        max(-1.0, 1.0
                                            - 0.02 / radius_mil))
                                    if seg_rad > 0.0:
                                        arc_steps = max(
                                            arc_steps, int(
                                                math.ceil(
                                                    abs(sweep)
                                                    / seg_rad)))
                                arc_steps = min(arc_steps, 8192)
                                samples = [(
                                    ux + radius * math.cos(
                                        angles[0]
                                        + sweep * i / arc_steps),
                                    uy + radius * math.sin(
                                        angles[0]
                                        + sweep * i / arc_steps))
                                    for i in range(arc_steps + 1)]
                                if item.width_mm > 0:
                                    for first, second in zip(
                                            samples, samples[1:]):
                                        add_polygon(
                                            pad, line_rectangle(
                                                first, second,
                                                item.width_mm),
                                            primitive, layer_ids)
                                if item.fill:
                                    # 扇区填充（Round UZ）：
                                    # gr_arc (fill solid)
                                    # 此前只描边、扇区内腔
                                    # 幻影空洞——环形圆舌
                                    # 尖伸入扇区判正间隙假
                                    # 绿。现圆心+外半径
                                    # （半径+半宽，同描边
                                    # 外包络）采样扇区多边
                                    # 形入判定；整圆走下方精
                                    # 确圆/环分支（VM）。fill
                                    # none 只描边不变，未知
                                    # fill 保守扇区（解析期
                                    # 已计数）。
                                    outer = radius \
                                        + item.width_mm / 2.0
                                    sector = [(
                                        ux + outer * math.cos(
                                            angles[0]
                                            + sweep * i
                                            / arc_steps),
                                        uy + outer * math.sin(
                                            angles[0]
                                            + sweep * i
                                            / arc_steps))
                                        for i in range(
                                            arc_steps + 1)]
                                    if abs(sweep) < \
                                            2 * math.pi - 1e-9:
                                        sector = [(ux, uy)] \
                                            + sector
                                    add_polygon(
                                        pad, sector, primitive,
                                        layer_ids)
                            elif start == end and mid != start:
                                # 整圆扇区（Round VL/VM）：
                                # start==end 且 mid 相异
                                # 三点行列式为零落共线分
                                # 支，fill solid 整圆盘/
                                # 描边圆环静默消失只剩锚
                                # 点。口径明示（VM，VL 交
                                # 叉残留）：gr_arc 无独立
                                # 圆心声明，start-mid 即
                                # 直径、mid 按构造对径，
                                # 任意方向/偏心 mid 均定
                                # 义同一整圆，不存在"非对
                                # 径 mid"可判畸形；mid 与
                                # start 重合才退化（解析
                                # 期计 malformed 丢弃）。
                                # VM 改精确圆/环元素（同
                                # gr_circle）：fill solid
                                # 圆盘半径+半宽、fill none
                                # 环带外半径+半宽/内半径
                                # -半宽，消除 VL 采样多边
                                # 形/矩形串弦切误差（对侧
                                # 舌尖 gap 偏大至 0.02mil）
                                # 与数十元素膨胀；anchor
                                # circle 舌形 gap 精确。
                                ux = (start[0] + mid[0]) / 2.0
                                uy = (start[1] + mid[1]) / 2.0
                                radius = math.hypot(
                                    start[0] - ux,
                                    start[1] - uy)
                                if item.fill:
                                    add_circle(
                                        pad, (ux, uy),
                                        radius
                                        + item.width_mm / 2.0,
                                        primitive, layer_ids)
                                elif item.width_mm > 0:
                                    add_circle(
                                        pad, (ux, uy),
                                        radius
                                        + item.width_mm / 2.0,
                                        primitive, layer_ids,
                                        hole_radius=max(
                                            0.0, radius
                                            - item.width_mm
                                            / 2.0))
                            else:
                                # 共线极值端点（Round UW，
                                # UV 交叉残留）：mid 落
                                # start-end 段外时此前矩
                                # 形/端帽只到 end，极值段
                                # 铜静默缺失。现取三点最
                                # 远对为段端点。
                                extreme = max(
                                    ((start, mid), (start, end),
                                     (mid, end)),
                                    key=lambda pair: (
                                        pair[0][0] - pair[1][0]) ** 2
                                    + (pair[0][1]
                                       - pair[1][1]) ** 2)
                                if item.width_mm > 0:
                                    for cap in extreme:
                                        add_circle(
                                            pad, cap,
                                            item.width_mm / 2.0,
                                            primitive, layer_ids)
                                    add_polygon(
                                        pad, line_rectangle(
                                            extreme[0], extreme[1],
                                            item.width_mm),
                                        primitive, layer_ids)
            if pad.padstack_layers:
                covered = set()
                # "*.Cu" 通配展开（Round TT，TR 交叉
                # 残留）：此前通配名查无层 id 整条不
                # 生效、回退基础大尺寸假报 SHORT。显
                # 式列明层优先，通配补余下焊盘铜层。
                for layer_name, layer_shape, layer_size \
                        in pad.padstack_layers:
                    if layer_name == "*.Cu":
                        continue
                    layer_id = layer_id_by_name_emit.get(
                        layer_name)
                    if layer_id is None or \
                            layer_id not in pad.copper_layer_ids:
                        continue
                    covered.add(layer_id)
                    emit(layer_shape.lower(), layer_size[0],
                         layer_size[1], (layer_id,))
                for layer_name, layer_shape, layer_size \
                        in pad.padstack_layers:
                    if layer_name != "*.Cu":
                        continue
                    for layer_id in pad.copper_layer_ids:
                        if layer_id in covered:
                            continue
                        covered.add(layer_id)
                        emit(layer_shape.lower(), layer_size[0],
                             layer_size[1], (layer_id,))
                remaining = tuple(
                    layer_id for layer_id in pad.copper_layer_ids
                    if layer_id not in covered)
                if remaining:
                    emit(pad.shape.lower(), pad.size[0],
                         pad.size[1], remaining)
            else:
                emit(pad.shape.lower(), pad.size[0],
                     pad.size[1], tuple(pad.copper_layer_ids))
        for via in self.vias:
            if (not via.net or via.diameter_mm <= 0.0
                    or not via.copper_layer_ids):
                continue
            radius = via.diameter_mm / 2.0 * MIL_PER_MM
            if radius <= 0.0:
                continue
            center = (via.center.x * MIL_PER_MM, via.center.y * MIL_PER_MM)
            primitive = f"via:{via.center.x:g}:{via.center.y:g}:{via.net_number}"
            elements.append(Check3Circle(
                via.net, center, radius, via.copper_layer_ids[0], primitive,
                "VIA", tuple(via.copper_layer_ids)))

        # zone 铜皮（Round TP）：filled_polygon 是编辑器
        # 已填充的实际铜皮（已避让异网），按 FILL 进判定，
        # 异网重叠是真短路不降级；无填充结果时外框只是
        # 铺铜意图，按 POUR 口径（完整包络+keepout 余量
        # 降 WARN）。(fill no)/keepout 区不产铜元素。
        layer_id_by_name = {layer.name: layer.id
                            for layer in self.layers
                            if layer.is_copper}
        stale_zone_fill_count = 0
        zone_fill_area_mismatch_count = 0
        zone_fill_island_overlap_count = 0
        zone_fill_self_intersecting_count = 0
        # 逐 zone 标记（Round UU，见字段注释）。
        stale_flags = [False] * len(self.zones)
        area_flags = [False] * len(self.zones)
        overlap_flags = [False] * len(self.zones)
        selfx_flags = [False] * len(self.zones)
        for zone_index, zone in enumerate(self.zones):
            if zone.keepout or not zone.fill or not zone.net:
                if zone.filled:
                    stale_zone_fill_count += 1
                    stale_flags[zone_index] = True
                continue
            # "*.Cu" 通配展开全部铜层（Round TQ，TP
            # 交叉残留）：此前通配名查无层 id 整区丢弃。
            def expand(names):
                out = []
                for name in names:
                    if name == "*.Cu":
                        out.extend(layer_id_by_name)
                    else:
                        out.append(name)
                return out

            ring_group_ids: list[int] = []
            if zone.filled:
                # filled keyhole 多环（Round TU）：单环
                # 重复点切分子环后按包含深度分类，
                # 奇数深度为洞环进 Polygon.holes，
                # 桥段不再成幻影铜边；重复子环先去
                # 重（与 check3 重复环口径一致，防深
                # 度互判整铜消失）。多 filled_polygon
                # 岛各自独立，口径不变。
                from .check3 import _ring_contains_all
                # 陈旧 filled 判定（Round TV，见字段
                # 注释）：层不一致/点落外框外/层未知
                # 任一成立逐 zone 计一，判定口径不变。
                zone_layer_names = set(expand(
                    zone.layer_names))
                outline_xy = tuple(
                    (point.x, point.y)
                    for point in zone.outline)
                if any(
                        layer_name != "*.Cu" and (
                            layer_name not in layer_id_by_name
                            or (zone_layer_names
                                and layer_name
                                not in zone_layer_names))
                        for layer_name, _ring in zone.filled
                ) or (len(outline_xy) >= 3 and any(
                        not _ring_contains_all(
                            tuple((point.x, point.y)
                                  for point in ring),
                            outline_xy)
                        for _layer_name, ring
                        in zone.filled)):
                    stale_zone_fill_count += 1
                    stale_flags[zone_index] = True
                rings = []
                for layer_name, ring in zone.filled:
                    loops = _split_keyhole_ring(ring)
                    def canonical(loop):
                        pts = tuple((p.x, p.y) for p in loop)
                        return min(
                            tuple(seq[k:] + seq[:k])
                            for seq in (pts, pts[::-1])
                            for k in range(len(seq)))

                    unique: list[tuple[Point, ...]] = []
                    for loop in loops:
                        if all(canonical(loop) != canonical(other)
                               for other in unique):
                            unique.append(loop)
                    unique_xy = [
                        tuple((p.x, p.y) for p in loop)
                        for loop in unique]
                    depths = [
                        sum(1 for other_index, other
                            in enumerate(unique_xy)
                            if other_index != index
                            and _ring_contains_all(
                                unique_xy[index], other))
                        for index in range(len(unique))]
                    # 洞环只挂最近偶深度祖先（Round
                    # TV，TU 交叉残留，与 check3 同
                    # 口径）：四层嵌套岛洞不双挂外环
                    # 与岛环，防岛洞假 SHORT/重复
                    # HARD；同深度多父取面积最小者。
                    def loop_area(index: int) -> float:
                        pts = unique_xy[index]
                        return abs(sum(
                            pts[i][0]
                            * pts[(i + 1) % len(pts)][1]
                            - pts[(i + 1) % len(pts)][0]
                            * pts[i][1]
                            for i in range(len(pts)))) / 2.0

                    holes_by_parent: dict[int, list[int]] = {}
                    for hole_index in range(len(unique)):
                        if not depths[hole_index] % 2:
                            continue
                        parents = [
                            index
                            for index in range(len(unique))
                            if not depths[index] % 2
                            and _ring_contains_all(
                                unique_xy[hole_index],
                                unique_xy[index])]
                        if not parents:
                            continue
                        parent = min(
                            parents,
                            key=lambda index: (
                                -depths[index],
                                loop_area(index)))
                        holes_by_parent.setdefault(
                            parent, []).append(hole_index)
                    for index, loop in enumerate(unique):
                        if depths[index] % 2:
                            continue
                        holes = tuple(
                            unique[hole_index]
                            for hole_index
                            in holes_by_parent.get(index, ()))
                        for name in expand([layer_name]):
                            rings.append((name, loop, holes))
                # 跨 filled 条目重复岛去重（Round TX）：
                # 同层同环（含洞）重复 filled_polygon
                # 此前逐条成元素、面积双计；与单条内
                # 重复子环同口径只留首个。
                def _canon_pts(pts):
                    seq = tuple((pt.x, pt.y) for pt in pts)
                    return min(
                        tuple(rot[k:] + rot[:k])
                        for rot in (seq, seq[::-1])
                        for k in range(len(rot))) if seq else ()

                seen_islands: set[tuple] = set()
                deduped_rings = []
                for entry in rings:
                    entry_key = (
                        entry[0], _canon_pts(entry[1]),
                        tuple(sorted(
                            _canon_pts(hole)
                            for hole in entry[2])))
                    if entry_key in seen_islands:
                        continue
                    seen_islands.add(entry_key)
                    deduped_rings.append(entry)
                rings = tuple(deduped_rings)
                # 岛间重叠/自交披露（Round TX，见字段
                # 注释）：同层岛对边严格交叉或一岛顶
                # 点严格落另一岛铜区（外环减洞）计重
                # 叠；贴边/共顶点/岛落洞内不计。自交
                # 环边与自身严格交叉逐环计。
                from .check3 import (
                    _point_in_polygon_region,
                    _point_segment_closest,
                    _rings_properly_cross,
                )

                def _xy(pts):
                    return tuple((pt.x, pt.y) for pt in pts)

                def _strictly_in_region(point, loop, holes):
                    if not _point_in_polygon_region(
                            point, loop, holes):
                        return False
                    return all(
                        _point_segment_closest(
                            point, ring[i],
                            ring[(i + 1) % len(ring)])[1]
                        > 1e-9
                        for ring in (loop, *holes)
                        for i in range(len(ring)))

                for name, loop, holes in rings:
                    if _rings_properly_cross(
                            _xy(loop), _xy(loop)):
                        zone_fill_self_intersecting_count += 1
                        selfx_flags[zone_index] = True
                # 重叠岛组（Round TY，TX 交叉残留）：
                # 共享 primitive_id 只限重叠岛组（并
                # 查集连通），分离岛保留环序号归因——
                # 此前同 zone 全环共享 id，同走线贯穿
                # 两分离岛只报一条、另一岛短路无归因。
                island_parent = list(range(len(rings)))

                def _island_find(item):
                    while island_parent[item] != item:
                        island_parent[item] = island_parent[
                            island_parent[item]]
                        item = island_parent[item]
                    return item

                for i in range(len(rings)):
                    for j in range(i + 1, len(rings)):
                        if rings[i][0] != rings[j][0]:
                            continue
                        loop_i, holes_i = (
                            _xy(rings[i][1]),
                            tuple(_xy(h) for h in rings[i][2]))
                        loop_j, holes_j = (
                            _xy(rings[j][1]),
                            tuple(_xy(h) for h in rings[j][2]))
                        def _samples(loop, holes):
                            # 顶点+边中点：边界对齐的部分
                            # 重叠（共线边）顶点全落对方
                            # 边界，边中点才严格入内。洞
                            # 边同采样（Round TY，TX 交
                            # 叉残留）：同外环异洞岛外环
                            # 采样全落对方边界此前漏检，
                            # 洞边中点严格落对方铜区。
                            points = []
                            for ring in (loop, *holes):
                                points.extend(ring)
                                points.extend(
                                    ((ring[k][0]
                                      + ring[(k + 1)
                                             % len(ring)][0])
                                     / 2.0,
                                     (ring[k][1]
                                      + ring[(k + 1)
                                             % len(ring)][1])
                                     / 2.0)
                                    for k in range(len(ring)))
                            return points

                        if _rings_properly_cross(
                                loop_i, loop_j) or any(
                                _strictly_in_region(
                                    point, loop_j, holes_j)
                                for point in _samples(
                                    loop_i, holes_i)) \
                                or any(
                                _strictly_in_region(
                                    point, loop_i, holes_i)
                                for point in _samples(
                                    loop_j, holes_j)):
                            zone_fill_island_overlap_count += 1
                            overlap_flags[zone_index] = True
                            root_i = _island_find(i)
                            root_j = _island_find(j)
                            if root_i != root_j:
                                island_parent[max(
                                    root_i, root_j)] = min(
                                        root_i, root_j)
                ring_group_ids = [
                    _island_find(index)
                    for index in range(len(rings))]
                kind = "FILL"
                # filled/outline 面积比（Round TW，见
                # 字段注释）：逐声明层净面积比 <0.5
                # 或 >1 逐 zone 计一，仅披露。
                def _ring_area(pts) -> float:
                    return abs(sum(
                        pts[i][0] * pts[(i + 1) % len(pts)][1]
                        - pts[(i + 1) % len(pts)][0] * pts[i][1]
                        for i in range(len(pts)))) / 2.0

                outline_area = _ring_area(outline_xy) \
                    if len(outline_xy) >= 3 else 0.0
                declared_layers = [
                    name for name in expand(zone.layer_names)
                    if name in layer_id_by_name]
                if outline_area > 0.0 and declared_layers:
                    filled_area: dict[str, float] = {}
                    for name, loop, holes in rings:
                        net_area = _ring_area(tuple(
                            (p.x, p.y) for p in loop)) - sum(
                            _ring_area(tuple(
                                (p.x, p.y) for p in hole))
                            for hole in holes)
                        filled_area[name] = (
                            filled_area.get(name, 0.0)
                            + net_area)
                    # 阈值对称容差（Round TX，TW 交叉
                    # 残留）：上界此前带 1e-9 容差、下
                    # 界裸比，浮点噪声在 0.5 附近单侧
                    # 误计；两界同加 1e-9。
                    if any(
                            filled_area.get(name, 0.0)
                            / outline_area < 0.5 - 1e-9
                            or filled_area.get(name, 0.0)
                            / outline_area > 1.0 + 1e-9
                            for name in declared_layers):
                        zone_fill_area_mismatch_count += 1
                        area_flags[zone_index] = True
            elif len(zone.outline) >= 3:
                rings = tuple(
                    (name, zone.outline, ())
                    for name in expand(zone.layer_names))
                kind = "POUR"
            else:
                continue
            # filled 全部不可用回退（Round TV）：filled
            # 层未知/环退化/非有限时此前整区无元素、
            # outline 意图亦不判，铜皮静默消失。现无
            # 可用 filled 环且外框可用时回退 POUR
            # 意图口径（陈旧计数已披露）；部分可用
            # 时只判可用环，口径不变。洞环非有限同
            # 判不可用（此前 inf 洞环进元素）。
            def _usable(ring_entry) -> bool:
                layer_name, ring, holes = ring_entry
                return (
                    layer_name in layer_id_by_name
                    and len(ring) >= 3
                    and all(math.isfinite(axis)
                            for point in ring
                            for axis in (point.x, point.y))
                    and all(math.isfinite(axis)
                            for hole in holes
                            for point in hole
                            for axis in (point.x, point.y)))

            if zone.filled and not any(
                    _usable(entry) for entry in rings) \
                    and len(zone.outline) >= 3:
                rings = tuple(
                    (name, zone.outline, ())
                    for name in expand(zone.layer_names))
                kind = "POUR"
            for ring_index, (layer_name, ring, holes) \
                    in enumerate(rings):
                layer_id = layer_id_by_name.get(layer_name)
                if layer_id is None or len(ring) < 3:
                    continue
                points = tuple(
                    (point.x * MIL_PER_MM, point.y * MIL_PER_MM)
                    for point in ring)
                hole_points = tuple(
                    tuple((point.x * MIL_PER_MM,
                           point.y * MIL_PER_MM)
                          for point in hole)
                    for hole in holes)
                if not all(math.isfinite(axis)
                           for point in points for axis in point) \
                        or not all(
                            math.isfinite(axis)
                            for hole in hole_points
                            for point in hole for axis in point):
                    continue
                # 重叠岛组共享 primitive_id（Round
                # TX/TY）：重叠岛对同一异网元素逐岛
                # 重复 HARD，共享 id 后 scan 同记录
                # 去重只留最强一条；分离岛带环组序
                # 号各自归因，同走线贯穿两岛各报一
                # 条。单环/POUR 外框 id 口径不变。
                if kind == "FILL" and len(rings) > 1 \
                        and ring_index < len(ring_group_ids):
                    primitive_id = (
                        f"zone:{zone_index + 1}:"
                        f"{ring_group_ids[ring_index] + 1}")
                else:
                    primitive_id = f"zone:{zone_index + 1}"
                elements.append(Check3Polygon(
                    zone.net, points, layer_id,
                    primitive_id,
                    kind, (layer_id,), holes=hole_points,
                    zone_priority=zone.priority))
        self.stale_zone_fill_count = stale_zone_fill_count
        self.zone_fill_area_mismatch_count = (
            zone_fill_area_mismatch_count)
        self.zone_stale_fill_flags = tuple(stale_flags)
        self.zone_fill_area_mismatch_flags = tuple(
            area_flags)
        self.zone_fill_island_overlap_count = (
            zone_fill_island_overlap_count)
        self.zone_fill_self_intersecting_count = (
            zone_fill_self_intersecting_count)
        self.zone_fill_island_overlap_flags = tuple(
            overlap_flags)
        self.zone_fill_self_intersecting_flags = tuple(
            selfx_flags)
        for trace in self.traces:
            if trace.width_mm <= 0.0:
                continue
            if track_width == COPPER_TRACKS or track_width == "envelope":
                dx = (trace.end.x - trace.start.x) * MIL_PER_MM
                dy = (trace.end.y - trace.start.y) * MIL_PER_MM
                length = math.hypot(dx, dy)
                if length <= 1e-9:
                    continue
                nx, ny = -dy / length, dx / length
                half = trace.width_mm / 2.0 * MIL_PER_MM
                ax = trace.start.x * MIL_PER_MM
                ay = trace.start.y * MIL_PER_MM
                bx = trace.end.x * MIL_PER_MM
                by = trace.end.y * MIL_PER_MM
                corners = (
                    (ax + nx * half, ay + ny * half),
                    (bx + nx * half, by + ny * half),
                    (bx - nx * half, by - ny * half),
                    (ax - nx * half, ay - ny * half),
                )
                elements.append(Check3Polygon(
                    trace.net, corners, trace.layer_id, trace.identifier,
                    "LINE", (trace.layer_id,)))
            else:
                if trace.length_mm <= 1e-12:
                    continue
                elements.append(Check3Segment(
                    trace.net,
                    (trace.start.x * MIL_PER_MM, trace.start.y * MIL_PER_MM),
                    (trace.end.x * MIL_PER_MM, trace.end.y * MIL_PER_MM),
                    trace.layer_id, trace.identifier, "LINE",
                    (trace.layer_id,)))
        return elements


# 兼容旧项目里曾经用过的类名；新代码请使用 KicadBoard / Trace。
KicadGeometry = KicadBoard
KiCadSegment = Trace


# ---------------------------------------------------------------------------
# S-表达式词法 / 语法
# ---------------------------------------------------------------------------


def _tokenize_s_expression(text: str) -> list[str]:
    tokens: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            tokens.append("(")
            i += 1
            continue
        if ch == ")":
            tokens.append(")")
            i += 1
            continue
        if ch == '"':
            i += 1
            buf: list[str] = []
            while i < n:
                ch = text[i]
                if ch == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    escapes = {"n": "\n", "t": "\t", "r": "\r",
                               '"': '"', "\\": "\\"}
                    buf.append(escapes.get(nxt, nxt))
                    i += 2
                    continue
                if ch == '"':
                    i += 1
                    break
                buf.append(ch)
                i += 1
            tokens.append(_QuotedStr("".join(buf)))
            continue
        start = i
        while i < n and not text[i].isspace() and text[i] not in '()"':
            i += 1
        tokens.append(text[start:i])
    return tokens


def _parse_s_expressions(tokens: Sequence[str]) -> list[list]:
    roots: list[list] = []
    stack: list[list] = []
    for token in tokens:
        if token == "(":
            stack.append([])
        elif token == ")":
            if not stack:
                raise ValueError("unbalanced ')' in KiCad source")
            node = stack.pop()
            if stack:
                stack[-1].append(node)
            else:
                roots.append(node)
        else:
            if not stack:
                # A top-level bare token is not valid KiCad but keeping it
                # makes the parser fail later with a clearer message.
                roots.append([token])
            else:
                stack[-1].append(token)
    if stack:
        raise ValueError("unbalanced '(' in KiCad source")
    return roots


def _children(node: Sequence, name: str) -> list[list]:
    return [child for child in node[1:]
            if isinstance(child, list) and child and child[0] == name]


def _first_child(node: Sequence, name: str) -> list | None:
    for child in _children(node, name):
        return child
    return None


def _coord(node: Sequence | None) -> Point | None:
    if node is None or len(node) < 3:
        return None
    try:
        x = float(node[1])
        y = float(node[2])
    except (TypeError, ValueError, OverflowError):
        return None
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    if abs(x) > _VALUE_BOUND or abs(y) > _VALUE_BOUND:
        return None
    return Point(x, y)


def _layer_id(value: object) -> int | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    try:
        return int(number)
    except (TypeError, ValueError, OverflowError):
        return None


def _net_id(net_node: Sequence | None) -> int | None:
    if net_node is None or len(net_node) < 2:
        return None
    return _layer_id(net_node[1])


def _strict_net_id(net_node: Sequence) -> int | None:
    # pad/via net id 严格校验（Round WH/WI）：
    # _layer_id 经 float() 截断，小数 id 1.9 静
    # 默绑 net 1、负 id -1 照绑声明名，实际网归属被
    # 改写零信号。现只认非负整数值（1.0/1e2
    # 等整数值形态无歧义照绑），非数/小数/负
    # 值/非有限/列表 token/缺 id 槽为畸形。
    if len(net_node) < 2 or isinstance(
            net_node[1], list):
        return None
    # 先 int 精确解析（Round WI，WC-WH 交叉
    # 残留）：float 对 >2^53 的 id 舍入，
    # 9007199254740993 经 float 静默绑
    # 9007199254740992 幻影网。整数形态先
    # int 精确绑定，1.0/1e2 等整数值浮点形
    # 态回退 float 且超 2^53 不猜。
    # 形态判定显式正则（Round WK，WJ 交叉残
    # 留）：此前形态收紧靠 strip/startswith/
    # isascii/isdigit 组合 + int()/float() 异
    # 常兜底，形态集不可一目核对。现只认两
    # 类 ASCII 规范形态——整数形态可选负号+
    # ASCII 数字（逐位精确解析，超 2^53 不
    # 舍入、超长不触发 int 位数上限），整数
    # 值浮点形态须含小数点或指数（1.0/1./
    # 1e2/1e+2，值须非负整数且 <2^53）；正
    # 号/首尾空白/全角/下划线/十六进制/
    # inf/nan 一律不匹配畸形不猜，无异常兜
    # 底。非字符串数值 token（程序构造）只
    # 认非 bool 有限非负整数值。整数形态位
    # 数上限 32 位（Round WL，WK 交叉残
    # 留）：逐位累乘对超长数字串是平方级大
    # 整数运算，恶意/损坏文件可拖慢解析
    # （DoS）；超 32 位计畸形不绑（真实 net
    # id 远不及此，超 2^53 精确绑定口径在
    # 上限内不变）。
    token = net_node[1]
    if isinstance(token, bool):
        return None
    if isinstance(token, int):
        return token if token >= 0 else None
    if isinstance(token, float):
        if not math.isfinite(token) or token < 0 \
                or token != int(token) \
                or token >= 9007199254740992:
            return None
        return int(token)
    if not isinstance(token, str):
        return None
    if re.fullmatch(r"-?[0-9]+", token):
        digits = token.lstrip("-")
        if len(digits) > 32:
            return None
        negative = token.startswith("-")
        value = 0
        for char in digits:
            value = value * 10 + (ord(char) - 48)
        if negative and value:
            return None
        return value
    if not re.fullmatch(
            r"-?[0-9]+(\.[0-9]*)?([eE][+-]?[0-9]+)?",
            token) or not any(
                mark in token for mark in ".eE"):
        return None
    value = float(token)
    if not math.isfinite(value) or value < 0 \
            or value != int(value) \
            or value >= 9007199254740992:
        return None
    return int(value)


def _net_name(net_node: Sequence | None, nets: dict[int, str],
              blank_by_net: dict[str, int] | None = None
              ) -> str | None:
    # 内联网名空白归一（Round VJ）：声明侧网表
    # 名（VI）与 add_net 名（VH）已去首尾空白
    # 绑定，唯 (net id " GND ") 内联名原样入
    # trace/via/pad/zone 网名，track_width/
    # diff_pair_width 等规则表按去空白名键控
    # 全落空静默失效、zone priority detail 逐
    # 区 netclass unknown 归因查无。现内联名
    # 同口径去首尾，空白形态逐处计入
    # blank_by_net 归因声明网（合并入板级
    # netclass unknown 同账）。
    if net_node is None or len(net_node) < 2:
        return None
    nid = _layer_id(net_node[1])
    if nid is None:
        return None
    if len(net_node) > 2:
        declared = nets.get(nid)
        raw = net_node[2]
        if not isinstance(raw, str):
            # 内联名非标量（Round VK）：(net 1
            # (GND)) 此前 str(list) 成幻影网名
            # "['GND']"，clearance/via 规则按声明
            # 名键控全落空且零计数。现回退网表
            # 声明名绑定、逐处计 unknown 归因
            # 声明网（无声明归因空名，板级总数
            # 同账）；额外 token 逐个同计。
            if blank_by_net is not None:
                key = declared or ""
                blank_by_net[key] = blank_by_net.get(
                    key, 0) + 1 + max(
                        0, len(net_node) - 3)
            return declared
        name = raw.strip()
        if not name:
            # 内联名空白-only（Round VK）：(net 1
            # " ") 此前回空名，via/segment 整条
            # 静默丢弃、zone 网名成 None，规则
            # 全落空零计数。现回退声明名绑定
            # （net 0 空名回退 "" 口径不变）、
            # 逐处计 unknown 归因声明网。
            if blank_by_net is not None:
                # 空串内联名同计（Round VL，VK 交
                # 叉残留）：(net 1 "") 此前 raw 为
                # 空被豁免、与空格形态分裂；声明
                # 名非空时同计 unknown，net 0 空
                # 名规范形态不计（额外 token 照计）。
                count = (1 if declared else 0) + max(
                    0, len(net_node) - 3)
                if count:
                    key = declared or ""
                    blank_by_net[key] = blank_by_net.get(
                        key, 0) + count
            return declared
        if blank_by_net is not None:
            # 空白形态 + 额外 token 逐个计数
            # （Round VK）：(net 1 "GND" extra)
            # 此前额外 token 静默忽略（zone 侧
            # 另计 zone_unknown，两账非互斥）。
            # 内联名与声明名冲突计数（Round VL，
            # VK 交叉残留）：(net 1 "VCC") 声明
            # GND 此前内联名静默胜、规则按 VCC
            # 键控与网表分裂零信号。绑定口径
            # 不变（内联名胜），冲突逐处计
            # unknown 归因实际网名；id 不在网
            # 表无声明可比不计。
            extra = max(0, len(net_node) - 3)
            count = (1 if raw != name else 0) + extra
            if declared is not None and name != declared:
                count += 1
            if count:
                blank_by_net[name] = \
                    blank_by_net.get(name, 0) + count
        return name
    return nets.get(nid)


# ---------------------------------------------------------------------------
# 解析
# ---------------------------------------------------------------------------


def _diff_pair_counterpart(name: str) -> str | None:
    """差分对网名互认（Round TS）：_P/_N、_+/_
    -、+/- 后缀同基名互为对端；其余不猜。"""
    for positive, negative in (("_P", "_N"), ("_+", "_-"),
                               ("+", "-")):
        if name.endswith(positive) and len(name) > len(positive):
            return name[:-len(positive)] + negative
        if name.endswith(negative) and len(name) > len(negative):
            return name[:-len(negative)] + positive
    return None


def _arc_sample_points(start: Point, mid: Point,
                       end: Point) -> list[Point]:
    """三点定圆弧采样（Round TQ，mm）。

    KiCad ``(arc (start)(mid)(end)...)`` 圆弧走线此前
    整段跳过、铜皮不可见。采样步数按半径弦高上限
    自适应（0.02 mil 同 check3 口径、封顶 8192）；
    三点共线退化为弦两端点，不猜圆心。
    """
    d = 2 * (start.x * (mid.y - end.y)
             + mid.x * (end.y - start.y)
             + end.x * (start.y - mid.y))
    if abs(d) <= 1e-12:
        if start == end and mid != start:
            # 整圆 arc（Round VL，同 custom
            # gr_arc）：start==end 且 mid 相异
            # 此前退化为同点弦、整圆走线铜静默
            # 消失。口径明示（VM）：无独立圆心
            # 声明，start-mid 即直径、mid 按构
            # 造对径，任意方向 mid 均定义整圆；
            # 圆心 start-mid 中点整圆采样（弦高
            # 口径同下、闭合回 start）。
            ux = (start.x + mid.x) / 2.0
            uy = (start.y + mid.y) / 2.0
            radius = math.hypot(start.x - ux, start.y - uy)
            radius_mil = radius * MIL_PER_MM
            steps = 16
            if radius_mil > 0.02:
                seg_rad = 2.0 * math.acos(
                    max(-1.0, 1.0 - 0.02 / radius_mil))
                if seg_rad > 0.0:
                    steps = max(steps, int(math.ceil(
                        2.0 * math.pi / seg_rad)))
            steps = min(steps, 8192)
            base = math.atan2(start.y - uy, start.x - ux)
            return [Point(
                ux + radius * math.cos(
                    base + 2.0 * math.pi * i / steps),
                uy + radius * math.sin(
                    base + 2.0 * math.pi * i / steps))
                for i in range(steps + 1)]
        return [start, end]
    ux = ((start.x ** 2 + start.y ** 2) * (mid.y - end.y)
          + (mid.x ** 2 + mid.y ** 2) * (end.y - start.y)
          + (end.x ** 2 + end.y ** 2) * (start.y - mid.y)) / d
    uy = ((start.x ** 2 + start.y ** 2) * (end.x - mid.x)
          + (mid.x ** 2 + mid.y ** 2) * (start.x - end.x)
          + (end.x ** 2 + end.y ** 2) * (mid.x - start.x)) / d
    if not (math.isfinite(ux) and math.isfinite(uy)):
        return [start, end]
    angles = [math.atan2(point.y - uy, point.x - ux)
              for point in (start, mid, end)]
    sweep = angles[2] - angles[0]
    mid_sweep = angles[1] - angles[0]
    while sweep <= -math.pi:
        sweep += 2 * math.pi
    while sweep > math.pi:
        sweep -= 2 * math.pi
    while mid_sweep <= -math.pi:
        mid_sweep += 2 * math.pi
    while mid_sweep > math.pi:
        mid_sweep -= 2 * math.pi
    # mid 须落在弧上（Round VG，同 custom
    # gr_arc 口径）：异号或 |mid|>|sweep| 同号
    # 时真弧为反向大弧，此前同号超出按小弧采
    # 样、走线铜整象限错位。
    if sweep and mid_sweep and (
            (sweep > 0) != (mid_sweep > 0)
            or abs(mid_sweep) > abs(sweep)):
        sweep += 2 * math.pi if sweep < 0 else -2 * math.pi
    radius = math.hypot(start.x - ux, start.y - uy)
    steps = max(8, int(math.ceil(abs(sweep) / math.radians(5))))
    sagitta_mm = 0.02 / MIL_PER_MM
    if radius > sagitta_mm:
        seg_rad = 2.0 * math.acos(
            max(-1.0, 1.0 - sagitta_mm / radius))
        if seg_rad > 0.0:
            steps = max(steps, int(math.ceil(
                abs(sweep) / seg_rad)))
    steps = min(steps, 8192)
    return [Point(ux + radius * math.cos(angles[0] + sweep * i / steps),
                  uy + radius * math.sin(angles[0] + sweep * i / steps))
            for i in range(steps + 1)]


def parse_kicad_pcb(file_path: Union[str, Path]) -> KicadBoard:
    """直解一个 ``.kicad_pcb`` 文件。

    解析器按 S-表达式结构而非行内正则读记录，因此字段跨行、字段顺序乱、
    字符串含空格都不会改变拼写。未知记录类型原样跳过，避免因文件版本差异
    静默生成一块“零元素”的假干净板。
    """
    path = Path(file_path)
    # 非法 UTF-8 字节按 parse.py 同口径 replace（Round TF）：
    # 此前严格解码让畸形文件 UnicodeDecodeError 崩溃。
    # 替换逐个计数披露（Round AAB 残留）：解码后
    # U+FFFD 数减原始字节字面 EF BF BD 数（该字节
    # 序恒解码为字面 U+FFFD、不被更长非法序列吞
    # 没），余为非法字节/CESU-8 代理字节替换数。
    raw_bytes = path.read_bytes()
    text = raw_bytes.decode("utf-8", errors="replace")
    decode_replacement_count = (
        text.count("\ufffd")
        - raw_bytes.count(b"\xef\xbf\xbd"))
    roots = _parse_s_expressions(_tokenize_s_expression(text))
    if not roots:
        raise ValueError(f"{path}: empty KiCad PCB file")
    root = roots[0]
    if not root or root[0] != "kicad_pcb":
        raise ValueError(f"{path}: not a .kicad_pcb file (first record {root[:1]})")

    version = ""
    generator = ""
    for child in root[1:]:
        if child and child[0] == "version":
            version = str(child[1]) if len(child) > 1 else ""
        elif child and child[0] == "generator":
            generator = str(child[1]) if len(child) > 1 else ""

    # layers / nets are global tables; collected before the per-layer body.
    layer_map: dict[int, KiCadLayer] = {}
    name_to_layer: dict[str, KiCadLayer] = {}
    nets: dict[int, str] = {}
    net_clearances: dict[str, float] = {}
    net_diff_pair_gaps: dict[str, float] = {}
    net_track_widths: dict[str, float] = {}
    net_diff_pair_widths: dict[str, float] = {}
    net_via_dias: dict[str, float] = {}
    net_via_drills: dict[str, float] = {}
    net_microvia_dias: dict[str, float] = {}
    net_microvia_drills: dict[str, float] = {}
    padstack_unrecognized_layer_count = 0
    padstack_unknown_count = 0
    zone_rule_conflict_count = 0
    malformed_zone_priority_count = 0
    keepout_unknown_restriction_count = 0
    zone_unknown_layer_count = 0
    zone_unknown_fill_count = 0
    zone_unknown_connect_pads_count = 0
    zone_unknown_hatch_count = 0
    zone_unknown_polygon_count = 0
    zone_unknown_net_layer_count = 0
    zone_unknown_meta_count = 0
    zone_unknown_attr_count = 0
    footprint_reference_conflict_count = 0
    footprint_property_conflict_count = 0
    footprint_unknown_attr_count = 0
    via_unknown_type_count = 0
    via_drill_unknown_count = 0
    via_layers_unknown_count = 0
    via_net_unknown_count = 0
    via_at_unknown_count = 0
    via_size_unknown_count = 0
    via_unknown_count = 0
    trace_net_unknown_count = 0
    trace_width_unknown_count = 0
    trace_layer_unknown_count = 0
    trace_point_unknown_count = 0
    trace_unknown_count = 0
    malformed_footprint_pad_count = 0
    custom_primitive_malformed_point_count = 0
    custom_primitive_unknown_count = 0
    netclass_unknown_count = 0
    netclass_unknown_by_net: dict[str, int] = {}
    setup_rules: dict[str, float] = {}
    board_setup_unknown_count = 0
    board_edge_segments: list[tuple[Point, Point]] = []
    board_edge_unknown_count = 0
    root_unknown_count = 0
    board_edge_text_count = 0
    board_edge_dimension_count = 0

    def _edge_sampled_segments(samples):
        # 采样重合段不计数（Round VU，VT 交叉
        # 残留）：弧/圆采样相邻重合点是采样
        # 产物非声明退化，静默剔除；解析重合
        # 点（gr_line/fp_line 起终重合、poly
        # 相邻 xy 重合）保留入表，收尾逐段计
        # board_edge_unknown_count 区分。
        return [(first, second)
                for first, second in zip(
                    samples, samples[1:])
                if first != second]

    seen_setup = False
    footprint_mount_type_mismatch_count = 0
    footprint_unknown_pad_type_count = 0
    pad_solder_mask_margin_count = 0
    pad_solder_paste_margin_count = 0
    pad_solder_paste_margin_ratio_count = 0
    pad_margin_unknown_count = 0
    footprint_solder_mask_margin_count = 0
    footprint_solder_paste_margin_count = 0
    footprint_solder_paste_margin_ratio_count = 0
    footprint_margin_unknown_count = 0
    board_edge_nonzero_stroke_count = 0
    pad_roundrect_ratio_unknown_count = 0
    footprint_clearance_count = 0
    footprint_clearance_unknown_count = 0
    pad_clearance_count = 0
    pad_clearance_unknown_count = 0
    pad_layers_unknown_count = 0
    footprint_layer_unknown_count = 0
    footprint_at_unknown_count = 0
    footprint_at_missing_count = 0
    pad_at_unknown_count = 0
    pad_size_unknown_count = 0
    pad_net_unknown_count = 0
    pad_no_copper_count = 0
    board_edge_non_none_fill_count = 0
    pad_rect_delta_unknown_count = 0
    pad_rect_delta_out_of_range_count = 0
    pad_oval_drill_count = 0
    pad_drill_unknown_count = 0
    pad_unknown_count = 0
    footprint_unknown_count = 0

    def _edge_stroke_width(item):
        # Edge.Cuts 图元 stroke width 解析
        # （Round VX）：(stroke (width W) ...)
        # 与旧式直挂 (width W) 同口径收集，首
        # 合法胜；畸形（缺值/多余 token/非数/
        # 负值）与重复逐项计 unknown 返回
        # (合法宽度或 None, unknown 数)。无
        # width 声明为 (None, 0) 不虚构。跨形
        # 态优先级明示（Round VY，VX 交叉残
        # 留）：收集序 stroke 内 width 在前、
        # 直挂 width 在后，与文档书写序无关
        # ——两形态并存时 stroke 形态首合法
        # 胜、直挂声明计重复 unknown（新版
        # 形态优先于旧式直挂）。
        stroke_nodes = _children(item, "stroke")
        width_nodes = []
        for stroke_child in stroke_nodes:
            width_nodes.extend(
                _children(stroke_child, "width"))
        stroke_width_count = len(width_nodes)
        direct_width_nodes = _children(item, "width")
        width_nodes.extend(direct_width_nodes)
        # 重复 width 内部值域照核（Round
        # YH）：此前首合法绑定后重复 width
        # （含旧式直挂）只计重复一，
        # (stroke (width 0)) (width abc)
        # 非数、(width -1) 负值、(width)
        # 缺槽、(width 0 extra) 多余 token
        # 与重复合法值同计一静默（YG fill
        # 重复内部已叠加共二，width 未
        # 扩）——重复声明内部偏差无从归
        # 因。现重复一与内部畸形一逐项叠
        # 加；首畸形后续合法补位绑定口径
        # 不变（畸形不占槽、补位非重
        # 复），绑定值/非零判定不变。只入
        # 披露账、非 finding。嵌套 token
        # (width (0)) 显式 isinstance 判定
        # 计一（YI，YH 交叉残留，首/重复
        # 两分支同口径），不靠 _size_mm
        # 对 list 返回 None 的偶然路径。
        width_value = None
        unknown = 0
        for width_child in width_nodes:
            if width_value is not None:
                unknown += 1
                if len(width_child) != 2 or not \
                        isinstance(
                            width_child[1], str) or \
                        _size_mm(width_child[1]) \
                        is None:
                    unknown += 1
                continue
            if len(width_child) != 2:
                unknown += 1
                continue
            parsed = _size_mm(width_child[1]) \
                if isinstance(width_child[1], str) \
                else None
            if parsed is None:
                unknown += 1
                continue
            width_value = parsed
        # 直挂 width 与 stroke 并存形态
        # （Round YJ）：此前直挂 (width W)
        # 与无 width 的 stroke（type/color
        # only 或空 stroke）并存零计数静
        # 默——旧式直挂与新版 stroke 声明
        # 混写、哪份生效跨工具不一致（只
        # 认 stroke 的读者丢直挂宽度），偏
        # 差无从归因。现并存计一入同账；
        # stroke 内已有 width 时直挂已计
        # 重复（YH 内部照核叠加）、不另计
        # 并存防双计，绑定/非零判定不变
        # （直挂首合法仍绑定）。只入披露
        # 账、非 finding。
        if direct_width_nodes and stroke_nodes \
                and not stroke_width_count:
            unknown += 1
        return width_value, unknown

    def _edge_fill(item):
        # Edge.Cuts 图元 fill 解析（Round VY）：
        # 首合法胜；畸形（缺值/多余 token/未知
        # 值）与重复逐项计 unknown 返回 (合法
        # fill 值或 None, unknown 数)。无 fill
        # 声明为 (None, 0) 不虚构（缺省口径不
        # 猜）。合法值集扩 hatch/outline/
        # background（Round VZ，VY 交叉残留）：
        # KiCad 图形 fill 合法形态此前按未知值
        # 计 unknown 且不入 non-none 披露，现
        # 与 solid 同入 non-none 计数。重复
        # fill 内部枚举照核（Round YG）：此前
        # 首合法绑定后重复 fill 只计重复一，
        # (fill none) (fill bogus) 枚举外值、
        # (fill none) (fill solid extra) 多余
        # token 与重复合法值同计一静默（YF
        # stroke type 重复 dashed 重复一与枚
        # 举外一叠加共二，fill 未扩）——重复
        # 声明内部偏差无从归因。现重复一与
        # 内部畸形一逐项叠加；首畸形后续合
        # 法补位绑定口径不变（畸形不占槽、
        # 补位非重复），绑定值/non-none 判
        # 定不变。嵌套 token (fill (solid))
        # 显式 isinstance 判定计一（YH，YG
        # 交叉残留，首/重复两分支同口径），
        # 不靠 str() 化后偶然不匹配。只入
        # 披露账、非 finding。
        fill_value = None
        unknown = 0
        for fill_child in _children(item, "fill"):
            if fill_value is not None:
                unknown += 1
                if len(fill_child) != 2 or not \
                        isinstance(
                            fill_child[1], str) or \
                        fill_child[1] not in (
                            "none", "solid",
                            "hatch", "outline",
                            "background"):
                    unknown += 1
                continue
            if len(fill_child) != 2 or not \
                    isinstance(fill_child[1], str) \
                    or fill_child[1] not in (
                        "none", "solid", "hatch",
                        "outline", "background"):
                unknown += 1
                continue
            fill_value = fill_child[1]
        return fill_value, unknown

    def _edge_stroke_fill_necessity(item, kind):
        # 板框图形 stroke/fill 节点必备性
        # （Round WV arc/circle，WW 扩 rect/
        # poly/line）：KiCad gr_arc/gr_circle/
        # gr_rect/gr_poly（fp_ 同）恒写
        # stroke（含 width）与 fill，gr_line
        # 恒写 stroke（无 fill 槽），此前节
        # 点整体缺失静默——描边宽按零、fill
        # 按缺省猜，板框段表与声明偏差无信
        # 号。现无 width 声明（stroke 内与
        # 直挂皆无）计一、rect/poly/arc/
        # circle 无 fill 节点计一，入
        # board_edge_unknown 同账；节点在场
        # 畸形已由 _edge_stroke_width/
        # _edge_fill 计数不叠加，段表绑定口
        # 径不变。gr_curve/fp_curve 必备性
        # （Round WX）：几何不猜另账一不
        # 变，但 stroke/fill/pts 节点整体
        # 缺失此前与合法形态同计一、无从
        # 归因——现无 width 计一、无 fill
        # 计一（同 arc/circle 口径），pts
        # 缺失计一、首 pts 内 xy 数非四
        # （贝塞尔四控制点，空 pts 含）计
        # 一；重复 pts 已由未知子节点账计
        # 不叠加，非板框不计数。
        if kind not in ("gr_arc", "gr_circle",
                        "fp_arc", "fp_circle",
                        "gr_rect", "gr_poly",
                        "fp_rect", "fp_poly",
                        "gr_line", "fp_line",
                        "gr_curve", "fp_curve"):
            return 0
        unknown = 0
        width_nodes = [
            sub for stroke_child
            in _children(item, "stroke")
            for sub in _children(stroke_child, "width")]
        if not width_nodes and not _children(
                item, "width"):
            unknown += 1
        if kind not in ("gr_line", "fp_line") \
                and not _children(item, "fill"):
            unknown += 1
        if kind in ("gr_curve", "fp_curve"):
            pts_nodes = _children(item, "pts")
            if not pts_nodes:
                unknown += 1
            # curve pts 内部完整性（Round WY，
            # WX 交叉残留）：此前只核首 pts
            # xy 个数，xy 槽位个数/坐标可解
            # 析性、pts 内非 xy 子节点/裸
            # token 整段静默。现逐 pts 节点
            # 审计（重复 pts 内部照核口径明
            # 示：重复本身已由未知子节点账
            # 计一，其内部偏差逐项另计不合
            # 并）：xy 数非四计一，xy 坐标
            # 缺槽/不可解析计一、多余 token
            # 逐个计，非 xy 子节点/裸 token
            # 逐个计；几何不猜一不变。
            for pts_node in pts_nodes:
                xy_nodes = []
                for sub in pts_node[1:]:
                    if isinstance(sub, list) and sub \
                            and str(sub[0]) == "xy":
                        xy_nodes.append(sub)
                    else:
                        unknown += 1
                if len(xy_nodes) != 4:
                    unknown += 1
                for xy_node in xy_nodes:
                    if _coord(xy_node) is None:
                        unknown += 1
                    unknown += max(
                        0, len(xy_node) - 3)
        return unknown

    def _edge_hide_value_unknown(sub):
        # hide 值槽共用校验（Round WJ，WI 交叉
        # 残留）：effects 内（WB）、标注直挂
        # （WI）、图形图元直挂（WJ）三处同口径
        # ——只认裸声明或单 yes/no，畸形值计
        # 一、多余 token 逐个计；重复计数由各
        # 调用方 seen 账另计。抽共用防三处漂移。
        vals = sub[1:]
        unknown = 0
        if vals and str(vals[0]) not in (
                "yes", "no"):
            unknown += 1
        unknown += max(0, len(vals) - 1)
        return unknown

    def _edge_color_unknown(vals):
        # color 四通道整数值域共用校验
        # （Round YE，YD effects font color
        # 与板框图形 stroke color 同口径）：
        # 只认规范整数形态 0 或非零起
        # ASCII 数字串且值在 0..255，逐槽
        # 计一（1.0/1e2/+1/01/1_0/-0/全角
        # 数字等整数值非规范形态同计一，
        # 披露口径宽于值域本身）；畸形/缺
        # 槽/超界单槽只计一不双计
        # （256.5 只一），多余 token 逐个
        # 计。alpha 槽同按 0..255 整数
        # 披露口径（Discovery Qwen
        # YD-YE 批 minor 表述核对）：KiCad
        # alpha 亦有分数写出形态，分数
        # alpha（如 0.5）计披露一、非
        # finding，口径宽于写出形态与
        # 值域本身同前。重复 color 计数
        # 由各调用方 seen 账另计、内部
        # 照核。抽共用防
        # 两处漂移。原始 token 契约（YE，
        # YD 交叉残留）：vals 须为 S 表达式
        # 原始 token 串，规范形态判定读原
        # 始文本（01/1.0/+1 与 1 值同而形
        # 异、只原始文本可分）；调用方不得
        # 先把通道解析成数值再传入，否则
        # 形态账失效。
        unknown = 0
        for index in range(4):
            # 缺槽显式 continue + 非 str
            # 防御（YF，YE 交叉残留）：
            # 缺槽单槽计一后跳过，不靠
            # parsed None 与 or 短路耦合
            # 防 vals[index] 越界；非
            # str token（嵌套列表等）同
            # 计一，不靠 str() 化后正则
            # 偶然不匹配。
            if index >= len(vals) \
                    or not isinstance(
                        vals[index], str):
                unknown += 1
                continue
            parsed = _signed_mm(vals[index])
            if parsed is None or not (
                    0 <= parsed <= 255) \
                    or not re.fullmatch(
                        r"0|[1-9][0-9]*",
                        vals[index]):
                unknown += 1
        unknown += max(0, len(vals) - 4)
        return unknown

    def _edge_unknown_subnodes(item, kind):
        # Edge.Cuts 图元未知子节点披露（Round
        # VZ）：合法附属节点（几何点/pts/layer/
        # stroke/width/fill/uuid）之外的子节点、
        # 裸标量 token、重复几何点/pts/uuid、
        # stroke 内未知子节点、layer 多余 token
        # 此前整段静默——板框声明与实际绑定段
        # 表的偏差无从归因。现逐项计数（入
        # board_edge_unknown_count 同账），段表
        # 绑定口径不变（几何点首声明胜、重复
        # 只计数）。layer/stroke width/fill 的
        # 重复与畸形已在各自解析计数，此处不
        # 重复叠加；stroke 内合法附属仅
        # width/type/color。
        geometry = {
            "gr_line": ("start", "end"),
            "fp_line": ("start", "end"),
            "gr_rect": ("start", "end"),
            "fp_rect": ("start", "end"),
            "gr_arc": ("start", "mid", "end"),
            "fp_arc": ("start", "mid", "end"),
            "gr_circle": ("center", "end"),
            "fp_circle": ("center", "end"),
            "gr_poly": ("pts",),
            "fp_poly": ("pts",),
            "gr_curve": ("pts",),
            "fp_curve": ("pts",),
        }.get(kind, ())
        allowed = set(geometry) | {
            "layer", "stroke", "width", "fill",
            "uuid", "hide"}
        unknown = 0
        # seen 作用域（YJ，YI 交叉残留）：
        # 单图元单次调用内计数，跨图元不
        # 累计——重复判定只认同一 item 内
        # 第二起声明。
        seen = {}
        for sub in item[1:]:
            if not isinstance(sub, list) or not sub:
                unknown += 1
                continue
            name = str(sub[0])
            if name not in allowed:
                unknown += 1
                continue
            if name in geometry or name == "uuid":
                seen[name] = seen.get(name, 0) + 1
                if seen[name] > 1:
                    unknown += 1
                if name in ("start", "mid", "end",
                            "center"):
                    # 几何点节点内部完整性
                    # （Round WY，gr_arc/gr_circle
                    # 几何点必备性复核）：点节点
                    # 整体缺失/首点畸形已在绑定
                    # 处逐点计一，但点内多余
                    # token 与重复点内部畸形此
                    # 前整段静默（重复只计重复
                    # 一）。现多余 token 逐个计，
                    # 重复点坐标畸形再计一（首
                    # 点畸形绑定账已计不叠加）；
                    # pts 节点不适用（多 xy 合
                    # 法），段表绑定口径不变。
                    unknown += max(0, len(sub) - 3)
                    if seen[name] > 1 and _coord(
                            sub) is None:
                        unknown += 1
                elif name == "uuid":
                    # 图形图元 uuid 值槽深核
                    # （Round XP）：VZ 只核重复，
                    # (uuid)/(uuid 42)/(uuid
                    # "x" extra) 整段静默，与标注
                    # uuid 深核（WE）口径不一致。
                    # 现同 WE：只认单非空非数值
                    # 字符串 token，缺值/空/纯数
                    # 值计一，多余逐个计，重复计
                    # 一且内部照核。段表不变。
                    # 重复路径明示（XQ，XP 交叉
                    # 残留）：重复 uuid 不走跳过
                    # 分支，首/重复节点逐个进本
                    # 分支深核，重复账（seen>1
                    # 计一）与值槽账逐项叠加不
                    # 合并；任一 uuid 在场即 seen
                    # 在位，必备性缺失不叠加。
                    vals = sub[1:]
                    if not vals or not isinstance(
                            vals[0], str) \
                            or not vals[0].strip() \
                            or _signed_mm(vals[0]) \
                            is not None:
                        unknown += 1
                    unknown += max(0, len(vals) - 1)
                elif name == "pts" and kind in (
                        "gr_poly", "fp_poly"):
                    # poly pts 内部 xy 完整性
                    # （Round WZ）：首 pts 畸形
                    # xy/非 xy/arc 缺点已在绑定
                    # 处逐项计，但 xy 多余
                    # token、重复 pts 内部偏差、
                    # arc 内未知/重复点/点内多
                    # 余整段静默。现逐 pts 节点
                    # 审计：xy 多余逐个计，重复
                    # pts 内畸形 xy/非 xy 逐个
                    # 计（首 pts 绑定账已计不叠
                    # 加；首 pts arc 内部分工明示
                    # （XA，WZ 交叉残留）：arc 缺
                    # 点/点畸形由绑定账计、此处只
                    # 计未知/裸/重复点/点内多余，
                    # 重复 pts 内 arc 缺点才在此
                    # 逐个计，两账不双计；与几何
                    # 点节点口径差异明
                    # 示，WZ WY 交叉残留：点节点
                    # 重复只核坐标畸形+多余，
                    # pts 是容器、重复内部全部偏
                    # 差逐项审计不合并），arc 内
                    # 未知子节点/裸
                    # 标量/空节点逐个计、重复几
                    # 何点计一且内部照核、点内
                    # 多余逐个计、重复点畸形再
                    # 计一；重复 pts 内 arc 缺点
                    # 逐个计（首 pts 绑定账已计
                    # 不叠加）。段表绑定不变。
                    for inner in sub[1:]:
                        if isinstance(inner, list) \
                                and inner and str(
                                    inner[0]) == "xy":
                            unknown += max(
                                0, len(inner) - 3)
                            if seen[name] > 1 \
                                    and _coord(
                                        inner) is None:
                                unknown += 1
                            continue
                        if not (isinstance(
                                inner, list)
                                and inner and str(
                                    inner[0])
                                == "arc"):
                            if seen[name] > 1:
                                unknown += 1
                            continue
                        arc_seen = {}
                        for arc_sub in inner[1:]:
                            if not isinstance(
                                    arc_sub, list) \
                                    or not arc_sub:
                                unknown += 1
                                continue
                            arc_name = str(
                                arc_sub[0])
                            if arc_name not in (
                                    "start", "mid",
                                    "end"):
                                unknown += 1
                                continue
                            arc_seen[arc_name] = \
                                arc_seen.get(
                                    arc_name, 0) + 1
                            if arc_seen[
                                    arc_name] > 1:
                                unknown += 1
                                if _coord(
                                        arc_sub) \
                                        is None:
                                    unknown += 1
                            unknown += max(
                                0, len(arc_sub) - 3)
                        if seen[name] > 1:
                            unknown += sum(
                                1 for point_name in
                                ("start", "mid",
                                 "end")
                                if _coord(
                                    _first_child(
                                        inner,
                                        point_name))
                                is None)
            elif name == "hide":
                # 图形图元 hide 值槽深核（Round
                # WJ）：gr_*/fp_* 板框图元直挂
                # (hide ...) 此前不在合法集——合
                # 法 (hide yes) 反被当未知子节点
                # 误计一，(hide bogus extra) 只计
                # 一、畸形值与多余 token 不逐项
                # 计（WI 只扩标注 kind）。现同 WI
                # 标注口径：只认裸声明或单
                # yes/no，畸形值计一、多余 token
                # 逐个计，重复计一且内部照核；段
                # 表判定不变（hide 不猜可见性）。
                seen[name] = seen.get(name, 0) + 1
                if seen[name] > 1:
                    unknown += 1
                unknown += _edge_hide_value_unknown(
                    sub)
            elif name == "layer":
                # (layer) 空值计 unknown（Round WA，
                # VZ 交叉残留）：缺值/空串/空白此前
                # 零计数，层声明偏差无信号；多余
                # token 照常逐项计。
                if len(sub) < 2 or not str(
                        sub[1]).strip():
                    unknown += 1
                unknown += max(0, len(sub) - 2)
            elif name == "stroke":
                # 板框图形重复 stroke 节点
                # （Round YI）：此前重复 stroke
                # 本体不计数——首 stroke 合法
                # 绑定后第二 stroke 只挂合法
                # type/color、空 stroke、或与
                # 直挂 width 并存的 type-only
                # stroke 均零计数静默（width
                # 重复自 VX/YH、type/color 内
                # 部自 YF/YE 已核，但 stroke
                # 声明本身重复、哪份生效无从
                # 归因）。现第二起 stroke 逐
                # 个计一入同账，内部 width/
                # type/color/未知子节点/裸
                # token 照核逐项叠加不合并；
                # 首 stroke 空/畸形补位口径
                # 不变（空首 stroke 后合法
                # stroke 计重复一、绑定照常，
                # 同 fill/width 畸形不占槽而
                # stroke 容器在场即声明在
                # 场）。非 Edge.Cuts 不计数
                # （调用方先筛 layer）。只入
                # 披露账、非 finding。
                seen[name] = seen.get(name, 0) + 1
                if seen[name] > 1:
                    unknown += 1
                stroke_seen = {}
                for inner in sub[1:]:
                    if not isinstance(inner, list) \
                            or not inner:
                        unknown += 1
                        continue
                    inner_name = str(inner[0])
                    if inner_name not in (
                            "width", "type", "color"):
                        unknown += 1
                    elif inner_name in ("type", "color"):
                        stroke_seen[inner_name] = \
                            stroke_seen.get(
                                inner_name, 0) + 1
                        if stroke_seen[inner_name] > 1:
                            unknown += 1
                        if inner_name == "type" and (
                                len(inner) != 2
                                or not isinstance(
                                    inner[1], str)
                                or inner[1] not in (
                                    "solid", "dash",
                                    "dot", "dash_dot",
                                    "dash_dot_dot",
                                    "default")):
                            # 板框图形 stroke type
                            # 枚举值域（Round
                            # YF）：此前 stroke 内
                            # type 只核重复，
                            # (type dashed) 枚举
                            # 外值、大小写变体、
                            # 缺槽/多余 token 与
                            # 合法枚举同零计数静
                            # 默（pad 自定义图元
                            # stroke type 自 VM
                            # 起已核同一枚举，板
                            # 框图形未扩）——
                            # KiCad 写出恒为
                            # solid/dash/dot/
                            # dash_dot/
                            # dash_dot_dot/
                            # default 之一，枚举
                            # 外声明偏差无从归
                            # 因。现同 VM 口径每
                            # type 节点计一入同
                            # 账（缺槽/多余/枚举
                            # 外单节点只计一不双
                            # 计）；type 节点缺失
                            # 为合法缺省不计，重
                            # 复 type 重复一与内
                            # 部枚举账叠加，重复
                            # stroke 逐个照核。
                            # 非 Edge.Cuts 不计数
                            # （调用方先筛
                            # layer）。嵌套 token
                            # (type (nested)) 显式
                            # isinstance 判定计一
                            # （YG，YF 交叉残留），
                            # 不靠 str() 化后偶然
                            # 不匹配。只入披露账、
                            # 非 finding。
                            unknown += 1
                        if inner_name == "color":
                            # 板框图形 stroke color
                            # 通道整数值域（Round
                            # YE）：此前 stroke 内
                            # color 只核重复，
                            # (color 1.5 0 0 255)
                            # 非整数通道、alpha
                            # 254.5、超界/畸形/缺
                            # 槽/多余 token 与整数
                            # 形态同零计数静默
                            # （YD 只扩 effects
                            # font color）——KiCad
                            # 写出四通道恒为
                            # 0..255 整数，分数通
                            # 道声明偏差无从归
                            # 因。现同 YD 口径逐槽
                            # 计一入同账（共用
                            # _edge_color_unknown，
                            # gr_*/fp_* 板框图形同
                            # 核）；color 节点缺失
                            # 为合法缺省不计（既有
                            # stroke 只挂 width/
                            # type 形态不变），重
                            # 复 color 重复一与内
                            # 部逐槽账叠加，重复
                            # stroke 逐个照核。非
                            # Edge.Cuts 不计数（调
                            # 用方先筛 layer）。只
                            # 入披露账、非
                            # finding。
                            unknown += \
                                _edge_color_unknown(
                                    inner[1:])
        # 图形图元 uuid 必备性（Round XP）：
        # XN/XO 只扩标注（gr_text/fp_text/
        # text_box），板框图形图元（gr_line/
        # gr_arc/gr_circle/gr_rect/gr_poly/
        # gr_curve 及 fp_ 同族）缺 uuid 此前
        # 与 KiCad 写出全形态同零计数静默，
        # 图元身份声明缺失无从归因。现缺失
        # 计一入同账（空/畸形 uuid 在场只计
        # 值槽畸形不叠加缺失、重复计一且内
        # 部照核）；旧版/第三方缺 uuid 只计
        # 披露 unknown、非 finding。非
        # Edge.Cuts 不计数（调用方先筛
        # layer）。
        if not seen.get("uuid"):
            unknown += 1
        return unknown

    def _edge_effects_unknown(item):
        # Edge.Cuts 标注 effects 内部畸形披露
        # （Round WB）：WA 只核 effects 内子节点
        # 名（font/justify/hide）与重复，font 内
        # 部（face/size/thickness/bold/italic/
        # line_spacing/color）与 justify token
        # 整段静默——(font (size x y) (bogus 1))、
        # (justify bogus left left)、空 font/
        # justify/effects 均零计数，标注声明偏差
        # 无信号。现逐项计数入
        # board_edge_unknown_count 同账：未知子
        # 节点/裸标量/重复声明逐项计，数值槽
        # 缺失/畸形/多余逐槽计（size 双正数、
        # thickness 非负、line_spacing 正数、
        # color 四槽 0..255），bold/italic/hide
        # 只认裸声明或 yes/no，justify 只认
        # left/right/top/bottom/mirror 且重复与
        # 对向并存（left+right、top+bottom）逐
        # 项计。条数/段表口径不变。
        unknown = 0
        if len(item) <= 1:
            return 1
        seen = {}
        for inner in item[1:]:
            if not isinstance(inner, list) or not inner:
                unknown += 1
                continue
            name = str(inner[0])
            if name not in ("font", "justify", "hide"):
                unknown += 1
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                unknown += 1
            vals = inner[1:]
            if name == "hide":
                unknown += _edge_hide_value_unknown(
                    inner)
                continue
            if name == "justify":
                if not vals:
                    unknown += 1
                    continue
                tokens: list[str] = []
                for token in vals:
                    if not isinstance(token, str) \
                            or token not in (
                                "left", "right", "top",
                                "bottom", "mirror"):
                        unknown += 1
                        continue
                    if token in tokens:
                        unknown += 1
                        continue
                    if (token == "left"
                            and "right" in tokens) \
                            or (token == "right"
                                and "left" in tokens) \
                            or (token == "top"
                                and "bottom" in tokens) \
                            or (token == "bottom"
                                and "top" in tokens):
                        unknown += 1
                    tokens.append(token)
                continue
            # font 内部逐子节点核。
            if not vals:
                unknown += 1
                continue
            font_seen = {}
            for sub in vals:
                if not isinstance(sub, list) or not sub:
                    unknown += 1
                    continue
                sub_name = str(sub[0])
                if sub_name not in (
                        "face", "size", "thickness",
                        "bold", "italic",
                        "line_spacing", "color"):
                    unknown += 1
                    continue
                font_seen[sub_name] = \
                    font_seen.get(sub_name, 0) + 1
                if font_seen[sub_name] > 1:
                    unknown += 1
                sub_vals = sub[1:]
                if sub_name == "face":
                    # font face 字体名值域
                    # （Round XV）：此前只认单
                    # 非空字符串，纯数值名
                    # (face "123")、首尾空白
                    # (face " Arial")、内部制
                    # 表/换行、零宽/私有区/未
                    # 分配码点、路径分隔符
                    # (face "dir/Arial") 与合法
                    # 字体名同零计数静默，字体
                    # 声明偏差无从归因。现值域
                    # 外计一入同账（单槽一计、
                    # 多缺陷不叠加）：纯数值、
                    # 首尾空白、内部非普通空
                    # 格空白、非空白 Cc/Cf/Co/
                    # Cn 字符、/ 与反斜杠任一
                    # 在场计一；内部普通空格
                    # （KiCad Font）、连字符/
                    # 数字后缀（Font-2）、可打
                    # 印非 ASCII 字体名合法不
                    # 收紧。共享口径同 justify/
                    # hide，适用于板框标注与
                    # footprint property
                    # effects。只入披露账、非
                    # finding。纯数值形态口径
                    # （XW，XV 交叉残留）：
                    # _signed_mm 按 Python float
                    # 有限有界形态判——指数
                    # 1e3、正负号 +1、小数 .5、
                    # 下划线 1_000、全角数字
                    # １２３ 均纯数值计一；
                    # inf/nan/1e999 非有限不入
                    # 数值账、按可打印名合法零
                    # 计。any 内两析取显式括号
                    # （XW），不靠 and/or 优先
                    # 级默会。
                    if not sub_vals or not isinstance(
                            sub_vals[0], str) \
                            or not sub_vals[0].strip():
                        unknown += 1
                    elif _signed_mm(
                            sub_vals[0]) is not None \
                            or sub_vals[0] != \
                            sub_vals[0].strip() \
                            or "/" in sub_vals[0] \
                            or "\\" in sub_vals[0] \
                            or any(
                                (char.isspace()
                                 and char != " ")
                                or (not char.isspace()
                                    and unicodedata
                                    .category(char)
                                    in ("Cc", "Cf",
                                        "Co", "Cn",
                                        "Cs"))
                                for char
                                in sub_vals[0]):
                        unknown += 1
                    unknown += max(0, len(sub_vals) - 1)
                elif sub_name in ("bold", "italic"):
                    if sub_vals and str(
                            sub_vals[0]) not in (
                                "yes", "no"):
                        unknown += 1
                    unknown += max(0, len(sub_vals) - 1)
                elif sub_name == "size":
                    # size 双正数口径（Round WC，WB
                    # 交叉残留明示）：零值与畸形同
                    # 计 unknown（字高/字宽零无意
                    # 义），与 thickness 非负（零合
                    # 法）区分。
                    for index in range(2):
                        parsed = _size_mm(
                            sub_vals[index]) \
                            if index < len(sub_vals) \
                            else None
                        if not parsed:
                            unknown += 1
                    unknown += max(0, len(sub_vals) - 2)
                elif sub_name == "color":
                    # color 通道整数值域
                    # （Round YD）：WB 只核四槽
                    # 数值在 0..255，(color 1.5
                    # 0 0 255) 非整数通道、alpha
                    # 254.5 与整数形态同零计数
                    # 静默——KiCad 写出四通道恒
                    # 为 0..255 整数，分数通道
                    # 声明偏差无从归因。现逐槽
                    # 计一入同账：只认规范整数
                    # 形态 0 或非零起 ASCII 数字
                    # 串且值在 0..255（1.0/1e2/
                    # +1/01/1_0/全角数字等整数
                    # 值非规范形态同计一，披露
                    # 口径宽于值域本身）；畸形/
                    # 缺槽/超界既有计一不双计
                    # （256.5 单槽只计一），多余
                    # token 逐个计，重复 color
                    # 逐个判。共享口径同
                    # justify/hide，适用于板框
                    # 标注与 footprint property
                    # effects。只入披露账、非
                    # finding。
                    # 共用校验（Round YE）：
                    # 与板框图形 stroke color
                    # 同一 _edge_color_unknown，
                    # 两处口径不漂移。
                    unknown += _edge_color_unknown(
                        sub_vals)
                else:
                    # thickness 非负、line_spacing
                    # 正数，单槽。
                    parsed = _size_mm(sub_vals[0]) \
                        if sub_vals else None
                    if parsed is None or (
                            sub_name == "line_spacing"
                            and not parsed):
                        unknown += 1
                    unknown += max(0, len(sub_vals) - 1)
            # font size 必备性（Round XM）：
            # WB 只核在场 size 双正数，font
            # 只挂 face/thickness/bold 等缺
            # size 与 KiCad 写出全形态同零
            # 计数静默，字高/字宽声明缺失
            # 无从归因。现非空 font 缺 size
            # 计一入同账（空 font 已计一不
            # 叠加、畸形 size 在场不叠加缺
            # 失、重复 font 逐个判）。
            # seen/font_seen 不叠加口径明示
            # （Round XN，XM 交叉残留）：
            # font_seen/seen 按节点存在性记
            # 账，畸形 size/font 在场时只计
            # 值槽畸形、不再叠加缺失一；节
            # 点整体缺失才计必备性一，两账
            # 不双计同一缺失。
            if not font_seen.get("size"):
                unknown += 1
            # font face/thickness 必备性
            # （Round XR）：XM 只扩 size，
            # font 只挂 size（或 size+bold
            # 等）缺 face/thickness 与
            # KiCad 写出全形态（face/size/
            # thickness 恒带）同零计数静
            # 默，字体名/笔画宽声明缺失无
            # 从归因。现非空 font 缺失逐个
            # 计一入同账（空 font 已计一不
            # 叠加、畸形 face/thickness 在
            # 场只计值槽畸形不叠加缺失、重
            # 复 font 逐个判）。只入披露
            # 账、非 finding。
            for required in ("face",
                             "thickness"):
                if not font_seen.get(required):
                    unknown += 1
            # font bold/italic/line_spacing/
            # color 必备性（Round XT）：XR
            # 只扩 face/thickness，font 只
            # 挂 face/size/thickness 缺粗
            # 体/斜体/行距/颜色四槽与全形
            # 态同零计数静默，字形声明缺失
            # 无从归因。现非空 font 缺失逐
            # 个计一入同账（空 font 已计一
            # 不叠加、畸形在场只计值槽畸形
            # 不叠加缺失、重复 font 逐个
            # 判）。写出条件明示：KiCad 四
            # 槽为可选节点、非默认（bold/
            # italic 为 yes、line_spacing
            # 非一、color 非默认）时才写
            # 出，本账披露口径宽于写出条
            # 件、缺失照计一（同 XS justify/
            # XQ render_cache 先例）。只入
            # 披露账、非 finding。
            for required in ("bold", "italic",
                             "line_spacing",
                             "color"):
                if not font_seen.get(required):
                    unknown += 1
        # effects font 必备性（Round XM）：
        # 板框 dimension 嵌套 gr_text 的
        # effects 只挂 justify/hide 缺 font
        # 此前零计数静默（WT/WQ 只核
        # effects 节点必备与内部在场
        # 槽）。现非空 effects 缺 font 计
        # 一入同账（空 effects 已计一不
        # 叠加、重复 effects 逐个判）；
        # 本函数为标注/property effects
        # 共享口径，hide 必备性见 XU。只
        # 入披露账、非 finding。
        if not seen.get("font"):
            unknown += 1
        # effects justify 必备性（Round
        # XS）：XM/XR 只扩 font 及其内
        # 槽，effects 只挂 font（或
        # font+hide）缺 justify 与全形
        # 态同零计数静默，对齐声明缺失
        # 无从归因。现非空 effects 缺
        # justify 计一入同账（空
        # effects 已计一不叠加、畸形
        # justify 在场只计值槽畸形不叠
        # 加缺失、重复 effects 逐个
        # 判）；hide 必备性见 XU。写出条
        # 件明示：KiCad justify 为可选
        # 节点、默认居中时可省略（同
        # render_cache 先例），本账披露
        # 口径宽于写出条件、缺失照计
        # 一。共享口径明示（XT，XS 交叉
        # 残留）：本函数为板框标注
        # （gr_text/fp_text/text_box/
        # dimension 嵌套 gr_text）与
        # footprint property effects 共
        # 享，justify/font 及其内槽必备
        # 性同口径适用于 property
        # effects（入 footprint 账），非
        # 板框专属。只入披露账、非
        # finding。
        if not seen.get("justify"):
            unknown += 1
        # effects hide 必备性（Round
        # XU）：XM/XS 只扩 font/justify，
        # effects 只挂 font+justify 缺
        # hide 与全形态同零计数静默，
        # 可见性声明缺失无从归因（此前
        # 注释「hide 可选不虚构」本轮
        # 收回）。现非空 effects 缺 hide
        # 计一入同账（空 effects 已计一
        # 不叠加、畸形 hide 在场只计值
        # 槽畸形不叠加缺失、重复
        # effects 逐个判）。写出条件明
        # 示：KiCad hide 为可选节点、默
        # 认可见时可省略，本账披露口径
        # 宽于写出条件、缺失照计一（同
        # XS justify/XQ render_cache 先
        # 例）；共享口径同 justify，适
        # 用于板框标注与 footprint
        # property effects。旧版 hide 在
        # effects 外口径明示（XV，XU 交
        # 叉残留）：标注/property 直挂
        # (hide ...) 为旧版形态、本身合
        # 法只核值槽（WI 口径），但不抵
        # effects 内 hide 必备性——直挂
        # hide 在场而 effects 缺 hide 仍
        # 计一，两处 hide 声明不合并、
        # 不互相豁免。只入披露账、非
        # finding。
        if not seen.get("hide"):
            unknown += 1
        return unknown

    def _edge_dimension_inner_unknown(name, item):
        # dimension format/style 内部深核
        # （Round WC）：WA 只核 format/style 内
        # 子节点名与重复，值槽整段静默——
        # (units bogus)/(precision -1)/(style
        # (thickness -1) (arrow_direction
        # sideways))、空 format/style、多余槽
        # 均零计数；合法 (override_value "10mm")
        # 反被当未知子节点误计。现逐项计
        # board_edge_unknown_count 同账：空节
        # 点计一，裸标量/未知子节点/重复声明
        # 逐项计（重复内部照核，同 WB effects
        # 口径）；format 文本槽 prefix/suffix/
        # override_value 只认单字符串（空串合
        # 法），units/units_format/precision
        # 只认单非负整数，suppress_zeroes/
        # keep_text_aligned 只认 yes/no；style
        # thickness/arrow_length/
        # extension_height/extension_offset 只
        # 认单正数（四槽零值计一，Round
        # XF/XG），text_position_mode 只认
        # 单非负整数，arrow_direction 只认
        # inward/outward。缺槽/畸形/多余逐槽计。
        if len(item) <= 1:
            return 1
        # 文本三槽名单单一常量派生（ZH，
        # ZG 交叉残留）：text_slots 集合与
        # 值域 elif 守卫同源于此元组，
        # 防两处名单漂移；扩员须同步三
        # 槽全成员 fixture，值域随名单
        # 同步扩及新槽为显式决策、非静
        # 默扩域（ZG 显式三槽口径不变）。
        text_slot_names = ("prefix", "suffix",
                           "override_value")
        text_slots = set(text_slot_names)
        # int_slots 分开定义（Round WI，WC-WH
        # 交叉残留）：此前 format/style 共用
        # int_slots，style 内 (units 1)、
        # format 内 (text_position_mode 1) 串
        # 槽合法化零计数。现 format 整数槽
        # units/units_format/precision、style
        # 整数槽仅 text_position_mode，串槽
        # 按未知子节点计。
        format_int_slots = {"units", "units_format",
                            "precision"}
        style_int_slots = {"text_position_mode"}
        int_slots = format_int_slots | style_int_slots
        yes_no_slots = {"suppress_zeroes",
                        "keep_text_aligned"}
        size_slots = {"thickness", "arrow_length",
                      "extension_height",
                      "extension_offset"}
        allowed = (text_slots | format_int_slots
                   | yes_no_slots) if name == "format" \
            else (size_slots | style_int_slots
                  | yes_no_slots
                  | {"arrow_direction"})
        unknown = 0
        seen = {}
        for inner in item[1:]:
            # 裸 keep_text_aligned（Round AAL，
            # XH-XI Qwen 交叉残留 B2）：KiCad
            # 写出 style 内 keep_text_aligned
            # 为裸原子旗标（无括号/yes 值），
            # 此前裸原子照未知子节点计一且
            # seen 未记再计缺槽一共二，比缺
            # 失一更重、真 KiCad 板误计。现
            # style 内裸 keep_text_aligned
            # 认在场（重复照重复账计一，与
            # 括号形态同账）；format 内裸
            # suppress_zeroes 非写出形态，
            # 照未知+缺槽共二不豁免。
            if name == "style" and \
                    inner == "keep_text_aligned":
                seen[inner] = seen.get(inner, 0) + 1
                if seen[inner] > 1:
                    unknown += 1
                continue
            if not isinstance(inner, list) or not inner:
                unknown += 1
                continue
            inner_name = str(inner[0])
            if inner_name not in allowed:
                unknown += 1
                continue
            seen[inner_name] = seen.get(inner_name, 0) + 1
            if seen[inner_name] > 1:
                unknown += 1
            vals = inner[1:]
            # text_slots 前置依赖（XY，XX
            # 交叉残留；ZH 单一常量派生）：
            # 本分支顺序不可
            # 换——缺槽/非字符串守卫在前，
            # override_value 空值账次之，
            # 值域 elif 最后；空/纯空白只
            # 计空值账一不与值域双计，靠
            # 此 elif 链前置短路保证。
            if inner_name in text_slots:
                if not vals or not isinstance(
                        vals[0], str):
                    unknown += 1
                elif inner_name == "override_value" \
                        and not vals[0].strip():
                    # override_value 空值披露
                    # （Round XB）：prefix/suffix
                    # 空串为 KiCad 恒写形态合法，
                    # override_value 节点在场却
                    # 空/纯空白等于无覆盖声明，
                    # 此前与合法覆盖同零计数静
                    # 默。现计一；纯数值文本
                    # "10" 为合法覆盖文本不收
                    # 紧（引号形态解析后不可
                    # 分）。缺槽/列表/多余/重复
                    # 既有口径不变。
                    unknown += 1
                elif (inner_name
                        in text_slot_names) and (
                        (inner_name
                         == "override_value"
                         and vals[0]
                         != vals[0].strip(" "))
                        or any(
                            (char.isspace()
                             and char != " ")
                            or (not char.isspace()
                                and unicodedata
                                .category(char) in (
                                    "Cc", "Cf",
                                    "Co", "Cn",
                                    "Cs"))
                            for char in vals[0])):
                    # format prefix/suffix 文本
                    # 值域（Round XW）：此前两
                    # 槽只认单字符串，制表/换行
                    # 等非普通空格空白、零宽/
                    # 私有区/未分配码点/控制字
                    # 符与合法标注文本同零计数
                    # 静默，尺寸标注文本不可见
                    # 偏差无从归因。现值域外计
                    # 一入同账（单槽一计、多缺
                    # 陷不叠加，两槽各自判）：
                    # 非普通空格空白或非空白
                    # Cc/Cf/Co/Cn 字符任一在场
                    # 计一；空串（KiCad 恒写形
                    # 态）、普通空格含首尾分隔
                    # 空格（" mm"/"2x "）、可打
                    # 印非 ASCII（Ø/±/中文）、
                    # 纯数值与斜杠文本合法不收
                    # 紧。只入披露账、非
                    # finding。
                    # format override_value 文本
                    # 值域（Round XX）：XW 只扩
                    # prefix/suffix，override_
                    # value 非空后制表/换行、零
                    # 宽/私有区/未分配/控制字符
                    # 仍与合法覆盖文本同零计数
                    # 静默。现同值域计一（单槽
                    # 一计、多缺陷不叠加，空/纯
                    # 空白已由 XB 空值账计一不
                    # 双计）；override 为整段显
                    # 示文本、非分隔槽，首尾普
                    # 通空格为不可见偏差同计一
                    # （与 prefix/suffix 首尾分
                    # 隔空格合法分账），内部普
                    # 通空格（"10 mm"）、可打印
                    # 非 ASCII、纯数值合法不变。
                    unknown += 1
            elif inner_name in yes_no_slots:
                if not vals or str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
            elif inner_name == "arrow_direction":
                if not vals or str(vals[0]) not in (
                        "inward", "outward"):
                    unknown += 1
            elif inner_name in int_slots:
                parsed = _size_mm(vals[0]) \
                    if vals else None
                # format 枚举范围（Round XC）：
                # 此前 units/units_format/
                # precision 只认非负整数，
                # (units 99)/(units_format 3)/
                # (precision 99) 越界枚举与合
                # 法值同零计数静默。现按 KiCad
                # 枚举集逐槽核范围：units
                # 0..3（inch/mils/mm/auto）、
                # units_format 0..2（无后缀/
                # 裸后缀/括号后缀）、precision
                # 0..9（X..X_XXXXX/V_VV..
                # V_VVVVV），越界计一入同账；
                # 整值小数形态（2.0）合法口径
                # 不变。style text_position_
                # mode 枚举范围（Round XD）：
                # 此前只认非负整数，(text_
                # position_mode 3/99) 越界与
                # 合法值同零计数静默。现按
                # KiCad 枚举集核 0..2（outside/
                # inline/manual），越界计一
                # 入同账；arrow_direction 已
                # 只认 inward/outward 枚举
                # （WC），本轮 pin 锁定不收紧。
                enum_max = {
                    "units": 3,
                    "units_format": 2,
                    "precision": 9,
                    "text_position_mode": 2,
                }.get(inner_name)
                if parsed is None \
                        or parsed != int(parsed) \
                        or (enum_max is not None
                            and parsed > enum_max):
                    unknown += 1
            else:
                parsed = _size_mm(vals[0]) \
                    if vals else None
                if parsed is None \
                        or parsed == 0:
                    # style 四槽零值披露（Round
                    # XF extension 两槽、XG
                    # thickness/arrow_length）：
                    # 此前只认单非负数，
                    # (extension_height 0)/
                    # (thickness 0)/
                    # (arrow_length 0) 零值与合
                    # 法值同零计数静默，延伸线
                    # 高/偏移、标注线宽/箭头长
                    # 为零时标注几何退化无从归
                    # 因（同 XE height/
                    # leader_length 零值口径）。
                    # 现零值计一入同账，重复零
                    # 值逐节点计（重复账另计）；
                    # 负值既有 _size_mm 拒计不
                    # 变。只入披露账、非
                    # finding，段表不变。注
                    # font thickness 零合法
                    # （WB）与 dimension style
                    # thickness 零退化分账。
                    unknown += 1
            unknown += max(0, len(vals) - 1)
        # format/style 内部必备槽（WU 起
        # 逐轮扩至 XJ style 七槽、XL
        # format prefix/suffix/units/
        # units_format/precision/
        # suppress_zeroes 六槽必备，注释
        # 去重）：此前只核在场槽值，
        # format 缺任一必备槽、style 缺
        # 任一槽与 KiCad 写出全形态同零
        # 计数静默（XL 前 units_format/
        # precision 只核在场枚举范围、
        # 缺失静默）。现非空节点缺必备
        # 槽逐个计一入同账（空节点已计
        # 一不叠加、畸形在场不叠加缺
        # 失、重复节点逐个判；
        # override_value 可选不虚构）；
        # 旧版/第三方缺槽只计披露
        # unknown、非 finding（同 WM 版
        # 本口径）。
        required_inner = {
            "format": ("prefix", "suffix",
                       "units", "units_format",
                       "precision",
                       "suppress_zeroes"),
            "style": ("thickness",
                      "arrow_direction",
                      "text_position_mode",
                      "arrow_length",
                      "keep_text_aligned",
                      "extension_height",
                      "extension_offset"),
        }.get(name, ())
        for required in required_inner:
            if not seen.get(required):
                unknown += 1
        return unknown

    def _edge_render_cache_unknown(item):
        # render_cache 内部深核（Round WF）：
        # dimension 嵌套 gr_text（及顶层 gr_text/
        # fp_text）的 (render_cache "text" angle
        # (polygon (pts (xy x y) ...)) ...) 此前
        # 只核子节点名，文本/角度槽与 polygon/
        # pts/xy 畸形整段静默，标注字形缓存声
        # 明偏差无从归因。现逐项计
        # board_edge_unknown_count 同账：文本槽
        # 只认单标量 token（数值形文本合法，空
        # 串合法），角度只认有限带符号数，其余
        # 只认 polygon 节点；polygon 内只认 pts
        # （缺 pts 计一，重复 pts 计一且内部照
        # 核），pts 空计一、点只认 (xy x y) 有
        # 限坐标逐个计。无 polygon 不计（空格
        # 等无字形文本合法形态），条数/段表不
        # 变。
        vals = item[1:]
        unknown = 0
        if not vals or isinstance(vals[0], list):
            unknown += 1
        elif isinstance(vals[0], str) and any(
                (char.isspace()
                 and char not in " \n\t\r")
                or (not char.isspace()
                    and unicodedata.category(char)
                    in ("Cc", "Cf", "Co", "Cn",
                        "Cs"))
                for char in vals[0]):
            # render_cache 文本值域（Round
            # YA）：WF 只核文本槽单标量在
            # 场，dimension 嵌套 gr_text
            # render_cache 文本含零宽/私有
            # 区/未分配/控制字符或 NBSP 等
            # 非普通空格空白与合法字形缓存
            # 文本同零计数静默，标注字形声
            # 明不可见偏差无从归因（XY/XZ
            # 只扩标注文本本体）。现同 XY
            # 值域计一（单槽一计、多缺陷不
            # 叠加）：非普通空格空白（多行
            # 换行/制表/回车合法同 XY）或
            # 非空白 Cc/Cf/Co/Cn 任一在场
            # 计一；空串/纯普通空格为无字
            # 形合法形态不变（WF pin），可
            # 打印非 ASCII/纯数值合法。本
            # 函数为标注共享口径，顶层
            # gr_text/fp_text/text_box
            # render_cache 同核；非
            # Edge.Cuts 不计数（调用方先筛
            # layer）。只入披露账、非
            # finding。
            unknown += 1
        if len(vals) < 2 or _signed_mm(vals[1]) is None:
            unknown += 1
        for polygon in vals[2:]:
            if not isinstance(polygon, list) \
                    or not polygon \
                    or str(polygon[0]) != "polygon":
                unknown += 1
                continue
            pts_nodes = 0
            for inner in polygon[1:]:
                if not isinstance(inner, list) \
                        or not inner \
                        or str(inner[0]) != "pts":
                    unknown += 1
                    continue
                pts_nodes += 1
                if pts_nodes > 1:
                    unknown += 1
                if len(inner) <= 1:
                    unknown += 1
                for point in inner[1:]:
                    if not isinstance(point, list) \
                            or len(point) != 3 \
                            or str(point[0]) != "xy" \
                            or _signed_mm(point[1]) \
                            is None \
                            or _signed_mm(point[2]) \
                            is None:
                        unknown += 1
            if not pts_nodes:
                unknown += 1
        return unknown

    def _edge_annotation_on_edge_cuts(item):
        # 标注 layer 全 token 判定（Round WI，
        # WC-WH 交叉残留）：此前筛层只看每
        # layer 节点首 token，(layer "F.SilkS"
        # "Edge.Cuts") 多余 token 里的板框层
        # 漏判、text_box 等标注整条静默不计
        # 数。现全部 token 参与判定（同 WC
        # dimension 嵌套 gr_text 口径），任一
        # token 为 Edge.Cuts 即板框标注；多余
        # token 畸形计数由标注内部核同账。
        return any(
            token == "Edge.Cuts"
            for sub in _children(item, "layer")
            for token in sub[1:]
            if isinstance(token, str))

    def _edge_annotation_unknown_subnodes(item, kind):
        # Edge.Cuts 标注未知子节点披露（Round
        # WA）：gr_text/fp_text/dimension 在板框
        # 层此前只计标注条数，未知子节点/裸标
        # 量/重复附属节点整段静默——标注声明与
        # 实际解析的偏差无从归因（VZ 只扩图形
        # 图元）。现逐项计数入
        # board_edge_unknown_count 同账，标注
        # 条数与段表口径不变；非 Edge.Cuts 标
        # 注不计数（调用方先筛 layer）。合法附
        # 属：gr_text at/layer/effects/uuid/
        # render_cache/hide（WI），fp_text 同，
        # dimension type/layer/uuid/pts/height/
        # orientation/leader_length/gr_text/
        # format/style；effects 内合法仅 font/
        # justify/hide，format/style 内合法集
        # 同 KiCad 尺寸标注形态。裸标量：gr_text
        # 首个为文本、fp_text 前二为类型+文本，
        # 其余逐个计数；gr_text 文本缺失计一
        # （fp_text 值槽畸形已计 property 冲突
        # 账，不叠加）。
        allowed = {
            # hide 直挂值槽（Round WI）：fp_text/
            # fp_text_box 直挂 (hide ...) 此前只
            # 核子节点名，(hide bogus extra) 值
            # 槽整段静默；gr_text/gr_text_box 直
            # 挂合法 (hide yes) 反被当未知子节
            # 点误计。现四标注 kind 直挂 hide
            # 同口径：只认裸声明或 yes/no，多
            # 余 token 逐个计，重复计一且内部
            # 照核（effects 内 hide 同 WB 口径
            # 不变）。
            "gr_text": {"at", "layer", "effects",
                        "uuid", "render_cache",
                        "hide"},
            # gr_text_box（Round WG）：板框层文
            # 本框此前整段静默（条数/未知均零
            # 信号），合法附属 start/end/layer/
            # uuid/effects/render_cache，首裸标
            # 量为文本同 gr_text 口径。真实 KiCad
            # 语法核查（Round WM B11）：文本恒
            # 为首裸标量、无 (text ...) 子节点
            # 形态（该形态计未知+文本缺失），另
            # 有 (margins l t r b) 边距节点此前
            # 不在合法集反被误计，现入集逐槽核。
            "gr_text_box": {"start", "end", "layer",
                            "uuid", "effects",
                            "render_cache", "hide",
                            "margins"},
            # fp_text_box（Round WH）：footprint
            # 内板框层文本框此前整段静默（条数/
            # 未知均零信号，WG 只扩顶层
            # gr_text_box），合法附属同
            # gr_text_box 另 hide（同 fp_text
            # 口径），首裸标量为文本。
            "fp_text_box": {"start", "end", "layer",
                            "uuid", "effects",
                            "render_cache", "hide",
                            "margins"},
            "fp_text": {"at", "layer", "effects",
                        "uuid", "render_cache",
                        "hide"},
            # dimension hide 直挂值槽（Round
            # WK）：dimension 直挂 (hide ...) 此
            # 前不在合法集——合法 (hide yes) 反
            # 被当未知子节点误计一，(hide bogus
            # extra) 只计一不逐项（WI 扩标注、
            # WJ 扩图形图元，dimension 漏扩）。
            # 现同 WI/WJ 口径入合法集：只认裸声
            # 明或单 yes/no，多余逐个计，重复
            # 计一且内部照核（hide 分支同账）。
            "dimension": {"type", "layer", "uuid",
                          "pts", "height",
                          "orientation",
                          "leader_length",
                          "gr_text", "format",
                          "style", "hide"},
        }.get(kind, set())
        inner_allowed = {"format", "style"}
        # 文本槽耦合注释（XZ，XY 交叉残
        # 留）：scalar_slots 与下方文本值
        # 域判定耦合——值域只核第
        # scalar_slots 个裸标量（fp_text
        # 第二标量为文本、首标量为类型不
        # 核值域，余 kind 首标量为文本），
        # 标量计数按出现序、列表子节点不
        # 占槽；改 scalar_slots 须同步值
        # 域与必备性判定。
        scalar_slots = {"gr_text": 1, "fp_text": 2,
                        "gr_text_box": 1,
                        "fp_text_box": 1,
                        "dimension": 0}.get(kind, 0)
        unknown = 0
        seen = {}
        scalars = 0
        for sub in item[1:]:
            if not isinstance(sub, list) or not sub:
                scalars += 1
                if scalars > scalar_slots:
                    unknown += 1
                elif kind in ("gr_text", "fp_text",
                              "gr_text_box",
                              "fp_text_box") \
                        and scalars == scalar_slots \
                        and isinstance(sub, str) and (
                            not sub.strip() or any(
                                (char.isspace()
                                 and char
                                 not in " \n\t\r")
                                or (not char.isspace()
                                    and unicodedata
                                    .category(char) in (
                                        "Cc", "Cf",
                                        "Co", "Cn",
                                        "Cs"))
                                for char in sub)):
                    # gr_text/fp_text 文本值域
                    # （Round XY）：此前文本标
                    # 量只核在场/个数，空/纯空
                    # 白文本、零宽/私有区/未分
                    # 配/控制字符与合法标注文
                    # 本同零计数静默，板框文字
                    # 不可见偏差无从归因（XW/
                    # XX 只扩 dimension format
                    # 文本槽）。现文本槽（gr_
                    # text 首标量、fp_text 第
                    # 二标量，dimension 嵌套
                    # gr_text 递归同口径）值域
                    # 外计一入同账（单槽一计、
                    # 多缺陷不叠加）：空/纯空
                    # 白计一，非普通空格空白
                    # （NBSP/全角空格/\v 垂直
                    # 制表/\f 换页等；合法空白
                    # 集仅普通空格/换行/制表/
                    # 回车，\v/\f 不在集内照
                    # 计）或非空白 Cc/Cf/
                    # Co/Cn 字符任一在场计一；
                    # 多行换行/制表/回车为标
                    # 注合法形态不收紧（与
                    # format 文本槽分账），首
                    # 尾/内部普通空格、可打印
                    # 非 ASCII、纯数值合法不
                    # 变。非 Edge.Cuts 不计数
                    # （调用方先筛 layer，嵌
                    # 套显式非板框整段不核）。
                    # 只入披露账、非 finding。
                    # text_box 文本值域（Round
                    # XZ）：XY 只扩 gr_text/
                    # fp_text，gr_text_box/
                    # fp_text_box 首标量空/纯空
                    # 白/零宽等值域外文本同零
                    # 计数静默；现同口径计一
                    # （单槽一计、多行换行制表
                    # 合法、非 Edge.Cuts 不计
                    # 数）。
                    unknown += 1
                continue
            name = str(sub[0])
            if name not in allowed:
                unknown += 1
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                unknown += 1
                # 重复节点内部照核（Round WE 扩
                # uuid/at/gr_text，WF 扩
                # render_cache，WI 扩 effects/
                # format/style）：此前重复节点只
                # 计重复一、内部畸形整段跳过。
                # margins 重复内部照核只限
                # text_box（Round WR，DeepSeek
                # 席 B1）：此前 margins 在共享
                # 重复白名单，非 text_box 的
                # margins 虽被 per-kind allowed
                # 拦下计未知，共享项仍过宽易
                # 漂移；现删共享项，重复内部
                # 照核按 kind 判定，非 text_box
                # margins 逐个计未知一。
                if name not in (
                        "layer", "uuid", "at",
                        "start", "end", "hide",
                        "effects", "format", "style",
                        "gr_text", "render_cache") and not (
                        name == "margins" and kind in (
                            "gr_text_box",
                            "fp_text_box")) and not (
                        kind == "dimension" and name in (
                            "type", "pts", "height",
                            "orientation",
                            "leader_length")):
                    continue
            if name == "layer":
                # (layer) 空值计 unknown（Round WA，
                # VZ 交叉残留），同图形图元口径：
                # 重复与空值分账逐项计。首 token
                # 非字符串计 unknown（Round WC，WB
                # 交叉残留：此前 str() 强转非空即
                # 放行；sexpr 原子皆字符串，纯数
                # 值 token 同非字符串层名计），多
                # 余 token 逐个计同账。
                if len(sub) < 2 or not isinstance(
                        sub[1], str) or not sub[1].strip() \
                        or _signed_mm(sub[1]) is not None:
                    unknown += 1
                unknown += max(0, len(sub) - 2)
            elif name == "uuid":
                # uuid 值槽深核（Round WE）：WA 只
                # 核子节点名，(uuid)/(uuid 12345)/
                # (uuid "x" extra) 整段静默。现只
                # 认单非空非数值字符串 token，缺
                # 值/空/纯数值计一，多余逐个计，
                # 重复计一且内部照核。标注条数/
                # 段表不变。
                vals = sub[1:]
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) is not None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "at":
                # 标注 at 值槽深核（Round WE）：
                # dimension 嵌套 gr_text（及顶层
                # gr_text/fp_text）(at ...) 此前
                # 只核子节点名，畸形坐标/角度/多
                # 余 token 整段静默，标注位置声
                # 明偏差无从归因。现 x/y 只认有
                # 限带符号数逐槽计，角度可选只
                # 认有限带符号数，多余逐个计，
                # 重复计一且内部照核；at 节点缺
                # 失必备性另计（Round WT，见
                # 下 gr_text/fp_text 必备性）。
                vals = sub[1:]
                for i in (0, 1):
                    if i >= len(vals) or _signed_mm(
                            vals[i]) is None:
                        unknown += 1
                if len(vals) > 2:
                    parsed_angle = _signed_mm(
                        vals[2])
                    if parsed_angle is None or abs(
                            parsed_angle) > \
                            _ANNOTATION_AT_ANGLE_LIMIT_DEG:
                        # 板框标注 at 角度值域界
                        # （Round YB）：WE 只认有
                        # 限带符号数，(at 1 2
                        # 720)/(at 1 2 -720) 超一
                        # 整圈未归一角度与合法角
                        # 度同零计数静默（XH 只扩
                        # model rotate 分量界）；
                        # KiCad 写出角度归一在
                        # [-360, 360] 度内，超界
                        # 声明方向等价但非写出形
                        # 态、偏差无从归因。现超
                        # 界计一入同账（360 整圈
                        # 合法、畸形角度既有计一
                        # 不双计，重复 at 逐个
                        # 判、坐标畸形逐项叠加）；
                        # dimension 嵌套 gr_text
                        # 递归同口径，非 Edge.Cuts
                        # 不计数。只入披露账、非
                        # finding，不取模归一。
                        unknown += 1
                unknown += max(0, len(vals) - 3)
            elif name in ("start", "end"):
                # gr_text_box 角点值槽深核（Round
                # WG）：x/y 只认有限带符号数逐槽
                # 计，多余逐个计，重复计一且内部
                # 照核；角点节点缺失必备性另计
                # （Round WS，见下）。
                vals = sub[1:]
                for i in (0, 1):
                    if i >= len(vals) or _signed_mm(
                            vals[i]) is None:
                        unknown += 1
                unknown += max(0, len(vals) - 2)
            elif name == "margins":
                # text_box margins 值槽核（Round
                # WM B11）：四边距只认有限非负数
                # 逐槽计，多余逐个计，重复计一且
                # 内部照核；缺失不计（WN 口径明
                # 示：margins 为可选节点，KiCad
                # 缺省边距时可不写，缺失按缺省不
                # 虚构必备槽；在场则四槽逐槽核，
                # 空节点四槽全缺计四）。
                vals = sub[1:]
                for i in range(4):
                    if i >= len(vals) or _size_mm(
                            vals[i]) is None:
                        unknown += 1
                unknown += max(0, len(vals) - 4)
            elif name == "hide":
                # 直挂 hide 值槽深核（Round WI）：
                # 只认裸声明或单 yes/no（同 WB
                # effects 内 hide 口径），畸形值
                # 计一、多余 token 逐个计，重复
                # 计一且内部照核。
                unknown += _edge_hide_value_unknown(
                    sub)
            elif name == "render_cache":
                # render_cache 内部深核（Round
                # WF）：文本/角度槽与 polygon/pts/
                # xy 畸形逐项计，重复计一且内部
                # 照核。
                unknown += _edge_render_cache_unknown(
                    sub)
            elif name == "effects":
                # effects 内部深核（Round WB）：
                # font/justify/hide 内部畸形逐项
                # 计，不止子节点名。
                unknown += _edge_effects_unknown(sub)
            elif name in inner_allowed:
                # format/style 内部深核（Round
                # WC）：值槽畸形逐项计，不止子
                # 节点名。
                unknown += _edge_dimension_inner_unknown(
                    name, sub)
            elif kind == "dimension" and name in (
                    "type", "pts", "height",
                    "orientation", "leader_length"):
                # dimension 值槽深核（Round WD）：
                # WA/WC 只核子节点名与 format/
                # style 内部，五值槽整段静默——
                # (type bogus)/(pts 畸形点)/
                # (height bogus)/(orientation
                # 多余槽)/(leader_length -1)
                # 均零计数，标注几何声明偏差无
                # 从归因。现逐项计同账，条数/
                # 段表不变，重复节点计一且内部
                # 照核：type 只认单合法类型名，
                # pts 只认 1-3 个 (xy x y) 有限
                # 点（畸形子项逐个计、空计一、
                # 超三逐个计），height/
                # orientation 只认单有限带符号
                # 数，leader_length 只认单非负
                # 数；缺槽/多余逐槽计。槽缺失
                # 不计（height/orientation/
                # leader_length 随 type 而定，
                # 不虚构必备槽）。
                vals = sub[1:]
                if name == "type":
                    if not vals or str(vals[0]) not in (
                            "aligned", "orthogonal",
                            "leader", "center",
                            "radial", "diameter"):
                        unknown += 1
                    unknown += max(0, len(vals) - 1)
                elif name == "pts":
                    valid_pts = 0
                    for point_item in vals:
                        if isinstance(point_item, list) \
                                and len(point_item) == 3 \
                                and str(point_item[0]) \
                                == "xy" \
                                and _signed_mm(
                                    point_item[1]) \
                                is not None \
                                and _signed_mm(
                                    point_item[2]) \
                                is not None:
                            valid_pts += 1
                        else:
                            unknown += 1
                    if not vals:
                        unknown += 1
                    unknown += max(0, valid_pts - 3)
                elif name == "leader_length":
                    # height/leader_length 值域
                    # （Round XE）：此前零值与合
                    # 法值同零计数静默——延伸线
                    # 高/引线长为零时标注几何退
                    # 化无从归因。现零值计一入
                    # 同账（重复零值逐节点计）；
                    # height 负值方向合法不收
                    # 紧，leader_length 负值既有
                    # _size_mm 拒计不变。解析器
                    # 差异明示（Round XF，XE 交
                    # 叉残留）：height 走
                    # _signed_mm（带符号，负值合
                    # 法、仅零退化），
                    # leader_length 走 _size_mm
                    # （非负，负值与零同计畸形
                    # 一）；零值退化只入
                    # board_edge_unknown_count
                    # 披露账，非 finding、段表与
                    # 几何绑定不变。
                    parsed = _size_mm(vals[0]) \
                        if vals else None
                    if parsed is None or not parsed:
                        unknown += 1
                    unknown += max(0, len(vals) - 1)
                elif name == "height":
                    parsed = _signed_mm(vals[0]) \
                        if vals else None
                    if parsed is None or not parsed:
                        unknown += 1
                    unknown += max(0, len(vals) - 1)
                else:
                    # dimension orientation 角度
                    # 值域界（Round YC）：WD 只
                    # 认单有限带符号数，
                    # (orientation 720)/
                    # (orientation -720) 超一
                    # 整圈未归一方向与合法方向
                    # 同零计数静默（YB 只扩标注
                    # at 角度界）；KiCad 写出
                    # orientation 归一在
                    # [-360, 360] 度内，超界声
                    # 明方向等价但非写出形态、
                    # 偏差无从归因。现超界计一
                    # 入同账（360 整圈合法、畸
                    # 形/缺槽既有计一不双计，
                    # 重复 orientation 逐个
                    # 判、多余 token 逐项叠
                    # 加，错挂 type 账另计不合
                    # 并）；非 Edge.Cuts 不计
                    # 数。只入披露账、非
                    # finding，不取模归一。
                    parsed = _signed_mm(vals[0]) \
                        if vals else None
                    if parsed is None or abs(
                            parsed) > \
                            _ANNOTATION_AT_ANGLE_LIMIT_DEG:
                        unknown += 1
                    unknown += max(0, len(vals) - 1)
            elif name == "gr_text":
                # dimension 嵌套标注文本同口径核
                # 未知子节点（条数不叠加，VV）。
                # 嵌套 layer 判断（Round WB，WA 交
                # 叉残留）：嵌套 gr_text 显式声明非
                # Edge.Cuts 层时此前内部偏差仍入板
                # 框账，与顶层标注先筛 layer 口径
                # 不一致。现显式非空层名全非
                # Edge.Cuts 时整段不核（非板框标
                # 注）；无 layer/空 layer 继承
                # dimension 的 Edge.Cuts 照核（空
                # layer 畸形计数在内），任一 layer
                # 为 Edge.Cuts 照核。
                # layer 全 token 遍历（Round WC，WB
                # 交叉残留）：此前只看每 layer 节
                # 点首 token 且 str() 强转，多余
                # token 里的 Edge.Cuts 漏判、非字
                # 符串值静默。现全部 token 参与
                # Edge.Cuts 判断，非字符串 token
                # 计 unknown（照核时由递归 layer
                # 分账计，整段跳过时在此计，不重
                # 复）。
                nested_layers = []
                nested_non_str = 0
                for layer_item in sub[1:]:
                    if not isinstance(layer_item, list) \
                            or not layer_item \
                            or str(layer_item[0]) \
                            != "layer":
                        continue
                    for token in layer_item[1:]:
                        if isinstance(token, str) and \
                                _signed_mm(token) is None \
                                and token.strip():
                            nested_layers.append(
                                token.strip())
                        else:
                            # 数值/空 layer token 分账
                            # （Round WR，WQ 交叉残
                            # 留）：数值/空 token 不
                            # 构成显式层名，无合法层
                            # 名时继承 dimension 的
                            # Edge.Cuts 照核并由递归
                            # layer 分账计；显式非
                            # Edge.Cuts 时整段跳过，
                            # 在此逐个计不静默、不与
                            # 递归双计。
                            nested_non_str += 1
                if not nested_layers or \
                        "Edge.Cuts" in nested_layers:
                    unknown += \
                        _edge_annotation_unknown_subnodes(
                            sub, "gr_text")
                else:
                    unknown += nested_non_str
        if kind in ("gr_text", "gr_text_box",
                    "fp_text_box") \
                and scalars == 0:
            unknown += 1
        if kind == "fp_text" and scalars < 2:
            # fp_text 文本槽必备性（XZ，XY
            # 交叉残留）：此前文本槽缺失
            # （只挂类型 user 或零标量）只
            # 入 footprint property 冲突
            # 账，板框账与 gr_text 缺文本
            # 计一口径不对称、板框文字缺
            # 失无从归因。现 scalars<2 计
            # 一入 board_edge 同账（类型/
            # 文本双缺仍一，单槽必备性一
            # 计）；property 冲突账另计不
            # 合并（两账逐项叠加，同既有
            # 分账口径），非 Edge.Cuts 不
            # 计数（调用方先筛 layer）。
            unknown += 1
        if kind in ("gr_text_box", "fp_text_box"):
            # text_box start/end/effects 节点
            # 必备性（Round WS）：WG/WH 只核
            # 在场角点值槽与 effects 内部，节
            # 点整体缺失整段静默——无 start/
            # end 的文本框外廓无从归因、无
            # effects 的字体声明偏差零信号
            # （KiCad 写出形态恒含三节点）。
            # 现缺失逐个计一入同账（空节点
            # 在场不计缺失、只计值槽畸形，
            # 同 WL 空槽口径）；margins 可选
            # 不虚构（WM 明示），非 Edge.Cuts
            # 不计数（调用方先筛 layer）。
            # uuid 必备性（Round XO）：XN
            # 只扩 gr_text/fp_text，text_box
            # 缺 uuid 此前整段静默——标注身
            # 份声明缺失无从归因（KiCad 写
            # 出形态恒含 uuid，同 XN 口径）。
            # 现缺失计一入同账（空/畸形
            # uuid 在场只计值槽畸形不叠加
            # 缺失、重复计一且内部照核）；
            # 旧版/第三方缺 uuid 只计披露
            # unknown、非 finding。
            # render_cache 必备性（Round
            # XQ）：WF 只核在场 render_cache
            # 内部，text_box 缺 render_cache
            # 此前整段静默——标注字形缓存声
            # 明缺失无从归因。官方写出条件
            # 明示（XR，XQ 交叉残留核官方
            # writer/格式文档）：render_cache
            # 为可选节点、仅 outline（非
            # stroke）字体写字形轮廓缓存，
            # 默认 KiCad stroke 字体缺失为
            # 官方合法形态；本账披露口径宽
            # 于写出条件、缺失一律计披露
            # unknown 非 finding，同 XN/XO
            # uuid 口径。现缺失计一入同账
            # （空/畸形在场只计内部畸形不叠
            # 加缺失、重复计一且内部照核）；
            # 旧版/第三方缺 render_cache 只
            # 计披露 unknown、非 finding。
            for required in ("start", "end",
                             "effects", "uuid",
                             "render_cache"):
                if not seen.get(required):
                    unknown += 1
        if kind in ("gr_text", "fp_text"):
            # gr_text/fp_text at/effects 节点
            # 必备性（Round WT）：WA/WB/WE 只
            # 核在场 at 值槽与 effects 内部，
            # 节点整体缺失整段静默——无 at 的
            # 板框文字位置无从归因、无 effects
            # 的字体声明偏差零信号（KiCad 写
            # 出形态恒含 at/effects，dimension
            # 嵌套 gr_text 同口径）。现缺失逐
            # 个计一入同账（空节点在场不计缺
            # 失、只计值槽畸形，同 WS 口径）；
            # 非 Edge.Cuts 不计数（调用方先筛
            # layer，嵌套显式非板框整段不核）。
            # uuid 必备性（Round XN）：WE 只
            # 核在场 uuid 值槽，dimension 嵌
            # 套 gr_text（及顶层 gr_text/
            # fp_text，共享口径同 WT）缺 uuid
            # 此前整段静默——标注身份声明缺
            # 失无从归因（KiCad 写出形态恒含
            # uuid，同 WO dimension 本体口
            # 径）。现缺失计一入同账（空/畸
            # 形 uuid 在场只计值槽畸形不叠加
            # 缺失，重复内部照核）；旧版/第
            # 三方缺 uuid 只计披露 unknown、
            # 非 finding。text_box uuid 必备
            # 性 Round XO 已扩（见 WS 段）。
            # render_cache 必备性（Round
            # XQ）：gr_text/fp_text（dimension
            # 嵌套 gr_text 递归同口径）缺
            # render_cache 此前整段静默，同
            # text_box 段 XQ 口径计一入同账
            # （官方仅 outline 字体写出、
            # stroke 缺失合法，披露口径宽于
            # 写出条件明示见 text_box 段）；
            # 旧版/第三方缺失只计披露
            # unknown、非 finding。
            for required in ("at", "effects",
                             "uuid", "render_cache"):
                if not seen.get(required):
                    unknown += 1
        if kind == "dimension":
            # dimension 专属值槽随 type 必备性
            # （Round WL）：WD 只核各值槽形态，
            # leader/center/radial 的专属槽缺失
            # 或错挂整段静默——radial 无
            # leader_length（引线长无从归因）、
            # leader/center 挂 height/
            # orientation/leader_length（线性/
            # radial 专属槽）、三类 pts 缺失或
            # 合法点不足（center 须中心点、
            # leader/radial 须起终两点）均零
            # 计数。现按首合法 type 逐项计同
            # 账：radial 缺 leader_length 计
            # 一，非专属槽逐个计一，pts 缺失
            # 计一、合法点不足计一（空 pts 已
            # 计一不叠加）；aligned/orthogonal
            # 口径不变（height/orientation 必
            # 备性不虚构，WD 明示），无合法
            # type 不猜专属集。条数/段表不变。
            # 空槽双计叠加口径明示（Round WM，
            # WL 交叉残留）：非专属判定按节点
            # 存在性（seen），空非专属槽（如
            # leader 的 (height)）值槽空计一
            # （WD）+ 非专属存在计一，两账叠
            # 加不合并；空专属槽（radial 的
            # (leader_length)）节点存在不计缺
            # 失、只计值槽空一。全畸形分账明示
            # （WN，WM 交叉残留）：pts 全节点合
            # 法点为零时只计畸形点逐个（+重复
            # pts 重复计），点不足/缺失不叠加；
            # 首合法 pts 在场才判点不足（WN 首
            # 合法胜仲裁）。valid_pts==0
            # 分账口径：pts 在场但合法点为零
            # 时畸形点逐个已计（WD），点不足
            # 不另计（0<valid<need 才计），空
            # pts 计一同理不叠加。
            dim_type = None
            for sub in item[1:]:
                if isinstance(sub, list) and sub \
                        and str(sub[0]) == "type" \
                        and len(sub) > 1 \
                        and str(sub[1]) in (
                            "aligned", "orthogonal",
                            "leader", "center",
                            "radial", "diameter"):
                    dim_type = str(sub[1])
                    break
            # dimension type/pts 必备性
            # （Round WP）：type 节点整体缺失
            # 此前整段静默（bogus type 计一、
            # 缺 type 零计数），aligned/
            # orthogonal/diameter 的 pts 缺失
            # 或合法点不足亦静默（WL 只扩
            # leader/center/radial）——标注类
            # 型与锚点声明偏差无从归因（KiCad
            # 规范 dimension 恒写 type 与 pts，
            # center 须一中心点、余须起终两
            # 点）。现缺 type 计一入同账（空/
            # 畸形 type 已计一不叠加，seen 在
            # 位；无合法 type 不猜 pts 必备
            # 集），有合法 type 时各类型 pts
            # 缺失计一、首合法 pts 合法点不足
            # 计一（无合法 type 不判 pts 必备
            # 性，全畸形/空 pts 分账同 WL/WN
            # 不叠加；WP 交叉残留收紧表述，
            # 「全类型」不含无合法 type 情形）。
            if not seen.get("type"):
                unknown += 1
            if dim_type in ("leader", "center",
                            "radial", "diameter"):
                if dim_type == "radial" and not seen.get(
                        "leader_length"):
                    unknown += 1
                nonspecific = (
                    ("height", "orientation")
                    if dim_type == "radial" else
                    ("height", "orientation",
                     "leader_length"))
                # 错挂槽逐节点计（Round XA）：
                # 此前按存在性只计一，重复错
                # 挂节点只计重复一、第二节点
                # 错挂本身静默。现按 seen 节
                # 点数逐个计（重复账另计不合
                # 并，aligned/orthogonal 同）。
                unknown += sum(
                    seen.get(slot, 0)
                    for slot in nonspecific)
            # dimension height/orientation 随
            # type 必备性（Round WR）：WL 只判
            # leader/center/radial 专属集，
            # aligned 缺 height（延伸线高无从
            # 归因）、orthogonal 缺 height/
            # orientation（方向无从归因）整段
            # 静默，aligned 错挂 orientation/
            # leader_length、orthogonal 错挂
            # leader_length、diameter 错挂三槽
            # 亦然（KiCad 写出形态：aligned
            # 恒写 height，orthogonal 恒写
            # height+orientation，diameter 三
            # 槽皆不写）。现缺必备槽逐个计一、
            # 错挂槽逐个计一入同账；空必备槽
            # 节点存在不计缺失、只计值槽空一
            # （同 WL 空专属槽口径），无合法
            # type 不猜必备集，非 Edge.Cuts
            # 不计数（调用方先筛）。
            if dim_type == "aligned":
                if not seen.get("height"):
                    unknown += 1
                unknown += sum(
                    seen.get(slot, 0) for slot in (
                        "orientation",
                        "leader_length"))
            elif dim_type == "orthogonal":
                if not seen.get("height"):
                    unknown += 1
                if not seen.get("orientation"):
                    unknown += 1
                unknown += seen.get(
                    "leader_length", 0)
            if dim_type is not None:
                pts_nodes = _children(item, "pts")
                if not pts_nodes:
                    unknown += 1
                else:
                    # pts 首合法胜仲裁（Round WN，
                    # Discovery DeepSeek 席残留）：
                    # 此前合法点数只看首 pts 节点，
                    # 畸形首 pts（合法点为零）后合
                    # 法 pts 的点不足不核——重复计
                    # 一在位但必备性判定被首节点阻
                    # 断。现取首个含合法点的 pts 节
                    # 点判点不足（同首合法胜口径），
                    # 全节点合法点为零仍不另计（畸
                    # 形点逐个已计，WM 分账不变）。
                    valid_pts = 0
                    for pts_node in pts_nodes:
                        valid_pts = sum(
                            1 for point_item
                            in pts_node[1:]
                            if isinstance(point_item, list)
                            and len(point_item) == 3
                            and str(point_item[0]) == "xy"
                            and _signed_mm(
                                point_item[1]) is not None
                            and _signed_mm(
                                point_item[2]) is not None)
                        if valid_pts:
                            break
                    need_pts = (
                        1 if dim_type == "center"
                        else 2)
                    if 0 < valid_pts < need_pts:
                        unknown += 1
                    # pts 合法点超需求逐个计
                    # （Round XA）：此前只判点
                    # 不足，center 挂两三点、其
                    # 余类型挂三点整段静默（WD
                    # 只计超三点）。现逐 pts 节
                    # 点计超需求点（与 WD 超三
                    # 分账不双计：每节点只计
                    # min(valid,3)-need 的正部，
                    # 超三部分 WD 已计）。
                    for pts_node in pts_nodes:
                        node_valid = sum(
                            1 for point_item
                            in pts_node[1:]
                            if isinstance(point_item, list)
                            and len(point_item) == 3
                            and str(point_item[0])
                            == "xy"
                            and _signed_mm(
                                point_item[1]) is not None
                            and _signed_mm(
                                point_item[2]) is not None)
                        unknown += max(
                            0, min(node_valid, 3)
                            - need_pts)
            # dimension format/style 节点必备性
            # （Round WM）：WC 只核两节点内部值
            # 槽，节点整体缺失整段静默——无
            # format 的单位/精度声明、无 style
            # 的箭头/线宽声明偏差无从归因（KiCad
            # 规范 dimension 恒写两节点）。现缺
            # format 计一、缺 style 计一入同账；
            # 空节点已计一不叠加（seen 在位），
            # 重复内部照核口径不变，非 Edge.Cuts
            # 不计数（调用方先筛 layer），条数/
            # 段表不变。版本口径明示（WN，WM 交
            # 叉残留）：必备性按现行 KiCad 写出
            # 形态（format/style/gr_text 恒写）；
            # 旧版或第三方写出缺节点时计披露
            # unknown 而非 finding，不改判定，
            # 归因时须带版本口径。
            if not seen.get("format"):
                unknown += 1
            if not seen.get("style"):
                unknown += 1
            # dimension gr_text 必备性（Round
            # WN）：嵌套标注文本此前只核在场时
            # 内部偏差，节点整体缺失整段静默
            # ——无文本的尺寸标注声明偏差无从
            # 归因（KiCad 规范 dimension 恒写
            # 嵌套 gr_text，同 WM format/style
            # 口径）。现缺 gr_text 计一入同账；
            # 在场但显式非 Edge.Cuts 层整段不
            # 核口径不变（seen 在位不计缺失），
            # 重复内部照核，非 Edge.Cuts
            # dimension 不计数（调用方先筛）。
            if not seen.get("gr_text"):
                unknown += 1
            # dimension 嵌套 gr_text effects
            # 必备性（Round WQ，WT 归并）：
            # WQ 在 dimension 层逐个核嵌套
            # gr_text 缺 effects 计一；WT 起
            # gr_text/fp_text at/effects 必备
            # 性在标注层统一计（嵌套递归同
            # 口径），dimension 层循环删除防
            # 双计。显式非 Edge.Cuts 嵌套整
            # 段不核、gr_text 整体缺失只计缺
            # gr_text 一不叠加，口径不变。
            # dimension layer/uuid 必备性（Round
            # WO）：layer/uuid 此前只核在场时值槽
            # 形态，uuid 节点整体缺失整段静默
            # （KiCad 规范 dimension 恒写 layer
            # 与 uuid，同 WM/WN 口径）。现缺 uuid
            # 计一入同账；缺 layer 由调用方分发
            # 处计（无 layer 时本函数不被调用，
            # 见 dimension 分发），此处 seen 无
            # layer 同计一防御直调。空/畸形节点
            # 已计一不叠加（seen 在位），重复内
            # 部照核，非 Edge.Cuts 不计数。
            if not seen.get("uuid"):
                unknown += 1
            if not seen.get("layer"):
                unknown += 1
        return unknown
    # 内联网名空白形态逐处计数（Round VJ）：
    # body 解析期 _net_name/zone net_name 汇入，
    # 板构造前合并入 netclass unknown 同账。
    inline_blank_by_net: dict[str, int] = {}
    # 跨类同网规则首绑定值（Round VC）：同网
    # 被多个 net_class 绑定异值时此前逐网取
    # 最大静默合并、冲突零披露。现异值逐声明
    # 计 unknown（最大值口径不变），同值不计。
    netclass_bound_values: dict[tuple[str, str], float] = {}
    # net_class 类名集（Round VF）：同名类重复
    # 声明此前同值时零信号、异值只计跨类冲
    # 突，类名重复本身不披露。现逐重复类计
    # unknown 入本类归因，绑定口径不变。
    netclass_seen_names: set[str] = set()
    # via_dia<via_drill 已计数网（Round VC）：
    # 类内组合已计者跨类合并后不重复计。
    netclass_via_impossible_counted: set[
        tuple[str, str]] = set()
    # 网名集预扫（Round UZ）：add_net 网名不在
    # 网表判定须与 net/net_class 节点序无关。
    # 声明网名预扫同 net 表首胜口径（Round
    # VI）：重复 net id 后声明名此前仍入声明
    # 集，add_net 绑后声明名通过在表检查、
    # 规则绑幻影网静默失效。现预扫按 id 首
    # 胜、空白去首尾，与下方 net 表同账。
    declared_net_names = set()
    _declared_net_ids = set()
    for child in root[1:]:
        if not isinstance(child, list) or len(child) <= 1 \
                or child[0] != "net":
            continue
        declared_id = _layer_id(child[1])
        if declared_id is None \
                or declared_id in _declared_net_ids:
            continue
        # 预扫与主表首胜口径统一（Round VJ，VI
        # 交叉残留）：首声明名为空/非标量时主表
        # nets[id]="" 首胜，后声明同 id 合法名
        # 此前仍入预扫声明集，add_net 绑后声明
        # 名通过在表检查、规则绑幽灵网静默失
        # 效。现 id 首现即占位，名仅首声明合法
        # 非空时入集，与主表同账。
        _declared_net_ids.add(declared_id)
        if len(child) > 2 and isinstance(child[2], str):
            declared_name = child[2].strip()
            if declared_name:
                declared_net_names.add(declared_name)
    # add_net 大小写异名归因（Round VH）：KiCad
    # 网名大小写敏感，add_net "gnd" 对声明网
    # "GND" 不绑定（规则不生效、unknown 已计），
    # 但此前 unknown 归因键为 "gnd"，zone
    # priority detail 按区网 "GND" 查无、逐区
    # 披露落空。唯一大小写折叠匹配时 unknown
    # 归因到声明网（仅披露归因、不改绑定）。
    declared_by_casefold: dict[str, set[str]] = {}
    for declared_name in declared_net_names:
        declared_by_casefold.setdefault(
            declared_name.casefold(), set()).add(declared_name)
    for child in root[1:]:
        if not child:
            continue
        if child[0] == "layers":
            for entry in child[1:]:
                if not isinstance(entry, list) or len(entry) < 2:
                    continue
                lid = _layer_id(entry[0])
                if lid is None:
                    continue
                name = str(entry[1])
                kind = str(entry[2]) if len(entry) > 2 else ""
                layer = KiCadLayer(lid, name, kind)
                layer_map[lid] = layer
                name_to_layer[name] = layer
        elif child[0] == "net":
            # net 表声明归一/重复计数（Round VI）：
            # 差分对端大小写/空白仲裁——声明名
            # " USB_P " 此前原样入表，zone/trace
            # 网名带空白、diff_pair 对端互认与
            # 规则绑定全落空且 unknown 零信号
            # （add_net 侧 VH 已归一，声明侧未
            # 收尾）；重复 net id 后声明静默覆盖
            # 先声明（zone 网名整段换名）、同名
            # 不同 id/缺名/多余 token/畸形 id 全
            # 静默。现空白去首尾入表且空白形态
            # 计 unknown 归因声明网，重复 id 首
            # 胜逐个计数，同名异 id/缺名/多余
            # token/畸形 id 逐项计数；大小写仍
            # 敏感不归一（同 VH 口径，异名对端
            # 不绑规则、unknown 逐网披露）。
            nid = _layer_id(child[1]) if len(child) >= 2 \
                else None
            raw_name = child[2] if len(child) > 2 else None
            net_name = raw_name.strip() \
                if isinstance(raw_name, str) else ""
            if nid is None:
                netclass_unknown_count += 1
                continue
            if not isinstance(raw_name, str) \
                    or (not net_name and nid != 0):
                netclass_unknown_count += 1
            elif raw_name != net_name and net_name:
                netclass_unknown_count += 1
                netclass_unknown_by_net[net_name] = \
                    netclass_unknown_by_net.get(
                        net_name, 0) + 1
            if len(child) > 3:
                netclass_unknown_count += len(child) - 3
                if net_name:
                    netclass_unknown_by_net[net_name] = \
                        netclass_unknown_by_net.get(
                            net_name, 0) + len(child) - 3
            if nid in nets:
                # 重复 (net 0 "") 豁免（Round VJ，
                # VI 交叉残留）：net 0 空名是 KiCad
                # 未连接网的规范声明，重复空声明
                # 无歧义、不计 unknown；net 0 带名
                # 或与已有名冲突照常计数。
                if not (nid == 0 and not nets[nid]
                        and not net_name):
                    netclass_unknown_count += 1
                    existing = nets[nid]
                    if existing:
                        netclass_unknown_by_net[existing] = \
                            netclass_unknown_by_net.get(
                                existing, 0) + 1
                continue
            if net_name and net_name in nets.values():
                netclass_unknown_count += 1
                netclass_unknown_by_net[net_name] = \
                    netclass_unknown_by_net.get(
                        net_name, 0) + 1
            nets[nid] = net_name
        elif child[0] == "setup":
            # board setup 全局规则（Round VR/VS/VT/VU/VV）：
            # 只认十二项声明，其余 setup 子节点
            # （stackup/pcbplotparams 等合法形态）
            # 不计数不猜。规则首合法胜，重复/缺值/
            # 多余 token/畸形值逐项计 board_setup_
            # unknown_count（多余 token 口径明示，
            # Round VS，VR 交叉残留：整项不绑定、
            # 合法值亦不取，后续合法同名声明照常
            # 绑定，不猜哪项为真值）；尺寸类零值
            # 畸形不阻断
            # 后续合法（同 VA），min_clearance 零
            # 合法绑定（同 VC）。重复 setup 节点
            # 本身计一、其内规则同口径仲裁。
            if seen_setup:
                board_setup_unknown_count += 1
            seen_setup = True
            for item in child[1:]:
                if not isinstance(item, list) or not item:
                    continue
                rule_name = str(item[0])
                if rule_name not in (
                        "min_clearance", "min_track_width",
                        "min_via_diameter", "min_via_drill",
                        "min_microvia_diameter",
                        "min_microvia_drill",
                        "min_copper_edge_clearance",
                        "min_hole_to_hole",
                        "min_hole_clearance",
                        "min_annular_width",
                        "pad_to_mask_clearance",
                        "solder_mask_min_width"):
                    continue
                if len(item) != 2:
                    board_setup_unknown_count += max(
                        1, len(item) - 2) if len(item) > 2 \
                        else 1
                    continue
                # pad_to_mask_clearance 负值合法
                # （Round VV）：阻焊开窗可小于焊
                # 盘，走带符号解析；其余尺寸类非
                # 负口径不变。
                value = _signed_mm(item[1]) \
                    if rule_name == \
                    "pad_to_mask_clearance" \
                    else _size_mm(item[1])
                if value is None or (
                        value == 0 and rule_name not in (
                            "min_clearance",
                            "min_copper_edge_clearance",
                            "min_hole_to_hole",
                            "min_hole_clearance",
                            "min_annular_width",
                            "pad_to_mask_clearance",
                            "solder_mask_min_width")):
                    board_setup_unknown_count += 1
                    continue
                if rule_name in setup_rules:
                    board_setup_unknown_count += 1
                    continue
                setup_rules[rule_name] = value * MIL_PER_MM
        elif child[0] == "net_class" and len(child) >= 2:
            # netclass 规则（Round TR clearance，TS 扩
            # diff_pair_gap/diff_pair_width/track_width）：
            # 逐网取最大声明值（mil）；单项畸形不猜、
            # 只跳过该项不连带其余规则。add_net 缺失
            # 的类不绑定任何网。diff_pair_* 只绑定同
            # 类内互为差分对的网，单侧声明不猜对端。
            # 未知/畸形形态逐项计数（Round UZ）：此
            # 前规则畸形整项静默跳过（首畸形还阻断
            # 后续合法同名规则）、未知子节点、add_
            # net 畸形/重复/网名不在网表全无信号。
            # 现计数披露，规则取首个合法值；本类未
            # 知数逐 add_net 网归因供 priority
            # detail 逐侧披露。
            class_unknown = 0
            known_class_children = {
                "clearance", "track_width", "diff_pair_gap",
                "diff_pair_width", "via_dia", "via_drill",
                "microvia_dia", "microvia_drill",
                "uvia_dia", "uvia_drill",
                "add_net"}
            class_name = child[1] if isinstance(
                child[1], str) else None
            # 类名/描述畸形（Round VG）：此前类名
            # 槽为规则子节点（整段无类名）、空/全
            # 空格类名、描述槽缺失或为规则子节点
            # 时规则照常绑定且 unknown 零信号，
            # priority detail 无从归因。现逐项计
            # unknown 入本类归因，绑定口径不变；
            # 类名/描述槽为未知子节点者已由下方
            # 未知子项计数，不重复计。描述位裸
            # 标量计数（Round VG，VF 交叉残
            # 留）：描述槽标量与已知规则名同名
            # （如 (net_class "C" clearance
            # ...)）是裸规则名被当描述吞掉、规
            # 则整条消失，计 unknown；其余标量
            # 串与合法描述不可区分（tokenizer
            # 不保留引号），按描述在场不计数。
            if class_name is None:
                if not child[1] or str(child[1][0]) \
                        in known_class_children:
                    class_unknown += 1
            elif not class_name.strip():
                class_unknown += 1
            if len(child) < 3:
                class_unknown += 1
            elif isinstance(child[2], list) and (
                    not child[2] or str(child[2][0])
                    in known_class_children):
                class_unknown += 1
            elif isinstance(child[2], str) and child[2] \
                    in known_class_children:
                class_unknown += 1
            if class_name is not None:
                if class_name in netclass_seen_names:
                    class_unknown += 1
                else:
                    netclass_seen_names.add(class_name)
            for item in child[1:]:
                if isinstance(item, list) and item \
                        and str(item[0]) \
                        not in known_class_children:
                    class_unknown += 1
            # 标量未知子项（Round VF）：类名/描述
            # 之后的裸标量（未知词、裸规则名、
            # 多余描述串）此前整项静默忽略，规
            # 则以裸词形态出现时整条消失零信
            # 号。逐标量计 unknown，绑定不变。
            scalar_start = 3 if len(child) > 2 \
                and isinstance(child[2], str) else 2
            for item in child[scalar_start:]:
                if not isinstance(item, list):
                    class_unknown += 1
            add_nets = []
            net_attribution: dict[str, str] = {}
            for add_child in _children(child, "add_net"):
                if len(add_child) <= 1 or not isinstance(
                        add_child[1], str) \
                        or not add_child[1].strip():
                    class_unknown += 1
                    continue
                if len(add_child) > 2:
                    # 额外 token 逐个计（Round VF，
                    # 同 wire xy 口径）：此前多余
                    # token 无论几个只计 1。
                    class_unknown += len(add_child) - 2
                # add_net 空白归一（Round VH）：此前
                # " GND " 原样入绑定表与归因键，
                # clearance 绑到幻影网名不生效、
                # unknown 归因 zone detail 查无。
                # 现去首尾空白绑定/归因，空白形态
                # 本身计 unknown 披露不静默。
                net_name = add_child[1].strip()
                if add_child[1] != net_name:
                    class_unknown += 1
                if net_name in add_nets:
                    class_unknown += 1
                    continue
                # 声明集为空不短路（Round VJ，VI 交
                # 叉残留幽灵绑定）：首声明全畸形/
                # 空名时声明集为空，此前在表检查整
                # 段跳过，add_net 绑幽灵网零信号。
                if net_name not in declared_net_names:
                    class_unknown += 1
                    casefold_matches = declared_by_casefold.get(
                        net_name.casefold(), set())
                    if len(casefold_matches) == 1:
                        net_attribution[net_name] = \
                            next(iter(casefold_matches))
                add_nets.append(net_name)
            add_net_set = set(add_nets)

            def rule_mm(rule_name: str,
                        *aliases: str) -> float | None:
                nonlocal class_unknown
                # 旧版别名（Round VQ）：uvia_dia/
                # uvia_drill 与 microvia_* 同规则，
                # 两形态声明合并逐项校验、重复计
                # 数同口径，首合法胜。别名同值重
                # 复不计（Round VR，VQ 交叉残留）：
                # 规范名与别名同值并存是版本迁移
                # 形态、无歧义，仅值冲突时计重复；
                # 同形态重复照常计数。
                canonical_children = _children(
                    child, rule_name)
                rule_children = canonical_children
                for alias in aliases:
                    rule_children = rule_children + \
                        _children(child, alias)
                if len(rule_children) > 1:
                    class_unknown += len(rule_children) - 1
                canonical_legal: float | None = None
                alias_legal_values: list[float] = []
                # 全声明校验（Round VF）：此前首合
                # 法声明即 return，后续重复声明的
                # 畸形值/额外 token 不再计数，额
                # 外 token 无论几个只计 1。现逐
                # 声明校验计数（重复本身另计，
                # 同首畸形口径），绑定仍首合法胜。
                first_value: float | None = None
                for rule_index, rule_child in enumerate(
                        rule_children):
                    if len(rule_child) <= 1:
                        class_unknown += 1
                        continue
                    if len(rule_child) > 2:
                        class_unknown += len(rule_child) - 2
                    value = _size_mm(rule_child[1])
                    if value is None:
                        class_unknown += 1
                        continue
                    if value == 0 and rule_name not in (
                            "clearance", "diff_pair_gap"):
                        # 尺寸类规则零声明（Round VA
                        # via，VB 扩 track/diff width）：
                        # 零宽/零孔径物理不可能，此前
                        # 零值入表、判定恒不触发且阻
                        # 断后续合法声明，规则静默消
                        # 失。按畸形计数，后续合法补
                        # 位；只有零声明时不入表、
                        # unknown 逐区披露。
                        # clearance/diff_pair_gap 零
                        # 语义（Round VC，VB 交叉残留
                        # 核规范）：两者是最小间距约
                        # 束而非尺寸，0 是合法最小值
                        # （KiCad custom rule clearance
                        # min 甚至可为负以允许重叠，
                        # docs.kicad.org 约束帮助；
                        # board min_clearance 默认亦
                        # 为 0），VB 一并按畸形是误
                        # 伤。现恢复绑定：零入表为
                        # 0.0（判定阈值取 max 不降低
                        # 全局门槛），重复声明首胜同
                        # 其它规则。
                        class_unknown += 1
                        continue
                    if first_value is None:
                        first_value = value
                    if rule_index < len(canonical_children):
                        if canonical_legal is None:
                            canonical_legal = value
                    else:
                        alias_legal_values.append(value)
                if canonical_legal is not None and \
                        canonical_legal in alias_legal_values:
                    # 别名同值重复豁免一格（Round
                    # VR）：上方重复计数含别名声明，
                    # 同值无冲突不计；别名异值/同形
                    # 态重复计数不变。
                    class_unknown -= 1
                return first_value

            via_rule_mm: dict[str, float] = {}
            # 跨类冲突逐网精确归因（Round VD，VC
            # 交叉残留）：冲突 unknown 只归冲突网
            # 本身，不经 class_unknown 全额摊派
            # 本类全部 add_net（此前同类无冲突网
            # 的 zone detail 亦带冲突计数）。
            # 叠加口径（Round VE，VD 交叉残
            # 留）：同类同时有 class_unknown
            # （摊派全部 add_net）与 precise
            # 冲突时，冲突网 by_net 为两者叠
            # 加、无冲突网只得摊派，板级计数
            # 为两者之和不重复。
            precise_unknown_by_net: dict[str, int] = {}
            for rule_name, table, pair_only, aliases in (
                    ("clearance", net_clearances, False, ()),
                    ("track_width", net_track_widths,
                     False, ()),
                    ("diff_pair_gap", net_diff_pair_gaps,
                     True, ()),
                    ("diff_pair_width",
                     net_diff_pair_widths, True, ()),
                    ("via_dia", net_via_dias, False, ()),
                    ("via_drill", net_via_drills, False, ()),
                    ("microvia_dia", net_microvia_dias,
                     False, ("uvia_dia",)),
                    ("microvia_drill", net_microvia_drills,
                     False, ("uvia_drill",))):
                value_mm = rule_mm(rule_name, *aliases)
                if value_mm is None:
                    continue
                if rule_name in (
                        "via_dia", "via_drill",
                        "microvia_dia", "microvia_drill"):
                    via_rule_mm[rule_name] = value_mm
                for net_name in add_nets:
                    if pair_only and _diff_pair_counterpart(
                            net_name) not in add_net_set:
                        # diff 对端缺失（Round VA）：
                        # 规则声明在场但对端不在同类
                        # add_net（或网名非差分形态）
                        # 此前静默不绑定、间隙/线宽规
                        # 则消失零披露。逐未绑定网计
                        # unknown 入逐区归因，不猜对端
                        # 绑定。
                        class_unknown += 1
                        continue
                    bound_key = (rule_name, net_name)
                    bound_value = netclass_bound_values.get(
                        bound_key)
                    if bound_value is None:
                        netclass_bound_values[bound_key] = \
                            value_mm
                    elif abs(bound_value - value_mm) > 1e-9:
                        # 跨类同网异值冲突（Round
                        # VC）：逐声明计 unknown，
                        # 判定仍取最大值不猜哪类为
                        # 准；同值重复绑定不计。首
                        # 绑定值不更新，后续与首值
                        # 异者逐个计。归因逐网精确
                        # （Round VD，VC 交叉残
                        # 留）：只入冲突网 by_net，
                        # 不摊派本类其余 add_net。
                        precise_unknown_by_net[net_name] = \
                            precise_unknown_by_net.get(
                                net_name, 0) + 1
                    table[net_name] = max(
                        table.get(net_name, 0.0),
                        value_mm * MIL_PER_MM)
            for dia_name, drill_name in (
                    ("via_dia", "via_drill"),
                    ("microvia_dia", "microvia_drill")):
                if via_rule_mm.get(dia_name) is not None \
                        and via_rule_mm.get(drill_name) \
                        is not None \
                        and via_rule_mm[dia_name] \
                        < via_rule_mm[drill_name]:
                    # via_dia < via_drill（Round VA，
                    # VQ 扩 microvia）：物理不可能的
                    # 规则组合此前静默接受。计
                    # unknown 披露，两规则照常绑定
                    # 判定不猜修正。
                    class_unknown += 1
                    netclass_via_impossible_counted.update(
                        (dia_name, net_name)
                        for net_name in add_nets)
            netclass_unknown_count += class_unknown
            netclass_unknown_count += sum(
                precise_unknown_by_net.values())
            for net_name, count in \
                    precise_unknown_by_net.items():
                attributed = net_attribution.get(
                    net_name, net_name)
                netclass_unknown_by_net[attributed] = \
                    netclass_unknown_by_net.get(
                        attributed, 0) + count
            if class_unknown:
                # 逐网摊派口径（Round VA，UZ 交叉
                # 残留明示）：本类未知数（跨类冲突
                # 除外，Round VD 精确归因）全额归
                # 因每个 add_net（不分摊），供
                # priority detail 逐侧披露该区网
                # 所属类的未知总量；by_net 各网之
                # 和可大于板级 netclass_unknown_
                # count，非重复计数错误。
                # 摊派归因限定（Round VI，VH 交叉
                # 残留）：同类同时有大小写异名条
                # 目（gnd 归因 GND）与精确条目
                # （GND）时，此前两条目各摊派一
                # 遍 class_unknown 到同一声明网，
                # by_net 双倍于板级计数。现归因
                # 目标去重，同一声明网每类只摊派
                # 一遍；精确+空白重复条目不在
                # add_nets 内（重复已跳过）口径
                # 不变。
                for attributed in dict.fromkeys(
                        net_attribution.get(net_name, net_name)
                        for net_name in add_nets):
                    netclass_unknown_by_net[attributed] = \
                        netclass_unknown_by_net.get(
                            attributed, 0) + class_unknown
        elif child[0] == "net_class":
            # 无类名整段（Round VG）：(net_class)
            # 此前 len<2 整段静默跳过零信号。计
            # unknown 披露；无 add_net 不虚构逐
            # 区归因。
            netclass_unknown_count += 1

    # 跨类 via 组合（Round VC）：via_dia 与
    # via_drill 分属不同类、同网合并后 dia<
    # drill 此前类内检查看不见、静默接受。合
    # 并后逐网复核，未在类内计数者计 unknown
    # 并逐网归因（priority detail 披露），判
    # 定照常绑定不猜修正。
    for dia_name, dia_table, drill_table in (
            ("via_dia", net_via_dias, net_via_drills),
            ("microvia_dia", net_microvia_dias,
             net_microvia_drills)):
        for net_name, dia_mil in dia_table.items():
            drill_mil = drill_table.get(net_name)
            if drill_mil is not None \
                    and dia_mil < drill_mil \
                    and (dia_name, net_name) not in \
                    netclass_via_impossible_counted:
                netclass_unknown_count += 1
                netclass_unknown_by_net[net_name] = \
                    netclass_unknown_by_net.get(
                        net_name, 0) + 1

    for dia_rule, drill_rule in (
            ("min_via_diameter", "min_via_drill"),
            ("min_microvia_diameter",
             "min_microvia_drill")):
        if setup_rules.get(dia_rule, 0.0) \
                and setup_rules.get(drill_rule, 0.0) \
                and setup_rules[dia_rule] \
                < setup_rules[drill_rule]:
            # setup via 组合不可能（Round VR/VS）：
            # 同 netclass via_dia<via_drill 口径计
            # 数披露，两声明照常入判定取大。
            board_setup_unknown_count += 1

    all_copper_ids = tuple(layer.id for layer in layer_map.values()
                           if layer.is_copper)

    pads: list[Pad] = []
    footprints: list[FootprintPlacement] = []
    traces: list[Trace] = []
    vias: list[Via] = []
    zones: list[Zone] = []

    def copper_ids_for_layer_names(layer_names: Sequence[str]) -> tuple[int, ...]:
        if "*.Cu" in layer_names:
            return all_copper_ids
        ids = []
        for name in layer_names:
            layer = name_to_layer.get(name)
            if layer is not None and layer.is_copper:
                ids.append(layer.id)
        # Preserve the source order but remove duplicates.
        out: list[int] = []
        for layer_id in ids:
            if layer_id not in out:
                out.append(layer_id)
        return tuple(out)

    def copper_names_for_ids(ids: Sequence[int]) -> tuple[str, ...]:
        by_id = {layer.id: layer for layer in layer_map.values()}
        return tuple(by_id[i].name for i in ids if i in by_id)

    def _trace_net(child):
        # segment/arc net 声明仲裁（Round WJ）：
        # 此前只取首个 (net ...) 节点——重复静
        # 默丢弃，畸形首节点阻断后续合法整条走
        # 线消失（铜判定假绿），小数/负 id 经
        # float 截断静默改写网归属，未知 id 绑
        # 幻影网或无名整条消失、缺节点整条消失
        # 全零信号。现按文档序首合法 id 胜（同
        # WH/WI pad/via net 口径），逐项计
        # trace_net_unknown_count：畸形 id 计一
        # 不绑定不阻断后续合法（多余 token 逐个
        # 同计），重复节点计一且内部照核（未知
        # id 另计一，多余/冲突/空白经 _net_name
        # 计 netclass unknown 同账），未知 id 计
        # 一内联名照绑保守入判定；缺节点计一
        # （走线须连网），net 0 空名合法绑定后
        # 按空名口径丢弃不计数。仲裁先于几何/
        # 宽度/层畸形跳过，整条丢弃时 net 声明
        # 偏差仍有信号（同 WA/WB/WI）。
        # 重复计数不对称口径明示（Round WK，WJ
        # 交叉残留）：「重复」只在已绑定后又来
        # 合法节点时计一；畸形节点只计畸形本
        # 身（+多余 token 逐个），不另计重复，
        # 首畸形后合法照绑不计重复（pad/via
        # net、trace width/layer 同口径）。
        # 畸形节点内联名不入 netclass 账（同
        # 残留明示）：id 不可解析时无声明名可
        # 比对冲突/空白，内联名不经 _net_name
        # 核，偏差只计 trace_net 账（畸形一+
        # 多余逐个）；合法重复节点内联名照经
        # _net_name 计 netclass 同账。
        # 重复+多余/空白叠加口径明示（Round
        # WL，WK 交叉残留）：合法重复节点计
        # trace_net 重复一，其多余 token/内
        # 联名冲突/空白形态另经 _net_name 计
        # netclass unknown，两账叠加不合并抵
        # 销（重复+多余 = trace 一 + netclass
        # 一，重复+冲突+多余 = trace 一 +
        # netclass 二）；首节点空白内联名计
        # netclass 一、后续合法重复计 trace
        # 一，同样跨账叠加。pad/via net 同口
        # 径。
        unknown = 0
        nid = None
        net = None
        bound = False
        net_nodes = _children(child, "net")
        if not net_nodes:
            unknown += 1
        for net_node in net_nodes:
            cand = _strict_net_id(net_node)
            if cand is None:
                unknown += 1 + max(
                    0, len(net_node) - 3)
                continue
            if bound:
                unknown += 1
                if cand not in nets:
                    unknown += 1
                _net_name(
                    net_node, nets,
                    inline_blank_by_net)
                continue
            bound = True
            nid = cand
            if cand not in nets:
                unknown += 1
            net = _net_name(
                net_node, nets,
                inline_blank_by_net)
        return nid, net, unknown

    def _trace_width_layer(child):
        # segment/arc width/layer 声明仲裁
        # （Round WK）：此前只取首个 (width ..)/
        # (layer ..) 节点——重复静默首胜，畸形
        # 首节点（width bogus/负值、layer 未知
        # 名）阻断后续合法整条走线消失（铜判定
        # 假绿），多余 token/缺节点零信号，
        # layer 经 str() 强转、空白层名不绑、
        # 非铜层（Edge.Cuts）反照绑成走线入判
        # 定。现按文档序首合法胜（同 WJ trace
        # net 口径），逐项计 trace_width/layer_
        # unknown_count：width 只认有限非负界
        # 内数（零宽合法同 _size_mm 口径），
        # layer 只认板层表内铜层名（空白去空白
        # 绑定计一，未知/非铜/非字符串计一不
        # 绑不猜）；畸形计一不绑定不阻断后续合
        # 法（多余 token 逐个同计），重复计一
        # 且内部照核，缺节点计一（走线须声明宽
        # 度与铜层）。仲裁先于几何畸形跳过，整
        # 条丢弃时声明偏差仍有信号（同 WJ）。
        # 重复不对称同 net 口径（Round WK，WJ
        # 交叉残留明示）：已绑定后合法节点才计
        # 重复一，畸形节点只计畸形本身不另计
        # 重复，首畸形后合法不计重复。
        width = None
        width_unknown = 0
        width_nodes = _children(child, "width")
        if not width_nodes:
            width_unknown += 1
        for node in width_nodes:
            vals = node[1:]
            cand = _size_mm(vals[0]) if vals else None
            extra = max(0, len(vals) - 1)
            if cand is None:
                width_unknown += 1 + extra
                continue
            if width is not None:
                width_unknown += 1 + extra
                continue
            width = cand
            width_unknown += extra
        layer = ""
        lid = None
        layer_unknown = 0
        layer_nodes = _children(child, "layer")
        if not layer_nodes:
            layer_unknown += 1
        for node in layer_nodes:
            vals = node[1:]
            extra = max(0, len(vals) - 1)
            token = vals[0] if vals else None
            name = token.strip() if isinstance(
                token, str) else ""
            layer_def = name_to_layer.get(name) \
                if name else None
            if layer_def is None \
                    or not layer_def.is_copper:
                layer_unknown += 1 + extra
                continue
            if token != name:
                layer_unknown += 1
            if lid is not None:
                layer_unknown += 1 + extra
                continue
            layer = name
            lid = layer_def.id
            layer_unknown += extra
        return (width, layer, lid,
                width_unknown, layer_unknown)

    def _trace_point(child, name):
        # segment/arc start/end/mid 声明仲裁
        # （Round WM）：此前只取首个节点经
        # _coord 解析——重复静默首胜，畸形首节
        # 点 (start bogus 0) (start 0 0) 阻断后
        # 续合法整条走线消失（铜判定假绿），多
        # 余 token/缺节点零信号。现按文档序首
        # 合法胜（同 WL via at 口径），逐项计
        # trace_point_unknown_count：坐标分量
        # 缺失/畸形/超界逐槽计且不阻断后续合
        # 法，多余 token 逐个计，重复计一且内
        # 部照核，缺节点计一（segment 须
        # start/end、arc 另须 mid）。仲裁先于
        # net 空名丢弃，整条丢弃时端点偏差仍
        # 有信号；无合法坐标仍整条丢弃不猜。
        point = None
        unknown = 0
        nodes = _children(child, name)
        if not nodes:
            unknown += 1
        # 重复计数独立于合法点（Round WR，
        # DeepSeek 席 B2）：此前重复计一门
        # 控于已绑合法点，双畸形/畸形+合法
        # 的重复声明不计。现重复按 N-1 独
        # 立计，内部畸形逐槽照计，首合法胜
        # 绑定口径不变。
        unknown += max(0, len(nodes) - 1)
        for node in nodes:
            vals = node[1:]
            coords = [
                _signed_mm(vals[i])
                if i < len(vals) else None
                for i in (0, 1)]
            bad = sum(1 for c in coords
                      if c is None)
            unknown += bad
            unknown += max(0, len(vals) - 2)
            if not bad and point is None:
                point = Point(coords[0], coords[1])
        return point, unknown

    def _trace_unknown_subnodes(child, kind):
        # segment/arc 未知子节点完整性披露
        # （Round WN）：net/width/layer/端点仲
        # 裁（WJ/WK/WM）只核已知节点，未知附
        # 属子节点与裸标量整段静默——(bogus 1)/
        # stray 声明偏差零信号。现逐项计
        # trace_unknown_count：合法附属 segment
        # start/end、arc 另 mid，及 width/
        # layer/net/uuid/locked/tstamp；未知子
        # 节点/裸标量/空节点逐个计，uuid 只认
        # 单非空非数值字符串、locked 只认裸声
        # 明或 yes/no、tstamp 只认单 token，值
        # 槽畸形计一、多余 token 逐个计，重复
        # uuid/locked/tstamp 计一且内部照核。
        # 已知节点重复/畸形已在各自仲裁账计，
        # 此处不叠加；绑定口径不变。
        allowed = {"start", "end", "width",
                   "layer", "net", "uuid",
                   "locked", "tstamp"}
        if kind == "arc":
            allowed.add("mid")
        unknown = 0
        seen = {}
        for sub in child[1:]:
            if not isinstance(sub, list) or not sub:
                unknown += 1
                continue
            name = str(sub[0])
            if name not in allowed:
                unknown += 1
                continue
            if name not in ("uuid", "locked",
                            "tstamp"):
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                unknown += 1
            vals = sub[1:]
            if name == "uuid":
                # uuid 数值串口径明示（Round WO，
                # WN 交叉残留）：sexpr 原子皆字符
                # 串、引号不可区分，纯数值串（含
                # 带引号形态）经 _signed_mm 判定
                # 计畸形；真实 uuid 含连字符/字母
                # 不误伤，全数字 uuid 形态只计披
                # 露 unknown 不改绑定。
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) is not None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "locked":
                # locked 裸声明合法口径明示
                # （Round WP，WO 交叉残留）：
                # (locked) 无值槽为 KiCad 旧式
                # 裸声明合法不计数，(locked
                # yes/no) 同合法；其余首值计
                # 畸形一、多余逐个计。
                if vals and str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            else:
                # tstamp 空字符串 token 计畸形
                # （Round WO，WN 交叉残留）：此前
                # (tstamp "") 空串照单 token 放行
                # 零计数；空/纯空白串同缺值计一，
                # 数值/非空串 token 合法不变。
                if not vals or isinstance(
                        vals[0], list) or (
                        isinstance(vals[0], str)
                        and not vals[0].strip()):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
        return unknown

    def _via_unknown_subnodes(child):
        # via 未知子节点完整性披露（Round WO）：
        # drill/layers/net/at/size 仲裁（WA/WB/
        # WI/WL）只核已知节点，未知附属子节点
        # 与空节点整段静默——(bogus 1)/() 声明
        # 偏差零信号，uuid/locked/tstamp/free
        # 值槽畸形亦然（WN 只扩 segment/arc）。
        # 现逐项计 via_unknown_count：合法附属
        # at/size/drill/layers/net/uuid/locked/
        # tstamp/free；未知子节点/空节点逐个
        # 计，uuid 只认单非空非数值字符串、
        # locked 只认裸声明或 yes/no、tstamp
        # 只认单 token、free 只认裸声明，值槽
        # 畸形计一、多余 token 逐个计，重复
        # uuid/locked/tstamp/free 计一且内部照
        # 核。已知节点重复/畸形已在各自仲裁账
        # 计，此处不叠加；裸标量计 via_unknown
        # _type 账不叠加；绑定口径不变。仲裁先
        # 于整 via 丢弃，丢弃时偏差仍有信号。
        allowed = {"at", "size", "drill",
                   "layers", "net", "uuid",
                   "locked", "tstamp", "free"}
        unknown = 0
        seen = {}
        for sub in child[1:]:
            if not isinstance(sub, list):
                continue
            if not sub:
                unknown += 1
                continue
            name = str(sub[0])
            if name not in allowed:
                unknown += 1
                continue
            if name not in ("uuid", "locked",
                            "tstamp", "free"):
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                unknown += 1
            vals = sub[1:]
            if name == "uuid":
                # uuid 数值串口径明示（Round WO，
                # WN 交叉残留）：sexpr 原子皆字符
                # 串、引号不可区分，纯数值串（含
                # 带引号形态）经 _signed_mm 判定
                # 计畸形；真实 uuid 含连字符/字母
                # 不误伤，全数字 uuid 形态只计披
                # 露 unknown 不改绑定。
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) is not None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "locked":
                # locked 裸声明合法口径明示
                # （Round WP，WO 交叉残留）：
                # (locked) 无值槽为 KiCad 旧式
                # 裸声明合法不计数，(locked
                # yes/no) 同合法；其余首值计
                # 畸形一、多余逐个计。
                if vals and str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "free":
                # free 裸声明合法口径明示
                # （Round WP，WO 交叉残留）：
                # (free) 无值槽为 via 自由角度
                # 裸声明合法不计数，任一值槽
                # token 逐个计畸形。
                unknown += len(vals)
            else:
                # tstamp 空字符串 token 计畸形
                # （Round WO，WN 交叉残留）：此前
                # (tstamp "") 空串照单 token 放行
                # 零计数；空/纯空白串同缺值计一，
                # 数值/非空串 token 合法不变。
                if not vals or isinstance(
                        vals[0], list) or (
                        isinstance(vals[0], str)
                        and not vals[0].strip()):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
        return unknown

    def _pad_unknown_subnodes(pad_child):
        # pad 未知子节点完整性披露（Round WP）：
        # layers/net/at/size/drill/clearance/
        # margins/options/primitives/padstack
        # 仲裁只核已知节点，未知附属子节点、
        # 裸标量与空节点整段静默——(bogus 1)/
        # stray/() 声明偏差零信号，uuid/
        # locked/tstamp 值槽畸形亦然（WN/WO
        # 只扩 segment/arc/via）。现逐项计
        # pad_unknown_count：合法附属 at/size/
        # layers/net/drill/clearance/
        # roundrect_rratio/rect_delta/options/
        # primitives/padstack/solder_mask_
        # margin/solder_paste_margin/solder_
        # paste_margin_ratio/uuid/locked/
        # tstamp/pinfunction/pintype/property/
        # zone_connect/thermal_width/thermal_
        # gap/remove_unused_layers/keep_end_
        # layers；未知子节点/裸标量/空节点逐
        # 个计，uuid 只认单非空非数值字符串、
        # locked 只认裸声明或 yes/no、tstamp
        # 只认单 token，值槽畸形计一、多余
        # token 逐个计，重复 uuid/locked/
        # tstamp 计一且内部照核。已知节点重
        # 复/畸形已在各自仲裁账计，此处不叠
        # 加；绑定口径不变。头三槽 id/type/
        # shape 不在此核（type 未知另账 VR）。
        # chamfer_ratio/chamfer/die_length
        # 合法入集（Round WQ，WP 交叉残
        # 留）：倒角矩形焊盘恒写前二、键合
        # 焊盘写 die_length，此前误计未知；
        # offset 只在 drill 内合法、pad 直
        # 挂 (offset ...) 仍计未知一。裸标
        # 量双计口径明示（WQ）：头槽 type
        # 裸标量只入 VR type 账、头后裸标
        # 量只入本账，同一 token 不双计；
        # 头后裸标量形如 type 名亦只计本账
        # 一、不再入 type 账。
        allowed = {
            "at", "size", "layers", "net",
            "drill", "clearance",
            "roundrect_rratio", "rect_delta",
            "chamfer_ratio", "chamfer",
            "die_length",
            "options", "primitives", "padstack",
            "solder_mask_margin",
            "solder_paste_margin",
            "solder_paste_margin_ratio",
            "uuid", "locked", "tstamp",
            "pinfunction", "pintype", "property",
            "zone_connect", "thermal_width",
            "thermal_gap", "remove_unused_layers",
            "keep_end_layers"}
        unknown = 0
        seen = {}
        # pad 头槽移位核查（Round WR，
        # DeepSeek 席 B4）：此前只核
        # pad_child[4:]，头三槽（编号/
        # type/shape）被列表节点占位时整
        # 节点被吞（如 shape 槽 (at 0 0)
        # 零计数照绑）。现头槽列表元素逐
        # 个计 pad_unknown，移位标量在
        # [4:] 照计不合并，绑定口径不变。
        unknown += sum(
            1 for head in pad_child[1:4]
            if isinstance(head, list))
        # pad 头三槽畸形标量取值核查（Round
        # WS，WR 交叉残留）：列表占位已计，
        # 标量取值此前只核 type（VR 另账
        # footprint_unknown_pad_type，不双
        # 计）——shape 未知标量整焊盘无铜
        # 静默、编号纯空白照绑。现 shape
        # 标量不在 rect/circle/oval/
        # roundrect/trapezoid/custom 集计
        # 一（大小写不敏感同绑定口径，列表
        # 槽已计不叠加），编号纯空白计一
        # （空串为无名焊盘合法不计）；绑定
        # 口径不变。
        if len(pad_child) > 1 and isinstance(
                pad_child[1], str) \
                and pad_child[1] \
                and not pad_child[1].strip():
            unknown += 1
        if len(pad_child) > 3 and not isinstance(
                pad_child[3], list) and str(
                pad_child[3]).lower() not in (
                    "rect", "circle", "oval",
                    "roundrect", "trapezoid",
                    "custom"):
            unknown += 1
        for sub in pad_child[4:]:
            if not isinstance(sub, list) or not sub:
                unknown += 1
                continue
            name = str(sub[0])
            if name not in allowed:
                unknown += 1
                continue
            if name not in ("uuid", "locked",
                            "tstamp", "zone_connect",
                            "thermal_width",
                            "thermal_gap",
                            "remove_unused_layers",
                            "keep_end_layers",
                            "pinfunction", "pintype",
                            "property",
                            "chamfer_ratio", "chamfer",
                            "die_length"):
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                unknown += 1
            vals = sub[1:]
            if name == "zone_connect":
                # pad zone_connect/thermal 值槽
                # 完整性（Round WX）：三节点此
                # 前只在白名单、值槽畸形整段静
                # 默（footprint 级 WT 已核、pad
                # 级未扩）。现同 WT 口径逐项计
                # pad_unknown：zone_connect 只
                # 认单 0-3 整数模式（整值形态
                # 1.0/1e0 合法不收紧，-0.0 与
                # 模式 0 等值合法明示，WY WX
                # 交叉残留），thermal_
                # width/thermal_gap 只认单非负
                # 有限数；缺槽/畸形计一、多余
                # 逐个计，重复计一且内部照核。
                # 绑定口径不变（pad 级覆铜连接
                # 模式不入几何判定）。
                mode = _signed_mm(vals[0]) \
                    if vals else None
                if mode is None or mode != int(mode) \
                        or not 0 <= mode <= 3:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name in ("thermal_width",
                          "thermal_gap"):
                if not vals or _size_mm(
                        vals[0]) is None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name in ("remove_unused_layers",
                          "keep_end_layers"):
                # pad 层保留旗标值槽完整性
                # （Round WY）：两节点此前只在
                # 白名单、值槽畸形整段静默。同
                # locked/旗标口径只认裸声明或
                # 单 yes/no（值槽在场只认
                # yes/no，true/false/1/0 等
                # 异形态不认、计畸形一，WZ WY
                # 交叉残留注释明示），多余逐
                # 个计，重复计一且内部照核；
                # 绑定口径不变（不入几何判定）。
                if vals and str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name in ("pinfunction", "pintype"):
                # pad pinfunction/pintype 值槽
                # 完整性（Round WY）：两节点此
                # 前只在白名单、值槽畸形整段静
                # 默。现只认单字符串槽（空串/
                # 纯数值文本合法，缺槽/列表槽计
                # 一、多余逐个计），重复计一且
                # 内部照核；绑定口径不变。
                if not vals or isinstance(
                        vals[0], list):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "property":
                # pad property 值槽完整性
                # （Round XB）：节点此前只在
                # 白名单、值槽整段静默——
                # (property bogus_token)/空
                # 节点/多余/重复/列表槽均零
                # 计数。现只认单 pad_prop_*
                # 枚举 token（bga/fiducial_
                # glob/fiducial_loc/
                # testpoint/heatsink/
                # castellated，none 为无属
                # 性声明同合法），缺槽/未知/
                # 列表槽计一、多余逐个计，
                # 重复计一且内部照核；绑定
                # 口径不变（不入几何判定）。
                # 枚举集按 KiCad 官方文件格
                # 式文档核对（Round XC，XB
                # 交叉残留）：本地基准 token
                # 为 pad_prop_fiducial_loc
                # （XB 误写 fiducial_local，
                # 现修正、误写形态计未知），
                # pad_prop_mechanical 不在官
                # 方枚举集、计未知一。列表槽
                # 经 str() 形态与枚举集必不
                # 等、计一，无需 isinstance
                # 前置守卫（同账口径）。
                if not vals or str(vals[0]) not in (
                        "pad_prop_bga",
                        "pad_prop_fiducial_glob",
                        "pad_prop_fiducial_loc",
                        "pad_prop_testpoint",
                        "pad_prop_heatsink",
                        "pad_prop_castellated",
                        "none"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name in ("chamfer_ratio",
                          "die_length"):
                # pad chamfer_ratio/die_length
                # 值槽完整性（Round WZ）：两节
                # 点 WQ 只入白名单、值槽畸形/
                # 重复整段静默。现 chamfer_
                # ratio 只认单 [0,0.5] 有限数
                # （倒角占短边比例上限半边，
                # 下界零合法：无倒角声明不计，
                # 负值经 _size_mm 拒计一，XA
                # WZ 交叉残留注释明示），
                # die_length 只认单非负有限
                # 数（零合法同理）；缺槽/畸形/
                # 超界计一、多余
                # 逐个计，重复计一且内部照核。
                # 绑定口径不变（不入几何判定）。
                value = _size_mm(vals[0]) \
                    if vals else None
                if value is None or (
                        name == "chamfer_ratio"
                        and value > 0.5):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "chamfer":
                # pad chamfer 角集完整性
                # （Round WZ）：只认一至四个
                # top_left/top_right/
                # bottom_left/bottom_right 角
                # token，空集计一、未知/列表
                # token 逐个计、重复角逐个计；
                # 重复节点计一且内部照核，绑
                # 定口径不变。
                if not vals:
                    unknown += 1
                corners = set()
                for token in vals:
                    if not isinstance(token, str) \
                            or token not in (
                                "top_left",
                                "top_right",
                                "bottom_left",
                                "bottom_right") \
                            or token in corners:
                        unknown += 1
                    else:
                        corners.add(token)
            elif name == "uuid":
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) is not None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "locked":
                # locked 裸声明合法口径明示
                # （Round WP，WO 交叉残留）：
                # (locked) 无值槽为 KiCad 旧式
                # 裸声明合法不计数，(locked
                # yes/no) 同合法；其余首值计
                # 畸形一、多余逐个计。
                if vals and str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            else:
                if not vals or isinstance(
                        vals[0], list) or (
                        isinstance(vals[0], str)
                        and not vals[0].strip()):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
        return unknown

    def _footprint_model_unknown(sub):
        # model 值槽深核（Round WR）：路径
        # 只认单非空非纯数值字符串；附属
        # offset/scale/rotate 只认单
        # (xyz x y z) 有限带符号三槽
        # （scale 分量只认正数，XG），
        # hide 只认裸声明或 yes/no，
        # opacity 只认单 [0,1] 数（WS 收紧
        # 上限）；未知附属/
        # 裸标量/空节点/重复附属逐项计，
        # 重复内部照核。model 本身可多节
        # 点合法，重复判定在调用方豁免。
        # 附属必备性（XF offset/scale/
        # rotate、XI hide/opacity，注释去
        # 重）：路径合法却缺附属与 KiCad
        # 写出全形态同零计数静默。现缺失
        # 逐个计一入同账（路径畸形不叠加
        # 必备性、畸形在场不叠加缺失）。
        # 版本来源明示：hide/opacity 为
        # 新版 KiCad 写出节点，旧版/第三
        # 方文件可省略，缺失只计披露
        # unknown、非非法/finding（同
        # XF/WU 口径）。
        unknown = 0
        vals = sub[1:]
        path_ok = bool(vals) and isinstance(
            vals[0], str) \
            and bool(vals[0].strip()) \
            and _signed_mm(vals[0]) is None
        if not path_ok:
            unknown += 1
        else:
            # model 路径扩展名与变量形态
            # （Round XJ）：此前路径只认单
            # 非空非纯数值串，(model
            # "a.txt")/(model "a") 无 3D
            # 模型扩展名、${KICAD_3DMODEL_
            # DIR}（缺版本号）/${KICAD6_
            # 3DMODEL}（截断）/${ 未闭合/
            # ${} 空名/$KICAD6_3DMODEL_DIR
            # 裸变量与合法形态同零计数静
            # 默，模型文件声明偏差无从归
            # 因。现路径合法时逐项计一入
            # 同账：基名须非空主干 + 扩展
            # 名 step/stp/wrl/iges/igs
            # （大小写不敏感，KiCad 写出小
            # 写）；每个 $ 须为 ${NAME}
            # 形态，NAME 以 KICAD 开头且
            # 含 3DMODEL 时只认
            # KICAD<数字>_3DMODEL_DIR
            # （旧式 KISYS3DMOD 与通用环境
            # 变量 ${FOO} 合法不收紧）；
            # 未闭合/空名/裸 $ 逐个计
            # （ANSI-C 引号 $'...' 同裸 $
            # 账计一、单引号字面合法不另设
            # 引号账，YN pin；本地化翻译引
            # 号 $"..." 同裸 $ 账计一、双引
            # 号由非法字符账逐字计，YO
            # pin；算术展开 $((...)) 同裸
            # $ 账逐个计一、括号字面合法，
            # YP pin；旧式算术 $[...] 裸
            # $ 一与字符类一叠加共二，YQ
            # pin；段首美元号口径
            # （Round ZK）：变量展开式段
            # 首 $a.step 同裸 $ 账逐个计
            # 一（段内裸 $ 同计、多裸 $
            # 逐字计），不并入段首字符合
            # 并账防双计；全角美元号合
            # 法，${NAME} 段首合法零计）。
            # 路径畸形
            # 只计路径一不叠加（同必
            # 备性门控）。只入披露账、非
            # finding。
            path = vals[0].strip()
            # model 路径空白/百分号编码形态
            # （Round XM）：此前路径先 strip
            # 再核扩展名/变量/目录，首尾空
            # 白被静默吞掉、内部制表/换行等
            # 控制空白与 a%20b.step/%41.step
            # 百分号编码形态与字面路径同零
            # 计数静默，模型文件声明偏差无
            # 从归因。现逐项计一入同账：首
            # 空白、尾空白各计一，内部非普
            # 通空格空白（制表/换行等）逐字
            # 计，每个 %XX 百分号编码序列
            # 逐个计；内部普通空格为合法文
            # 件名形态不收紧，裸 % 非编码序
            # 列（如 100%.step）合法不计，
            # 与扩展名/变量/目录/协议账逐
            # 项叠加不合并。只入披露账、非
            # finding。
            if vals[0] != vals[0].lstrip():
                unknown += 1
            if vals[0] != vals[0].rstrip():
                unknown += 1
            unknown += sum(
                1 for char in path
                if char.isspace() and char != " ")
            # model 路径 Windows 环境变量
            # %VAR% 形态（Round XV）：XM 只
            # 计 %XX 百分号编码，%FOO%/
            # a.step、%KICAD6_3DMODEL_DIR%/
            # a.step 等 Windows 环境变量形
            # 态与字面路径同零计数静默——
            # KiCad 变量展开只认 ${NAME}，
            # %VAR% 不展开、模型文件声明在
            # KiCad 内不可复现，偏差无从归
            # 因。现逐个计一入同账：闭合
            # %NAME%（NAME 字母/下划线起、
            # 字母数字下划线连字符续）计
            # 一，%NAME 后跟分隔符未闭合
            # 计一，%% 空名计一；环境变量
            # 形态跨度内的 %XX 不再另计百
            # 分号编码账（%AB%/a.step 只计
            # 环境变量一），跨度外 %XX 照
            # XM 逐个计（%FOO%/a%20b.step
            # 环境变量一与编码一共二，
            # %FOO%20b.step 共享闭合 % 只
            # 计环境变量一）；裸 %
            # 非变量/编码形态（100%.step）
            # 合法不计，${NAME} 合法形态不
            # 变。与既有各账逐项叠加。只入
            # 披露账、非 finding。变量名
            # Unicode/ASCII 口径明示（XW，
            # XV 交叉残留）：名首为 Unicode
            # 字母或下划线、续为 Unicode
            # 词字符或连字符——%中文%、
            # %café%、%_FOO% 同计一，非
            # ASCII-only（Windows 环境变量
            # 名本可 Unicode，KiCad ${}
            # 展开仍只认 ASCII 名、两账不
            # 混）；数字/连字符起、名内点/
            # 空格非变量形态零计
            # （%-FOO%/%FOO.BAR%/
            # %FOO BAR%），数字起
            # %1FOO% 只由 %1F 编码账计
            # 一、%9% 两账皆不入零计。边
            # 界形态：a%FOO%b.step 段内闭
            # 合照计一，%FOO%%/a.step 闭
            # 合后余 % 非空名形态只共一。
            env_spans = []
            index = 0
            while index < len(path):
                if path[index] != "%":
                    index += 1
                    continue
                match = re.match(
                    "%(" + _MODEL_ENV_VAR_NAME
                    + ")%",
                    path[index:])
                closed = match is not None
                if match is None:
                    match = re.match(
                        "%(" + _MODEL_ENV_VAR_NAME
                        + r")(?=[/\\])",
                        path[index:])
                if match is None and path[
                        index:index + 2] == "%%":
                    unknown += 1
                    env_spans.append(
                        (index, index + 2))
                    index += 2
                    continue
                if match is None:
                    index += 1
                    continue
                unknown += 1
                env_spans.append(
                    (index, index + match.end()))
                if closed:
                    # model 路径 Windows 环境变量
                    # 前后邻接拼接形态（Round
                    # YB）：XV 只计 %VAR% 本体，
                    # pre%FOO%/a.step 前缀拼接、
                    # %FOO%bar/a.step 后缀拼接与
                    # 段界形态 %FOO%/a.step 同只
                    # 计一静默（XZ/YA 只扩
                    # ${NAME} 邻接）；拼接形态
                    # 展开边界（变量值首尾分隔
                    # 符与否）不可复现。现闭合
                    # %NAME% 前紧跟字符非
                    # / \ . % 且非路径首、后紧
                    # 跟字符非 / \ . 且非路径
                    # 结尾逐个计一入同账（. 为
                    # 段界/扩展名界，.%FOO%/
                    # 隐藏段与 %FOO%.step 主干
                    # 合法界不变）；相邻双变量
                    # %FOO%%BAR%/ 后邻接计一、
                    # 次变量前字 % 豁免不双计
                    # （同 XZ/YA 两向分账），闭
                    # 合后余 % 非变量形态
                    # （%FOO%%/）不另计（XV pin
                    # 不变）；前后双拼接
                    # a%FOO%b.step 三账共三（XW
                    # 期望一更新注明），共享闭
                    # 合 %FOO%20b.step 后邻接另
                    # 计一共二（XV 期望一更新
                    # 注明，编码账仍不双计）。
                    # 未闭合/空名形态只计本体
                    # 一不叠邻接。只入披露账、
                    # 非 finding。
                    if index and path[index - 1] \
                            not in "/\\" and not (
                            path[index - 1] == "."
                            and (index == 1 or path[
                                index - 2]
                                in "/\\")) and not (
                            path[index - 1] == "%"
                            and _MODEL_ENV_VAR_CLOSED_RE
                            .search(path[:index])):
                        # 点豁免同 YA 收窄（YB
                        # 残留同口径）：只限段首
                        # 隐藏段点，a.%FOO%/ 照
                        # 计前邻接一。% 豁免收窄
                        # （YW，Qwen YB-YC 批残
                        # 留）：只限有效变量闭合
                        # %（相邻双变量
                        # %FOO%%BAR%/ 次变量前字
                        # % 为首变量闭合、不双
                        # 计）；空名 %% 的次 % 非
                        # 有效闭合，%%%FOO%/ 空
                        # 名一与本体一与前邻接一
                        # 共三；50%%FOO%/ 空名
                        # 扫描优先、FOO% 孤儿闭
                        # 合不另认变量，只计空名
                        # 一（XV 空名口径不变）。
                        unknown += 1
                    # 后邻接点豁免口径明示
                    # （YC，YB 交叉残留）：后紧
                    # 跟 . 不计后邻接——扩展名
                    # 界 %FOO%.step 合法主干界；
                    # %FOO%./ 的点段尾随点已由
                    # XQ 段尾随点账计一、与本体
                    # 共二，不静默、不双计（同
                    # ${NAME} 后点口径）。
                    after = index + match.end()
                    if after < len(path) and path[
                            after] not in "/\\.":
                        if path[after] != "%" or \
                                re.match(
                                    "%("
                                    + _MODEL_ENV_VAR_NAME
                                    + ")%",
                                    path[after:]):
                            unknown += 1
                index += match.end()
            unknown += sum(
                1 for found in re.finditer(
                    r"%[0-9A-Fa-f]{2}", path)
                if not any(
                    start <= found.start() < end
                    for start, end in env_spans))
            # model 路径控制/格式字符形态
            # （Round XN）：XM 只计空白类控
            # 制字符（制表/换行等），非空白
            # C0/DEL/C1 控制字符（\x01/\x07/
            # \x7f/\x9f）与零宽/BOM 等格式
            # 字符（U+200B/U+FEFF）此前与字
            # 面路径同零计数静默，模型文件
            # 声明不可见偏差无从归因。现逐
            # 字计一入同账：Unicode 类别
            # Cc/Cf 且非空白者逐个计（空白
            # 类控制字符已由 XM 空白账计、
            # 不双计）；可打印非 ASCII（中
            # 文/café/emoji 文件名）为合法
            # UTF-8 路径形态不收紧，NBSP/
            # 全角空格等非 ASCII 空白已由
            # XM 空白账计。与扩展名/变量/
            # 目录/协议账逐项叠加不合并。
            # 只入披露账、非 finding。
            # model 路径私有区/未分配码点
            # 形态（Round XO）：XN 只计
            # Cc/Cf，私有区字符（类别 Co，
            # U+E000..U+F8FF 及补充私有区
            # 平面）与未分配码点/非字符
            # （类别 Cn，如 U+0378/U+FFFF/
            # U+FDD0）此前与字面路径同零计
            # 数静默——无标准字形/语义的路
            # 径声明跨机不可复现、偏差无从
            # 归因。现同账逐字计。Cn 口径
            # 句（XO 交叉残留明示）：Cn 按
            # 本机运行时 Unicode 版本判定，
            # 旧运行时未收录的新分配字符在
            # 旧运行时计披露、新运行时合法
            # 零计，跨版本计数差异只入披露
            # 账、非非法/finding；非字符
            # （U+FDD0..U+FDEF 及各平面
            # xFFFE/xFFFF）永不分配、恒 Cn。
            # 可打印已分配非 ASCII 仍合法不
            # 收紧。与既有各账逐项叠加。
            # 覆盖边界与 isspace 耦合（XN
            # 交叉残留）：非空白门控只为避
            # 免与 XM 空白账双计——空白类
            # Cc（制表/换行/U+0085）与
            # Zs/Zl/Zp 空白已由 XM 逐字计，
            # 此处只补非空白 Cc/Cf/Co/Cn/Cs；
            # Cs 孤立代理经 UTF-8 解码不可
            # 达（替换为 U+FFFD，类别 So 不
            # 计），谓词补 Cs 为直构字符串
            # 防御（ZF，Discovery DeepSeek
            # XX-XY 批；文本值域五处同补）。ZWJ（U+200D）/ZWNJ
            # （U+200C）等 Cf 连接符口径
            # 明示（YB，YA 交叉残留）：
            # emoji 序列/文字连接形态不豁
            # 免，连接符逐个计披露，emoji
            # 本体合法零计。
            unknown += sum(
                1 for char in path
                if not char.isspace()
                and unicodedata.category(char)
                in ("Cc", "Cf", "Co", "Cn",
                    "Cs"))
            # model 路径组合记号/变体选择符
            # 形态（Round XP）：组合记号
            # （类别 Mn/Mc/Me）与变体选择符
            # （U+FE00..U+FE0F、U+E0100..
            # U+E01EF，类别 Mn）本身为合法
            # 文字形态——分解式 café、天城文
            # 元音符号、emoji+VS16、CJK+IVS、
            # 键帽序列均不收紧；但无基字孤儿
            # 记号（路径/段首、分隔符/点/空白
            # 后）渲染不可见、跨机规范化
            # （NFC/NFD）后与字面路径不可区
            # 分，VS 挂 ASCII 字母数字后或
            # 重叠 VS 无字形语义，此前全零计
            # 数静默。现逐字计一入同账：记号
            # 前字缺失/为 / \ . 或空白计一，
            # VS 前字为 ASCII 字母数字或 VS
            # 本身计一；有基字组合序列合法
            # 零计。与既有各账逐项叠加。只
            # 入披露账、非 finding。
            def _is_vs(char):
                return "\ufe00" <= char <= "\ufe0f" \
                    or "\U000e0100" <= char \
                    <= "\U000e01ef"
            for index, char in enumerate(path):
                if unicodedata.category(char) \
                        not in ("Mn", "Mc", "Me"):
                    continue
                prev = path[index - 1] \
                    if index else None
                if prev is None or prev in "/\\." \
                        or prev.isspace():
                    unknown += 1
                elif _is_vs(char) and (
                        _is_vs(prev) or (
                            prev.isascii()
                            and prev.isalnum()
                            and not (
                                char == "\ufe0f"
                                and prev in "0123456789#*"
                                and index + 1
                                < len(path)
                                and path[index + 1]
                                == "\u20e3"))):
                    # 键帽序列（数字/#/*+VS16+
                    # U+20E3）为合法 emoji 形态
                    # 豁免 VS-after-ASCII 账；豁
                    # 免收窄只认 VS16（XQ，XP 交
                    # 叉残留）：VS15/IVS 等其它
                    # VS 夹在键帽基字与 U+20E3
                    # 间非键帽形态、照计一。Mc
                    # 基字口径明示（XQ）：间距组
                    # 合记号（Mc，如天城文元音
                    # 符号）同 Mn/Me 须基字——段
                    # 首/分隔符/点/空白后孤儿计
                    # 一，有基字（含记号叠记号只
                    # 首字无基字计一）合法零计，
                    # 不因 Mc 有间距字形而豁免。
                    unknown += 1
            base = re.split(r"[/\\]", path)[-1]
            stem, dot, ext = base.rpartition(".")
            # 扩展名白名单口径（XK，XJ 交叉
            # 残留）：KiCad footprint model
            # 写出 step/stp/iges/igs/wrl，
            # vrml/x3d 为 VRML 家族同认；
            # idf/emn（板级 IDF 交换）、
            # glb/3ds/brep 非 KiCad 写出模
            # 型格式，收窄计披露一。叠加/
            # 全路径扫描：扩展名、每个变量、
            # 目录形态逐项独立计不合并，变
            # 量扫描走全路径（双坏变量计
            # 二）；${FOO}.step 变量作主干
            # 非空合法。
            if not dot or not stem or ext.lower() \
                    not in ("step", "stp", "wrl",
                            "vrml", "x3d",
                            "iges", "igs"):
                unknown += 1
            index = 0
            while index < len(path):
                if path[index] != "$":
                    index += 1
                    continue
                match = re.match(
                    r"\$\{(" + _MODEL_DOLLAR_VAR_NAME
                    + r")\}",
                    path[index:])
                if match is None:
                    unknown += 1
                    index += 1
                    continue
                var = match.group(1)
                # 变量名大小写口径（Round
                # AAI，XJ-XK 交叉残留）：
                # KICAD 畸形变体判定按
                # upper 比较，小写/混合畸
                # 形变体（缺 _DIR/多尾缀）
                # 同计一不静默逃逸；正确
                # 形态小写同认合法零计。
                if var.upper().startswith("KICAD") \
                        and "3DMODEL" in var.upper() \
                        and not re.fullmatch(
                            r"KICAD\d+_3DMODEL_DIR",
                            var.upper()):
                    unknown += 1
                # model 路径变量嵌套/后紧跟非
                # 分隔符形态（Round XZ）：此前
                # ${FOO}bar/a.step、
                # ${KICAD6_3DMODEL_DIR}models/
                # a.step、${FOO}${BAR}/a.step
                # 变量后紧跟非分隔符拼接与
                # ${FOO}/a.step 段界形态同零
                # 计数静默——KiCad 写出变量恒
                # 占整段后跟分隔符，拼接形态
                # 展开边界（变量值尾随分隔符
                # 与否）不可复现、偏差无从归
                # 因。现合法变量后紧跟字符非
                # / \ . 且非路径结尾逐个计一
                # 入同账（. 为扩展名界，
                # ${FOO}.step 变量作主干合法
                # 不变，XK pin；变量前字面前
                # 缀拼接见 YA）。嵌套形态
                # ${${FOO}}/a.step 外层 $ 非
                # 合法变量已由畸形账计一、内
                # 层变量后紧跟 } 再计邻接一
                # 共二，逐项叠加不合并；坏
                # KICAD 变量拼接同叠加。只入
                # 披露账、非 finding。
                after = index + match.end()
                # } 走邻接账（XZ 交叉残留明
                # 示）：变量后紧跟 }（嵌套内
                # 层/多余闭合）非分隔符、计
                # 后邻接一，不另设闭合括号账；
                # 变量前 } 则为相邻变量界、YA
                # 前账豁免防双计，两向分账不
                # 对称属明示口径。
                if after < len(path) and path[
                        after] not in "/\\.":
                    unknown += 1
                # model 路径变量前紧跟非分隔
                # 符形态（Round YA）：XZ 只核
                # 变量后邻接，pre${FOO}/a.step
                # 字面前缀拼接、dir/pre${FOO}/
                # a.step 与段界形态同零计数静
                # 默——KiCad 写出变量恒占整段、
                # 前跟分隔符或路径首，拼接形
                # 态展开边界（变量值前导分隔
                # 符与否）不可复现。现合法变
                # 量前紧跟字符非 / \ . 且非路
                # 径首逐个计一入同账（. 为段
                # 界/扩展名界，.${FOO}/a.step
                # 隐藏段变量合法不变）；前字
                # 为 } 时相邻双变量已由 XZ 后
                # 邻接计一不双计，前字为 { 时
                # 嵌套外层畸形账已计不叠加，
                # 前后双拼接 a${FOO}b.step 两
                # 账共二（XZ 期望一更新注
                # 明）。坏 KICAD 变量前缀拼接
                # 同叠加。只入披露账、非
                # finding。
                # 前邻接豁免收窄（Round YB，
                # YA 交叉残留）：. 豁免只限段
                # 首点（隐藏段 .${FOO}/、
                # dir/.${FOO}/），字面段后点
                # a.${FOO}/ 照计一；花括号豁
                # 免只限相邻变量闭合 } 与嵌
                # 套外层 ${ 的 {，字面 }/{ 
                # 前缀拼接照计一。
                if index:
                    prev = path[index - 1]
                    if prev not in "/\\" and not (
                            prev == "." and (
                                index == 1 or path[
                                    index - 2]
                                in "/\\")) and not (
                            prev == "{" and index >= 2
                            and path[index - 2]
                            == "$") and not (
                            prev == "}" and re.search(
                                r"\$\{"
                                + _MODEL_DOLLAR_VAR_NAME
                                + r"\}$",
                                path[:index])):
                        unknown += 1
                index += match.end()
            # model 路径目录形态（Round XK）：
            # 此前只核扩展名/变量形态，
            # /home/user/a.step、C:/models/
            # a.step 绝对路径、../a.step 上跳
            # 段、dir//a.step 空段与变量相对
            # 合法形态同零计数静默，模型路径
            # 不可移植/目录声明偏差无从归
            # 因。现逐项计一入同账：绝对路径
            # （首 / 或 \ 或盘符 X: 前缀）计
            # 一、每个 .. 段计一、每个内部空
            # 段计一（根部空段不与绝对双
            # 计、尾空段已由基名扩展名账
            # 计）；./a.step 点段与 dir\a.step
            # 反斜杠相对合法不收紧。只入披
            # 露账、非 finding。
            # model 路径 URL/协议形态（Round
            # XL）：此前协议形态只靠目录空段
            # 误账——http://host/a.step 空段
            # 计一（归因错）、file:///home/
            # a.step 空段计二（双计）、
            # http:a.step/mailto:a.step 无 //
            # 形态零计数静默。现 scheme 前缀
            # （字母起、字母数字 +.- 续、冒
            # 号结，长度大于一以区别盘符
            # X: 绝对账）逐项计一入同账，
            # 协议后的 // 权威分隔空段不再
            # 另计（file:/// 只计协议一）；
            # 权威后内部空段、.. 段、坏扩
            # 展名、畸形变量仍逐项叠加不合
            # 并。只入披露账、非 finding。
            # 盘符口径明示（XK 交叉残留）：
            # 单字母冒号前缀一律按盘符形态
            # 计一，含盘符相对 X:rel.step 与
            # a:b.step（与单字母 scheme 不可
            # 分、均非可移植相对路径），不
            # 与协议账双计。尾空段口径：尾
            # 斜杠使基名为空、已由扩展名账
            # 计一，目录账不另计尾空段
            # （dir/ 与 a.step/ 各共一）。
            # scheme 口径明示（XM，XL 交叉
            # 残留）：不设协议白名单，长度大
            # 于一的 scheme 前缀一律计一——
            # KiCad model 路径只认本地/变量
            # 相对形态，foo://、git+ssh://
            # 等任何协议形态均非可移植模型
            # 声明；单斜杠 http:/h/a.step 与
            # 混合分隔 http:\/、http:/\ 同
            # 只计协议一（权威分隔双分隔符
            # 不另计空段，单分隔无空段）。
            # 查询串/片段分账：a.step#frag
            # 无协议时只由扩展名账计一（片
            # 段污染扩展名）；a.step?dl=1
            # 另有 ? 入 XS 非法字符账、与
            # 扩展名账叠加共二，
            # http://h/a.step?dl=1 协议/
            # 扩展名/? 三账共三。
            scheme = re.match(
                r"([A-Za-z][A-Za-z0-9+.-]*):",
                path)
            # 冒号判定分支收敛（XT，XS 交
            # 叉残留）：scheme 命中即首冒号
            # 已入账——多字母为协议账、单
            # 字母为盘符账，只判定一次，
            # XS 非法字符账扣除同一首冒号
            # 不再重判。
            colon_accounted = scheme is not None
            dir_path = path
            if colon_accounted \
                    and len(scheme.group(1)) > 1:
                unknown += 1
                dir_path = path[scheme.end():]
                if len(dir_path) >= 2 \
                        and dir_path[0] in "/\\" \
                        and dir_path[1] in "/\\":
                    dir_path = dir_path[2:]
            elif colon_accounted:
                unknown += 1
                # 盘符段剥离（XU，XT 交叉残
                # 留）：单字母盘符此前不剥
                # 离、首段含盘符参与逐段判定
                # （C:CON.step 保留名漏计、
                # C:./a.step 尾随点误账），与
                # 协议剥离口径不一致。现盘符
                # 前缀同协议剥离后再逐段判
                # 定（保留名/尾随点空格/段长/
                # 空段/上跳只核真实段），盘符
                # 本身仍只计一、余冒号账不变。
                dir_path = path[scheme.end():]
            elif path[:1] in ("/", "\\"):
                unknown += 1
            # model 路径 UNC/设备路径前缀
            # 形态（Round XU）：此前
            # \\server\share\a.step 与
            # //server/share/a.step 只按普
            # 通绝对路径计一、与
            # /server/share/a.step 本地绝对
            # 不可区分，\\?\C:\a.step 设备
            # 前缀靠 ? 非法字符账误账、
            # \\.\C:\a.step 只剩冒号账，
            # 网络共享/设备命名空间声明偏
            # 差无从归因。现无 scheme 时首
            # 部双分隔符（/ \ 任意组合、含
            # 三个以上）后跟服务器段计
            # UNC 一（与绝对账叠加共二，
            # XK //server/a.step 期望
            # 1→2 注明）；双分隔符后
            # ?/. 段为设备前缀
            # （\\?\、\\.\、//?/、//./）
            # 计设备一、不再计 UNC，?
            # 非法字符/冒号账逐项叠加不合
            # 并（\\?\UNC\server\share\
            # a.step 只计设备一不叠 UNC
            # 关键词）；.. 首段非服务器段
            # 不计 UNC（//../a.step 仍绝
            # 对一+上跳一共二），单分隔符
            # 本地绝对不收紧，scheme 权威
            # （file://server/）已入协议账
            # 不另计 UNC。设备前缀 lead>=2
            # （XV，XU 交叉残留）：此前设备
            # 前缀只认恰双分隔符，三分隔符
            # ///?/C:/a.step 只计绝对与 ?
            # 非法字符共二、与 UNC 三分隔
            # 符照计口径不对称；现双分隔符
            # 以上后跟 ?/. 段同计设备一
            # （///?/C:/a.step 共四、
            # ///./C:/a.step 共三，同双分
            # 隔符形态）。只入披露账、非
            # finding。
            device_dot_pos = None
            if not colon_accounted:
                lead = len(path) - len(
                    path.lstrip("/\\"))
                if lead >= 2:
                    rest = path[lead:]
                    first = re.split(
                        r"[/\\]", rest)[0] \
                        if rest else ""
                    if first in (
                            "?", ".") \
                            and len(rest) > 1 \
                            and rest[1] in "/\\":
                        unknown += 1
                        if first == ".":
                            device_dot_pos = lead
                    elif first and first not in (
                            "?", ".", ".."):
                        unknown += 1
            segments = re.split(r"[/\\]", dir_path)
            seen_nonempty = False
            for pos, segment in enumerate(segments):
                if segment == "..":
                    unknown += 1
                elif segment == "" and seen_nonempty \
                        and pos < len(segments) - 1:
                    unknown += 1
                # model 路径内部点段形态
                # （Round YC）：XK 只计 .. 上
                # 跳段与内部空段，dir/./a.step、
                # dir/./sub/./a.step 内部 . 段
                # 与规范相对路径 dir/a.step 同
                # 零计数静默——KiCad 写出相对
                # 路径不含冗余点段，声明非规
                # 范形态偏差无从归因。现剥离
                # scheme/盘符后非首段的 . 段
                # 逐个计一入同账（./a.step 首
                # 段点段为显式相对形态合法不
                # 变，././a.step 次点段照计
                # 一；设备前缀 //./ 的 . 段已
                # 入设备账不双计，//././a.step
                # 次点段照计；尾点段 dir/. 与
                # 基名扩展名账逐项叠加共二）；
                # .hidden 隐藏段非点段合法不
                # 变。与既有各账逐项叠加。只
                # 入披露账、非 finding。首段
                # 口径明示（YD，YC 交叉残
                # 留）：pos 为剥离后 dir_path
                # 的段序——/./ 首分隔符生空
                # 首段、点段 pos=1 照计与绝
                # 对账共二，C:/./ 盘符剥离
                # 后同 pos=1 与盘符账共二，
                # 唯 C:./ 点段 pos=0 豁免只
                # 计盘符一。device_dot_pos
                # 等价：其值 lead 为首部分隔
                # 符字符数，每分隔符生一空
                # 段，设备点段段序恰等于
                # lead（//./ pos=2、///./
                # pos=3），两量同值非巧合；
                # 字符偏移与段索引混用核实
                # （YW，Qwen YB-YC 批残
                # 留）：dir_path 未剥离时
                # lead 个首部分隔符恰生
                # lead 个空段，////./ 点段
                # pos=4=lead 照豁免、次点段
                # pos=5 照计，判别 fixture
                # 入 YW 测试 pin。
                if segment == "." and pos > 0 \
                        and pos != device_dot_pos:
                    unknown += 1
                if segment:
                    seen_nonempty = True
            # model 路径 Windows 保留设备名/
            # 尾随点形态（Round XQ）：此前
            # CON.step/NUL.wrl/COM1.step 等
            # 保留设备名主干（任意扩展名、
            # 大小写不敏感，含目录段
            # dir/CON/a.step）与 dir./a.step
            # 段尾随点与合法相对路径同零计
            # 数静默——Win32 打开时保留名绑
            # 设备、段尾随点被剥离，模型文
            # 件声明在 Windows 上不可复现、
            # 偏差无从归因。现逐段计一入同
            # 账：段主干（首点前、剥尾随点/
            # 空格后）大写在 CON/PRN/AUX/
            # NUL/COM1-9/LPT1-9 集内计一
            # （上标数字 COM¹/LPT² 等 Win32
            # 同认保留、归一后判；COM10/
            # console 等近名合法不收紧；
            # CONIN$/CONOUT$ 含裸 $ 已由变
            # 量账计一、不另设保留账双计）；
            # 段以点结尾且非 ./.. 点段计一
            # （尾段 a.step. 与扩展名账逐项
            # 叠加共二，dir./a.step 只计尾
            # 随点一）。与既有各账逐项叠加
            # 不合并。只入披露账、非
            # finding。
            # 上标只认 ¹²³、纯点段豁免明示
            # （XR，XQ 交叉残留）：上标归一
            # 只认 U+00B9/B2/B3，COM⁴
            # （U+2074）不归一不计保留；纯
            # 点段 ./.. 豁免尾随点账（点段
            # 语义，.. 已由上跳账计一不双
            # 计），... 三点段非点段、尾随
            # 点照计一。
            for segment in segments:
                stem = segment.split(".")[0] \
                    .rstrip(" .")
                # 多上标保留名归一（Round AAA
                # 残留，Discovery XP-XQ Qwen
                # 席）：此前只归一末位上标，
                # COM/LPT 后多上标数字序列
                # 残留上标致保留账漏计。现整
                # 段尾随上标序列归一后判：多
                # 上标 COM/LPT（归一数值非
                # 零）计一，单上标仍走保留集
                # 判定，纯 ASCII COM11 等近
                # 名合法不收紧，COM 上标零/
                # CLOCK 上标式不计。
                sup_digits = []
                while stem and stem[-1] in                         _MODEL_SUPERSCRIPT_DIGITS:
                    sup_digits.append(
                        _MODEL_SUPERSCRIPT_DIGITS[
                            stem[-1]])
                    stem = stem[:-1]
                sup_run = len(sup_digits)
                if sup_digits:
                    stem += "".join(
                        reversed(sup_digits))
                stem_upper = stem.upper()
                if stem_upper in \
                        _MODEL_RESERVED_SEGMENTS:
                    unknown += 1
                elif sup_run >= 2 and (
                        stem_upper[:3] in
                        ("COM", "LPT")
                        and stem_upper[3:]
                        and all(
                            "0" <= ch <= "9"
                            for ch in stem_upper[3:])
                        and any(
                            ch != "0"
                            for ch in stem_upper[3:])):
                    # 避 int 转换（Round AAB 残
                    # 留，AAA 交叉验证三席同
                    # 指）：isdigit 对圈号数字
                    # 为真而 int 不可解析、
                    # 超长上标序列触 int 位数
                    # 上限，均崩解析。改 ASCII
                    # 数字判定 + 任一非零字符
                    # 判保留，畸形只入披露账
                    # 不崩。
                    unknown += 1
                if segment.endswith(".") \
                        and segment not in (".", ".."):
                    unknown += 1
            # model 路径段长/总长上限形态
            # （Round XR）：此前超长段
            # （单段 UTF-8 字节数 >255，
            # ext4/NTFS 单分量上限）与超长
            # 总路径（UTF-16 码元数 >259，
            # Win32 MAX_PATH 260 含终止符，
            # XS 交叉残留由码点改码元）
            # 与合法相对路径同零计数静
            # 默，模型文件声明在常见文件系
            # 统上不可落盘/打开、偏差无从
            # 归因。现逐段计一（段长按
            # UTF-8 字节计、非字符数，多
            # 字节文件名更早触限）+ 总长
            # 超限计一入同账，逐项叠加不
            # 合并（超长尾段通常段账与总
            # 账共二）；界内（含 255 字节
            # 段、259 码元总长）合法不收
            # 紧。变量占位按字面长度计（展
            # 开长度不可知，只入披露账）。
            # 总长码元口径（XS，XR 交叉残
            # 留）：Win32 MAX_PATH 按
            # UTF-16 码元计，星平面字符
            # （emoji 等）一字占二码元，
            # 码点计会漏报临界超限；现按
            # utf-16-le 字节数/2 计。
            # surrogatepass 防御（XT，XS
            # 交叉残留）：孤代理项经 UTF-8
            # 解码不可达（替换为 U+FFFD），
            # 直构字符串仍不崩溃、按一码元
            # 计；段长 utf-8 编码同防御。
            # 只入披露账、非 finding。
            for segment in segments:
                if len(segment.encode(
                        "utf-8",
                        "surrogatepass")) > 255:
                    unknown += 1
            if len(path.encode(
                    "utf-16-le",
                    "surrogatepass")) // 2 > 259:
                unknown += 1
            # model 路径 Windows 非法字符
            # 形态（Round XS）：此前
            # a<b>.step/a|b.step/a*b.step/
            # a?b.step/含引号与 dir/a:b.step
            # 中段冒号与合法相对路径同零计
            # 数静默——Win32 文件名禁用
            # <>:"|?*（冒号另作盘符/ADS 分
            # 隔），模型文件声明在 Windows
            # 上不可落盘/打开、偏差无从归
            # 因。现逐字计一入同账：
            # <>"|?* 每字计一；冒号扣除已
            # 由协议/盘符账计一的首冒号后
            # 逐个计（dir:name/a.step 与
            # C:/a.step 仍共一，a:b:c.step
            # 盘符一与余冒号一共二、
            # dir/a:b.step 计一，
            # /a:b.step 绝对一与冒号一叠
            # 加）；? 查询串与扩展名账逐项
            # 叠加（a.step?dl=1 共二）。与
            # 既有各账逐项叠加不合并。只入
            # 披露账、非 finding。
            unknown += sum(
                1 for char in path
                if char in _MODEL_ILLEGAL_CHARS)
            # model 路径段尾随空格形态
            # （Round XT）：XM 只计路径首/
            # 尾空白与内部非普通空格空白，
            # dir /a.step、dir /sub /a.step
            # 段尾随普通空格（分隔符前）与
            # 合法内部空格（my model.step/
            # dir name/a.step）同零计数静
            # 默——Win32 打开时段尾随空格
            # 被剥离（同 XQ 段尾随点），模
            # 型文件声明在 Windows 上不可
            # 复现、偏差无从归因。现逐段计
            # 一入同账：段以普通空格结尾计
            # 一（多空格仍一、纯空格段照
            # 计）；尾段尾随空格已由 XM 路
            # 径尾空白账计一（path 已
            # strip，尾段不再以空格结尾，
            # 不双计）；段内普通空格合法不
            # 收紧（段首空格 YD 起计披露，
            # 见下）。与既有各账逐项叠加不
            # 合并（CON /a.step 保留名一与
            # 尾随空格一共二）。纯空格段计
            # 数来源即本尾随账（YE，YD 交
            # 叉残留）：纯空格段以空格结尾
            # 在此计一，YD 段首账排除纯空
            # 格段防双计。只入披露账、非
            # finding。
            for segment in segments:
                if segment.endswith(" "):
                    unknown += 1
            # model 路径段首空格形态
            # （Round YD）：XT 只计段尾随
            # 空格并明示段首空格合法，
            # dir/ a.step、dir/ sub/ a.step
            # 段首普通空格（分隔符后）与
            # 合法段内空格（my model.step/
            # dir name/a.step）同零计数静
            # 默——KiCad 写出相对路径段首
            # 不带空格，段首空格在多数字
            # 段/路径处理中被 trim 吞没、
            # 声明不可复现、偏差无从归
            # 因。现逐段计一入同账：段以
            # 普通空格（U+0020）起且非纯空
            # 格段计一（多空格仍一；纯空格
            # 段计数来源为 XT 段尾随空格
            # 账、此处排除不双计；段首制
            # 表/NBSP 等非 U+0020 空白已由
            # XM 内部非普通空格空白账逐字
            # 计、此处不另计，U+0020 口径
            # 明示 YE/YD 交叉残留）；首
            # 段段首空格已由 XM 路径首空
            # 白账计一（path 已 strip，
            # 首段不再以空格起，盘符/
            # scheme 剥离后段首空格照计
            # 与盘符/协议账叠加）；段内普
            # 通空格合法不变。与既有各账
            # 逐项叠加不合并（dir/ sub /
            # a.step 段首一与段尾一共
            # 二）。只入披露账、非
            # finding。
            for segment in segments:
                if segment.startswith(" ") \
                        and segment.strip(" "):
                    unknown += 1
            # model 路径段首连字符形态
            # （Round YE）：此前
            # -model.step、dir/-model.step、
            # dir/--models/a.step 段首 ASCII
            # 连字符（选项式段）与合法段内
            # 连字符（my-model.step、
            # dir-name/a.step）同零计数静
            # 默——段首连字符在命令行/脚本
            # 工具链中易被当选项吞没（裸 -
            # 为 stdin 惯例、-- 为选项终止
            # 符），模型文件声明跨工具不可
            # 复现、偏差无从归因。现剥离
            # scheme/盘符后的段逐段计一入
            # 同账：段以 - 起计一（多连字
            # 符仍一、裸 -/-- 段照计、尾段
            # 与目录段同口径）；段内连字符、
            # Unicode 减号/短横线（非 ASCII
            # 连字符）合法不收紧，段首空格
            # 后连字符只入 YD 段首空格账不
            # 双计。与既有各账逐项叠加不合
            # 并（C:/-a.step 盘符一与段首一
            # 共二、-MODEL~1.step 段首一与
            # 8.3 别名一共二、-${FOO}/
            # a.step 段首一与变量前邻接一共
            # 二）。只入披露账、非
            # finding。计数循环与下 YF
            # 段首感叹号合并（双循环合并，
            # YF/YE 交叉残留）：段首字符
            # 互斥、单段至多计一，口径
            # 不变。
            # model 路径段首感叹号形态
            # （Round YF）：此前
            # !model.step、dir/!model.step、
            # dir/!!models/a.step 段首 ASCII
            # 感叹号（shell 历史展开式段）
            # 与合法段内感叹号
            # （my!model.step）同零计数静
            # 默——段首感叹号在交互 shell/
            # 脚本工具链中易被历史展开吞
            # 没或改写（裸 ! 段同），模型
            # 文件声明跨工具不可复现、偏
            # 差无从归因。现剥离 scheme/
            # 盘符后的段逐段计一入同账：
            # 段以 ! 起计一（多感叹号仍
            # 一、裸 !/!! 段照计、尾段与
            # 目录段同口径）；段内感叹号、
            # 全角感叹号（非 ASCII）合法
            # 不收紧，段首空格/连字符后感
            # 叹号只入 YD/YE 段首账不双
            # 计。与既有各账逐项叠加不合
            # 并（C:/!a.step 盘符一与段首
            # 一共二、!${FOO}/a.step 段首
            # 一与变量前邻接一共二、
            # !%FOO%/a.step 本体/前邻接/
            # 段首三账共三）。只入披露账、
            # 非 finding。
            # model 路径段首加号形态
            # （Round YG）：此前
            # +model.step、dir/+model.step、
            # dir/++models/a.step 段首 ASCII
            # 加号（URL 空格编码式段）与合
            # 法段内加号（my+model.step）同
            # 零计数静默——段首加号在 URL/
            # 表单编码工具链中被解码为空格
            # （裸 + 段同），模型文件声明跨
            # 工具不可复现、偏差无从归因。
            # 现剥离 scheme/盘符后的段逐段
            # 计一入同账：段以 + 起计一（多
            # 加号仍一、裸 +/++ 段照计、尾
            # 段与目录段同口径）；段内加
            # 号、全角加号（非 ASCII）合法
            # 不收紧，段首空格/连字符/感叹
            # 号后加号只入 YD/YE/YF 段首账
            # 不双计。与既有各账逐项叠加不
            # 合并（C:/+a.step 盘符一与段首
            # 一共二、+${FOO}/a.step 段首一
            # 与变量前邻接一共二、
            # +%FOO%/a.step 本体/前邻接/段
            # 首三账共三）。只入披露账、非
            # finding。计数循环与 YE/YF 段
            # 首连字符/感叹号同合并：段首字
            # 符互斥、单段至多计一。
            # model 路径段首井号形态
            # （Round YH）：此前
            # #model.step、dir/#model.step、
            # dir/##models/a.step 段首 ASCII
            # 井号（URL fragment 式段）与合
            # 法段内井号（my#model.step、尾
            # 片段 a.step#frag 只计扩展名
            # 一）同零计数静默——段首井号在
            # URL/脚本工具链中被当 fragment
            # 起点或注释吞没（裸 # 段同），
            # 模型文件声明跨工具不可复现、
            # 偏差无从归因。现剥离 scheme/
            # 盘符后的段逐段计一入同账：段
            # 以 # 起计一（多井号仍一、裸
            # #/## 段照计、尾段与目录段同
            # 口径）；段内井号、全角井号
            # （非 ASCII）合法不收紧，段首
            # 空格/连字符/感叹号/加号后井
            # 号只入 YD/YE/YF/YG 段首账不
            # 双计。与既有各账逐项叠加不合
            # 并（C:/#a.step 盘符一与段首一
            # 共二、#${FOO}/a.step 段首一与
            # 变量前邻接一共二、
            # #%FOO%/a.step 本体/前邻接/段
            # 首三账共三）。只入披露账、非
            # finding。计数循环与 YE/YF/YG
            # 段首连字符/感叹号/加号同合
            # 并：段首字符互斥、单段至多计
            # 一。
            # model 路径段首 at 符号形态
            # （Round YI）：此前
            # @model.step、dir/@model.step、
            # dir/@@models/a.step 段首 ASCII
            # at 符号（提及式段）与合法段内
            # at 符号（my@model.step）同零
            # 计数静默——段首 at 符号在
            # shell/构建工具链中被当响应文
            # 件、作用域包或提及标记吞没改
            # 写（裸 @/@@ 段同），模型文件
            # 声明跨工具不可复现、偏差无从
            # 归因。现剥离 scheme/盘符后的
            # 段逐段计一入同账：段以 @ 起
            # 计一（多 at 符号仍一、裸
            # @/@@ 段照计、尾段与目录段同
            # 口径）；段内 at 符号、全角 at
            # 符号（非 ASCII）合法不收紧，
            # 段首空格/连字符/感叹号/加号/
            # 井号后 at 符号只入
            # YD/YE/YF/YG/YH 段首账不双
            # 计。与既有各账逐项叠加不合
            # 并（C:/@a.step 盘符一与段首
            # 一共二、@${FOO}/a.step 段首一
            # 与变量前邻接一共二、
            # @%FOO%/a.step 本体/前邻接/段
            # 首三账共三）。只入披露账、非
            # finding。计数循环与
            # YE/YF/YG/YH 段首连字符/感叹
            # 号/加号/井号同合并：段首字符
            # 互斥、单段至多计一。
            # model 路径段首脱字符形态
            # （Round YT）：此前
            # ^old^new.step、dir/^old^new/
            # a.step、^model.step 段首 ASCII
            # 脱字符（快速替换式段）与合法段
            # 内脱字符（a^b.step、dir/a^b
            # .step）同零计数静默（YS 只扩
            # 段内 !^）——段首脱字符在交互
            # shell 中为快速替换记号、脚本
            # 工具链中易被展开改写（裸 ^/^^
            # 段同），模型文件声明跨工具不
            # 可复现、偏差无从归因。现剥离
            # scheme/盘符后的段逐段计一入
            # 同账：段以 ^ 起计一（多脱字
            # 符仍一、尾段与目录段同口
            # 径）；段内脱字符、全角脱字符
            # （非 ASCII）合法不收紧，段首
            # 空格/连字符/感叹号/加号/井
            # 号/at 符号后脱字符只入
            # YD/YE/YF/YG/YH/YI 段首账不双
            # 计。与既有各账逐项叠加不合
            # 并（C:/^a.step 盘符一与段首一
            # 共二、^${FOO}.step 段首一与
            # 变量前邻接一共二、^%FOO%
            # .step 本体/前邻接/段首三账共
            # 三）。只入披露账、非
            # finding。保守披露口径（YT 交
            # 叉残留明示）：非快速替换形态
            # 的段首脱字符（^model.step 单
            # 脱字符段）亦同计一，不按
            # ^old^new 双脱字符形态收窄——
            # 披露账宁宽勿漏、非 finding。
            # 计数循环与 YE/YF/YG/YH/YI 段
            # 首连字符/感叹号/加号/井号/
            # at 符号同合并：段首字符互斥、
            # 单段至多计一。
            # model 路径段首等号形态
            # （Round YU）：此前 =cmd.step、
            # dir/=cmd/a.step、=model.step
            # 段首 ASCII 等号（等号展开式
            # 段）与合法段内等号
            # （a=b.step、dir/a=b.step）同
            # 零计数静默（YT 只扩段首脱字
            # 符）——段首等号在 zsh 等交互
            # shell 中为等号展开记号（=cmd
            # 展开为命令全路径）、脚本工具
            # 链中易被展开改写（裸 =/== 段
            # 同），模型文件声明跨工具不可
            # 复现、偏差无从归因。现剥离
            # scheme/盘符后的段逐段计一入
            # 同账：段以 = 起计一（多等号
            # 仍一、尾段与目录段同口径）；
            # 段内等号、全角等号（非
            # ASCII）合法不收紧，段首空
            # 格/连字符/感叹号/加号/井
            # 号/at 符号/脱字符后等号只入
            # YD/YE/YF/YG/YH/YI/YT 段首账
            # 不双计。与既有各账逐项叠加
            # 不合并（C:/=a.step 盘符一与
            # 段首一共二、=${FOO}.step 段
            # 首一与变量前邻接一共二、
            # =%FOO%.step 本体/前邻接/段
            # 首三账共三）。只入披露账、非
            # finding。保守披露口径（YU 交
            # 叉残留明示）：非等号展开形态
            # 的段首等号（=model.step 等）亦
            # 同计一，不按 =cmd 命令名形态
            # 收窄——披露账宁宽勿漏、非
            # finding。计数循环与
            # YE/YF/YG/YH/YI/YT 段首连字
            # 符/感叹号/加号/井号/at 符
            # 号/脱字符同合并：段首字符互
            # 斥、单段至多计一。
            # model 路径段首左括号形态
            # （Round YV）：此前 (a.step、
            # dir/(a/b.step、(model.step 段
            # 首 ASCII 左括号（子 shell 式
            # 段）与合法段内左括号
            # （a(b.step、dir/a(b.step）同
            # 零计数静默（YU 只扩段首等
            # 号）——段首左括号在 shell 中
            # 为子 shell/数组记号、脚本工
            # 具链中易被解析改写（裸 (/(( 
            # 段同），模型文件声明跨工具不
            # 可复现、偏差无从归因。现剥离
            # scheme/盘符后的段逐段计一入
            # 同账：段以 ( 起计一（多左括
            # 号仍一、尾段与目录段同口
            # 径）；段内左括号、全角左括号
            # （非 ASCII）合法不收紧，段首
            # 空格/连字符/感叹号/加号/井
            # 号/at 符号/脱字符/等号后左括
            # 号只入 YD/YE/YF/YG/YH/YI/
            # YT/YU 段首账不双计。与既有
            # 各账逐项叠加不合并
            # （C:/(a.step 盘符一与段首一
            # 共二、(${FOO}.step 段首一与
            # 变量前邻接一共二、(%FOO%
            # .step 本体/前邻接/段首三账共
            # 三）。只入披露账、非
            # finding。计数循环与
            # YE/YF/YG/YH/YI/YT/YU 段首连
            # 字符/感叹号/加号/井号/at 符
            # 号/脱字符/等号同合并：段首字
            # 符互斥、单段至多计一。
            # model 路径段首分号形态
            # （Round YW）：此前 ;a.step、
            # dir/;a/b.step、;model.step 段
            # 首 ASCII 分号（命令分隔式
            # 段）与合法段内分号
            # （a;b.step、dir/a;b.step）同
            # 零计数静默（YV 只扩段首左括
            # 号）——段首分号在 shell/构建
            # 工具链中为命令分隔记号、脚本
            # 工具链中易被解析截断改写（裸
            # ;/;; 段同），模型文件声明跨
            # 工具不可复现、偏差无从归因。
            # 现剥离 scheme/盘符后的段逐段
            # 计一入同账：段以 ; 起计一
            # （多分号仍一、尾段与目录段
            # 同口径）；段内分号、全角分号
            # （非 ASCII）合法不收紧，段首
            # 空格/连字符/感叹号/加号/井
            # 号/at 符号/脱字符/等号/左括
            # 号后分号只入既有段首账不双
            # 计。与既有各账逐项叠加不合
            # 并（C:/;a.step 盘符一与段首
            # 一共二、;${FOO}.step 段首一
            # 与变量前邻接一共二、;%FOO%
            # .step 本体/前邻接/段首三账共
            # 三）。只入披露账、非
            # finding。保守披露口径：非命
            # 令分隔形态的段首分号
            # （;model.step）亦同计一，披
            # 露账宁宽勿漏。计数循环与既
            # 有段首字符同合并：段首字符互
            # 斥、单段至多计一。
            # model 路径段首 & 形态
            # （Round YX）：此前 &a.step、
            # dir/&a/b.step、&model.step 段
            # 首 ASCII &（后台执行式段）与
            # 合法段内 &（a&b.step、
            # dir/a&b.step、a&&b.step）同零
            # 计数静默（YW 只扩段首分
            # 号）——段首 & 在 shell/构建工
            # 具链中为后台执行/命令分隔记
            # 号、脚本工具链中易被解析截断
            # 改写（裸 &/&& 段同），模型文
            # 件声明跨工具不可复现、偏差无
            # 从归因。现剥离 scheme/盘符后
            # 的段逐段计一入同账：段以 &
            # 起计一（多 & 仍一、尾段与目
            # 录段同口径）；段内 &、全角 &
            # （非 ASCII）合法不收紧，段首
            # 空格/连字符/感叹号/加号/井
            # 号/at 符号/脱字符/等号/左括
            # 号/分号后 & 只入既有段首账不
            # 双计。与既有各账逐项叠加不合
            # 并（C:/&a.step 盘符一与段首
            # 一共二、&${FOO}.step 段首一
            # 与变量前邻接一共二、&%FOO%
            # .step 本体/前邻接/段首三账共
            # 三）。只入披露账、非
            # finding。保守披露口径：非后
            # 台执行形态的段首 &
            # （&model.step）亦同计一，披
            # 露账宁宽勿漏。
            # model 路径段首右括号形态
            # （Round YY）：此前 )a.step、
            # dir/)a/b.step、)model.step 段
            # 首 ASCII 右括号（子 shell 闭
            # 合式段）与合法段内右括号
            # （a)b.step、a((1))b.step）同
            # 零计数静默（YX 只扩段首
            # &）——段首右括号在 shell/构
            # 建工具链中为子 shell/分组闭
            # 合记号、脚本工具链中易被解析
            # 截断改写（裸 )/)) 段同），模
            # 型文件声明跨工具不可复现、偏
            # 差无从归因。现剥离 scheme/盘
            # 符后的段逐段计一入同账：段以
            # ) 起计一（多右括号仍一、尾段
            # 与目录段同口径）；段内右括
            # 号、全角右括号（非 ASCII）合
            # 法不收紧，段首空格/连字符/感
            # 叹号/加号/井号/at 符号/脱字
            # 符/等号/左括号/分号/& 后右括
            # 号只入既有段首账不双计。与既
            # 有各账逐项叠加不合并
            # （C:/)a.step 盘符一与段首一共
            # 二、)${FOO}.step 段首一与变
            # 量前邻接一共二、)%FOO%.step
            # 本体/前邻接/段首三账共三）。
            # 只入披露账、非 finding。保守
            # 披露口径：非闭合形态的段首右
            # 括号（)model.step）亦同计
            # 一，披露账宁宽勿漏。计数循环
            # 与既有段首字符同合并：段首字
            # 符互斥、单段至多计一。
            # model 路径段首右方括号形态
            # （Round ZA）：此前 ]a.step、
            # dir/]a/b.step、]model.step 段
            # 首 ASCII 右方括号（字符类闭
            # 合式段）与合法段内右方括号
            # （a]b.step、a]]b.step）同零
            # 计数静默（YY 只扩段首右括
            # 号、YZ 段首竖线已由 XS 非法
            # 字符账逐字计）——段首右方括
            # 号在 shell/glob 工具链中为字
            # 符类闭合记号、脚本工具链中易
            # 被解析截断改写（裸 ]/]] 段
            # 同），模型文件声明跨工具不可
            # 复现、偏差无从归因。现剥离
            # scheme/盘符后的段逐段计一入
            # 同账：段以 ] 起计一（多右方
            # 括号仍一、尾段与目录段同口
            # 径）；段内右方括号、全角右方
            # 括号（非 ASCII）合法不收紧，
            # 段首空格/连字符后右方括号只
            # 入既有段首账不双计，段首竖
            # 线后右方括号只入 XS 非法字
            # 符账（|]a.step 一）、右方括
            # 号后竖线两账叠加共二
            # （]|a.step 段首一与非法字符
            # 一，防双计口径同 YZ）。与既
            # 有各账逐项叠加不合并
            # （C:/]a.step 盘符一与段首一共
            # 二、]${FOO}.step 段首一与变
            # 量前邻接一共二、]%FOO%.step
            # 本体/前邻接/段首三账共三）；
            # glob 字符类逐类计不受段首账
            # 影响（[]].step 字符类一、
            # [abc]]a.step 字符类一、段首
            # 右方括号后字符类 ]a[bc].step
            # 两账共二）。只入披露账、非
            # finding。保守披露口径：非字
            # 符类闭合形态的段首右方括号
            # （]model.step）亦同计一，披
            # 露账宁宽勿漏。计数循环与既
            # 有段首字符同合并：段首字符互
            # 斥、单段至多计一。
            # model 路径段首单引号形态
            # （Round ZB）：此前 'a.step、
            # dir/'a/b.step、'model.step 段
            # 首 ASCII 单引号（引号式段
            # 首）与合法段内单引号
            # （a'b.step、a''b.step）同零
            # 计数静默（YN 只 pin 裸 $ 账
            # 计 $'...'、单引号本身不设
            # 账，ZA 只扩段首右方括号）
            # ——段首单引号在 shell 工具链
            # 中为引号开启记号、脚本工具
            # 链中易被解析截断改写（裸
            # '' 段同），模型文件声明跨工
            # 具不可复现、偏差无从归因。
            # 现剥离 scheme/盘符后的段逐
            # 段计一入同账：段以 ' 起计
            # 一（多单引号仍一、尾段与目
            # 录段同口径）；段内单引号、
            # 全角引号（非 ASCII）合法不
            # 收紧，段首空格/连字符后单
            # 引号只入既有段首账不双计，
            # 段首竖线后单引号只入 XS 非
            # 法字符账（|'a.step 一）、单
            # 引号后竖线两账叠加共二
            # （'|a.step 段首一与非法字符
            # 一，防双计口径同 YZ/ZA）。
            # 与既有各账逐项叠加不合并
            # （C:/'a.step 盘符一与段首一
            # 共二、'${FOO}.step 段首一与
            # 变量前邻接一共二、
            # '%FOO%.step 本体/前邻接/段
            # 首三账共三）；ANSI-C 引号
            # $'...' 段首为 $、仍只入裸
            # $ 账不双计（$'a'.step 一，
            # YN 口径不变）。只入披露账、
            # 非 finding。保守披露口径：
            # 非引号开启形态的段首单引号
            # （'model.step）亦同计一，
            # 披露账宁宽勿漏。计数循环与
            # 既有段首字符同合并：段首字
            # 符互斥、单段至多计一。
            # model 路径段首右花括号形态
            # （Round ZC）：此前 }a.step、
            # dir/}a/b.step、}model.step 段
            # 首 ASCII 右花括号（花括号闭
            # 合式段首）与合法段内右花括
            # 号（a}b.step、model}.step）
            # 同零计数静默（ZB 只扩段首单
            # 引号、YK 花括号展开只逐组
            # 计 {a,b} 式展开组、孤右花括
            # 号不设账）——段首右花括号在
            # shell/构建工具链中为花括号展
            # 开/分组闭合记号、脚本工具链
            # 中易被解析截断改写（裸 }/}}
            # 段同），模型文件声明跨工具不
            # 可复现、偏差无从归因。现剥离
            # scheme/盘符后的段逐段计一入
            # 同账：段以 } 起计一（多右花
            # 括号仍一、尾段与目录段同口
            # 径）；段内右花括号、全角右花
            # 括号（非 ASCII）合法不收紧，
            # 段首空格/连字符/单引号后右
            # 花括号只入既有段首账不双
            # 计，段首竖线后右花括号只入
            # XS 非法字符账（|}a.step
            # 一）、右花括号后竖线两账叠
            # 加共二（}|a.step 段首一与非
            # 法字符一，防双计口径同
            # YZ/ZA/ZB）。与既有各账逐项
            # 叠加不合并（C:/}a.step 盘符
            # 一与段首一共二、}${FOO}.step
            # 段首一与变量前邻接一共二、
            # }%FOO%.step 本体/前邻接/段
            # 首三账共三、}a{b,c}.step 段
            # 首一与展开组一共二）；展开组
            # 段首为 { 不入本账（{a,b}.step
            # 只计展开一、{a,b}}c.step 段
            # 内右花括号合法同只一），
            # ${FOO} 变量段首为 $、闭合花
            # 括号段内合法不双计
            # （${FOO}/a.step 零计、
            # ${FOO}}a.step 只计变量后邻
            # 接一）。只入披露账、非
            # finding。保守披露口径：非闭
            # 合形态的段首右花括号
            # （}model.step）亦同计一，披
            # 露账宁宽勿漏。计数循环与既
            # 有段首字符同合并：段首字符互
            # 斥、单段至多计一。
            # model 路径段首逗号形态
            # （Round ZE）：此前 ,a.step、
            # dir/,a/b.step、,model.step 段
            # 首 ASCII 逗号（列表分隔式段
            # 首）与合法段内逗号（a,b.step、
            # a,,b.step）同零计数静默（ZD
            # 双引号入 XS 非法字符账、逗号
            # 非 Win32 禁用字符未扩，YK 花
            # 括号展开只逐组计 {a,b} 组内逗
            # 号、段首孤逗号不设账）——段首
            # 逗号在 shell/构建/CSV 列表工具
            # 链中为分隔记号、易被解析拆分
            # 改写（裸 ,/,, 段同），模型文
            # 件声明跨工具不可复现、偏差无
            # 从归因。现剥离 scheme/盘符后
            # 的段逐段计一入同账：段以 , 起
            # 计一（多逗号仍一、尾段与目录
            # 段同口径）；段内逗号、全角逗
            # 号（非 ASCII）合法不收紧，段
            # 首空格/连字符/单引号/右花括
            # 号后逗号只入既有段首账不双
            # 计，段首竖线/双引号后逗号只
            # 入 XS 非法字符账（|,a.step、
            # ",a.step 一）、逗号后竖线/双
            # 引号两账叠加共二（,|a.step、
            # ,"a.step 段首一与非法字符一，
            # 防双计口径同 YZ/ZA/ZB/ZC/ZD）。
            # 与既有各账逐项叠加不合并
            # （C:/,a.step 盘符一与段首一共
            # 二、,${FOO}.step 段首一与变量
            # 前邻接一共二、,%FOO%.step 本
            # 体/前邻接/段首三账共三、
            # ,{a,b}.step 段首一与展开组一
            # 共二）；展开组段首为 { 不入本
            # 账（{a,b}.step 只计展开一、组
            # 内逗号不另计）。只入披露账、
            # 非 finding。保守披露口径：非
            # 列表分隔形态的段首逗号
            # （,model.step）亦同计一，披
            # 露账宁宽勿漏。计数循环与既有
            # 段首字符同合并：段首字符互
            # 斥、单段至多计一。
            # 段首字符互斥限定（YJ，YI 交叉
            # 残留）：空格段首账（YD 独立循
            # 环）与 -/!/+/#/@/^/=/(/;/&/)/]/'/}/
            # , 合并循环段首字符互斥，单段段
            # 首账至多计一；互斥只限段首合
            # 并账内，跨账（非法字符/盘符/
            # 变量邻接/扩展名/glob 字符类/
            # 段内形态等）照逐项叠加不合
            # 并；glob 字符类（下）逐类
            # 计、不受此限。
            for segment in segments:
                if segment.startswith(
                        ("-", "!", "+", "#", "@",
                         "^", "=", "(", ";", "&",
                         ")", "]", "'", "}",
                         ",")):
                    unknown += 1
            # model 路径历史展开段内形态
            # （Round YR）：此前段内 !!
            # （a!!b.step、dir/a!!b.step、
            # echo!!.step）与合法段内单感
            # 叹号（my!model.step）同零计
            # 数静默（YF 只扩段首感叹
            # 号）——!! 为交互 shell 历史
            # 展开记号、段内出现同样被展
            # 开改写，字面双感叹号文件名
            # 跨工具不可复现、偏差无从归
            # 因。现剥离 scheme/盘符后的
            # 段逐处计一入同账：段内 !!
            # 非重叠逐处计（a!!!!b 两
            # 处、a!!!b 一处）；段首感叹
            # 号连串只入 YF 段首账不双计
            # （!!!.step 仍一、!!x!! 段首
            # 一与段内一共二），段首空格/
            # 连字符后 !! 照计段内一
            # （-!!.step 段首一与段内一共
            # 二）。!$ 段内形态由裸 $ 账
            # 计一不另设账（a!$.step 一、
            # 同 YL $(...) 裸 $ 口径），段
            # 首 !$ 由段首一与裸 $ 一共
            # 二；段内单感叹号、全角感叹
            # 号合法不收紧。与既有各账逐
            # 项叠加不合并。只入披露账、
            # 非 finding。
            # 历史替换段内形态（Round
            # YS）：段内 !^（a!^b.step、
            # dir/a!^b.step、echo!^.step）
            # 此前同零计数静默——!^ 为历
            # 史首参记号、段内出现同样被
            # 展开改写。现与 !! 同一非重
            # 叠扫描逐处计一：a!^!^ 两
            # 处、a!^^ 一处，a!!^ 只计
            # !! 一处不双计（扫描逐字消
            # 耗）；段首 !^/!!^ 只入段首
            # 账（仍一），段首连字符后
            # !^ 照计段内一（-!^.step 共
            # 二）；段内单 ^（a^b.step）
            # 合法不收紧。段首连串整串口
            # 径（YS，YR 交叉残留明示）：
            # !!!!x 四连整串只入段首账
            # 一、不按两处 !! 计，连串长
            # 度不影响段首账，段内扫描自
            # 连串末起；段首空格后 !!
            # 非连串（ !!.step 段首空格
            # 一与段内 !! 一共二）。
            for segment in segments:
                _bang_run = len(segment) - len(
                    segment.lstrip("!"))
                _hist_i = max(1, _bang_run)
                while _hist_i < len(segment) - 1:
                    if segment[_hist_i:_hist_i + 2] \
                            in ("!!", "!^"):
                        unknown += 1
                        _hist_i += 2
                    else:
                        _hist_i += 1
            # model 路径 glob 括号段形态
            # （Round YJ）：此前
            # model[12].step、dir/[abc]/
            # a.step、[a-z]model.step 字符
            # 类形态与合法字面段同零计数静
            # 默（* ? 通配符已由 XS 非法字
            # 符账逐字计，括号字符类未扩）
            # ——字符类在 shell/glob 工具链
            # 中被展开匹配、字面括号文件名
            # 跨工具不可复现、偏差无从归
            # 因。现剥离 scheme/盘符后的段
            # 逐个字符类计一入同账：[ 后可
            # 选 !/^ 否定、紧跟的 ] 为字面
            # 成员（[]]、[!]] 照计），其后
            # 须有非空内容与闭合 ] 才成类
            # （[a-z][0-9] 两类共二）；未闭
            # 合 [abc、空 []、段内孤 ] 为
            # 字面合法不收紧（glob 同口径
            # 不展开；段首孤 ] 自 ZA 起入
            # 段首合并账计一，见上），全角
            # 括号（非 ASCII）合
            # 法。与既有各账逐项叠加不合并
            # （C:/[abc].step 盘符一与字符
            # 类一共二、-[abc].step 段首一
            # 与字符类一共二、${FOO}[abc]
            # .step 变量后邻接一与字符类一
            # 共二）。只入披露账、非
            # finding。
            for segment in segments:
                index = 0
                while index < len(segment):
                    if segment[index] != "[":
                        index += 1
                        continue
                    cursor = index + 1
                    if cursor < len(segment) \
                            and segment[cursor] \
                            in ("!", "^"):
                        cursor += 1
                    if cursor < len(segment) \
                            and segment[cursor] \
                            == "]":
                        cursor += 1
                    closing = segment.find(
                        "]", cursor)
                    if closing < 0:
                        # break 口径（YK，YJ 交叉
                        # 残留）：段内再无 ] 时其后
                        # 任何 [ 同样未闭合、字面合
                        # 法，break 与逐字 continue
                        # 等价，不漏计后续字符类。
                        break
                    unknown += 1
                    index = closing + 1
            # model 路径花括号展开段形态
            # （Round YK）：此前 {a,b}.step、
            # model{a,b}.step、dir/{a,b}/
            # x.step、{a..z}.step 花括号展开
            # 形态与合法字面段同零计数静默
            # （YJ 只扩 glob 字符类）——花括
            # 号展开在 shell/构建工具链中被
            # 展开为多路径、字面花括号文件
            # 名跨工具不可复现、偏差无从归
            # 因。现剥离 scheme/盘符后的路
            # 径逐个展开组计一入同账：组内
            # 顶层逗号（{a,b}）或范围形态
            # （{a..z}/{1..9}，单字母/整数
            # 端点）成
            # 展开组，嵌套组逐个计
            # （{a,{b,c}} 外内共二），组内含
            # 分隔符照计（{a/b,c/d}.step 一
            # 组）；无逗号无范围 {a}/空 {}/
            # 未闭合 {a,b/孤 } 为字面合法不
            # 收紧（shell 同口径不展开），全
            # 角花括号合法。${NAME} 变量形态
            # 豁免本账（变量账另计，
            # ${FOO,bar} 畸形变量只计一不双
            # 计）。变量体内展开组口径明示
            # （YL，YK 交叉残留）：豁免只限
            # 紧跟 $ 的 { 本体，体内再嵌展
            # 开组照计一与畸形变量账叠加
            # （${{a,b}}.step、${FOO{a,b}}
            # .step 各共二），无内组时不双
            # 计。与既有各账逐项叠加不合
            # 并（C:/{a,b}.step 盘符一与展
            # 开一共二、-{a,b}.step 段首一
            # 与展开一共二、{a,b}%FOO%/
            # a.step 展开/本体/后邻接三账共
            # 三）。只入披露账、非 finding。
            brace_index = 0
            while brace_index < len(dir_path):
                if dir_path[brace_index] != "{" \
                        or (brace_index > 0
                            and dir_path[
                                brace_index - 1]
                            == "$"):
                    brace_index += 1
                    continue
                depth = 0
                closing = -1
                for cursor in range(
                        brace_index, len(dir_path)):
                    if dir_path[cursor] == "{":
                        depth += 1
                    elif dir_path[cursor] == "}":
                        depth -= 1
                        if depth == 0:
                            closing = cursor
                            break
                if closing < 0:
                    # 未闭合逐字继续扫描（YL，
                    # YK 交叉残留）：此前 break
                    # 使未闭合外层后的内层展开
                    # 组漏计（{a,b{c,d}.step、
                    # {{a,b}.step 零计）；现未闭
                    # 合 { 本身字面合法不计、逐
                    # 字前进，内层闭合组照计一。
                    brace_index += 1
                    continue
                content = dir_path[
                    brace_index + 1:closing]
                inner_depth = 0
                top_comma = False
                for char in content:
                    if char == "{":
                        inner_depth += 1
                    elif char == "}":
                        inner_depth -= 1
                    elif inner_depth == 0 \
                            and char == ",":
                        top_comma = True
                # 范围端点只认单字母/整数
                # （{a...z}/{aa..zz} shell 不展
                # 开、字面合法）。整数端点/步
                # 长 + 前缀口径（YL，YK 交叉
                # 残留）：bash {+1..9}/
                # {1..+9} 照常展开、照计一，
                # 此前只认 - 前缀漏计；字母端
                # 点 + 前缀 {+a..z} bash 不展
                # 开、字面合法零计，+ 只限整
                # 数形态。范围形态收窄（YL，
                # Discovery DeepSeek 席
                # YJ–YK 批 minor）：混合端点
                # {a..5}/{5..a} 与字母范围步
                # 长 {a..z..2} 不计（YL 收窄
                # 纠正，YM，YL 交叉残留）：
                # bash 实测 {a..z..2}/
                # {a..z..+2}/{a..z..-2} 均照
                # 常展开，字母范围恢复可选带
                # 符号步长计数、期望 0→1；
                # 混合端点仍不计。零步长
                # {a..z..0}/{1..9..0} bash
                # 按步长 1 展开、同计一
                # （YN pin，YM 交叉残留）。
                top_range = re.fullmatch(
                    r"(?:[A-Za-z]\.\.[A-Za-z]"
                    r"(?:\.\.[+-]?[0-9]+)?"
                    r"|[+-]?[0-9]+\.\.[+-]?[0-9]+"
                    r"(?:\.\.[+-]?[0-9]+)?)",
                    content) is not None
                if top_comma or top_range:
                    unknown += 1
                brace_index += 1
            # model 路径命令替换段形态
            # （Round YL）：$(...) 形态此前
            # 已由变量扫描裸 $ 账逐个计一
            # （$(pwd)/a.step、$((1+2))
            # 算术形态、$() 空形态同计一，
            # 本轮 pin 不双计），但反引号
            # 形态 `pwd`/a.step、model`x`
            # .step、dir/`cmd`/a.step 与合
            # 法字面段同零计数静默——命令
            # 替换在 shell/构建工具链中被
            # 执行展开、KiCad 内不展开，字
            # 面反引号文件名跨工具不可复
            # 现、偏差无从归因。现剥离
            # scheme/盘符后的路径逐对反引
            # 号计一入同账（空对 `` 照计，
            # 多对逐项叠加，组内含分隔符
            # 照计）；未闭合单反引号、转义
            # \` 字面形态、全角反引号合法
            # 不收紧（shell 同口径不展
            # 开）。与既有各账逐项叠加不合
            # 并（C:/`x`/a.step 盘符一与命
            # 令替换一共二、-`x`.step 段首
            # 一与命令替换一共二、嵌套
            # $(echo `x`).step 裸 $ 一与反
            # 引号一共二）。只入披露账、非
            # finding。
            def _escaped_backtick(pos):
                # 前置奇数个反斜杠为 shell
                # 转义字面反引号，不成替换
                # 界；偶数个（转义反斜杠后）
                # 照常成界。
                slashes = 0
                cursor = pos - 1
                while cursor >= 0 and \
                        dir_path[cursor] == "\\":
                    slashes += 1
                    cursor -= 1
                return slashes % 2 == 1
            tick_index = 0
            while tick_index < len(dir_path):
                if dir_path[tick_index] != "`" \
                        or _escaped_backtick(
                            tick_index):
                    tick_index += 1
                    continue
                closing = -1
                for cursor in range(
                        tick_index + 1,
                        len(dir_path)):
                    if dir_path[cursor] == "`" \
                            and not \
                            _escaped_backtick(
                                cursor):
                        closing = cursor
                        break
                if closing < 0:
                    # 未闭合口径同 glob/花括
                    # 号：其后反引号全为转义
                    # 字面、无可闭合对，break
                    # 与逐字 continue 等价。
                    break
                unknown += 1
                tick_index = closing + 1
            # model 路径 8.3 短文件名波浪号
            # 形态（Round XW）：此前
            # MODEL~1.step、PROGRA~1/a.step、
            # LONGDI~1/LONGFI~1.STE 等
            # Windows 8.3 短文件名别名形态与
            # 字面长文件名同零计数静默——短
            # 名别名由文件系统按目录内容生
            # 成、跨机/跨目录不稳定，模型文
            # 件声明不可移植、偏差无从归
            # 因。现逐段计一入同账：段主干
            # （首点前）为一至六个非空白/
            # 非波浪号字符 + ~ + 非零起数字
            # 且主干总长不超八字符形态
            # （ABCDE~12 同认、ABCDEF~12
            # 主干九字不认），目录段与尾段
            # 同口径；扩展名不设限（别名主
            # 干挂 .step 长扩展名照计，披露
            # 口径宽于严格 8.3 写出形态，
            # 字面文件恰名 MODEL~1.step 亦
            # 只计披露）。波浪号非别名形态
            # 合法不收紧：backup~.step、
            # ~model.step、model~draft.step、
            # longfilename~1.step（主干超
            # 八）、a~1b.step、MODEL~0.step
            # （别名编号非零起）。与扩展名/
            # 保留名/目录账逐项叠加不合并
            # （LONGDI~1/LONGFI~1.STE 别名
            # 二与扩展名一共三）。只入披露
            # 账、非 finding。
            # 别名编号只认 ASCII 数字（XX，
            # XW 交叉残留）：\d 在 Unicode
            # 模式下同认阿拉伯-印度数字等，
            # MODEL~١ 非 Win32 别名形态、
            # 不计；编号尾随非 ASCII 数字
            # 同不认。隐藏段口径明示（XX）：
            # 点起段（.hidden/a.step、
            # dir/.hidden/a.step、.a.step）
            # 为 POSIX 隐藏文件/目录字面形
            # 态、合法零计，不入保留名/尾
            # 随点/别名账（./.. 点段既有
            # 豁免/上跳口径不变）。
            for segment in segments:
                stem = segment.split(".")[0]
                if len(stem) <= 8 and re.fullmatch(
                        r"[^./\\~\s]{1,6}~[1-9][0-9]*",
                        stem):
                    unknown += 1
            # model 路径混合分隔符形态
            # （Round XX）：此前 dir/sub\a.step、
            # dir\sub/a.step 与纯斜杠/纯反斜
            # 杠相对路径同零计数静默——反斜
            # 杠在 POSIX 上非分隔符、为文件
            # 名普通字符，混合形态声明跨平
            # 台不可复现、偏差无从归因。现
            # 剥离 scheme/盘符前缀后的目录
            # 路径同时含 / 与 \ 计一入同账
            # （形态一计、多次切换不叠加，
            # 同绝对/UNC/scheme 形态账口
            # 径）；纯斜杠与纯反斜杠合法不
            # 变，scheme 权威双分隔符已剥
            # 离不入判（http:\/h/a.step 只计
            # 协议一），权威后混合照计
            # （http://h/a\b.step 协议一与
            # 混合一共二），UNC/盘符/变量
            # 路径混合与既有各账逐项叠加
            # （//server/share\a.step 共三）。
            # 只入披露账、非 finding。
            # 段首反斜杠口径（Round ZL）：
            # 反斜杠本身即分隔符，纯反斜
            # 杠相对路径合法零计；段首反
            # 斜杠只在首部绝对/UNC 或与斜
            # 杠相邻混合+空段时入账，不设
            # 段首字符账、不与段首合并账
            # 双计，全角反斜杠字面合法。
            # 段首斜杠口径（Round ZM）：
            # 斜杠本身即分隔符，纯斜杠
            # 相对路径合法零计；段首斜
            # 杠只在首部绝对/UNC 或内部
            # 空段时入账，不设段首字符
            # 账、不与段首合并账双计，
            # 全角斜杠字面合法。
            # 段首点口径（Round ZN）：段
            # 首点后接非点字符为隐藏段
            # 合法零计，纯点段只入内部
            # 点段/上跳/尾随点账，不设
            # 段首字符账、不与段首合并
            # 账双计，全角点字面合法。
            # 段首下划线口径（Round
            # ZO）：段首下划线为标识符
            # 字面形态合法零计，不设段
            # 首字符账、不与段首合并账
            # 双计，全角下划线字面合法。
            # 段首数字口径（Round ZP）：
            # 段首数字为版本/规格字面形
            # 态合法零计，不设段首字符
            # 账、不与段首合并账双计，
            # 全角数字字面合法。
            # 段首字母口径（Round ZQ）：
            # 段首字母为标识符字面形态
            # 合法零计，不设段首字符
            # 账、不与段首合并账双计，
            # 全角字母字面合法。
            # 段首汉字口径（Round ZR）：
            # 段首汉字为 CJK 标识符字面
            # 形态合法零计，不设段首字
            # 符账、不与段首合并账双
            # 计，假名/谚文/CJK 扩展字
            # 面合法。
            # 段首假名口径（Round ZS）：
            # 段首假名（片假名/平假名/
            # 半角假名）为标识符字面形
            # 态合法零计，不设段首字符
            # 账、不与段首合并账双计，
            # 孤儿组合记号段首照孤儿账
            # 计一。
            # 段首谚文口径（Round ZT）：
            # 段首谚文（音节块/兼容字
            # 母/分解字母）为标识符字
            # 面形态合法零计，不设段首
            # 字符账、不与段首合并账双
            # 计，孤儿组合记号段首照孤
            # 儿账计一。
            # 段首西里尔口径（Round ZU）：
            # 段首西里尔（俄文/乌克兰
            # 文/扩展字母）为标识符字
            # 面形态合法零计，不设段首
            # 字符账、不与段首合并账双
            # 计，西里尔组合记号段首照
            # 孤儿账计一。
            # 段首希腊口径（Round ZV）：
            # 段首希腊（现代希腊/扩展
            # 希腊/古体字母）为标识符
            # 字面形态合法零计，不设段
            # 首字符账、不与段首合并账
            # 双计，希腊组合记号段首照
            # 孤儿账计一。
            # 段首希伯来口径（Round ZW）：
            # 段首希伯来（字母/尾形/表
            # 意形式）为标识符字面形态
            # 合法零计，不设段首字符
            # 账、不与段首合并账双计，
            # 希伯来组合记号段首照孤儿
            # 账计一。
            # 段首阿拉伯口径（Round ZX）：
            # 段首阿拉伯（字母/表意形
            # 式/连字/阿拉伯-印度数字）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，阿拉伯组
            # 合记号段首照孤儿账计一。
            # 段首天城文口径（Round ZY）：
            # 段首天城文（字母/独立元
            # 音/辅音连字/天城数字）为
            # 标识符字面形态合法零计，
            # 不设段首字符账、不与段首
            # 合并账双计，天城文组合记
            # 号段首照孤儿账计一。
            # 段首泰文口径（Round ZZ）：
            # 段首泰文（字母/前置元音/
            # 重复记号/泰文数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，泰文组合记号段首照孤儿
            # 账计一。
            # 段首老挝文口径（Round AAA）：
            # 段首老挝文（字母/前置元音/
            # 重复记号/老挝数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，老挝文组合记号段首照孤
            # 儿账计一。
            # 段首缅甸文口径（Round AAB）：
            # 段首缅甸文（字母/独立元音/
            # 小节记号/缅甸数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，缅甸文组合记号段首照孤
            # 儿账计一。
            # 段首高棉文口径（Round AAC）：
            # 段首高棉文（字母/独立元音/
            # 小节记号/高棉数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，高棉文组合记号段首照孤
            # 儿账计一。
            # 段首蒙古文口径（Round AAD）：
            # 段首蒙古文（字母/独立元音/
            # 小节记号/蒙古数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，自由变体选择符段首照孤
            # 儿账计一、元音分隔符照 Cf
            # 账计一。
            # 段首藏文口径（Round AAE）：
            # 段首藏文（字母/音节唵/
            # 垂符/藏文数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，藏文组合记号段首照孤
            # 儿账计一。
            # 段首僧伽罗文口径（Round
            # AAF）：段首僧伽罗文（字
            # 母/独立元音/小节记号/僧
            # 伽罗数字）为标识符字面形
            # 态合法零计，不设段首字符
            # 账、不与段首合并账双计，
            # 僧伽罗文组合记号段首照孤
            # 儿账计一。
            # 段首马拉雅拉姆文口径（Round
            # AAG）：段首马拉雅拉姆文（字
            # 母/独立元音/小节记号/马拉雅
            # 拉姆数字）为标识符字面形态
            # 合法零计，不设段首字符账、
            # 不与段首合并账双计，马拉雅
            # 拉姆文组合记号段首照孤儿账
            # 计一。
            # 段首泰米尔文口径（Round
            # AAH）：段首泰米尔文（字
            # 母/独立元音/visarga 记号/
            # 泰米尔数字）为标识符字面
            # 形态合法零计，不设段首字
            # 符账、不与段首合并账双计，
            # 泰米尔文组合记号段首照孤
            # 儿账计一。
            # 段首泰卢固文口径（Round
            # AAI）：段首泰卢固文（字
            # 母/独立元音/泰卢固数字）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，泰卢固文
            # 组合记号（含 visarga
            # U+0C03 为 Mc）段首照孤儿
            # 账计一。
            # 段首卡纳达文口径（Round
            # AAJ）：段首卡纳达文（字
            # 母/独立元音/卡纳达数字）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，卡纳达文
            # 组合记号（含 visarga
            # U+0C83 为 Mc、元音符号 i
            # U+0CBF 为 Mn）段首照孤儿
            # 账计一。
            # 段首古吉拉特文口径（Round
            # AAK）：段首古吉拉特文（字
            # 母/独立元音/古吉拉特数字）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，古吉拉特文
            # 组合记号（含 visarga
            # U+0A83 为 Mc、元音符号 i
            # U+0ABF 为 Mc、元音符号 u
            # U+0AC1 为 Mn）段首照孤儿
            # 账计一。
            # 段首旁遮普文口径（Round
            # AAL）：段首旁遮普文（字
            # 母/独立元音/旁遮普数字）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，旁遮普文
            # 组合记号（含 visarga
            # U+0A03 为 Mc、元音符号 i
            # U+0A3F 为 Mc、元音符号 u
            # U+0A41 为 Mn）段首照孤儿
            # 账计一。
            # 段首孟加拉文口径（Round
            # AAM）：段首孟加拉文（字
            # 母/独立元音/孟加拉数字）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，孟加拉文
            # 组合记号（含 visarga
            # U+0983 为 Mc、元音符号 i
            # U+09BF 为 Mc、元音符号 u
            # U+09C1 为 Mn）段首照孤儿
            # 账计一。
            # 段首奥里亚文口径（Round
            # AAN）：段首奥里亚文（字
            # 母/独立元音/奥里亚数字）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，奥里亚文
            # 组合记号（含 visarga
            # U+0B03 为 Mc、元音符号 i
            # U+0B3F 为 Mn、元音符号 u
            # U+0B41 为 Mn）段首照孤儿
            # 账计一。
            # 段首阿萨姆文口径（Round
            # AAO）：段首阿萨姆文（字
            # 母/独立元音/阿萨姆数字，
            # 含特有字母 U+09F0/U+09F1）
            # 为标识符字面形态合法零
            # 计，不设段首字符账、不与
            # 段首合并账双计，阿萨姆文
            # 组合记号（含 visarga
            # U+0983 为 Mc、元音符号 i
            # U+09BF 为 Mc、元音符号 u
            # U+09C1 为 Mn）段首照孤儿
            # 账计一。
            # 段首马尔代夫文口径（Round
            # AAP）：段首马尔代夫文（字
            # 母 U+0780..U+07A5 与
            # U+07B1，无本族数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，马尔代夫文元音记号（Mn
            # U+07A6..U+07B0，含
            # abafili U+07A6、ibifili
            # U+07A8、sukun U+07B0）段
            # 首照孤儿账计一。
            # 段首叙利亚文口径（Round
            # AAQ）：段首叙利亚文（字母
            # U+0710..U+072F 与
            # U+074D..U+074F，无本族数
            # 字）为标识符字面形态合法零
            # 计，不设段首字符账、不与段
            # 首合并账双计，叙利亚文组合
            # 记号（Mn U+0711 与
            # U+0730..U+074A，含 pthaha
            # U+0730、qushshaya
            # U+0741）段首照孤儿账计一，
            # 缩略记号 U+070F（Cf）照 Cf
            # 账计一，段首标点 U+0700
            # （Po）合法零计。
            # 段首撒马利亚文口径（Round
            # AAR）：段首撒马利亚文（字
            # 母 U+0800..U+0815 与修饰
            # 字母 Lm U+081A/U+0824/
            # U+0828，无本族数字）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，撒马利亚文组合记号（Mn
            # U+0816..U+0819 与
            # U+081B..U+0823/
            # U+0825..U+0827/
            # U+0829..U+082D，含 mark
            # in U+0816、vowel sign
            # long e U+081C、sukun
            # U+082C）段首照孤儿账计一，
            # 未分配码点 U+082E/U+083F
            # （Cn）照未分配账计一，段首
            # 标点 U+0830（Po）合法零计。
            # 段首曼达文口径（Round
            # AAS）：段首曼达文（字母
            # U+0840..U+0858，无本族数
            # 字）为标识符字面形态合法零
            # 计，不设段首字符账、不与段
            # 首合并账双计，曼达文组合记
            # 号（Mn U+0859 affrication/
            # U+085A vocalization/
            # U+085B gemination）段首照
            # 孤儿账计一，未分配码点
            # U+085C/U+085D/U+085F
            # （Cn）照未分配账计一，段首
            # 标点 U+085E（Po）合法零计。
            # 段首帝国阿拉米文口径（Round
            # AAT）：段首帝国阿拉米文（字
            # 母 U+10840..U+10855、数字
            # U+10858..U+1085F）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，本
            # 族无组合记号，通用组合记号段
            # 首照孤儿账计一，未分配码点
            # U+10856（Cn）照未分配账计
            # 一，段首标点 U+10857（Po）
            # 合法零计。
            # 段首帕尔米拉文口径（Round
            # AAU）：段首帕尔米拉文（字母
            # U+10860..U+10876、数字
            # U+10879..U+1087F、饰符
            # U+10877/U+10878）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，本
            # 族无组合记号且块内无未分配码
            # 点，通用组合记号段首照孤儿账
            # 计一。
            # 段首纳巴泰文口径（Round
            # AAV）：段首纳巴泰文（字母
            # U+10880..U+1089E，无本族数
            # 字/组合记号）为标识符字面形
            # 态合法零计，不设段首字符账、
            # 不与段首合并账双计，通用组合
            # 记号段首照孤儿账计一，未分配
            # 码点 U+1089F（Cn）照未分配账
            # 计一。
            # 段首哈特拉文口径（Round
            # AAW）：段首哈特拉文（字母
            # U+108E0..U+108F2 与
            # U+108F4/U+108F5、数字 No
            # U+108FB..U+108FF，无本族组
            # 合记号）为标识符字面形态合法
            # 零计，不设段首字符账、不与段
            # 首合并账双计，通用组合记号段
            # 首照孤儿账计一，未分配码点
            # U+108F3/U+108F6（Cn）照未分
            # 配账计一。
            # 段首古北阿拉伯文口径（Round
            # AAX）：段首古北阿拉伯文（字
            # 母 U+10A80..U+10A9C、数字
            # No U+10A9D..U+10A9F，无本族
            # 组合记号、块内无未分配码点）
            # 为标识符字面形态合法零计，不
            # 设段首字符账、不与段首合并账
            # 双计，通用组合记号段首照孤儿
            # 账计一，块外未分配码点
            # U+10AA0（Cn）照未分配账计一。
            # 段首古南阿拉伯文口径（Round
            # AAY）：段首古南阿拉伯文（字
            # 母 U+10A60..U+10A7C、数字
            # No U+10A7D..U+10A7E、数字指
            # 示符 Po U+10A7F，无本族组合
            # 记号、块内无未分配码点）为标
            # 识符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，通用组合记号段首照孤儿账
            # 计一，块外未分配码点
            # U+10AA0（Cn）照未分配账计一。
            # 段首摩尼文口径（Round
            # AAZ）：段首摩尼文（字母
            # U+10AC0..U+10AE4 含符号 So
            # U+10AC8、组合记号 Mn
            # U+10AE5..U+10AE6、数字 No
            # U+10AEB..U+10AEF、标点 Po
            # U+10AF0..U+10AF6，块内未分
            # 配 U+10AE7..U+10AEA 与
            # U+10AF7..U+10AFF）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，本
            # 族与通用组合记号段首照孤儿账
            # 计一，块内未分配码点照未分配
            # 账计一。
            # 段首阿维斯陀文口径（Round
            # ABA）：段首阿维斯陀文（字母
            # U+10B00..U+10B35、标点 Po
            # U+10B39..U+10B3F，无本族数
            # 字/组合记号，块内未分配
            # U+10B36..U+10B38）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，通
            # 用组合记号段首照孤儿账计一，
            # 块内未分配码点照未分配账计
            # 一。
            # 段首铭文巴列维文口径（Round
            # ABB）：段首铭文巴列维文（字
            # 母 U+10B60..U+10B72、数字
            # No U+10B78..U+10B7F，无本族
            # 标点/组合记号，块内未分配
            # U+10B73..U+10B77）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，通
            # 用组合记号段首照孤儿账计一，
            # 块内未分配码点照未分配账计
            # 一。
            # 段首铭文帕提亚文口径（Round
            # ABC）：段首铭文帕提亚文（字
            # 母 U+10B40..U+10B55、数字
            # No U+10B58..U+10B5F，无本族
            # 标点/组合记号，块内未分配
            # U+10B56..U+10B57）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，通
            # 用组合记号段首照孤儿账计一，
            # 块内未分配码点照未分配账计
            # 一。
            # 段首古意大利文口径（Round
            # ABD）：段首古意大利文（字
            # 母 U+10300..U+1031F 与
            # U+1032D..U+1032F、数字 No
            # U+10320..U+10323，无本族标
            # 点/组合记号，块内未分配
            # U+10324..U+1032C）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，通
            # 用组合记号段首照孤儿账计一，
            # 块内未分配码点照未分配账计
            # 一。
            # 段首古匈牙利文口径（Round
            # ABE）：段首古匈牙利文（大
            # 写字母 Lu U+10C80..U+10CB2、
            # 小写字母 Ll U+10CC0..U+10CF2、
            # 数字 No U+10CFA..U+10CFF，
            # 无本族标点/组合记号，块内未
            # 分配 U+10CB3..U+10CBF 与
            # U+10CF3..U+10CF9）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，通
            # 用组合记号段首照孤儿账计一，
            # 块内未分配码点照未分配账计
            # 一。
            # 段首古波斯楔形文口径（Round
            # ABF）：段首古波斯楔形文（字
            # 母 Lo U+103A0..U+103C3 与
            # U+103C8..U+103CF、词分隔符
            # Po U+103D0、数字 Nl
            # U+103D1..U+103D5，无本族组合
            # 记号，块内未分配
            # U+103C4..U+103C7 与
            # U+103D6..U+103DF）为标识符
            # 字面形态合法零计，不设段首字
            # 符账、不与段首合并账双计，通
            # 用组合记号段首照孤儿账计一，
            # 块内未分配码点照未分配账计
            # 一。
            # 段首乌加里特文口径（Round
            # ABG）：段首乌加里特文（字
            # 母 Lo U+10380..U+1039D、词
            # 分隔符 Po U+1039F，无本族数
            # 字/组合记号，块内未分配
            # U+1039E）为标识符字面形态合
            # 法零计，不设段首字符账、不与
            # 段首合并账双计，通用组合记号
            # 段首照孤儿账计一，块内未分配
            # 码点照未分配账计一。
            # 段首吕基亚文口径（Round
            # ABH）：段首吕基亚文（字母
            # Lo U+10280..U+1029C，无本族
            # 标点/数字/组合记号，块内未
            # 分配 U+1029D..U+1029F）为标
            # 识符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，通用组合记号段首照孤儿账
            # 计一，块内未分配码点照未分配
            # 账计一。
            # 段首吕底亚文口径（Round
            # ABI）：段首吕底亚文（字母
            # Lo U+10920..U+10939、三角
            # 记号 Po U+1093F，无本族数
            # 字/组合记号，块内未分配
            # U+1093A..U+1093E）为标识符
            # 字面形态合法零计，不设段首
            # 字符账、不与段首合并账双
            # 计，通用组合记号段首照孤儿
            # 账计一，块内未分配码点照未
            # 分配账计一。
            # 段首卡里亚文口径（Round
            # ABJ）：段首卡里亚文（字母
            # Lo U+102A0..U+102D0，无本
            # 族标点/数字/组合记号，块内
            # 未分配 U+102D1..U+102DF）
            # 为标识符字面形态合法零计，
            # 不设段首字符账、不与段首合
            # 并账双计，通用组合记号段首
            # 照孤儿账计一，块内未分配码
            # 点照未分配账计一。
            # 段首腓尼基文口径（Round
            # ABK）：段首腓尼基文（字母
            # Lo U+10900..U+10915、数字
            # 记号 No U+10916..U+1091B、
            # 词分隔符 Po U+1091F，无本
            # 族组合记号，块内未分配
            # U+1091C..U+1091E）为标识
            # 符字面形态合法零计，不设段
            # 首字符账、不与段首合并账双
            # 计，通用组合记号段首照孤儿
            # 账计一，块内未分配码点照未
            # 分配账计一。
            # 段首佉卢文口径（Round
            # ABL）：段首佉卢文（字母
            # Lo、组合记号 Mn、数字记
            # 号 No U+10A40..U+10A48、
            # 标点 Po U+10A50..U+10A58，
            # 块内未分配多段）字母/数
            # 字/标点为标识符字面形态
            # 合法零计，不设段首字符
            # 账、不与段首合并账双计，
            # 本族与通用组合记号段首照
            # 孤儿账计一，块内未分配码
            # 点照未分配账计一。
            # 段首婆罗米文口径（Round
            # ABM）：段首婆罗米文（字母
            # Lo、组合记号 Mc/Mn、标点
            # Po U+11047..U+1104D、数字
            # 记号 No U+11052..U+11065、
            # 十进制数字 Nd
            # U+11066..U+1106F，块内未分
            # 配 U+1104E..U+11051/
            # U+11076..U+1107E）字母/数
            # 字/标点为标识符字面形态合
            # 法零计，不设段首字符账、不
            # 与段首合并账双计，本族与通
            # 用组合记号段首照孤儿账计
            # 一，块内未分配码点照未分配
            # 账计一。
            # 段首悉昙文口径（Round
            # ABN）：段首悉昙文（字母
            # Lo、组合记号 Mc/Mn、标点
            # Po U+115C1..U+115D7，无本
            # 族数字，块内未分配
            # U+115B6..U+115B7/
            # U+115DE..U+115DF）字母/标
            # 点为标识符字面形态合法零
            # 计，不设段首字符账、不与段
            # 首合并账双计，本族与通用组
            # 合记号段首照孤儿账计一，块
            # 内未分配码点照未分配账计
            # 一。
            # 段首格兰塔文口径（Round
            # ABO）：段首格兰塔文（字母
            # Lo、组合记号 Mc/Mn，无本
            # 族标点/数字，块内未分配
            # U+11304/U+1134E 等）字母为
            # 标识符字面形态合法零计，不
            # 设段首字符账、不与段首合并
            # 账双计，本族与通用组合记号
            # 段首照孤儿账计一，块内未分
            # 配码点照未分配账计一。
            # 段首沙拉达文口径（Round
            # ABP）：段首沙拉达文（字母
            # Lo、组合记号 Mc/Mn、标点
            # Po、十进制数字 Nd，块内无
            # 未分配码点）字母/数字/标
            # 点为标识符字面形态合法零
            # 计，不设段首字符账、不与段
            # 首合并账双计，本族与通用组
            # 合记号段首照孤儿账计一，邻
            # 块未分配码点照未分配账计
            # 一。
            # 段首塔克里文口径（Round
            # ABQ）：段首塔克里文（字母
            # Lo、组合记号 Mc/Mn、标点
            # Po、十进制数字 Nd，块内未
            # 分配 U+116BA..U+116BF/
            # U+116CA..U+116CF）字母/数
            # 字/标点为标识符字面形态合
            # 法零计，不设段首字符账、不
            # 与段首合并账双计，本族与通
            # 用组合记号段首照孤儿账计
            # 一，块内未分配码点照未分配
            # 账计一（按运行时 Unicode 版
            # 本分档）。
            # 段首莫迪文口径（Round
            # ABR）：段首莫迪文（字母
            # Lo、组合记号 Mc/Mn、标点
            # Po、十进制数字 Nd，块内未
            # 分配 U+11645..U+1164F/
            # U+1165A..U+1165F）字母/数
            # 字/标点为标识符字面形态合
            # 法零计，不设段首字符账、不
            # 与段首合并账双计，本族与通
            # 用组合记号段首照孤儿账计
            # 一，块内未分配码点照未分配
            # 账计一（按运行时 Unicode 版
            # 本分档）。
            # 段首马哈贾尼文口径（Round
            # ABS）：段首马哈贾尼文（字母
            # Lo、组合记号 Mn、标点 Po，
            # 无本族数字，块内未分配
            # U+11177..U+1117F）字母/标点
            # 为标识符字面形态合法零计，不
            # 设段首字符账、不与段首合并账
            # 双计，本族与通用组合记号段首
            # 照孤儿账计一，块内未分配码点
            # 照未分配账计一（按运行时
            # Unicode 版本分档）。
            # 段首提尔胡塔文口径（Round
            # ABT）：段首提尔胡塔文（字母
            # Lo、组合记号 Mc/Mn、标点
            # Po、十进制数字 Nd，块内未
            # 分配 U+114C8..U+114CF/
            # U+114DA..U+114FF）字母/数
            # 字/标点为标识符字面形态合
            # 法零计，不设段首字符账、不
            # 与段首合并账双计，本族与通
            # 用组合记号段首照孤儿账计
            # 一，块内未分配码点照未分配
            # 账计一（按运行时 Unicode 版
            # 本分档）。
            # 段首阿洪文口径（Round
            # ABU）：段首阿洪文（字母
            # Lo、组合记号 Mc/Mn、十进
            # 制数字 Nd、其他数字 No、
            # 标点 Po、符号 So，块内未
            # 分配 U+1171B/U+1171C/
            # U+1172C..U+1172F/U+11747..
            # U+1174F）字母/数字/标点/
            # 符号为标识符字面形态合法零
            # 计，不设段首字符账、不与段
            # 首合并账双计，本族与通用组
            # 合记号段首照孤儿账计一，块
            # 内未分配码点照未分配账计一
            # （按运行时 Unicode 版本分
            # 档）。
            # 段首多格拉文口径（Round
            # ABV）：段首多格拉文（字母
            # Lo、组合记号 Mc/Mn、标点
            # Po，无本族数字，块内未分配
            # U+1183C..U+1184F）字母/标
            # 点为标识符字面形态合法零
            # 计，不设段首字符账、不与段
            # 首合并账双计，本族与通用组
            # 合记号段首照孤儿账计一，块
            # 内未分配码点照未分配账计一
            # （按运行时 Unicode 版本分
            # 档）。
            # 段首迪维希阿库鲁文口径（
            # Round ABW）：段首迪维希
            # 阿库鲁文（字母 Lo、组合
            # 记号 Mc/Mn、标点 Po、数
            # 字 Nd，块内未分配 U+1190
            # 7 等）字母/数字/标点为标
            # 识符字面形态合法零计，不
            # 设段首字符账、不与段首合
            # 并账双计，本族与通用组合
            # 记号段首照孤儿账计一，块
            # 内未分配码点照未分配账计
            # 一（按运行时 Unicode 版
            # 本分档）。
            # Segment-leading Nandinagari
            # caliber (Round ABX, clarified
            # ACA Qwen residual): letters Lo
            # and punctuation Po (no native
            # digits; unassigned in block
            # U+119A8 etc.) are identifier-
            # literal forms counting zero.
            # Combining marks Mc/Mn count
            # zero only word-internal; native
            # and generic combining marks
            # segment-leading count one in
            # the orphan ledger, not zero.
            # No segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Zanabazar
            # Square caliber (Round ABY,
            # clarified ACA Qwen residual):
            # letters Lo and punctuation Po
            # (no native digits; unassigned
            # in block U+11A48 etc.) are
            # identifier-literal forms
            # counting zero. Combining marks
            # Mn/Mc count zero only word-
            # internal; native and generic
            # combining marks segment-
            # leading count one in the
            # orphan ledger, not zero. No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Soyombo
            # caliber (Round ABZ): letters
            # Lo and punctuation Po
            # (combining marks Mn/Mc only
            # word-internally zero; no native
            # digits; unassigned in block
            # U+11AA3 etc.) are identifier-
            # literal forms counting zero;
            # no segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Native and
            # generic combining marks
            # segment-leading count one in
            # the orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Pau Cin Hau
            # caliber (Round ACA): letters
            # Lo only (no combining marks,
            # punctuation or native digits;
            # unassigned in block U+11AF9
            # etc.) are identifier-literal
            # forms counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Generic
            # combining marks segment-
            # leading count one in the
            # orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Bhaiksuki
            # caliber (Round ACB): letters
            # Lo, punctuation Po, digits
            # Nd and numbers No (combining
            # marks Mc/Mn only word-
            # internally zero; unassigned
            # in block U+11C09 etc.) are
            # identifier-literal forms
            # counting zero; no segment-
            # leading character ledger and
            # no double count against the
            # segment-leading merged
            # ledger. Native and generic
            # combining marks segment-
            # leading count one in the
            # orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Marchen
            # caliber (Round ACC): letters
            # Lo and punctuation Po
            # (combining marks Mc/Mn only
            # word-internally zero; no
            # native digits; unassigned
            # in block U+11C90 etc.) are
            # identifier-literal forms
            # counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Native and
            # generic combining marks
            # segment-leading count one in
            # the orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Masaram
            # Gondi caliber (Round ACD):
            # letters Lo and digits Nd
            # (combining marks Mn only
            # word-internally zero; no
            # native punctuation;
            # unassigned in block
            # U+11D07 etc.) are
            # identifier-literal forms
            # counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Native and
            # generic combining marks
            # segment-leading count one in
            # the orphan ledger;
            # unassigned codepoints count
            # one in the unassigned ledger
            # (tiered by runtime Unicode
            # version).
            # Segment-leading Gunjala
            # Gondi caliber (Round ACE):
            # letters Lo and digits Nd
            # (combining marks Mc/Mn only
            # word-internally zero; no
            # native punctuation;
            # unassigned in block
            # U+11D66 etc.) are
            # identifier-literal forms
            # counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Native and
            # generic combining marks
            # segment-leading count one in
            # the orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Makasar
            # caliber (Round ACF): letters
            # Lo and punctuation Po
            # (combining marks Mc/Mn only
            # word-internally zero; no
            # native digits; unassigned in
            # block U+11EF9 etc.) are
            # identifier-literal forms
            # counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Native and
            # generic combining marks
            # segment-leading count one in
            # the orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Kawi caliber
            # (Round ACG): letters Lo,
            # punctuation Po and digits Nd
            # (combining marks Mc/Mn only
            # word-internally zero; unassigned
            # in block U+11F11 etc.) are
            # identifier-literal forms
            # counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Native and
            # generic combining marks
            # segment-leading count one in
            # the orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Kaithi caliber
            # (Round ACH): letters Lo and
            # punctuation Po (combining marks
            # Mc/Mn only word-internally zero;
            # native Cf number signs count one
            # in the Cf ledger; unassigned in
            # block U+110C3 etc.) are
            # identifier-literal forms
            # counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Native and
            # generic combining marks
            # segment-leading count one in
            # the orphan ledger; unassigned
            # codepoints count one in the
            # unassigned ledger (tiered by
            # runtime Unicode version).
            # Segment-leading Lisu caliber
            # (Round ACI): letters Lo, tone
            # letters Lm and punctuation Po
            # (no native combining marks,
            # digits or unassigned codepoints
            # in block) are identifier-literal
            # forms counting zero; no
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger. Generic combining
            # marks segment-leading count one
            # in the orphan ledger.
            # Segment-leading Vai caliber
            # (Round ACJ): letters Lo, syllable
            # lengthener Lm, punctuation Po and
            # digits Nd (no native combining
            # marks in block; unassigned
            # U+A62C..U+A63F count one in the
            # unassigned ledger, tiered by
            # runtime Unicode version) are
            # identifier-literal forms counting
            # zero; no segment-leading character
            # ledger and no double count against
            # the segment-leading merged ledger.
            # Generic combining marks
            # segment-leading count one in the
            # orphan ledger.
            # Segment-leading Bamum caliber
            # (Round ACK): letters Lo, letter
            # numbers Nl and punctuation Po
            # are identifier-literal forms
            # counting zero; native combining
            # marks Mn count zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+A6F8..U+A6FF count one in the
            # unassigned ledger, tiered by
            # runtime Unicode version. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Bamum Supplement
            # caliber (Round ACL): letters Lo
            # U+16800..U+16A38 only (no native
            # combining marks, digits or
            # punctuation in block; unassigned
            # U+16A39..U+16A3F count one in the
            # unassigned ledger, tiered by
            # runtime Unicode version) are
            # identifier-literal forms counting
            # zero; no segment-leading character
            # ledger and no double count against
            # the segment-leading merged ledger.
            # Generic combining marks
            # segment-leading count one in the
            # orphan ledger.
            # Segment-leading Miao caliber
            # (Round ACM): letters Lo
            # U+16F00..U+16F4A and U+16F50,
            # tone letters Lm
            # U+16F93..U+16F9F (no digits or
            # punctuation in block) are
            # identifier-literal forms counting
            # zero; native combining marks Mn
            # U+16F4F/U+16F8F..U+16F92 and Mc
            # U+16F51..U+16F87 count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # unassigned U+16F4B..U+16F4E and
            # U+16F88..U+16F8E count one in
            # the unassigned ledger, tiered by
            # runtime Unicode version. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Yi caliber
            # (Round ACN): syllable letters Lo
            # U+A000..U+A014/U+A016..U+A48C,
            # iteration mark Lm U+A015 and
            # radicals So U+A490..U+A4C6 (no
            # native combining marks, digits or
            # punctuation in block) are
            # identifier-literal forms counting
            # zero; generic combining marks
            # count zero word-internal and one
            # in the orphan ledger
            # segment-leading; unassigned
            # U+A48D..U+A48F and
            # U+A4C7..U+A4CF count one in the
            # unassigned ledger, tiered by
            # runtime Unicode version. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Javanese caliber
            # (Round ACO): letters Lo
            # U+A984..U+A9B2, pangrangkap Lm
            # U+A9CF, digits Nd U+A9D0..U+A9D9
            # and punctuation Po
            # U+A9C1..U+A9CD/U+A9DE..U+A9DF are
            # identifier-literal forms counting
            # zero; native combining marks Mn/Mc
            # count zero word-internal and one
            # in the orphan ledger
            # segment-leading; unassigned U+A9CE
            # and U+A9DA..U+A9DD count one in
            # the unassigned ledger, tiered by
            # runtime Unicode version. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Balinese caliber
            # (Round ACP): letters Lo
            # U+1B05..U+1B33/U+1B45..U+1B4C,
            # musical symbols So
            # U+1B61..U+1B6A/U+1B74..U+1B7C,
            # digits Nd U+1B50..U+1B59 and
            # punctuation Po
            # U+1B5A..U+1B60/U+1B7D..U+1B7E are
            # identifier-literal forms counting
            # zero; native combining marks Mn/Mc
            # count zero word-internal and one
            # in the orphan ledger
            # segment-leading; unassigned
            # U+1B4D..U+1B4F and U+1B7F count one
            # in the unassigned ledger, tiered
            # by runtime Unicode version. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Sundanese caliber
            # (Round ACQ): letters Lo
            # U+1B83..U+1BA0/U+1BAE..U+1BAF/
            # U+1BBA..U+1BBF and digits Nd
            # U+1BB0..U+1BB9 are
            # identifier-literal forms counting
            # zero; native combining marks Mn/Mc
            # count zero word-internal and one
            # in the orphan ledger
            # segment-leading; no native
            # punctuation and no unassigned
            # codepoints in this block. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Batak caliber
            # (Round ACR): letters Lo
            # U+1BC0..U+1BE5 and punctuation Po
            # U+1BFC..U+1BFF are
            # identifier-literal forms counting
            # zero; native combining marks
            # Mn/Mc U+1BE6..U+1BF3 count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # unassigned U+1BF4..U+1BFB count
            # one in the unassigned ledger; no
            # native digits. No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Lepcha caliber
            # (Round ACS): letters Lo
            # U+1C00..U+1C23/U+1C4D..U+1C4F,
            # punctuation Po U+1C3B..U+1C3F and
            # digits Nd U+1C40..U+1C49 are
            # identifier-literal forms counting
            # zero; native combining marks
            # Mc/Mn U+1C24..U+1C37 count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # unassigned U+1C38..U+1C3A and
            # U+1C4A..U+1C4C count one in the
            # unassigned ledger. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Ol Chiki caliber
            # (Round ACT): digits Nd
            # U+1C50..U+1C59, letters Lo
            # U+1C5A..U+1C77, modifier letters
            # Lm U+1C78..U+1C7D and punctuation
            # Po U+1C7E..U+1C7F are
            # identifier-literal forms counting
            # zero; block fully assigned in
            # unicodedata 15.0.0, no native
            # combining marks and no unassigned
            # codepoints; generic combining
            # marks segment-leading count one in
            # the orphan ledger. No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Saurashtra caliber
            # (Round ACU): letters Lo
            # U+A882..U+A8B3, punctuation Po
            # U+A8CE..U+A8CF and digits Nd
            # U+A8D0..U+A8D9 are
            # identifier-literal forms counting
            # zero; native combining marks Mc
            # U+A880..U+A881 and U+A8B4..U+A8C3,
            # Mn U+A8C4..U+A8C5 segment-leading
            # count one in the orphan ledger;
            # unassigned U+A8C6..U+A8CD and
            # U+A8DA..U+A8DF count one in the
            # unassigned ledger (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Kayah Li caliber
            # (Round ACV): digits Nd
            # U+A900..U+A909, letters Lo
            # U+A90A..U+A925 and punctuation Po
            # U+A92E..U+A92F are
            # identifier-literal forms counting
            # zero; native combining marks Mn
            # U+A926..U+A92D segment-leading
            # count one in the orphan ledger;
            # block fully assigned in
            # unicodedata 15.0.0, no unassigned
            # codepoints. No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Rejang caliber
            # (Round ACW): letters Lo
            # U+A930..U+A946 and punctuation Po
            # U+A95F are identifier-literal
            # forms counting zero; native
            # combining marks Mn U+A947..U+A951
            # and Mc U+A952..U+A953 count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # unassigned U+A954..U+A95E count
            # one in the unassigned ledger
            # (unicodedata 15.0.0); no native
            # digits. No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Cham caliber
            # (Round ACX): letters Lo
            # U+AA00..U+AA28/U+AA40..U+AA42/
            # U+AA44..U+AA4B, digits Nd
            # U+AA50..U+AA59 and punctuation Po
            # U+AA5C..U+AA5F are
            # identifier-literal forms counting
            # zero; native combining marks Mn
            # U+AA29..U+AA2E/U+AA31..U+AA32/
            # U+AA35..U+AA36/U+AA43/U+AA4C and
            # Mc U+AA2F..U+AA30/U+AA33..U+AA34/
            # U+AA4D count zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+AA37..U+AA3F/U+AA4E..U+AA4F/
            # U+AA5A..U+AA5B count one in the
            # unassigned ledger (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Myanmar
            # Extended-A caliber (Round ACY):
            # letters Lo U+AA60..U+AA6F/
            # U+AA71..U+AA76/U+AA7A/
            # U+AA7E..U+AA7F, modifier letter
            # Lm U+AA70 and symbols So
            # U+AA77..U+AA79 are
            # identifier-literal forms counting
            # zero; native combining marks Mc
            # U+AA7B/U+AA7D and Mn U+AA7C count
            # zero word-internal and one in the
            # orphan ledger segment-leading;
            # block fully assigned, no native
            # digits or punctuation
            # (unicodedata 15.0.0). No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Myanmar
            # Extended-B caliber (Round ACZ):
            # letters Lo U+A9E0..U+A9E4/
            # U+A9E7..U+A9EF/U+A9FA..U+A9FE,
            # modifier letter Lm U+A9E6 and
            # digits Nd U+A9F0..U+A9F9 are
            # identifier-literal forms counting
            # zero; native combining mark Mn
            # U+A9E5 counts zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+A9FF counts one in the
            # unassigned ledger; no native
            # punctuation (unicodedata 15.0.0).
            # No segment-leading character
            # ledger and no double count against
            # the segment-leading merged ledger.
            # Segment-leading Tai Tham caliber
            # (Round ADA): letters Lo
            # U+1A20..U+1A54, modifier letter Lm
            # U+1AA7, digits Nd
            # U+1A80..U+1A89/U+1A90..U+1A99 and
            # punctuation Po U+1AA0..U+1AA6/
            # U+1AA8..U+1AAD are
            # identifier-literal forms counting
            # zero; native combining marks Mc/Mn
            # count zero word-internal and one
            # in the orphan ledger
            # segment-leading; unassigned
            # U+1A5F counts one in the
            # unassigned ledger (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Tai Viet caliber
            # (Round ADB): letters Lo
            # U+AA80..U+AAAF/U+AAB1/
            # U+AAB5..U+AAB6/U+AAB9..U+AABD/
            # U+AAC0/U+AAC2/U+AADB..U+AADC,
            # modifier letter Lm U+AADD and
            # punctuation Po U+AADE..U+AADF are
            # identifier-literal forms counting
            # zero; native combining marks Mn
            # count zero word-internal and one
            # in the orphan ledger
            # segment-leading; unassigned
            # U+AAC3..U+AADA count one in the
            # unassigned ledger; no native
            # digits (unicodedata 15.0.0). No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Meetei Mayek
            # Extensions caliber (Round ADC):
            # letters Lo U+AAE0..U+AAEA/
            # U+AAF2, modifier letters Lm
            # U+AAF3..U+AAF4 and punctuation Po
            # U+AAF0..U+AAF1 are identifier-
            # literal forms counting zero;
            # native combining marks Mc
            # U+AAEB/U+AAEE/U+AAEF/U+AAF5 and Mn
            # U+AAEC..U+AAED/U+AAF6
            # count zero word-internal and one
            # in the orphan ledger
            # segment-leading; unassigned
            # U+AAF7..U+AAFF count one in the
            # unassigned ledger; no native
            # digits (unicodedata 15.0.0). No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Ethiopic
            # Extended caliber (Round ADD):
            # letters Lo U+2D80..U+2D96/
            # U+2DA0..U+2DA6/U+2DA8..U+2DAE/
            # U+2DB0..U+2DB6/U+2DB8..U+2DBE/
            # U+2DC0..U+2DC6/U+2DC8..U+2DCE/
            # U+2DD0..U+2DD6/U+2DD8..U+2DDE
            # are identifier-literal forms
            # counting zero; generic combining
            # marks count zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+2D97..U+2D9F and isolated
            # unassigned codepoints count one
            # in the unassigned ledger; no
            # native combining marks, digits
            # or punctuation (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Ethiopic
            # Extended-A caliber (Round ADE):
            # letters Lo U+AB01..U+AB06/
            # U+AB09..U+AB0E/U+AB11..U+AB16/
            # U+AB20..U+AB26/U+AB28..U+AB2E
            # are identifier-literal forms
            # counting zero; generic combining
            # marks count zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+AB00/U+AB07..U+AB08/
            # U+AB0F..U+AB10/U+AB17..U+AB1F/
            # U+AB27/U+AB2F count one in the
            # unassigned ledger; no native
            # combining marks, digits or
            # punctuation (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Ethiopic
            # Extended-B caliber (Round ADF):
            # letters Lo U+1E7E0..U+1E7E6/
            # U+1E7E8..U+1E7EB/U+1E7ED..U+1E7EE/
            # U+1E7F0..U+1E7FE are identifier-
            # literal forms counting zero;
            # generic combining marks count
            # zero word-internal and one in
            # the orphan ledger segment-
            # leading; unassigned U+1E7E7/
            # U+1E7EC/U+1E7EF/U+1E7FF count
            # one in the unassigned ledger; no
            # native combining marks, digits
            # or punctuation (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Cherokee
            # Supplement caliber (Round ADG):
            # small letters Ll U+AB70..U+ABBF
            # (whole block fully assigned) are
            # identifier-literal forms counting
            # zero; generic combining marks
            # count zero word-internal and one
            # in the orphan ledger segment-
            # leading; no native combining
            # marks, digits, punctuation or
            # unassigned codepoints in the
            # block (unicodedata 15.0.0). No
            # segment-leading character ledger
            # and no double count against the
            # segment-leading merged ledger.
            # Segment-leading Cherokee
            # caliber (Round ADH): capital
            # letters Lu U+13A0..U+13F5 and
            # small letters Ll U+13F8..U+13FD
            # are identifier-literal forms
            # counting zero; generic combining
            # marks count zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+13F6..U+13F7/U+13FE..U+13FF
            # count one in the unassigned
            # ledger; no native combining
            # marks, digits or punctuation
            # (unicodedata 15.0.0). No segment-
            # leading character ledger and no
            # double count against the segment-
            # leading merged ledger.
            # Segment-leading Unified Canadian
            # Aboriginal Syllabics caliber
            # (Round ADI): letters Lo
            # U+1401..U+166C/U+166F..U+167F,
            # native hyphen Pd U+1400, chi
            # sign So U+166D and full stop Po
            # U+166E are identifier-literal
            # forms counting zero; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native combining marks,
            # digits or unassigned codepoints
            # in the block (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-
            # leading merged ledger.
            # Segment-leading Unified Canadian
            # Aboriginal Syllabics Extended
            # caliber (Round ADJ): letters Lo
            # U+18B0..U+18F5 are
            # identifier-literal forms
            # counting zero; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native combining marks,
            # digits or punctuation;
            # unassigned U+18F6..U+18FF count
            # one in the unassigned ledger
            # (unicodedata 15.0.0). No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # Segment-leading Unified Canadian
            # Aboriginal Syllabics Extended-A
            # caliber (Round ADK): letters Lo
            # U+11AB0..U+11ABF (whole block
            # assigned) are identifier-literal
            # forms counting zero; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native combining marks,
            # digits, punctuation or
            # unassigned codepoints
            # (unicodedata 15.0.0). No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # Segment-leading Ogham caliber
            # (Round ADL): letters Lo
            # U+1681..U+169A, feather mark Ps
            # U+169B and reversed feather mark
            # Pe U+169C are identifier-literal
            # forms counting zero; space mark
            # Zs U+1680 counts one in the
            # whitespace ledger; unassigned
            # U+169D..U+169F count one in the
            # unassigned ledger; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native combining marks or
            # digits (unicodedata 15.0.0). No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # Segment-leading Runic caliber
            # (Round ADM): letters Lo
            # U+16A0..U+16EA and
            # U+16F1..U+16F8, punctuation Po
            # U+16EB..U+16ED and letter
            # numbers Nl U+16EE..U+16F0 are
            # identifier-literal forms
            # counting zero; unassigned
            # U+16F9..U+16FF count one in the
            # unassigned ledger; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native combining marks or
            # digits (unicodedata 15.0.0). No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # Segment-leading Tagalog caliber
            # (Round ADN): letters Lo
            # U+1700..U+1711 and U+171F are
            # identifier-literal forms
            # counting zero; native combining
            # marks Mn U+1712..U+1714 and Mc
            # U+1715 count zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+1716..U+171E count one in the
            # unassigned ledger; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native digits or punctuation
            # (unicodedata 15.0.0). No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # Segment-leading Hanunoo caliber
            # (Round ADO): letters Lo
            # U+1720..U+1731 and punctuation
            # Po U+1735..U+1736 are
            # identifier-literal forms
            # counting zero; native combining
            # marks Mn U+1732..U+1733 and Mc
            # U+1734 count zero word-internal
            # and one in the orphan ledger
            # segment-leading; unassigned
            # U+1737..U+173F count one in the
            # unassigned ledger; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native digits
            # (unicodedata 15.0.0). No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # Segment-leading Buhid caliber
            # (Round ADP): letters Lo
            # U+1740..U+1751 are
            # identifier-literal forms
            # counting zero; native combining
            # marks Mn U+1752..U+1753 count
            # zero word-internal and one in
            # the orphan ledger
            # segment-leading; unassigned
            # U+1754..U+175F count one in the
            # unassigned ledger; generic
            # combining marks count zero
            # word-internal and one in the
            # orphan ledger segment-leading;
            # no native digits or punctuation
            # (unicodedata 15.0.0). No
            # segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # Segment-leading Tagbanwa caliber
            # (Round ADQ): letters Lo
            # U+1760..U+176C/U+176E..U+1770
            # are identifier-literal forms
            # counting zero; native combining
            # marks Mn U+1772..U+1773 count
            # zero word-internal and one in
            # the orphan ledger
            # segment-leading; unassigned
            # U+176D/U+1771/U+1774..U+177F
            # count one in the unassigned
            # ledger; generic combining marks
            # count zero word-internal and one
            # in the orphan ledger segment-
            # leading; no native digits or
            # punctuation (unicodedata
            # 15.0.0). No segment-leading
            # character ledger and no double
            # count against the segment-leading
            # merged ledger.
            # Segment-leading Limbu caliber
            # (Round ADR): letters Lo
            # U+1900..U+191E, sign So U+1940,
            # punctuation Po U+1944..U+1945
            # and digits Nd U+1946..U+194F
            # are identifier-literal forms
            # counting zero; native combining
            # marks Mn U+1920..U+1922/
            # U+1927..U+1928/U+1932/
            # U+1939..U+193B and Mc
            # U+1923..U+1926/U+1929..U+192B/
            # U+1930..U+1931/U+1933..U+1938
            # count zero word-internal and
            # one in the orphan ledger
            # segment-leading; unassigned
            # U+191F/U+192C..U+192F/
            # U+193C..U+193F/U+1941..U+1943
            # count one in the unassigned
            # ledger; generic combining marks
            # count zero word-internal and one
            # in the orphan ledger segment-
            # leading (unicodedata 15.0.0).
            # No segment-leading character
            # ledger and no double count
            # against the segment-leading
            # merged ledger.
            # dir_path 前置依赖（XY，XX 交
            # 叉残留）：混合判定读的是上
            # 方 scheme/盘符剥离后的
            # dir_path（权威双分隔符已剥
            # 不入判、单分隔符不剥照判，
            # 如 http:\h/a.step 协议一与
            # 混合一共二），剥离分支须在
            # 本判定之前、不可后移。
            if "/" in dir_path and "\\" in dir_path:
                unknown += 1
            # model 路径波浪号家目录展开
            # 形态（Round XY）：此前
            # ~/a.step、~user/a.step、
            # ~\a.step 与字面相对路径同零
            # 计数静默——KiCad 变量展开只
            # 认 ${NAME}，波浪号家目录为
            # shell 展开形态、KiCad 内不展
            # 开，模型文件声明不可移植、
            # 偏差无从归因。现路径首段为
            # ~ 或 ~user（~+/~- 同）后跟
            # 分隔符计一入同账（形态一
            # 计）；无分隔符的 ~model.step
            # 为字面文件名合法不收紧（XW
            # pin 不变），中段 dir/~/a.step
            # 非 shell 展开位置、字面目录
            # 名合法零计。与保留名/混合分
            # 隔/变量账逐项叠加不合并
            # （~/CON/a.step 共二）。只入
            # 披露账、非 finding。用户名
            # 形态口径明示（XZ，XY 交叉残
            # 留）：首段 ~ 后任意非分隔符
            # 串均按家目录形态计一，不核
            # 用户名合法性——~user.name/
            # ~123/~user name/~~/ 同计一
            # （披露口径宽于 shell 用户名
            # 语法），判定只看首段以 ~ 起
            # 且后跟分隔符。
            if re.match(r"~[^/\\]*[/\\]", path):
                unknown += 1
            unknown += max(
                0, path.count(":")
                - (1 if colon_accounted
                   else 0))
        seen = {}
        for item in vals[1:]:
            if not isinstance(item, list) \
                    or not item:
                unknown += 1
                continue
            name = str(item[0])
            if name not in ("offset", "scale",
                            "rotate", "hide",
                            "opacity"):
                unknown += 1
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                unknown += 1
            if name == "hide":
                unknown += _edge_hide_value_unknown(
                    item)
            elif name == "opacity":
                # opacity 上限收紧（Round WS，WR
                # 交叉残留）：不透明度只认单
                # [0,1] 数，超一此前照放行零信
                # 号，现与负数/畸形同计一。
                _opacity = _size_mm(item[1]) \
                    if len(item) >= 2 else None
                if _opacity is None or _opacity > 1:
                    unknown += 1
                unknown += max(0, len(item) - 2)
            else:
                xyz_nodes = [
                    node for node in item[1:]
                    if isinstance(node, list)
                    and node
                    and str(node[0]) == "xyz"]
                unknown += sum(
                    1 for node in item[1:]
                    if not (isinstance(node, list)
                            and node
                            and str(node[0])
                            == "xyz"))
                if not xyz_nodes:
                    unknown += 1
                for index, node in enumerate(
                        xyz_nodes):
                    if index:
                        unknown += 1
                    for i in (1, 2, 3):
                        parsed = _signed_mm(
                            node[i]) \
                            if i < len(node) \
                            else None
                        if parsed is None or (
                                name == "scale"
                                and parsed <= 0) or (
                                name == "rotate"
                                and abs(parsed) > _MODEL_ROTATE_LIMIT_DEG):
                            # scale xyz 值域披露
                            # （Round XG）：此前
                            # offset/scale/rotate
                            # 共用带符号三槽核，
                            # (scale (xyz 0 1 1))/
                            # (xyz 1 -1 1) 零/负
                            # 分量与合法缩放同零
                            # 计数静默，模型压扁/
                            # 镜像声明无从归因。
                            # 现 scale 分量只认正
                            # 数、零/负逐槽计一入
                            # 同账（重复 scale 内
                            # 部照核）；负 scale 镜
                            # 像口径明示（XG 交叉
                            # 残留）：KiCad 模型缩
                            # 放分量为正、镜像经
                            # rotate/offset 表达，
                            # 负分量非写出形态，
                            # 计披露 unknown 非
                            # finding。offset/
                            # rotate 零/负合法不
                            # 变。只入披露账、非
                            # finding。
                            # rotate xyz 值域界
                            # （Round XH）：此前
                            # rotate 只认有限带符
                            # 号三槽，(rotate
                            # (xyz 720 0 0))/
                            # (xyz 0 -720 0) 超一
                            # 整圈分量与合法姿态
                            # 同零计数静默，模型
                            # 姿态声明未归一无从
                            # 归因。现 rotate 分
                            # 量只认 [-360,360]
                            # 度、超界逐槽计一入
                            # 同账（重复 rotate
                            # 内部照核，360 整圈
                            # 本身合法）；offset
                            # 分量界沿 _signed_mm
                            # 1e9 含界合法、超界
                            # 计一（XH pin 锁
                            # 定）。只入披露账、
                            # 非 finding。
                            unknown += 1
                    unknown += max(
                        0, len(node) - 4)
        if path_ok:
            for required in ("offset", "scale",
                             "rotate", "hide",
                             "opacity"):
                if not seen.get(required):
                    unknown += 1
        return unknown

    def _footprint_property_unknown(sub):
        # property 容器内部未知披露（Round
        # WR，WQ 交叉残留）：名/值槽与额外
        # 裸标量已计 property 冲突账，容器
        # 内列表附属此前整段静默。现合法附
        # 属 at/layer/effects/hide/uuid/
        # show_name 逐槽核（at 坐标角度、
        # layer 单非空非数值名、effects 内
        # 部、hide 裸/yes/no、uuid 单非空
        # 非数值串、show_name yes/no），
        # 未知附属/空节点/重复附属逐项计，
        # 重复内部照核；裸标量不在此计（冲
        # 突账已计，不双计），名/值绑定口
        # 径不变。reference/value 是
        # fp_text 类型槽与 property 名槽，
        # 不是 footprint 子节点名，不入白
        # 名单（直挂计未知一）。
        # 头槽列表占位分账明示（Round WS，
        # WR 交叉残留）：名/值槽为列表或缺
        # 失在绑定处计 property 冲突账一
        # （VL），此处只核 sub[3:] 附属不
        # 双计；移位附属占名槽（如
        # (property (at 0 0) "R1")）整节点
        # 只计冲突一、内部不深核，同未知
        # 节点整体只计一口径。
        unknown = 0
        seen = {}
        for item in sub[3:]:
            if not isinstance(item, list):
                continue
            if not item:
                unknown += 1
                continue
            name = str(item[0])
            if name not in ("at", "layer",
                            "effects", "hide",
                            "uuid", "show_name"):
                unknown += 1
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                unknown += 1
            vals = item[1:]
            if name == "at":
                for i in (0, 1):
                    if i >= len(vals) or _signed_mm(
                            vals[i]) is None:
                        unknown += 1
                if len(vals) > 2 and _signed_mm(
                        vals[2]) is None:
                    unknown += 1
                unknown += max(0, len(vals) - 3)
            elif name == "layer":
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) \
                        is not None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "effects":
                unknown += _edge_effects_unknown(
                    item)
            elif name == "hide":
                unknown += _edge_hide_value_unknown(
                    item)
            elif name == "uuid":
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) \
                        is not None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            else:
                if not vals or str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
        # property at/layer/effects 必备性
        # （Round XB）：WR 只核在场附属内
        # 部偏差，三节点整体缺失整段静默
        # ——(property "Reference" "R1")
        # 与全形态同零计数（KiCad 写出
        # property 恒带 at/layer/
        # effects）。现名/值双标量在场时
        # 缺失逐个计一入同账，空节点在
        # 场只计内部畸形不叠加，重复附属
        # 既有口径不变；名/值缺失或列表
        # 移位已计冲突账一、不叠加必备性
        # （WS 分账口径）。
        if len(sub) >= 3 and isinstance(
                sub[1], str) and isinstance(
                sub[2], str):
            for required in ("at", "layer",
                             "effects"):
                if not seen.get(required):
                    unknown += 1
        return unknown

    def _footprint_unknown_subnodes(child):
        # footprint 未知子节点完整性披露
        # （Round WQ）：at/layer/property/
        # attr/pad/margins/clearance/fp_*
        # 仲裁只核已知节点，未知附属子节
        # 点、裸标量与空节点整段静默——
        # (bogus 1)/stray/() 声明偏差零信
        # 号，uuid/locked/tstamp 值槽畸形
        # 亦然（WN/WO/WP 只扩 segment/
        # arc/via/pad）。现逐项计
        # footprint_unknown_count：合法附
        # 属 layer/at/descr/tags/property/
        # fp_text/fp_text_box/fp_line/
        # fp_arc/fp_rect/fp_circle/fp_poly/
        # fp_curve/pad/model/attr/uuid/
        # locked/tstamp/path/sheetname/
        # sheetfile/autoplace_cost90/
        # autoplace_cost180/solder_mask_
        # margin/solder_paste_margin/
        # solder_paste_margin_ratio/
        # clearance/margins/zone_connect/thermal_
        # width/thermal_gap/net_tie_pad_
        # groups/duplicate_pad_numbers_
        # are_jumpers/private_layers/allow_
        # soldermask_bridges/embedded_
        # fonts；未知子节点/裸标量/空节点
        # 逐个计，uuid 只认单非空非数值字
        # 符串、locked 只认裸声明或 yes/
        # no、tstamp 只认单 token，值槽畸
        # 形计一、多余 token 逐个计，重复
        # uuid/locked/tstamp 计一且内部照
        # 核。已知节点重复/畸形已在各自仲
        # 裁账计，此处不叠加；头槽封装名不
        # 在此核（空白/非字符串另账 VK）；
        # 绑定口径不变。
        allowed = {
            "layer", "at", "descr", "tags",
            "property", "fp_text", "fp_text_box",
            "fp_line", "fp_arc", "fp_rect",
            "fp_circle", "fp_poly", "fp_curve",
            "pad", "model", "attr", "uuid",
            "locked", "placed", "tstamp", "tedit",
            "path",
            "sheetname", "sheetfile",
            "autoplace_cost90", "autoplace_cost180",
            "solder_mask_margin",
            "solder_paste_margin",
            "solder_paste_margin_ratio",
            "clearance", "zone_connect",
            "thermal_width", "thermal_gap",
            "net_tie_pad_groups",
            "duplicate_pad_numbers_are_jumpers",
            "private_layers",
            "allow_soldermask_bridges",
            "embedded_fonts", "margins",
            "component_classes"}
        unknown = 0
        seen = {}
        # footprint 头槽移位核查（Round
        # WR，DeepSeek 席 B4）：此前只核
        # child[2:]，名槽被列表节点占位
        # 时整节点被吞（如 (footprint
        # (layer "F.Cu") ...) 层节点零计
        # 数照绑）。现名槽列表计
        # footprint_unknown 一（名非字符
        # 串冲突账另计不合并），移位标量
        # 在 [2:] 照计，绑定口径不变。
        if len(child) > 1 and isinstance(
                child[1], list):
            unknown += 1
        for sub in child[2:]:
            # footprint 裸旗标完整性（Round
            # XD）：KiCad 官方形态 locked/
            # placed 为裸 token（非节点），
            # 此前裸标量一律计未知，合法声明
            # 反计一、重复同计无归因。现裸
            # locked/placed 首声明合法零计
            # 数，重复逐个计一（与节点形态
            # 共用 seen 账，跨形态重复同计，
            # 内部照核）；其余裸标量/空节点
            # 既有口径不变。
            if isinstance(sub, str) and sub in (
                    "locked", "placed"):
                seen[sub] = seen.get(sub, 0) + 1
                if seen[sub] > 1:
                    unknown += 1
                continue
            if not isinstance(sub, list) or not sub:
                unknown += 1
                continue
            name = str(sub[0])
            if name not in allowed:
                # 未知节点整体只计一（Round WR，
                # WQ 交叉残留注释明示）：内部
                # 嵌套/多余 token 不逐项展开，
                # 一节点一计数，避免未知语法
                # 内部形态放大账本。
                unknown += 1
                continue
            if name not in ("uuid", "locked",
                            "placed", "tedit",
                            "tstamp", "descr",
                            "tags", "model",
                            "property",
                            "component_classes",
                            "path", "sheetname",
                            "sheetfile",
                            "autoplace_cost90",
                            "autoplace_cost180",
                            "zone_connect",
                            "thermal_width",
                            "thermal_gap",
                            "net_tie_pad_groups",
                            "duplicate_pad_numbers_"
                            "are_jumpers",
                            "private_layers",
                            "allow_soldermask_"
                            "bridges",
                            "embedded_fonts",
                            "margins"):
                continue
            seen[name] = seen.get(name, 0) + 1
            # descr/tags/model 值槽完整性
            # （Round WR）：WQ 只核子节点名，
            # 三节点值槽畸形整段静默。现
            # descr/tags 只认单字符串槽（空
            # 串合法、纯数值文本合法不误判，
            # 缺槽/列表槽计一、多余逐个计，
            # 重复计一且内部照核）；model 可
            # 多节点合法（多 3D 模型）不计重
            # 复，路径与附属深核见
            # _footprint_model_unknown。
            if name != "model" and seen[name] > 1:
                unknown += 1
            vals = sub[1:]
            if name in ("descr", "tags"):
                if not vals or isinstance(
                        vals[0], list):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
                continue
            # path/sheetname/sheetfile/
            # autoplace_cost90/180 值槽完整性
            # （Round WS）：WQ 只核子节点名，
            # 五节点值槽畸形整段静默——
            # (path 123 extra)/(sheetname)/
            # (sheetfile (bogus))/
            # (autoplace_cost90 bogus extra)/
            # (autoplace_cost180 -5) 均零计数，
            # 原理图层级归属/自动布局代价声
            # 明偏差无从归因。现逐项计同账：
            # path/sheetname/sheetfile 只认单
            # 字符串槽（空串/纯数值文本合法不
            # 误判，同 descr 口径，缺槽/列表
            # 槽计一、多余逐个计），
            # autoplace_cost90/180 只认单非负
            # 有限数（缺槽/畸形/负数计一、多
            # 余逐个计）；五节点重复均计一且
            # 内部照核。绑定口径不变。
            if name in ("path", "sheetname",
                        "sheetfile"):
                if not vals or isinstance(
                        vals[0], list):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
                continue
            if name in ("autoplace_cost90",
                        "autoplace_cost180"):
                if not vals or _size_mm(
                        vals[0]) is None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
                continue
            # zone_connect/thermal_*/net_tie/
            # jumpers/private_layers/bridges/
            # embedded_fonts 值槽完整性
            # （Round WT）：WQ 只核子节点名，
            # 八节点值槽畸形整段静默——
            # (zone_connect bogus extra)/
            # (thermal_width -1)/(thermal_gap)/
            # (net_tie_pad_groups (bogus))/
            # (duplicate_pad_numbers_are_
            # jumpers maybe)/(private_layers
            # 123)/(allow_soldermask_bridges
            # maybe)/(embedded_fonts maybe)
            # 均零计数，覆铜连接/热焊盘/跳线
            # /私有层声明偏差无从归因。现逐
            # 项计同账：zone_connect 只认单
            # 0-3 整数模式（整值形态 1.0/1e0
            # 同 dimension 整数槽口径合法不
            # 收紧，WU WT 交叉残留明示；
            # -0.0 与模式 0 等值合法，WY WX
            # 交叉残留明示），
            # thermal_width/thermal_gap 只认
            # 单非负有限数，net_tie_pad_
            # groups 只认一至多非空字符串组
            # （纯数值 token 为组名文本合法，
            # 同 descr 纯数值文本口径不误判，
            # WU 明示），private_layers 只认
            # 一至多非空非数值层名字符串，
            # duplicate_pad_numbers_are_
            # jumpers/allow_soldermask_
            # bridges/embedded_fonts 只认裸
            # 声明或单 yes/no（同 locked 口
            # 径）；缺槽/畸形计一、多余逐个
            # 计，八节点重复均计一且内部照
            # 核。绑定口径不变（attr 内
            # allow_soldermask_bridges 旗标另
            # 账 VR，不双计）。
            # footprint margins 值槽完整性
            # （Round WU）：margins 此前不在
            # 白名单，合法 (margins l t r b)
            # 反计未知一、畸形同计一无槽级
            # 归因。现入白名单逐槽核（同
            # text_box margins 口径 WM）：四
            # 边距只认有限非负数逐槽计（空
            # 节点四槽全缺计四），多余逐个
            # 计，重复计一且内部照核；缺失
            # 不计（可选节点不虚构必备）。
            # 重复计数耦合明示（Round WV，
            # WU 交叉残留）：margins 重复一
            # 来自上方通用 seen 账（name 在
            # 核查名单内、seen>1 计一），本
            # 分支只核四槽不另计重复——改
            # 名单或 seen 口径时须同步本分
            # 支期望，勿在此叠加重复计数。
            if name == "margins":
                for i in range(4):
                    if i >= len(vals) or _size_mm(
                            vals[i]) is None:
                        unknown += 1
                unknown += max(0, len(vals) - 4)
                continue
            if name == "zone_connect":
                mode = _signed_mm(vals[0]) \
                    if vals else None
                if mode is None or mode != int(mode) \
                        or not 0 <= mode <= 3:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
                continue
            if name in ("thermal_width",
                        "thermal_gap"):
                if not vals or _size_mm(
                        vals[0]) is None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
                continue
            if name == "net_tie_pad_groups":
                if not vals:
                    unknown += 1
                unknown += sum(
                    1 for token in vals
                    if not isinstance(token, str)
                    or not token.strip())
                continue
            if name == "private_layers":
                if not vals:
                    unknown += 1
                unknown += sum(
                    1 for token in vals
                    if not isinstance(token, str)
                    or not token.strip()
                    or _signed_mm(token) is not None)
                continue
            if name in (
                    "duplicate_pad_numbers_are_"
                    "jumpers",
                    "allow_soldermask_bridges",
                    "embedded_fonts"):
                if vals and str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
                continue
            if name == "model":
                unknown += _footprint_model_unknown(
                    sub)
                continue
            if name == "property":
                unknown += \
                    _footprint_property_unknown(sub)
                continue
            if name == "component_classes":
                # component_classes 白名单口径
                # （Round WR，WQ 交叉残留核
                # 对）：KiCad 新版组件类声明为
                # 一至多字符串类名，此前不在白
                # 名单合法声明反计未知。现入白
                # 名单逐 token 核：缺槽/空串/
                # 列表槽逐个计，重复节点计一
                # 且内部照核。
                # 嵌套 class 形态（Round ABB，
                # WR-WT Step 5 席残留）：KiCad
                # 写出形态为 (component_classes
                # (class "power") ...)，此前
                # 列表槽逐个计一、合法声明反计
                # 未知。现 (class "名") 单非空
                # 字符串槽合法零计，(class)/
                # 空串/多余 token 逐项计，非
                # class 列表节点计一；裸字符串
                # 类名既有口径不变（不收紧）。
                if not vals:
                    unknown += 1
                for token in vals:
                    if isinstance(token, list):
                        if not token or str(
                                token[0]) != "class":
                            unknown += 1
                            continue
                        cvals = token[1:]
                        if not cvals or not isinstance(
                                cvals[0], str) \
                                or not cvals[0].strip() \
                                or _signed_mm(
                                    cvals[0]) is not None:
                            unknown += 1
                        unknown += max(
                            0, len(cvals) - 1)
                    elif not isinstance(token, str) \
                            or not token.strip() \
                            or _signed_mm(token) \
                            is not None:
                        # 裸数字类名（Round ABD，
                        # AAZ-ABC 网页批 Kimi 残
                        # 留）：(component_classes
                        # 42) 此前 token 为字符串
                        # "42"、strip 非空零计静
                        # 默。现裸 token 与嵌套
                        # class 首槽同口径：纯数
                        # 字计一（同 private_layers
                        # /uuid 数值名口径），非字
                        # 符串槽亦计一不崩溃。
                        unknown += 1
                continue
            if name == "uuid":
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) is not None:
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name in ("locked", "placed"):
                # locked 裸声明合法口径明示
                # （Round WP）：(locked) 无值槽
                # 为旧式裸声明合法不计数，
                # (locked yes/no) 同合法；其余
                # 首值计畸形一、多余逐个计。
                # placed 同口径（Round XD）：
                # 此前不在白名单，合法/畸形同
                # 计未知一无槽级归因。跨形态组
                # 合口径（Round XE，XD 交叉残
                # 留）：裸 placed 与节点
                # (placed yes/no) 共用 seen 账，
                # 任一形态首声明合法、其后任
                # 一形态逐个计重复一（内部照
                # 核），locked 同。
                if vals and str(vals[0]) not in (
                        "yes", "no"):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            elif name == "tedit":
                # tedit 值槽完整性（Round XD）：
                # 此前不在白名单，合法
                # (tedit HEX) 反计未知一、畸形
                # 同计一无归因。现只认单十六
                # 进制时间戳 token（KiCad 写
                # 出形态），缺槽/列表/非十六
                # 进制计一、多余逐个计，重复
                # 计一且内部照核（通用 seen
                # 账）。长度上限（Round XE，
                # XD 交叉残留）：tedit 为 32
                # 位十六进制时间戳，只认 1-8
                # 位（前导零省略形态合法），
                # 超 8 位计一。
                if not vals or not isinstance(
                        vals[0], str) or not re.fullmatch(
                        r"[0-9A-Fa-f]{1,8}", vals[0]):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
            else:
                if not vals or isinstance(
                        vals[0], list) or (
                        isinstance(vals[0], str)
                        and not vals[0].strip()):
                    unknown += 1
                unknown += max(0, len(vals) - 1)
        return unknown

    for child in root[1:]:
        if not child:
            continue
        # 无体节点零披露补计数（Round WR，
        # DeepSeek 席 B3）：(segment)/
        # (arc)/(via)/(footprint) 此前被
        # len>=2 门整段跳过零信号。现无体
        # 节点逐个计入各自 unknown 账一，
        # 不绑定不猜。ABH 残留扩
        # (gr_line)/(gr_text)/(dimension)/
        # (zone)：同为 len>=2 门跳过零信
        # 号，前三入 board_edge_unknown
        # 账一，zone 入 zone_unknown_net_
        # layer 账一（无网无层口径）。
        # ABL 残留（ABH-ABK 网页批
        # Step 5）扩 (gr_arc)/(gr_rect)/
        # (gr_circle)/(gr_poly)/
        # (gr_text_box)：同为零信号，
        # 入 board_edge_unknown 账一。
        # ABP 残留（ABL-ABO 网页批
        # DeepSeek）扩裸 (gr_curve) 与
        # 根级 fp_* 类：fp_line/fp_rect/
        # fp_arc/fp_circle/fp_poly/
        # fp_curve/fp_text/fp_text_box 为
        # footprint 内部图元/标注，落根级
        # （裸或带载荷）此前整段零信号，
        # 现逐个计 board_edge_unknown
        # 账一（错位声明披露，不猜几何、
        # 不入板框段表）；带载荷 gr_rect
        # 等根图元无 Edge.Cuts 层仍按非
        # 板框口径不计数（同下 gr_* 门）。
        # fp_ 精确八名（ABU 玻尔残差）：
        # 前缀匹配过宽，未知 fp_future/
        # fp_lien 等非图元名应入
        # root_unknown 而非 board_edge；
        # 只认八个已知 fp 图元/标注名。
        if isinstance(child, list) and child \
                and str(child[0]) in (
                    "fp_line", "fp_rect",
                    "fp_arc", "fp_circle",
                    "fp_poly", "fp_curve",
                    "fp_text", "fp_text_box"):
            board_edge_unknown_count += 1
            continue
        if isinstance(child, list) and child \
                and str(child[0]) == "image":
            root_unknown_count += \
                _image_unknown(child)
            continue
        # root 白名单（ABU Qwen 残差裁
        # 决）：image 为 KiCad PCB 真实顶
        # 层节（板面位图、非铜标注）补入
        # 白名单零计；lib_symbols/
        # sheet_instances/no_connect 为
        # 原理图节、layer/font/rule_area
        # 非 PCB 顶层节，落 PCB 根级属错
        # 位声明，照 root_unknown 计一
        # 不吞没。
        if isinstance(child, list) and child \
                and str(child[0]) not in (
                    "version", "generator",
                    "generator_version", "general",
                    "paper", "title_block",
                    "layers", "setup", "net",
                    "net_class", "segment", "arc",
                    "via", "gr_line", "gr_rect",
                    "gr_arc", "gr_circle",
                    "gr_poly", "gr_curve",
                    "gr_text", "gr_text_box",
                    "dimension", "zone",
                    "footprint", "group", "image",
                    "embedded_fonts"):
            root_unknown_count += 1
            continue
        if isinstance(child, list) \
                and len(child) == 1 and str(
                    child[0]) in (
                        "segment", "arc", "via",
                        "footprint", "gr_line",
                        "gr_text", "dimension",
                        "zone", "gr_arc",
                        "gr_rect", "gr_circle",
                        "gr_poly", "gr_curve",
                        "gr_text_box"):
            if str(child[0]) in ("segment", "arc"):
                trace_unknown_count += 1
            elif str(child[0]) == "via":
                via_unknown_count += 1
            elif str(child[0]) == "footprint":
                footprint_unknown_count += 1
            elif str(child[0]) == "zone":
                zone_unknown_net_layer_count += 1
            else:
                board_edge_unknown_count += 1
            continue
        if child[0] == "segment" and len(child) >= 2:
            trace_unknown_count += \
                _trace_unknown_subnodes(child, "segment")
            nid, net, _net_unknown = _trace_net(child)
            trace_net_unknown_count += _net_unknown
            (width, layer, lid,
             _width_unknown, _layer_unknown) = \
                _trace_width_layer(child)
            trace_width_unknown_count += _width_unknown
            trace_layer_unknown_count += _layer_unknown
            start, _point_unknown = _trace_point(
                child, "start")
            trace_point_unknown_count += _point_unknown
            end, _point_unknown = _trace_point(
                child, "end")
            trace_point_unknown_count += _point_unknown
            if start is None or end is None \
                    or width is None or lid is None:
                continue
            if not net:
                continue
            traces.append(Trace(
                start=start, end=end, width_mm=width, net=net,
                net_number=nid, layer=layer, layer_id=lid,
                identifier=f"segment:{len(traces) + 1}",
            ))
        elif child[0] == "arc" and len(child) >= 2:
            # 圆弧走线（Round TQ）：此前整段跳过铜皮
            # 不可见；三点采样折线逐段作 Trace 进判定，
            # 宽度/层/网口径同 segment。dimension 等
            # 非铜标注不进判定（pin）。
            trace_unknown_count += \
                _trace_unknown_subnodes(child, "arc")
            nid, net, _net_unknown = _trace_net(child)
            trace_net_unknown_count += _net_unknown
            (width, layer, lid,
             _width_unknown, _layer_unknown) = \
                _trace_width_layer(child)
            trace_width_unknown_count += _width_unknown
            trace_layer_unknown_count += _layer_unknown
            start, _point_unknown = _trace_point(
                child, "start")
            trace_point_unknown_count += _point_unknown
            mid, _point_unknown = _trace_point(
                child, "mid")
            trace_point_unknown_count += _point_unknown
            end, _point_unknown = _trace_point(
                child, "end")
            trace_point_unknown_count += _point_unknown
            if start is None or mid is None or end is None \
                    or width is None or lid is None:
                continue
            if not net:
                continue
            samples = _arc_sample_points(start, mid, end)
            arc_index = len(traces) + 1
            for seg_index, (first, second) in enumerate(
                    zip(samples, samples[1:])):
                traces.append(Trace(
                    start=first, end=second, width_mm=width,
                    net=net, net_number=nid, layer=layer,
                    layer_id=lid,
                    identifier=f"arc:{arc_index}:{seg_index + 1}",
                ))
        elif child[0] == "via" and len(child) >= 2:
            # via 未知子节点 + 类型 token 先行
            # （Round WO）：未知附属/空节点与
            # uuid/locked/tstamp/free 值槽畸形逐
            # 项计 via_unknown_count；类型 token
            # 仲裁（VQ）此前在整 via 丢弃 continue
            # 之后，丢弃 via 的未知类型整段静默，
            # 现先行计数绑定，丢弃时仍有信号。
            via_unknown_count += \
                _via_unknown_subnodes(child)
            via_type = ""
            for item in child[1:]:
                if isinstance(item, list):
                    continue
                if not via_type and str(item) in (
                        "micro", "blind", "buried"):
                    via_type = str(item)
                else:
                    via_unknown_type_count += 1
            # via drill 声明仲裁（Round WA）：规范
            # 形态 (drill d2)（Round TR）与旧式
            # (size d d2) 第二值此前只取首声明静
            # 默首胜——重复异值无信号、畸形首声
            # 明（bogus/负值/缺值/oval）阻断后续
            # 合法整孔消失（孔距/孔铜距/环宽判
            # 定假绿）、多余 token/offset/未知子
            # 节点整段忽略。现按文档序逐声明仲裁
            # 首合法胜（畸形不阻断后续合法），畸
            # 形/重复/多余 token 逐项计（显式零
            # 钻孔合法绑定 0.0 同 UT 口径、规则
            # 下照判违规，不作畸形）
            # via_drill_unknown_count；offset 非
            # via 规范形态逐项计数披露，钻孔值照
            # 常绑定于 via 中心不猜孔位偏移（与
            # pad drill offset 入几何口径区分明
            # 示）。仲裁先于 center/size 畸形跳过
            # 执行，整 via 丢弃时 drill 声明偏差
            # 仍有信号。diameter 畸形整条跳过、
            # drill 畸形单独回退 None 铜元素保留
            # 口径不变（Round TF/RQ）。
            # 重复声明内部逐项计数（Round WB，WA
            # 交叉残留）：重复 drill/size 此前只计
            # 一（重复 size 无第二值甚至零计数），
            # 内部多余 token/未知子节点/畸形值整
            # 段静默。现重复声明计一（重复 size
            # 无第二值同计一），内部偏差同首声明
            # 口径另行逐项计：drill 未知子节点逐
            # 个、标量缺失/多余逐个、单值畸形计
            # 一；size 多余 token 逐个、第二值畸
            # 形计一（首 size 第二值在 drill 已绑
            # 时同口径，重复与畸形分账）。首 size
            # 直径值畸形不入 drill 账（整 via 跳
            # 过口径不变），重复 size 直径值同。
            drill = None
            for item in child[1:]:
                if not isinstance(item, list) or not item:
                    continue
                if str(item[0]) == "size":
                    if item is not _first_child(
                            child, "size"):
                        # 重复 size 节点计一（无第二
                        # 值同计），内部多余 token/
                        # 第二值畸形另行逐项计不绑。
                        # 列表 token 分账（Round WC，
                        # WB 交叉残留明示）：占第二
                        # 值槽的列表 token 按第二值
                        # 畸形计一，第二值之后列表
                        # token 按多余 token 逐个计，
                        # 不另计未知子节点。
                        via_drill_unknown_count += 1
                        via_drill_unknown_count += max(
                            0, len(item) - 3)
                        if len(item) > 2 and _size_mm(
                                item[2]) is None:
                            via_drill_unknown_count += 1
                        continue
                    via_drill_unknown_count += max(
                        0, len(item) - 3)
                    if len(item) <= 2:
                        continue
                    parsed = _size_mm(item[2])
                    if drill is not None:
                        via_drill_unknown_count += 1
                        if parsed is None:
                            via_drill_unknown_count \
                                += 1
                        continue
                    if parsed is None:
                        via_drill_unknown_count += 1
                    else:
                        drill = parsed
                elif str(item[0]) == "drill":
                    duplicate = drill is not None
                    if duplicate:
                        via_drill_unknown_count += 1
                    scalars = [
                        token for token in item[1:]
                        if not isinstance(token, list)]
                    # offset/未知子节点逐项计数披露，
                    # 不阻断钻孔值绑定；重复声明内
                    # 部同口径逐项计（WB）。
                    via_drill_unknown_count += sum(
                        1 for token in item[1:]
                        if isinstance(token, list))
                    if len(scalars) != 1:
                        via_drill_unknown_count += max(
                            1, len(scalars) - 1)
                        continue
                    parsed = _size_mm(scalars[0])
                    if parsed is None:
                        via_drill_unknown_count += 1
                    elif not duplicate:
                        drill = parsed
            # via layers 声明仲裁（Round WB）：此前
            # 只取首个 (layers ...) 节点、token 原样
            # str() 入表——重复节点静默丢弃、空
            # layers/未知层名/非铜层/列表或数值
            # token/空白层名全静默回退全铜层判定
            # （盲孔错层声明扩成通孔、层集偏差无
            # 信号）。现按文档序首合法节点胜（节点
            # 含至少一合法铜层名或 *.Cu；畸形节点
            # 不阻断后续合法），重复节点/空节点/
            # 未知或非铜层名/重复层名/畸形 token
            # 逐项计 via_layers_unknown_count；层
            # 名首尾空白去空白绑定并计数，*.Cu 与
            # 具名层并存时具名层逐个计冗余只绑
            # 通配。无合法层名回退全铜口径不变
            # （保守判定+计数披露）；缺 layers 节
            # 点为旧式通孔不计数。仲裁先于 center/
            # size 畸形跳过，整 via 丢弃时层声明
            # 偏差仍有信号（同 WA drill 口径）。
            layer_names: tuple[str, ...] = ()
            for item in _children(child, "layers"):
                # 重复 layers 节点内部逐项计数
                # （Round WC，WB 交叉残留）：重复
                # 节点此前只计一、内部畸形整段静
                # 默。现重复节点计一，内部未知层/
                # 重复层名/空白/畸形 token 同首节
                # 点口径另行逐项计，绑定不变（同
                # WB 重复 drill/size 口径；pad 同）。
                duplicate_layers = bool(layer_names)
                if duplicate_layers:
                    via_layers_unknown_count += 1
                if len(item) <= 1:
                    if not duplicate_layers:
                        via_layers_unknown_count += 1
                    continue
                names: list[str] = []
                for token in item[1:]:
                    if not isinstance(token, str) \
                            or not token.strip():
                        via_layers_unknown_count += 1
                        continue
                    name = token.strip()
                    layer = name_to_layer.get(name)
                    if name != "*.Cu" and (
                            layer is None
                            or not layer.is_copper):
                        via_layers_unknown_count += 1
                    elif name in names:
                        via_layers_unknown_count += 1
                    else:
                        if name != token:
                            via_layers_unknown_count += 1
                        names.append(name)
                if "*.Cu" in names and len(names) > 1:
                    via_layers_unknown_count += \
                        len(names) - 1
                    names = ["*.Cu"]
                if names and not duplicate_layers:
                    layer_names = tuple(names)
            # via net 声明仲裁（Round WI）：此前
            # 只取首个 (net ...) 节点——重复静
            # 默丢弃，畸形首节点阻断后续合法整
            # via 消失（铜元素/孔判定假绿），小
            # 数/负 id 经 float 截断静默改写网
            # 归属，未知 id 绑幻影网或无名整条
            # 消失全零信号。现按文档序首合法
            # id 胜（同 WH pad net 口径），逐项
            # 计 via_net_unknown_count：畸形 id
            # 计一不绑定不阻断后续合法（多余
            # token 逐个同计），重复节点计一且
            # 内部照核（未知 id 另计一，多余/
            # 冲突/空白经 _net_name 计 netclass
            # unknown 同账），未知 id 计一内联
            # 名照绑保守入判定；缺节点计一（via
            # 须连网，不同 pad 未连接合法形
            # 态），net 0 空名合法绑定后按空名
            # 口径丢弃不计数。仲裁先于 center/
            # size 畸形跳过，整 via 丢弃时 net
            # 声明偏差仍有信号（同 WA/WB）。
            nid = None
            net = None
            net_bound = False
            net_nodes = _children(child, "net")
            if not net_nodes:
                via_net_unknown_count += 1
            for net_node in net_nodes:
                cand = _strict_net_id(net_node)
                if cand is None:
                    via_net_unknown_count += 1 + max(
                        0, len(net_node) - 3)
                    continue
                if net_bound:
                    via_net_unknown_count += 1
                    if cand not in nets:
                        via_net_unknown_count += 1
                    _net_name(
                        net_node, nets,
                        inline_blank_by_net)
                    continue
                net_bound = True
                nid = cand
                if cand not in nets:
                    via_net_unknown_count += 1
                net = _net_name(
                    net_node, nets,
                    inline_blank_by_net)
            # via at/size 声明仲裁（Round WL）：
            # 此前只取首个 (at ...)/(size ...)
            # 节点——重复静默首胜，畸形首节点
            # (at bogus 10)/(size bogus) 阻断
            # 后续合法整 via 消失（铜元素/孔判
            # 定假绿），多余 token/缺节点零信
            # 号。现按文档序首合法胜逐项计
            # via_at/via_size_unknown_count：
            # at 坐标分量缺失/畸形/超界逐槽计
            # 且不阻断后续合法，多余 token
            # （含角度槽，via 无角度语义）逐
            # 个计，重复计一且内部照核，缺节
            # 点计一；size 直径槽缺失/畸形/负
            # 值/超界逐节点计一且不阻断后续
            # 合法（零直径同 _size_mm 非负口
            # 径合法），缺节点计一，重复节点/
            # 多余 token/第二值钻孔偏差仍计
            # via_drill 账（WA/WB）分账不叠
            # 加。仲裁先于 net 空名丢弃，整
            # via 丢弃时 at/size 偏差仍有信号
            # （同 WA drill 口径）；无合法坐标/
            # 直径仍整条丢弃不猜。
            center = None
            at_nodes = _children(child, "at")
            if not at_nodes:
                via_at_unknown_count += 1
            for at_node in at_nodes:
                if center is not None:
                    via_at_unknown_count += 1
                vals = at_node[1:]
                coords = [
                    _signed_mm(vals[i])
                    if i < len(vals) else None
                    for i in (0, 1)]
                bad = sum(1 for c in coords
                          if c is None)
                via_at_unknown_count += bad
                via_at_unknown_count += max(
                    0, len(vals) - 2)
                if not bad and center is None:
                    center = Point(
                        coords[0], coords[1])
            diameter = None
            size_nodes = _children(child, "size")
            if not size_nodes:
                via_size_unknown_count += 1
            for size_node in size_nodes:
                parsed_dia = (
                    _size_mm(size_node[1])
                    if len(size_node) > 1 else None)
                if parsed_dia is None:
                    via_size_unknown_count += 1
                elif diameter is None:
                    diameter = parsed_dia
            if center is None or diameter is None:
                continue
            if not net:
                continue
            lids = copper_ids_for_layer_names(layer_names)
            if not lids:
                lids = all_copper_ids
            # via 类型 token 已先行仲裁（Round WO，
            # VQ/VR 口径不变）：首合法 token 胜，
            # 后续/未知标量逐个计 unknown。
            vias.append(Via(
                center=center, diameter_mm=diameter, net=net,
                net_number=nid, layer_names=layer_names,
                copper_layer_ids=lids,
                drill_mm=(float(drill) if drill is not None else None),
                via_type=via_type,
            ))
        elif child[0] in (
                "gr_line", "gr_rect", "gr_arc",
                "gr_circle", "gr_poly", "gr_curve") \
                and len(child) >= 2:
            # Edge.Cuts 板框（Round VS）：顶层图形
            # 此前整段忽略，setup 铜边距无从判定
            # 假绿。只认 layer Edge.Cuts（丝印等
            # 非板框图形不计数）；弧/圆采样弦高
            # 口径同 _arc_sample_points，gr_curve
            # 贝塞尔不猜计 unknown，畸形点逐项计
            # board_edge_unknown_count、整图元不
            # 猜几何。重复 layer 节点逐个计。
            # 重复 layer 先筛 Edge.Cuts 再计数绑定
            # （Round VT，VS 交叉残留）：此前只看
            # 首个 layer，首丝印次 Edge.Cuts 的板
            # 框整段静默丢弃零计数。现任一 layer
            # 为 Edge.Cuts 即绑定，重复 layer 节点
            # 逐个计 unknown；无 Edge.Cuts 不计数。
            layer_children = _children(child, "layer")
            if not any(
                    len(item) > 1 and str(item[1])
                    == "Edge.Cuts"
                    for item in layer_children):
                continue
            board_edge_unknown_count += max(
                0, len(layer_children) - 1)
            # stroke width 非零披露（Round VX）：
            # 逐图元计一（段数无关），畸形/重复
            # width 计 unknown；gr_curve 亦同账
            # （几何不猜与宽度披露分开）。
            _stroke_w, _stroke_bad = \
                _edge_stroke_width(child)
            board_edge_unknown_count += _stroke_bad
            if _stroke_w:
                board_edge_nonzero_stroke_count += 1
            # fill 非 none 披露（Round VY）：逐
            # 图元计一，畸形/重复 fill 计
            # unknown；gr_curve 亦同账。
            _fill_v, _fill_bad = _edge_fill(child)
            board_edge_unknown_count += _fill_bad
            if _fill_v is not None and _fill_v != "none":
                board_edge_non_none_fill_count += 1
            # 未知子节点披露（Round VZ），同账。
            board_edge_unknown_count += \
                _edge_unknown_subnodes(
                    child, str(child[0]))
            # 图形 stroke/fill 必备性
            # （Round WV/WW），同账。
            board_edge_unknown_count += \
                _edge_stroke_fill_necessity(
                    child, str(child[0]))
            kind = str(child[0])
            if kind == "gr_curve":
                board_edge_unknown_count += 1
                continue
            if kind == "gr_poly":
                pts_child = _first_child(child, "pts")
                points = []
                sampled_flags = []
                bad = 0
                for item in (pts_child[1:]
                             if pts_child else []):
                    # pts 内 arc 子节点采样入段
                    # （Round VT，VS 交叉残留）：弧形
                    # 板框边此前当畸形点计 unknown
                    # 且弧段几何整段丢失。现三点采
                    # 样同 gr_arc 弦高口径入点表；
                    # 畸形 arc 逐缺失点计数不猜。
                    if isinstance(item, list) and item \
                            and item[0] == "arc":
                        coords = [
                            _coord(_first_child(item, name))
                            for name in
                            ("start", "mid", "end")]
                        if any(point is None
                               for point in coords):
                            bad += sum(
                                1 for point in coords
                                if point is None)
                            continue
                        samples = _arc_sample_points(
                            *coords)
                        if points and samples and \
                                points[-1] == samples[0]:
                            samples = samples[1:]
                        points.extend(samples)
                        sampled_flags.extend(
                            [True] * len(samples))
                        continue
                    point = _coord(item) if isinstance(
                        item, list) and item and \
                        item[0] == "xy" else None
                    if point is None:
                        bad += 1
                    else:
                        points.append(point)
                        sampled_flags.append(False)
                board_edge_unknown_count += bad
                if len(points) < 3:
                    board_edge_unknown_count += 1
                    continue
                # 零长段区分（Round VU）：相邻 xy
                # 重合是解析退化保留计数，含采样
                # 点的重合段静默剔除。
                for _i in range(len(points)):
                    _j = (_i + 1) % len(points)
                    if points[_i] == points[_j] and (
                            sampled_flags[_i]
                            or sampled_flags[_j]):
                        continue
                    board_edge_segments.append(
                        (points[_i], points[_j]))
                continue
            named = {
                "gr_line": ("start", "end"),
                "gr_rect": ("start", "end"),
                "gr_arc": ("start", "mid", "end"),
                "gr_circle": ("center", "end"),
            }[kind]
            coords = [_coord(_first_child(child, name))
                      for name in named]
            if any(point is None for point in coords):
                board_edge_unknown_count += sum(
                    1 for point in coords
                    if point is None)
                continue
            if kind == "gr_line":
                board_edge_segments.append(
                    (coords[0], coords[1]))
            elif kind == "gr_rect":
                (x1, y1), (x2, y2) = (
                    (coords[0].x, coords[0].y),
                    (coords[1].x, coords[1].y))
                if x1 == x2 or y1 == y2:
                    board_edge_unknown_count += 1
                    continue
                corners = [Point(x1, y1), Point(x2, y1),
                           Point(x2, y2), Point(x1, y2)]
                board_edge_segments.extend(zip(
                    corners, corners[1:] + corners[:1]))
            elif kind == "gr_arc":
                samples = _arc_sample_points(*coords)
                board_edge_segments.extend(
                    _edge_sampled_segments(samples))
            else:  # gr_circle
                center, rim = coords
                radius = math.hypot(
                    rim.x - center.x, rim.y - center.y)
                if radius <= 0:
                    board_edge_unknown_count += 1
                    continue
                radius_mil = radius * MIL_PER_MM
                steps = 16
                if radius_mil > 0.02:
                    seg_rad = 2.0 * math.acos(max(
                        -1.0, 1.0 - 0.02 / radius_mil))
                    if seg_rad > 0.0:
                        steps = max(steps, int(math.ceil(
                            2.0 * math.pi / seg_rad)))
                steps = min(steps, 8192)
                base = math.atan2(
                    rim.y - center.y, rim.x - center.x)
                samples = [Point(
                    center.x + radius * math.cos(
                        base + 2.0 * math.pi * i / steps),
                    center.y + radius * math.sin(
                        base + 2.0 * math.pi * i / steps))
                    for i in range(steps + 1)]
                board_edge_segments.extend(
                    _edge_sampled_segments(samples))
        elif child[0] in ("gr_text", "gr_text_box") \
                and len(child) >= 2:
            # Edge.Cuts 文字标注（Round VU，WG 扩
            # gr_text_box）：板框层上文字/文本框
            # 非板框几何，此前整段静默（文本框条
            # 数/未知均零信号），与板框段混写时
            # 完整性无从归因。逐条计
            # board_edge_text_count 披露，不入段
            # 表；非 Edge.Cuts 文字不计数。
            # 口径明示（ABP 残留）：非
            # Edge.Cuts 层 gr_text/gr_text_box
            # 的 effects 畸形/重复同整段不计
            # （板框账只核板框层标注，丝印等
            # 层标注内部完整性不在本账范围，
            # 与 dimension 非板框层同口径；
            # fp_text/property effects 不受
            # 此门、照计 footprint 账）。
            if _edge_annotation_on_edge_cuts(child):
                board_edge_text_count += 1
                # 未知子节点披露（Round WA/WG），
                # 同账。
                board_edge_unknown_count += \
                    _edge_annotation_unknown_subnodes(
                        child, str(child[0]))
        elif child[0] == "dimension" and len(child) >= 2:
            # Edge.Cuts dimension 标注（Round
            # VV）：尺寸标注非板框几何此前整段
            # 静默（嵌套 gr_text 亦不计数），与
            # 板框段混写时完整性无从归因。逐条
            # 计 board_edge_dimension_count 披
            # 露，不入段表；非 Edge.Cuts 标注不
            # 计数（同 gr_text 口径）。
            if _edge_annotation_on_edge_cuts(child):
                board_edge_dimension_count += 1
                # 未知子节点披露（Round WA，含
                # 嵌套 gr_text 同口径），同账。
                board_edge_unknown_count += \
                    _edge_annotation_unknown_subnodes(
                        child, "dimension")
            else:
                # dimension layer 必备性（Round
                # WO）：无 layer 节点、或 layer 节
                # 点无合法层名 token（空/纯数值/
                # 列表）此前整段静默——标注所属层
                # 无从归因，与合法非 Edge.Cuts 层
                # 不可区分。现缺/畸形 layer 计一
                # 入 board_edge_unknown 同账，缺
                # uuid 另计一（必备性同账），不计
                # dimension 条数、不核内部（层归
                # 属不明不猜）；合法非 Edge.Cuts
                # 层口径不变整段不计数。
                _dim_layer_tokens = [
                    token
                    for sub in _children(child, "layer")
                    for token in sub[1:]
                    if isinstance(token, str)
                    and token.strip()
                    and _signed_mm(token) is None]
                if not _dim_layer_tokens:
                    board_edge_unknown_count += 1
                    # 已存在 uuid 空/畸形判定（Round
                    # WP，WO 交叉残留）：此前本分支
                    # 只判 uuid 节点缺失，(uuid)/
                    # (uuid 123)/多余 token/重复
                    # uuid 整段静默，与 Edge.Cuts
                    # 分支 WE 深核口径不一致。现同
                    # 口径逐项计：缺节点计一，空/
                    # 纯数值/空白计一，多余逐个计，
                    # 重复计一且内部照核。
                    _dim_uuid_nodes = _children(
                        child, "uuid")
                    if not _dim_uuid_nodes:
                        board_edge_unknown_count += 1
                    for _uuid_index, _uuid_node in \
                            enumerate(_dim_uuid_nodes):
                        if _uuid_index:
                            board_edge_unknown_count \
                                += 1
                        _uuid_vals = _uuid_node[1:]
                        if not _uuid_vals or not \
                                isinstance(
                                    _uuid_vals[0], str) \
                                or not _uuid_vals[0] \
                                .strip() or _signed_mm(
                                    _uuid_vals[0]) \
                                is not None:
                            board_edge_unknown_count \
                                += 1
                        board_edge_unknown_count += max(
                            0, len(_uuid_vals) - 1)
        elif child[0] == "zone" and len(child) >= 2:
            # zone（Round TP）：此前整段跳过，填充铜皮与
            # keepout 限制对判定完全不可见（异网焊盘落
            # 进 GND 填充区零 finding）。
            # 逐区未知 fill/connect 计数差分基线
            # （Round UX）：板级计数在本 zone 处理
            # 前后取差，逐区入 Zone 供 priority
            # detail 归因，板级口径不变。
            _fill_count_before = zone_unknown_fill_count
            _connect_count_before = \
                zone_unknown_connect_pads_count
            _polygon_count_before = \
                zone_unknown_polygon_count
            _keepout_count_before = \
                keepout_unknown_restriction_count
            def pts_of(node):
                # 畸形点/重复 pts/pts 内非 xy 项逐项
                # 计数（Round UD）：此前静默丢弃，外框
                # 形状被悄悄改写。返回 (点集, 畸形数)。
                # pts 内 arc 合法形态（Round UE，UD
                # 交叉残留）：KiCad 弧形 zone 边写
                # (arc (start)(mid)(end))，此前当畸形
                # 点丢弃、弧外凸铜区不可见且误计
                # unknown；现三点采样入环（同 TQ 弧
                # 走线采样口径），合法 arc 不计数，
                # 畸形 arc（缺/重 start/mid/end、多余
                # 子节点、坐标畸形）逐项计数丢弃。
                points = []
                bad = 0
                if node is None:
                    return (), 0
                pts_children = _children(node, "pts")
                bad += max(0, len(pts_children) - 1)
                if pts_children:
                    for xy in pts_children[0][1:]:
                        if isinstance(xy, list) and xy \
                                and str(xy[0]) == "arc":
                            arc_points = None
                            names = [
                                str(item[0])
                                for item in xy[1:]
                                if isinstance(item, list)
                                and item]
                            # arc 子节点坐标个数严格校验
                            # + 链连续性校验（Round UF，
                            # UE 交叉残留）：start/mid/
                            # end 各须恰两坐标，多余坐
                            # 标此前被 _coord 静默忽略；
                            # arc 起点须与链上前一点重
                            # 合，不连续此前照常采样、
                            # 弦接几何无从归因。现任一
                            # 不符逐 arc 计数丢弃，不猜
                            # 连接几何。
                            if names == ["start", "mid",
                                         "end"] and len(
                                    xy) == 4 and all(
                                    len(item) == 3
                                    for item in xy[1:]):
                                coords = [
                                    _coord(item)
                                    for item in xy[1:]]
                                # 近重合容差（Round UG，
                                # UF 交叉残留）：起点与
                                # 前一点距 <=1e-6mm 吸附
                                # 为前一点、不计数；超容
                                # 差仍计数丢弃不猜。
                                if all(coord is not None
                                       for coord in coords) \
                                        and points and (
                                            (points[-1].x
                                             - coords[0].x)
                                            ** 2
                                            + (points[-1].y
                                               - coords[0].y)
                                            ** 2) <= 1e-12:
                                    coords[0] = points[-1]
                                if all(coord is not None
                                       for coord in coords) \
                                        and (not points
                                             or points[-1]
                                             == coords[0]):
                                    arc_points = \
                                        _arc_sample_points(
                                            *coords)
                            if arc_points is None:
                                bad += 1
                            else:
                                for point in arc_points:
                                    if points and points[-1] \
                                            == point:
                                        continue
                                    points.append(point)
                            continue
                        point = _coord(["xy", xy[1], xy[2]]) \
                            if isinstance(xy, list) \
                            and len(xy) > 2 \
                            and str(xy[0]) == "xy" else None
                        if point is None:
                            bad += 1
                        else:
                            points.append(point)
                return tuple(points), bad

            # 未知 zone 子节点计数（Round UD）：如
            # outline 误拼 polygon 时外框整区消失
            # 此前零信号。已知集含 KiCad 规范子节点
            # 与直挂 thermal 规则；裸标量子节点同计。
            known_zone_children = {
                "net", "net_name", "layer", "layers",
                "uuid", "name", "locked", "hatch",
                "priority", "connect_pads",
                "min_thickness", "filled_areas_thickness",
                "keepout", "fill", "polygon",
                "filled_polygon", "clearance",
                "thermal_gap", "thermal_bridge_width",
                "attr"}
            zone_unknown_polygon_count += sum(
                1 for item in child[1:]
                if not isinstance(item, list) or not item
                or str(item[0]) not in known_zone_children)

            # 未知 net/layer 子节点形态逐项计数
            # （Round UE）：重复声明首胜、net 名与
            # net_name 冲突以 net 为准、layer 与
            # layers 并存合并，此前全静默。正常
            # (net id)+(net_name 同名) 不计数。
            net_children = _children(child, "net")
            net_name_children = _children(child, "net_name")
            layer_children = _children(child, "layer")
            layers_children = _children(child, "layers")
            zone_unknown_net_layer_count += (
                max(0, len(net_children) - 1)
                + max(0, len(net_name_children) - 1)
                + max(0, len(layer_children) - 1)
                + max(0, len(layers_children) - 1))
            if layer_children and layers_children:
                zone_unknown_net_layer_count += 1
            if not net_children and not net_name_children:
                zone_unknown_net_layer_count += 1
            if not layer_children and not layers_children:
                zone_unknown_net_layer_count += 1
            net_child = _first_child(child, "net")
            nid = _net_id(net_child)
            net = _net_name(
                net_child, nets, inline_blank_by_net) \
                if nid is not None else None
            if net_child is not None:
                if nid is None:
                    zone_unknown_net_layer_count += 1
                elif nid not in nets:
                    zone_unknown_net_layer_count += 1
                if len(net_child) > 3:
                    zone_unknown_net_layer_count += (
                        len(net_child) - 3)
                # 内联名冲突比较 strip 感知（Round
                # VJ）：空白变体与网表同名不算冲突
                # （空白形态已由 _net_name 计数），
                # 此前误计 zone unknown 两项。
                if nid is not None and len(net_child) > 2 \
                        and nid in nets and str(
                            net_child[2]).strip() != nets[nid]:
                    zone_unknown_net_layer_count += 1
            net_name_child = _first_child(child, "net_name")
            declared_zone_net = None
            if net_name_child is not None:
                if len(net_name_child) <= 1:
                    zone_unknown_net_layer_count += 1
                elif len(net_name_child) > 2:
                    zone_unknown_net_layer_count += (
                        len(net_name_child) - 2)
                if len(net_name_child) > 1 and isinstance(
                        net_name_child[1], str):
                    # zone net_name 空白归一（Round
                    # VJ）：此前原样作区网名，宽度/
                    # 间隙规则与 priority detail 逐
                    # 区归因全按去空白名键控落空且
                    # 零计数。现去首尾绑定，空白形
                    # 态计入 inline_blank_by_net 同
                    # 账；与 net 名空白变体同名不算
                    # 冲突。
                    raw_zone_net = net_name_child[1]
                    declared_zone_net = raw_zone_net.strip()
                    if raw_zone_net != declared_zone_net \
                            and declared_zone_net:
                        inline_blank_by_net[
                            declared_zone_net] = \
                            inline_blank_by_net.get(
                                declared_zone_net, 0) + 1
                    elif not declared_zone_net:
                        # net_name 空白-only/空串（Round
                        # VK/VL）：空串此前与空格形态
                        # 分裂不计数。net 声明名非空
                        # 时计 unknown 归因该名（区网
                        # 名仍以 net 为准回退），net 0
                        # 空名规范形态不计。
                        if net:
                            inline_blank_by_net[net] = \
                                inline_blank_by_net.get(
                                    net, 0) + 1
                        declared_zone_net = None
                elif len(net_name_child) > 1:
                    # net_name 非标量值（Round VK）：
                    # (net_name (GND)) 此前整段静默
                    # 跳过。计 unknown 归因 net 名。
                    key = net or ""
                    inline_blank_by_net[key] = \
                        inline_blank_by_net.get(key, 0) + 1
                if net and declared_zone_net \
                        and declared_zone_net != net:
                    zone_unknown_net_layer_count += 1
                    # net_name 与 net 名冲突归因
                    # （Round VL，VK 交叉残留）：此前
                    # 只计 zone unknown，priority
                    # detail netclass unknown 逐侧查
                    # 无。两账非互斥同 extra 口径。
                    inline_blank_by_net[net] = \
                        inline_blank_by_net.get(net, 0) + 1
            if not net:
                net = declared_zone_net or None
            layer_names = []
            layer_child = _first_child(child, "layer")
            if layer_child is not None:
                if len(layer_child) <= 1:
                    zone_unknown_net_layer_count += 1
                else:
                    # list 型层名计数后不追加（Round
                    # UF，UE 交叉残留）：此前 str(list)
                    # 入 layer_names，污染层名集并在
                    # 未知层计数里重复计。
                    if isinstance(layer_child[1], list):
                        zone_unknown_net_layer_count += 1
                    else:
                        layer_names.append(
                            str(layer_child[1]))
                    if len(layer_child) > 2:
                        zone_unknown_net_layer_count += (
                            len(layer_child) - 2)
            layers_child = _first_child(child, "layers")
            if layers_child is not None:
                if len(layers_child) <= 1:
                    zone_unknown_net_layer_count += 1
                zone_unknown_net_layer_count += sum(
                    1 for x in layers_child[1:]
                    if isinstance(x, list))
                layer_names.extend(
                    str(x) for x in layers_child[1:]
                    if not isinstance(x, list))
            zone_unknown_net_layer_count += (
                len(layer_names) - len(set(layer_names)))
            # zone 声明层名不在层表内逐项计数披露
            # （Round UA）；"*.Cu" 通配不计。
            zone_unknown_layer_count += sum(
                1 for name in layer_names
                if name != "*.Cu"
                and name not in name_to_layer)
            zone_unknown_layers = tuple(dict.fromkeys(
                name for name in layer_names
                if name != "*.Cu"
                and name not in name_to_layer))
            # 未知 name/uuid/locked/min_thickness 形
            # 态逐项计数（Round UF）：重复声明首胜、
            # 缺值/多余项/嵌套列表、locked 非
            # yes/no、uuid 空、min_thickness 畸形
            # 此前全静默。判定口径不变。合法首声明
            # 入表（Round UR）：name/uuid 取首声明
            # 字符串值、locked 裸声明/yes 为 True、
            # no 为 False；畸形首声明不入表、后续
            # 重复不补位（首声明胜口径不变）。
            zone_name = None
            zone_locked = None
            zone_uuid = None
            for meta_name in ("name", "uuid", "locked",
                              "min_thickness"):
                meta_children = _children(child, meta_name)
                zone_unknown_meta_count += max(
                    0, len(meta_children) - 1)
                # 重复 meta 节点畸形取值逐项计数
                # （Round UG，UF 交叉残留）：此前只
                # 验首声明、重复节点畸形值只计重复
                # 一项；现每个声明逐个验形态，重复
                # 与畸形分别计数，判定仍首声明胜。
                for meta_index, meta in enumerate(
                        meta_children):
                    if meta_name == "locked":
                        if len(meta) > 2 or (
                                len(meta) == 2 and str(
                                    meta[1]) not in (
                                    "yes", "no")):
                            zone_unknown_meta_count += 1
                        elif meta_index == 0:
                            zone_locked = (
                                len(meta) == 1
                                or str(meta[1]) == "yes")
                        continue
                    if len(meta) <= 1:
                        zone_unknown_meta_count += 1
                        continue
                    zone_unknown_meta_count += max(
                        0, len(meta) - 2)
                    if isinstance(meta[1], list):
                        zone_unknown_meta_count += 1
                    elif meta_name == "uuid" \
                            and not str(meta[1]):
                        # 空 uuid 计畸形不入表；空 name
                        # 为合法空值不计畸形、入表披露
                        # ""（Round UT，US 交叉残留：
                        # US 曾把空 name 与空 uuid 同
                        # 口径计畸形，name 是人读标识
                        # 可为空、uuid 是追踪键不可空，
                        # 两者语义不同）。
                        zone_unknown_meta_count += 1
                    elif meta_name == "min_thickness" and \
                            _size_mm(meta[1]) is None:
                        zone_unknown_meta_count += 1
                    elif meta_index == 0 and len(meta) == 2:
                        if meta_name == "name":
                            zone_name = str(meta[1])
                        elif meta_name == "uuid":
                            zone_uuid = str(meta[1])
            # 未知 filled_areas_thickness/attr/clearance
            # 形态逐项计数（Round UG）：此前只认名字
            # 不验取值全静默。直挂 clearance 合法值
            # 留作 connect_pads 未声明时的回退余量
            # （见 connect 解析后），畸形不猜。
            zone_direct_clearance = None
            zone_filled_areas_thickness = None
            zone_teardrop_type = None
            for attr_name in ("filled_areas_thickness",
                              "attr", "clearance"):
                attr_children = _children(child, attr_name)
                zone_unknown_attr_count += max(
                    0, len(attr_children) - 1)
                # 重复节点畸形取值同逐项计数（Round
                # UG，UF 交叉残留同口径）；直挂
                # clearance 取值仍首声明胜。
                for node_index, node in enumerate(
                        attr_children):
                    if attr_name == \
                            "filled_areas_thickness":
                        if len(node) <= 1 or str(
                                node[1]) not in ("yes", "no"):
                            zone_unknown_attr_count += 1
                        elif node_index == 0 and \
                                len(node) == 2:
                            # 多余项整声明不入表
                            # （Round UR，UQ 交叉残
                            # 留，与 hatch 同口径）：
                            # 此前 (filled_areas_
                            # thickness yes extra)
                            # 多余项计数后合法半边
                            # 仍入表披露。首声明畸
                            # 形后续合法不补位（首
                            # 胜含畸形，node_index
                            # 0 门）。
                            zone_filled_areas_thickness = (
                                str(node[1]) == "yes")
                        zone_unknown_attr_count += max(
                            0, len(node) - 2)
                    elif attr_name == "clearance":
                        if len(node) <= 1:
                            zone_unknown_attr_count += 1
                        else:
                            value = _size_mm(node[1])
                            if node_index == 0:
                                zone_direct_clearance = value
                            if value is None:
                                zone_unknown_attr_count += 1
                        zone_unknown_attr_count += max(
                            0, len(node) - 2)
                    else:
                        # attr 合法形态集（Round UH，UG
                        # 交叉残留按 KiCad 规范核定）：
                        # (attr (teardrop (type pth|via)))
                        # 为唯一规范形态；type 未知取值、
                        # teardrop/type 重复、teardrop
                        # 空节点此前静默，现逐项计数。
                        if len(node) <= 1:
                            zone_unknown_attr_count += 1
                        teardrops = [
                            item for item in node[1:]
                            if isinstance(item, list)
                            and item and str(
                                item[0]) == "teardrop"]
                        zone_unknown_attr_count += max(
                            0, len(teardrops) - 1)
                        for item in node[1:]:
                            if not isinstance(item, list) \
                                    or not item or str(
                                        item[0]) != "teardrop":
                                zone_unknown_attr_count += 1
                                continue
                            if len(item) <= 1:
                                zone_unknown_attr_count += 1
                            types = [
                                sub for sub in item[1:]
                                if isinstance(sub, list)
                                and sub and str(
                                    sub[0]) == "type"]
                            zone_unknown_attr_count += max(
                                0, len(types) - 1)
                            for sub in item[1:]:
                                if not isinstance(sub, list) \
                                        or not sub or str(
                                            sub[0]) != "type":
                                    zone_unknown_attr_count += 1
                                elif len(sub) != 2 or isinstance(
                                        sub[1], list) or str(
                                            sub[1]) not in (
                                            "pth", "via"):
                                    zone_unknown_attr_count += 1
                                elif node_index == 0 and \
                                        len(node) == 2 and \
                                        len(teardrops) == 1 and \
                                        item is teardrops[0] and \
                                        len(item) == 2 and \
                                        len(types) == 1 and \
                                        sub is types[0]:
                                    # 多余项整声明不入
                                    # 表（Round UR，UQ
                                    # 交叉残留，与 hatch
                                    # 同口径）：attr/
                                    # teardrop 层多余项
                                    # 此前计数后 type
                                    # 仍入表。首声明畸
                                    # 形后续合法不补位
                                    # （首胜含畸形）。
                                    zone_teardrop_type = str(
                                        sub[1])
            keepout = frozenset()
            keepout_unknown_names: list[str] = []
            keepout_children = _children(child, "keepout")
            if keepout_children:
                # 未知限制项名/取值逐项计数披露
                # （Round UA），不猜测语义、不入限制
                # 集；已知项 allowed/not_allowed 口径
                # 不变。重复 keepout 子节点限制取并
                # 集（Round UH）：此前只取首个，后续
                # 限制整段丢失；重复子节点、空
                # keepout、限制项多余项、同名限制
                # 重复（冲突时 not_allowed 并集胜）
                # 逐项计数。
                known_restrictions = {
                    "tracks", "vias", "pads",
                    "copperpour", "footprints"}
                keepout_unknown_restriction_count += max(
                    0, len(keepout_children) - 1)
                seen_restrictions: set[str] = set()
                restrictions: set[str] = set()
                for keepout_child in keepout_children:
                    if len(keepout_child) <= 1:
                        keepout_unknown_restriction_count += 1
                    for item in keepout_child[1:]:
                        if not isinstance(item, list) \
                                or len(item) <= 1 \
                                or str(item[0]) \
                                not in known_restrictions \
                                or str(item[1]) not in (
                                    "allowed", "not_allowed"):
                            keepout_unknown_restriction_count += 1
                            # 嵌套/裸标量形态入逐区披
                            # 露名（Round UX，UW 交叉
                            # 残留）：((tracks ..)) 项
                            # 首为列表、裸标量项此前只
                            # 计数不入表。取可读名：
                            # 列表首元素/标量本身。
                            _unknown_name = None
                            if isinstance(item, list) and item:
                                _head = item[0]
                                if isinstance(_head, str):
                                    _unknown_name = _head
                                elif isinstance(_head, list) \
                                        and _head and isinstance(
                                            _head[0], str):
                                    _unknown_name = _head[0]
                            elif isinstance(item, str):
                                _unknown_name = item
                            if _unknown_name is not None \
                                    and _unknown_name not in \
                                    keepout_unknown_names:
                                keepout_unknown_names.append(
                                    _unknown_name)
                            continue
                        if len(item) > 2:
                            keepout_unknown_restriction_count += 1
                            # 多余项入逐区披露名（Round
                            # UX，UW 交叉残留）：此前只
                            # 计数、限制名不入逐区表，
                            # priority/KEEPOUT detail
                            # 无从归因哪项声明带多余
                            # token。嵌套形态（项首为
                            # 列表/裸标量）同入表，见
                            # 上方未知分支。
                            if str(item[0]) not in \
                                    keepout_unknown_names:
                                keepout_unknown_names.append(
                                    str(item[0]))
                        name = str(item[0])
                        if name in seen_restrictions:
                            keepout_unknown_restriction_count += 1
                        seen_restrictions.add(name)
                        if str(item[1]) == "not_allowed":
                            restrictions.add(name)
                keepout = frozenset(restrictions)
            # hatch/island/smoothing 合法首声明入表
            # （Round UP）：供 priority 降级逐侧披露，
            # 畸形值只计数不入表。
            zone_hatch_style = None
            zone_hatch_pitch_mm = None
            zone_island_removal_mode = None
            zone_island_area_min_mm2 = None
            zone_smoothing = None
            zone_smoothing_radius_mm = None
            fill_child = _first_child(child, "fill")
            fill = not (fill_child is not None
                        and len(fill_child) > 1
                        and str(fill_child[1]) == "no")
            # 未知 fill 形态披露（Round UB）：取值非
            # yes/no、重复 fill、未知嵌套项此前静默
            # （未知值当 yes）。已知嵌套项含 thermal
            # 规则与 KiCad 填充选项（smoothing/island
            # 等不改 filled 实际铜判定，不计未知）。
            zone_unknown_fill_count += max(
                0, len(_children(child, "fill")) - 1)
            if fill_child is not None:
                if len(fill_child) <= 1 or str(
                        fill_child[1]) not in ("yes", "no"):
                    zone_unknown_fill_count += 1
                known_fill_children = {
                    "thermal_gap", "thermal_bridge_width",
                    "min_thickness", "smoothing", "radius",
                    "island_removal_mode", "island_area_min"}
                zone_unknown_fill_count += sum(
                    1 for item in fill_child[1:]
                    if isinstance(item, list) and item
                    and str(item[0])
                    not in known_fill_children)
                # 额外裸标量计数（Round UD，UB 交叉
                # 残留）：(fill yes bogus) 此前静默。
                zone_unknown_fill_count += sum(
                    1 for item in fill_child[2:]
                    if not isinstance(item, list))
                # fill 子项取值校验（Round UC）：此前
                # 只认名字——smoothing 未知值、island_
                # removal_mode 非 0/1/2、island_area_
                # min/radius 畸形、子项重复声明全静默。
                for name in known_fill_children:
                    zone_unknown_fill_count += max(
                        0, len(_children(fill_child, name)) - 1)
                smoothing = _first_child(
                    fill_child, "smoothing")
                if smoothing is not None and (
                        len(smoothing) <= 1 or str(
                            smoothing[1]) not in (
                            "none", "chamfer", "fillet")):
                    zone_unknown_fill_count += 1
                elif smoothing is not None:
                    zone_smoothing = str(smoothing[1])
                # island_removal_mode 合法集 0/1/2
                # （Round UD，UC 交叉残留）：UC 报告
                # 合法形态只列 0/2 与实现不一致，现统
                # 一为 0/1/2 全合法不计数。
                island_mode = _first_child(
                    fill_child, "island_removal_mode")
                if island_mode is not None and (
                        len(island_mode) <= 1
                        or isinstance(island_mode[1], bool)
                        or str(island_mode[1])
                        not in ("0", "1", "2")):
                    zone_unknown_fill_count += 1
                elif island_mode is not None:
                    zone_island_removal_mode = int(
                        str(island_mode[1]))
                for name in ("island_area_min", "radius"):
                    rule = _first_child(fill_child, name)
                    if rule is not None and (
                            len(rule) <= 1
                            or _size_mm(rule[1]) is None):
                        zone_unknown_fill_count += 1
                    elif rule is not None:
                        if name == "island_area_min":
                            zone_island_area_min_mm2 = \
                                _size_mm(rule[1])
                        elif zone_smoothing in (
                                "chamfer", "fillet"):
                            # radius 仅 smoothing 合法非
                            # none 时入表披露（Round
                            # UQ，UP 交叉残留）：smoothing
                            # none/未声明/畸形时 radius
                            # 无轮廓语义，此前独立披露
                            # 误导归因；畸形 radius 计数
                            # 口径不变。
                            zone_smoothing_radius_mm = \
                                _size_mm(rule[1])
            # hatch 未应用形态披露（Round UC）：zone
            # 级 (hatch style pitch) 此前整段忽略。
            hatch_children = _children(child, "hatch")
            zone_unknown_hatch_count += max(
                0, len(hatch_children) - 1)
            if hatch_children:
                hatch = hatch_children[0]
                # style/pitch 独立逐项计数（Round UD，
                # UC 交叉残留）：此前 elif 使双畸形只
                # 计一项；pitch 后多余项同逐项计。
                # 入表整声明口径（Round UQ，UP 交叉
                # 残留）：任一字段畸形或多余项时整
                # 声明不入表——此前合法半边单独披露，
                # 与畸形声明整体不可判口径分裂；计数
                # 逐项不变，(hatch style) 无 pitch
                # 合法整声明照常入表。
                hatch_style_ok = len(hatch) > 1 and str(
                    hatch[1]) in ("none", "edge", "full")
                if not hatch_style_ok:
                    zone_unknown_hatch_count += 1
                hatch_pitch_ok = len(hatch) <= 2 or \
                    _size_mm(hatch[2]) is not None
                if not hatch_pitch_ok:
                    zone_unknown_hatch_count += 1
                zone_unknown_hatch_count += max(
                    0, len(hatch) - 3)
                if hatch_style_ok and hatch_pitch_ok \
                        and len(hatch) <= 3:
                    zone_hatch_style = str(hatch[1])
                    if len(hatch) > 2:
                        zone_hatch_pitch_mm = _size_mm(
                            hatch[2])
            connect_child = _first_child(
                child, "connect_pads")
            connect_pads_mode = None
            if connect_child is not None \
                    and len(connect_child) > 1 \
                    and str(connect_child[1]) in (
                        "yes", "no", "thru_hole_only"):
                connect_pads_mode = str(connect_child[1])
            connect_clearance = None
            connect_clearance_declared = False
            zone_unknown_connect_pads_count += max(
                0, len(_children(child, "connect_pads")) - 1)
            if connect_child is not None:
                # 未知 connect_pads 形态披露（Round
                # UB）：模式非 yes/no/thru_hole_only、
                # 未知嵌套项、clearance 缺值/畸形/重复
                # 此前静默回退全局余量。模式本身不改
                # clearance 口径（no 仍是 pad 间隙声明）。
                if len(connect_child) > 1 and not isinstance(
                        connect_child[1], list) and str(
                        connect_child[1]) not in (
                        "yes", "no", "thru_hole_only"):
                    zone_unknown_connect_pads_count += 1
                # 缺模式/额外裸标量计数（Round UD，
                # UB 交叉残留）：(connect_pads) 与
                # (connect_pads (clearance ..)) 模式
                # token 必填、缺失此前静默；
                # (connect_pads yes bogus) 同理。
                if len(connect_child) <= 1 or isinstance(
                        connect_child[1], list):
                    zone_unknown_connect_pads_count += 1
                zone_unknown_connect_pads_count += sum(
                    1 for item in connect_child[2:]
                    if not isinstance(item, list))
                known_connect_children = {
                    "clearance", "thermal_gap",
                    "thermal_bridge_width", "min_thickness"}
                zone_unknown_connect_pads_count += sum(
                    1 for item in connect_child[1:]
                    if isinstance(item, list) and item
                    and str(item[0])
                    not in known_connect_children)
                clearance_rules = _children(
                    connect_child, "clearance")
                zone_unknown_connect_pads_count += max(
                    0, len(clearance_rules) - 1)
                connect_rule = _first_child(
                    connect_child, "clearance")
                if connect_rule is not None:
                    connect_clearance_declared = True
                    if len(connect_rule) > 1:
                        connect_clearance = _size_mm(
                            connect_rule[1])
                    if connect_clearance is None:
                        zone_unknown_connect_pads_count += 1
            # connect_pads thermal 子节点重复/嵌套形
            # 态披露（Round UI）：thermal_gap/thermal_
            # bridge_width/min_thickness 在 connect_
            # pads/fill/zone 直挂三父节点此前只认名字
            # 取首声明合法值——重复声明、缺值/多余
            # 项/嵌套列表/非数值全静默，畸形值使规则
            # 整段消失零披露。现逐声明验形态：connect
            # 父计 zone_unknown_connect_pads_count、
            # fill 父计 zone_unknown_fill_count（重复已
            # 由 UC 段计数，此处只计畸形/多余）、直挂
            # thermal 计 zone_unknown_attr_count（直挂
            # min_thickness 畸形已由 UF meta 段计数，
            # 此处只计重复）。判定仍首声明合法值胜、
            # 冲突计数口径不变。重复 connect/fill 子
            # 节点内的 thermal 同逐项验（重复父节点
            # 本身已计数，畸形值不合并）。
            for _parents, _counter in (
                    (_children(child, "connect_pads"),
                     "connect"),
                    (_children(child, "fill"), "fill"),
                    ([child], "direct")):
                for _parent in _parents:
                    for _name in ("thermal_gap",
                                  "thermal_bridge_width",
                                  "min_thickness"):
                        _rules = _children(_parent, _name)
                        _bad = 0
                        if _counter == "connect":
                            _bad += max(0, len(_rules) - 1)
                        elif _counter == "direct" and \
                                _name != "min_thickness":
                            _bad += max(0, len(_rules) - 1)
                        for _rule in _rules:
                            if _counter == "direct" and \
                                    _name == "min_thickness":
                                continue
                            if len(_rule) <= 1 or \
                                    _size_mm(_rule[1]) is None:
                                _bad += 1
                            _bad += max(0, len(_rule) - 2)
                        if _counter == "connect":
                            zone_unknown_connect_pads_count \
                                += _bad
                        elif _counter == "fill":
                            zone_unknown_fill_count += _bad
                        else:
                            zone_unknown_attr_count += _bad
            # connect clearance 重复声明冲突计数
            # （Round UJ）：重复 connect 父节点/同
            # 父重复 clearance 的合法冲突值此前
            # 只计重复未知数、不计规则冲突，与
            # thermal 多处声明口径不一致。取值仍
            # 首 connect 首声明胜。
            _clearance_values = []
            for _parent in _children(child, "connect_pads"):
                for _rule in _children(_parent, "clearance"):
                    if len(_rule) > 1:
                        _value = _size_mm(_rule[1])
                        if _value is not None:
                            _clearance_values.append(_value)
            if _clearance_values and max(
                    _clearance_values) - min(
                    _clearance_values) > 1e-9:
                zone_rule_conflict_count += 1
            # 直挂 clearance 回退（Round UG）：旧形态
            # zone 直挂 (clearance ..) 此前整段忽略，
            # anti-pad 余量恒按全局口径假降 WARN；
            # connect_pads 未声明时作回退，两处声
            # 明冲突计数、connect 口径优先。connect
            # clearance 已声明但畸形时不回退直挂
            # 值（Round UH，UG 交叉残留）：畸形已
            # 计数披露，余量回全局口径，不以旧形
            # 态值冒充 connect 声明。冲突比较带
            # 1e-9mm 容差，浮点表述差不计冲突。
            if zone_direct_clearance is not None:
                if connect_clearance is None:
                    if not connect_clearance_declared:
                        connect_clearance = \
                            zone_direct_clearance
                elif abs(connect_clearance
                         - zone_direct_clearance) > 1e-9:
                    zone_rule_conflict_count += 1

            def zone_rule_mm(name: str) -> float | None:
                # thermal 规则（Round TT）：规范形态在
                # (fill yes (thermal_gap ..) (thermal_
                # bridge_width ..))，connect_pads/zone
                # 直挂形态同认；畸形不猜、单项跳过。
                # 多处声明冲突计数（Round TU）：同规
                # 则在多父节点声明且值不一致时逐规则
                # 计披露，取值优先级不变。
                nonlocal zone_rule_conflict_count
                # 重复父节点/同父重复声明的冲突值同
                # 计冲突（Round UJ）：此前只取每类父
                # 节点首个、其首声明，重复 fill/
                # connect 内的合法冲突值只计重复父
                # 节点未知数、不计规则冲突，冲突披露
                # 与单父多处声明口径不一致。现全部
                # fill/connect 父节点全部声明入值集，
                # 首声明合法值胜（fill > connect >
                # 直挂）不变。
                values = []
                for parent in (
                        *_children(child, "fill"),
                        *_children(child, "connect_pads"),
                        child):
                    for rule in _children(parent, name):
                        if len(rule) > 1:
                            value = _size_mm(rule[1])
                            if value is not None:
                                values.append(value)
                if values and max(values) \
                        - min(values) > 1e-9:
                    zone_rule_conflict_count += 1
                return values[0] if values else None

            thermal_gap = zone_rule_mm("thermal_gap")
            thermal_bridge = zone_rule_mm(
                "thermal_bridge_width")
            # min_thickness 取值仍 zone 直挂为准，多
            # 处冲突声明同计数披露（Round TU）。
            # 直挂缺席时 fill/connect 声明作回退
            # （Round UJ）：此前合法形态声明在
            # fill/connect 内整段静默忽略、bridge
            # 宽度违规不判零披露；直挂已声明但
            # 畸形时不回退（同 UH connect
            # clearance 口径）。冲突值集含全部父
            # 节点全部声明（同 zone_rule_mm）。
            min_thickness_child = _first_child(
                child, "min_thickness")
            min_thickness = _size_mm(min_thickness_child[1]) \
                if min_thickness_child is not None \
                and len(min_thickness_child) > 1 else None
            _thickness_values = []
            for _parent in (
                    *_children(child, "fill"),
                    *_children(child, "connect_pads"),
                    child):
                for _rule in _children(
                        _parent, "min_thickness"):
                    if len(_rule) > 1:
                        _value = _size_mm(_rule[1])
                        if _value is not None:
                            _thickness_values.append(_value)
            if min_thickness_child is None \
                    and _thickness_values:
                min_thickness = _thickness_values[0]
            if _thickness_values and max(
                    _thickness_values) - min(
                    _thickness_values) > 1e-9:
                zone_rule_conflict_count += 1
            filled = []
            for filled_child in _children(child, "filled_polygon"):
                filled_layer = _first_child(filled_child, "layer")
                ring, bad_points = pts_of(filled_child)
                # filled 未知形态计数（Round UD）：畸
                # 形点、环 <3 点整岛丢弃、缺 layer 回
                # 退 zone 首层、layer/pts 外多余子节
                # 点此前全静默。
                zone_unknown_polygon_count += bad_points
                zone_unknown_polygon_count += sum(
                    1 for item in filled_child[1:]
                    if not isinstance(item, list) or not item
                    or str(item[0]) not in ("layer", "pts"))
                if filled_layer is None \
                        or len(filled_layer) <= 1:
                    zone_unknown_polygon_count += 1
                if len(ring) < 3:
                    zone_unknown_polygon_count += 1
                else:
                    filled.append((
                        str(filled_layer[1])
                        if filled_layer is not None
                        and len(filled_layer) > 1
                        else (layer_names[0] if layer_names else ""),
                        ring))
            priority_children = _children(child, "priority")
            priority = 0
            # 重复/空/多余项逐项计数（Round UH）：
            # 此前重复声明静默首胜、(priority) 空
            # 节点与多余项静默忽略；现每个声明逐
            # 个验形态，判定仍首声明胜（负值/非
            # 整数回退 0，Round TV）。
            malformed_zone_priority_count += max(
                0, len(priority_children) - 1)
            for index, priority_child in enumerate(
                    priority_children):
                if len(priority_child) <= 1:
                    malformed_zone_priority_count += 1
                    continue
                if len(priority_child) > 2:
                    malformed_zone_priority_count += 1
                raw_priority = priority_child[1]
                value = 0
                if isinstance(raw_priority, bool):
                    malformed_zone_priority_count += 1
                elif isinstance(raw_priority, int):
                    value = raw_priority
                elif isinstance(raw_priority, str):
                    try:
                        value = int(raw_priority)
                    except ValueError:
                        malformed_zone_priority_count += 1
                else:
                    malformed_zone_priority_count += 1
                if value < 0:
                    value = 0
                    malformed_zone_priority_count += 1
                if index == 0:
                    priority = value
            # polygon 未知形态计数（Round UD）：重
            # 复 polygon 首胜、pts 外多余子节点、畸
            # 形点、环 <3 点此前全静默，外框整区消
            # 失或形状改写无信号。
            polygon_children = _children(child, "polygon")
            zone_unknown_polygon_count += max(
                0, len(polygon_children) - 1)
            outline_points, outline_bad = pts_of(
                polygon_children[0] if polygon_children
                else None)
            zone_unknown_polygon_count += outline_bad
            if polygon_children:
                zone_unknown_polygon_count += sum(
                    1 for item in polygon_children[0][1:]
                    if not isinstance(item, list) or not item
                    or str(item[0]) != "pts")
                if len(outline_points) < 3:
                    zone_unknown_polygon_count += 1
            zones.append(Zone(
                net=net, net_number=nid,
                layer_names=tuple(layer_names),
                outline=outline_points,
                filled=tuple(filled), keepout=keepout, fill=fill,
                connect_pads_clearance_mm=connect_clearance,
                thermal_gap_mm=thermal_gap,
                thermal_bridge_width_mm=thermal_bridge,
                min_thickness_mm=min_thickness,
                priority=priority,
                hatch_style=zone_hatch_style,
                hatch_pitch_mm=zone_hatch_pitch_mm,
                island_removal_mode=(
                    zone_island_removal_mode),
                island_area_min_mm2=(
                    zone_island_area_min_mm2),
                smoothing=zone_smoothing,
                smoothing_radius_mm=(
                    zone_smoothing_radius_mm),
                filled_areas_thickness=(
                    zone_filled_areas_thickness),
                teardrop_type=zone_teardrop_type,
                name=zone_name, locked=zone_locked,
                uuid=zone_uuid,
                unknown_layer_names=zone_unknown_layers,
                keepout_unknown_restrictions=tuple(
                    keepout_unknown_names),
                unknown_fill_count=(
                    zone_unknown_fill_count
                    - _fill_count_before),
                unknown_connect_pads_count=(
                    zone_unknown_connect_pads_count
                    - _connect_count_before),
                connect_pads_mode=connect_pads_mode,
                unknown_polygon_count=(
                    zone_unknown_polygon_count
                    - _polygon_count_before),
                unknown_keepout_count=(
                    keepout_unknown_restriction_count
                    - _keepout_count_before)))
        elif child[0] == "footprint" and len(child) >= 2:
            # footprint 未知子节点先行计数
            # （Round WQ）：未知附属/裸标量/空
            # 节点与 uuid/locked/tstamp 值槽
            # 畸形逐项计 footprint_unknown_
            # count，绑定口径不变。
            footprint_unknown_count += \
                _footprint_unknown_subnodes(child)
            # 封装名空白归一（Round VK）：名带首尾
            # 空白此前原样入表，check2 封装对账误
            # 报/归因查无；非字符串名静默成空。现
            # 去首尾绑定，空白/非字符串形态计
            # footprint_property_conflict_count。
            if isinstance(child[1], str):
                fprint_name = child[1].strip()
                if child[1] != fprint_name:
                    footprint_property_conflict_count += 1
            else:
                fprint_name = ""
                footprint_property_conflict_count += 1
            # footprint at 声明仲裁（Round WE）：
            # 此前只取首个 (at ...) 节点——重复
            # 节点静默丢弃，畸形首节点阻断后续
            # 合法致原点回退 (0,0) 整封装错位，
            # 畸形角度静默回 0，多余 token/缺
            # 节点/缺分量零信号。现按文档序首
            # 合法坐标胜，逐项计
            # footprint_at_unknown_count：坐标
            # 分量缺失/畸形逐槽计且不绑定不阻
            # 断后续合法，角度畸形计一回 0 坐
            # 标照绑，多余 token 逐个计，重复
            # 节点计一且内部逐项照核，缺节点
            # 计一原点 (0,0) 角度 0 不猜。
            # 重复 at 叠加口径明示（Round WM，
            # WL 交叉残留）：重复节点计一与其
            # 内部畸形分量/畸形角度/多余 token
            # 逐项叠加不合并抵销（pad at 同口
            # 径）；角度槽口径（B1）：_signed_mm
            # 与 _angle_deg 同界（有限、|值|≤
            # 1e9），负角/≥360 不归一照绑（三
            # 角周期等价），超界/畸形计一回 0。
            origin = Point(0.0, 0.0)
            angle = 0.0
            at_bound = False
            at_nodes = _children(child, "at")
            if not at_nodes:
                footprint_at_unknown_count += 1
            for at_node in at_nodes:
                if at_bound:
                    footprint_at_unknown_count += 1
                vals = at_node[1:]
                coords = [
                    _signed_mm(vals[i])
                    if i < len(vals) else None
                    for i in (0, 1)]
                bad = sum(1 for c in coords
                          if c is None)
                footprint_at_unknown_count += bad
                node_angle = 0.0
                if len(vals) > 2:
                    parsed_angle = _signed_mm(vals[2])
                    if parsed_angle is None:
                        footprint_at_unknown_count += 1
                    else:
                        node_angle = parsed_angle
                footprint_at_unknown_count += max(
                    0, len(vals) - 3)
                if not bad and not at_bound:
                    origin = Point(coords[0], coords[1])
                    angle = node_angle
                    at_bound = True
            if not at_bound:
                # 原点捏造分离披露（Round WM B7）。
                footprint_at_missing_count += 1
            # footprint layer 声明仲裁（Round
            # WD）：此前只取首个 (layer ...) 节
            # 点原样 str() 绑定——重复节点静默
            # 丢弃，空首节点阻断后续合法致
            # layer 为空，空白 " B.Cu " 不判镜
            # 像（pad/fp 板框变换错侧）、未知/
            # 非铜层名照绑、数值 token 强转、
            # 多余 token 静默、缺节点零信号。
            # 现按文档序首合法铜层名胜（标准
            # F.Cu/B.Cu/InN.Cu 形态，板层表未
            # 列不阻断侧别判定；畸形/未知/非
            # 铜不绑定不阻断后续合法），重复
            # 节点计一且内部逐项照核，空/缺
            # 值/非字符串/纯数值/未知/非铜逐
            # 项计 footprint_layer_unknown_
            # count，层名空白去空白绑定并计
            # 数，多余 token 逐个计，缺节点
            # 计一 layer 为空不猜侧。
            footprint_layer = ""
            layer_nodes = _children(child, "layer")
            if not layer_nodes:
                footprint_layer_unknown_count += 1
            for layer_node in layer_nodes:
                duplicate_layer = bool(footprint_layer)
                if duplicate_layer:
                    footprint_layer_unknown_count += 1
                vals = layer_node[1:]
                candidate = None
                if not vals or not isinstance(
                        vals[0], str) \
                        or not vals[0].strip() \
                        or _signed_mm(vals[0]) is not None:
                    footprint_layer_unknown_count += 1
                else:
                    name = vals[0].strip()
                    copper_name = name in (
                        "F.Cu", "B.Cu") or (
                        name.startswith("In")
                        and name.endswith(".Cu")
                        and name[2:-3].isdigit())
                    if not copper_name:
                        footprint_layer_unknown_count += 1
                    else:
                        candidate = name
                        if name != vals[0]:
                            footprint_layer_unknown_count \
                                += 1
                footprint_layer_unknown_count += max(
                    0, len(vals) - 1)
                if candidate is not None \
                        and not duplicate_layer:
                    footprint_layer = candidate
            footprint_mirrored = \
                footprint_layer == "B.Cu"
            # footprint 内 Edge.Cuts 板框（Round
            # VT）：fp_line/fp_arc（及同族 fp_rect/
            # fp_circle/fp_poly）板框段此前整段忽
            # 略——板框只写在 footprint 内时铜边距
            # 判定无段可判、只计 unknown 假绿。现
            # 按 footprint 原点/角度/镜像变换绑定
            # 入 board_edge_segments（镜像口径同
            # pad transform：y 取反后旋转）；只认
            # layer Edge.Cuts，fp_curve 不猜计
            # unknown，畸形点逐项计、整图元不猜，
            # 重复 layer 逐个计，同顶层 gr_* 口径。
            def _fp_edge_point(point):
                x, y = point.x, point.y
                if footprint_mirrored:
                    y = -y
                if abs(angle) > 1e-12:
                    rad = math.radians(angle)
                    cos_r, sin_r = math.cos(rad), \
                        math.sin(rad)
                    x, y = (x * cos_r - y * sin_r,
                            x * sin_r + y * cos_r)
                return Point(origin.x + x, origin.y + y)

            # fp_text Edge.Cuts 标注（Round VU，
            # WH 扩 fp_text_box）：同顶层 gr_text
            # 口径逐条计 board_edge_text_count
            # 披露，不入段表；reference/value
            # 绑定照常。fp_text_box 此前整段静
            # 默（条数/未知均零信号）。
            for item in child[1:]:
                if isinstance(item, list) and item \
                        and str(item[0]) in (
                            "fp_text", "fp_text_box") \
                        and _edge_annotation_on_edge_cuts(
                            item):
                    board_edge_text_count += 1
                    # 未知子节点披露（Round WA/WH），
                    # 同顶层 gr_text 口径。
                    board_edge_unknown_count += \
                        _edge_annotation_unknown_subnodes(
                            item, str(item[0]))
            for item in child[1:]:
                if not isinstance(item, list) or not item \
                        or str(item[0]) not in (
                            "fp_line", "fp_arc", "fp_rect",
                            "fp_circle", "fp_poly",
                            "fp_curve"):
                    continue
                # 重复 layer 先筛 Edge.Cuts 再计数
                # 绑定（Round VT，VS 交叉残留），同
                # 顶层 gr_* 口径。
                layer_children = _children(item, "layer")
                if not any(
                        len(sub) > 1 and str(sub[1])
                        == "Edge.Cuts"
                        for sub in layer_children):
                    continue
                board_edge_unknown_count += max(
                    0, len(layer_children) - 1)
                # stroke width 非零披露（Round
                # VX），同顶层 gr_* 口径逐图元计。
                _stroke_w, _stroke_bad = \
                    _edge_stroke_width(item)
                board_edge_unknown_count += _stroke_bad
                if _stroke_w:
                    board_edge_nonzero_stroke_count += 1
                # fill 非 none 披露（Round VY），
                # 同顶层 gr_* 口径逐图元计。
                _fill_v, _fill_bad = _edge_fill(item)
                board_edge_unknown_count += _fill_bad
                if _fill_v is not None \
                        and _fill_v != "none":
                    board_edge_non_none_fill_count += 1
                # 未知子节点披露（Round VZ），
                # 同顶层 gr_* 口径。
                board_edge_unknown_count += \
                    _edge_unknown_subnodes(
                        item, str(item[0]))
                # 图形 stroke/fill 必备性
                # （Round WV/WW），同顶层口径。
                board_edge_unknown_count += \
                    _edge_stroke_fill_necessity(
                        item, str(item[0]))
                kind = str(item[0])
                if kind == "fp_curve":
                    board_edge_unknown_count += 1
                    continue
                if kind == "fp_poly":
                    pts_child = _first_child(item, "pts")
                    points = []
                    sampled_flags = []
                    bad = 0
                    for sub in (pts_child[1:]
                                if pts_child else []):
                        # pts 内 arc 采样入段（Round
                        # VT，VS 交叉残留），同 gr_poly
                        # 口径，采样点逐个变换。
                        if isinstance(sub, list) and sub \
                                and sub[0] == "arc":
                            coords = [
                                _coord(_first_child(
                                    sub, name))
                                for name in
                                ("start", "mid", "end")]
                            if any(point is None
                                   for point in coords):
                                bad += sum(
                                    1 for point in coords
                                    if point is None)
                                continue
                            samples = [
                                _fp_edge_point(point)
                                for point in
                                _arc_sample_points(
                                    *coords)]
                            if points and samples and \
                                    points[-1] == samples[0]:
                                samples = samples[1:]
                            points.extend(samples)
                            sampled_flags.extend(
                                [True] * len(samples))
                            continue
                        point = _coord(sub) if isinstance(
                            sub, list) and sub and \
                            sub[0] == "xy" else None
                        if point is None:
                            bad += 1
                        else:
                            points.append(
                                _fp_edge_point(point))
                            sampled_flags.append(False)
                    board_edge_unknown_count += bad
                    if len(points) < 3:
                        board_edge_unknown_count += 1
                        continue
                    # 零长段区分同 gr_poly（Round VU）。
                    for _i in range(len(points)):
                        _j = (_i + 1) % len(points)
                        if points[_i] == points[_j] and (
                                sampled_flags[_i]
                                or sampled_flags[_j]):
                            continue
                        board_edge_segments.append(
                            (points[_i], points[_j]))
                    continue
                named = {
                    "fp_line": ("start", "end"),
                    "fp_rect": ("start", "end"),
                    "fp_arc": ("start", "mid", "end"),
                    "fp_circle": ("center", "end"),
                }[kind]
                coords = [_coord(_first_child(item, name))
                          for name in named]
                if any(point is None for point in coords):
                    board_edge_unknown_count += sum(
                        1 for point in coords
                        if point is None)
                    continue
                if kind == "fp_rect":
                    # 本地对角四角先构造再逐点变换，
                    # 旋转/镜像下不按变换后坐标重组
                    # 轴对齐矩形（会改写板框形状）。
                    (x1, y1), (x2, y2) = (
                        (coords[0].x, coords[0].y),
                        (coords[1].x, coords[1].y))
                    if x1 == x2 or y1 == y2:
                        board_edge_unknown_count += 1
                        continue
                    corners = [
                        _fp_edge_point(point) for point in (
                            Point(x1, y1), Point(x2, y1),
                            Point(x2, y2), Point(x1, y2))]
                    board_edge_segments.extend(zip(
                        corners,
                        corners[1:] + corners[:1]))
                    continue
                coords = [_fp_edge_point(point)
                          for point in coords]
                if kind == "fp_line":
                    board_edge_segments.append(
                        (coords[0], coords[1]))
                elif kind == "fp_arc":
                    samples = _arc_sample_points(*coords)
                    board_edge_segments.extend(
                        _edge_sampled_segments(samples))
                else:  # fp_circle
                    center, rim = coords
                    radius = math.hypot(
                        rim.x - center.x, rim.y - center.y)
                    if radius <= 0:
                        board_edge_unknown_count += 1
                        continue
                    radius_mil = radius * MIL_PER_MM
                    steps = 16
                    if radius_mil > 0.02:
                        seg_rad = 2.0 * math.acos(max(
                            -1.0, 1.0 - 0.02 / radius_mil))
                        if seg_rad > 0.0:
                            steps = max(steps, int(
                                math.ceil(
                                    2.0 * math.pi
                                    / seg_rad)))
                    steps = min(steps, 8192)
                    base = math.atan2(
                        rim.y - center.y,
                        rim.x - center.x)
                    samples = [Point(
                        center.x + radius * math.cos(
                            base + 2.0 * math.pi * i
                            / steps),
                        center.y + radius * math.sin(
                            base + 2.0 * math.pi * i
                            / steps))
                        for i in range(steps + 1)]
                    board_edge_segments.extend(
                        _edge_sampled_segments(samples))
            # 位号（Round UT）：fp_text reference 与
            # property "Reference" 两形态首个非空
            # 字符串胜，缺失/畸形为 None 不猜。
            reference = None
            value = None
            fp_props: dict[str, str] = {}
            for item in child[1:]:
                if not isinstance(item, list) or not item:
                    continue
                if str(item[0]) in ("property", "fp_text") \
                        and (len(item) < 3
                             or not isinstance(item[1], str)
                             or not isinstance(item[2], str)):
                    # PCB property 非标量值计数（Round
                    # VL，VK 交叉残留）：值缺失/列表
                    # 形态、名非标量此前整条静默跳
                    # 过，型号/封装仲裁依据消失零信
                    # 号。计 footprint_property_
                    # conflict_count 不猜值；fp_text
                    # 非 reference/value 形态同计
                    # （值槽畸形同口径）。空串值是
                    # 未填常见形态不计（下方跳过）。
                    footprint_property_conflict_count += 1
                    continue
                if len(item) < 3:
                    continue
                if str(item[0]) == "property":
                    # property 额外标量 token 逐个计
                    # （Round VL）：合法附属为列表节
                    # 点（at/effects/hide 等），裸标
                    # 量此前静默忽略。
                    footprint_property_conflict_count += sum(
                        1 for extra in item[3:]
                        if not isinstance(extra, list))
                if not (isinstance(item[2], str)
                        and item[2].strip()):
                    continue
                # value 同口径首个非空胜（Round UU，
                # 供 check2 型号对账）；reference 与
                # value 各取首个，互不阻断。
                if (str(item[0]) == "fp_text"
                        and str(item[1]) == "reference") or (
                        str(item[0]) == "property"
                        and str(item[1]) == "Reference"):
                    declared = item[2].strip()
                    if reference is None:
                        reference = declared
                    elif declared != reference:
                        # 双形态冲突计数（Round UU）：
                        # 首声明胜，后续异值逐条计数。
                        footprint_reference_conflict_count += 1
                elif (str(item[0]) == "fp_text"
                        and str(item[1]) == "value") or (
                        str(item[0]) == "property"
                        and str(item[1]) == "Value"):
                    # Value 冲突计数（Round VK）：双
                    # 形态/重复异值此前首个静默胜，
                    # check2 型号仲裁依据无从归因；
                    # 同位号冲突口径逐异值计数。
                    declared = item[2].strip()
                    if value is None:
                        value = declared
                    elif declared != value:
                        footprint_property_conflict_count += 1
                elif (str(item[0]) == "property"
                        and str(item[1]) in (
                            "Footprint", "Datasheet")):
                    # Footprint/Datasheet property 重
                    # 复异值计数（Round VK）：此前整
                    # 段忽略，重复声明冲突零信号。
                    declared = item[2].strip()
                    prop_name = str(item[1])
                    if prop_name not in fp_props:
                        fp_props[prop_name] = declared
                    elif declared != fp_props[prop_name]:
                        footprint_property_conflict_count += 1
            # 装配属性 attr（Round VQ）：(attr smd
            # through_hole dnp exclude_from_bom
            # exclude_from_pos_files
            # allow_missing_courtyard
            # allow_soldermask_bridges) 此前整段忽
            # 略。合法 token 绑定 dnp/排除标志供
            # check4 BOM/PnP 对账；未知 token、列
            # 表项、重复 token/attr 节点逐项计
            # footprint_unknown_attr_count。
            attr_flags = {
                "dnp": False,
                "exclude_from_bom": False,
                "exclude_from_pos_files": False,
                # 容忍声明绑定（Round VS）：此前两
                # token 只认不绑、scan 不可见。
                "allow_soldermask_bridges": False,
                "allow_missing_courtyard": False}
            # board_only 为官方 attr token
            # （Round XC 官方文档核对）：此前
            # 不在已知集、合法声明反计未知一。
            # 现入已知集只认不绑（无原理图参
            # 照声明不入几何判定，重复照计）。
            known_attr_tokens = {
                "smd", "through_hole", "board_only",
                *attr_flags}
            seen_attr_tokens: set[str] = set()
            attr_children = _children(child, "attr")
            footprint_unknown_attr_count += max(
                0, len(attr_children) - 1)
            for attr_index, attr_child in enumerate(
                    attr_children):
                if len(attr_child) <= 1:
                    # 空 attr 节点披露（Round XC）：
                    # 此前空 (attr) 无 token 可核、
                    # 与合法声明同零计数静默（KiCad
                    # 写出 attr 恒带至少一 token，
                    # 无属性时整节点省略）。现逐空
                    # 节点计一入同账，重复空节点
                    # 另计重复一不合并；绑定不变。
                    # 空节点无 token 可核，显式
                    # continue 跳过 token 循环
                    # （Round XD，XC 交叉残留）。
                    footprint_unknown_attr_count += 1
                    continue
                for token in attr_child[1:]:
                    if attr_index > 0 and isinstance(
                            token, str) and token in \
                            seen_attr_tokens:
                        # 重复 attr 节点去叠加（Round
                        # VR，VQ 交叉残留）：重复节点
                        # 本身已计一，其内已见合法
                        # token 此前再逐个计重复，同
                        # 一冗余双计。现重复节点内已
                        # 见 token 不再计数（新 token
                        # 照常绑定、未知 token 照计）；
                        # 首节点内重复 token 照常计。
                        continue
                    if not isinstance(token, str) \
                            or token not in \
                            known_attr_tokens \
                            or token in seen_attr_tokens:
                        footprint_unknown_attr_count += 1
                        continue
                    seen_attr_tokens.add(token)
                    if token in attr_flags:
                        attr_flags[token] = True
            # 安装类型绑定（Round VR）：smd 与
            # through_hole 双 token 冲突此前零信号
            # （两 token 皆合法、seen 集不重），现
            # 计 unknown 且 mount_type 不猜为
            # None；单 token 绑定供 pad type 对账。
            # 双 attr 节点双 mount token 计数口径
            # 明示（Round VS，VR 交叉残留）：
            # (attr smd)(attr through_hole) 重复节
            # 点计一 + mount 冲突计一共二，单节点
            # 双 token 只计冲突一；两形态
            # mount_type 皆 None 不猜。
            mount_tokens = seen_attr_tokens & {
                "smd", "through_hole"}
            if len(mount_tokens) > 1:
                footprint_unknown_attr_count += 1
                mount_type = None
            elif mount_tokens:
                mount_type = next(iter(mount_tokens))
            else:
                mount_type = None
            # pad type 声明集预扫（Round VR）：对账
            # 按声明焊盘计（含几何畸形被丢弃者，
            # 声明一致性与几何可用性分开）；未知
            # 类型逐焊盘计 unknown，几何口径不变。
            declared_pad_types = []
            for pad_child in _children(child, "pad"):
                if len(pad_child) < 3:
                    continue
                declared_type = str(pad_child[2])
                declared_pad_types.append(declared_type)
                if declared_type not in (
                        "smd", "thru_hole", "connect",
                        "np_thru_hole"):
                    footprint_unknown_pad_type_count += 1
            if mount_type == "smd" and \
                    "thru_hole" in declared_pad_types:
                footprint_mount_type_mismatch_count += 1
            elif mount_type == "through_hole" and \
                    "thru_hole" not in declared_pad_types \
                    and any(t in ("smd", "connect")
                            for t in declared_pad_types):
                footprint_mount_type_mismatch_count += 1
            # footprint 级余量默认声明绑定
            # （Round VX）：同逐焊盘口径带符号
            # 解析、畸形/重复/多余 token 逐项计
            # footprint_margin_unknown_count 首
            # 合法胜（合法重复含同值亦计，冗余
            # 声明披露口径同逐焊盘）；逐焊盘覆
            # 盖仲裁在 pad 绑定处（焊盘声明在
            # 场胜、缺失继承）。
            footprint_margins: dict[
                str, float | None] = {}
            for margin_name in (
                    "solder_mask_margin",
                    "solder_paste_margin",
                    "solder_paste_margin_ratio"):
                margin_value = None
                for margin_child in _children(
                        child, margin_name):
                    # 重复内部照核 + 多余逐项
                    # （Round WU）：此前已绑定后
                    # 重复只计一、内部畸形/多余
                    # 整段跳过，len!=2 整项只计
                    # 一（多余 token 不逐个）。
                    # 现重复计一且内部照核：缺
                    # 槽/畸形首槽计一、多余逐个
                    # 计；绑定仍只认单合法槽首
                    # 合法胜（多余在场不绑定，
                    # VX 口径不变）。
                    if margin_value is not None:
                        footprint_margin_unknown_count += 1
                    margin_vals = margin_child[1:]
                    parsed_margin = _signed_mm(
                        margin_vals[0]) \
                        if margin_vals else None
                    if parsed_margin is None:
                        footprint_margin_unknown_count += 1
                    footprint_margin_unknown_count += \
                        max(0, len(margin_vals) - 1)
                    if margin_value is None \
                            and len(margin_vals) == 1 \
                            and parsed_margin is not None:
                        margin_value = parsed_margin
                footprint_margins[margin_name] = \
                    margin_value
            if footprint_margins[
                    "solder_mask_margin"] is not None:
                footprint_solder_mask_margin_count += 1
            if footprint_margins[
                    "solder_paste_margin"] is not None:
                footprint_solder_paste_margin_count += 1
            if footprint_margins[
                    "solder_paste_margin_ratio"] \
                    is not None:
                footprint_solder_paste_margin_ratio_count += 1
            # footprint 级 clearance 默认绑定
            # （Round VY）：同余量口径非负解析
            # （零合法、负值畸形）、畸形/重复/
            # 多余 token 逐项计
            # footprint_clearance_unknown_count
            # 首合法胜（合法重复含同值亦计）；
            # 逐焊盘覆盖仲裁在 pad 绑定处（焊
            # 盘声明在场胜、缺失继承默认入判
            # 定阈值）。
            footprint_clearance = None
            for clearance_child in _children(
                    child, "clearance"):
                # 重复内部照核 + 多余逐项
                # （Round WU，同余量口径）：
                # 此前已绑定后重复只计一、内
                # 部畸形/多余跳过，len!=2 整
                # 项只计一。现重复计一且内部
                # 照核，绑定只认单合法槽首合
                # 法胜（多余在场不绑定）。首畸
                # 形不占重复位口径明示（Round
                # WV，WU 交叉残留）：重复计数
                # 以已绑定合法值为准，首声明
                # 畸形/多余未绑定时后续合法声
                # 明只绑不计重复（余量同口
                # 径），合法绑定后重复才计一。
                if footprint_clearance is not None:
                    footprint_clearance_unknown_count += 1
                clearance_vals = clearance_child[1:]
                parsed_clearance = _size_mm(
                    clearance_vals[0]) \
                    if clearance_vals else None
                if parsed_clearance is None:
                    footprint_clearance_unknown_count += 1
                footprint_clearance_unknown_count += \
                    max(0, len(clearance_vals) - 1)
                if footprint_clearance is None \
                        and len(clearance_vals) == 1 \
                        and parsed_clearance is not None:
                    footprint_clearance = \
                        parsed_clearance
            if footprint_clearance is not None:
                footprint_clearance_count += 1
            # model 绑定口径（ABU 网页残
            # 差裁决：首合法胜，同 layers/
            # clearance 仲裁）：文档序首个
            # 带字符串槽的 model 节点绑定
            # 原样值（空串照绑、数值 token
            # 解析为字符串照绑），缺槽/列表
            # 槽畸形节点不阻断后续合法节
            # 点；无合法节点绑 None。未知
            # 账在 _footprint_unknown 逐节
            # 点判，与绑定互不替代。
            _model_nodes = _children(child, "model")
            _model_path = next(
                (node[1] for node in _model_nodes
                 if len(node) > 1
                 and isinstance(node[1], str)),
                None)
            footprints.append(FootprintPlacement(
                reference=reference, name=fprint_name,
                at=origin, angle=angle,
                mirrored=footprint_mirrored,
                layer=footprint_layer,
                value=value,
                dnp=attr_flags["dnp"],
                exclude_from_bom=(
                    attr_flags["exclude_from_bom"]),
                exclude_from_pos_files=(
                    attr_flags["exclude_from_pos_files"]),
                mount_type=mount_type,
                allow_soldermask_bridges=attr_flags[
                    "allow_soldermask_bridges"],
                allow_missing_courtyard=attr_flags[
                    "allow_missing_courtyard"],
                solder_mask_margin_mm=footprint_margins[
                    "solder_mask_margin"],
                solder_paste_margin_mm=footprint_margins[
                    "solder_paste_margin"],
                solder_paste_margin_ratio=(
                    footprint_margins[
                        "solder_paste_margin_ratio"]),
                clearance_mm=footprint_clearance,
                model=_model_path))
            for pad_child in _children(child, "pad"):
                # pad 未知子节点先行（Round WP）：
                # 未知附属/裸标量/空节点与 uuid/
                # locked/tstamp 值槽畸形逐项计
                # pad_unknown_count，整焊盘丢弃
                # （at/size 畸形）时仍有信号。
                pad_unknown_count += \
                    _pad_unknown_subnodes(pad_child)
                # pad shape 缺失与 malformed 账
                # 分工（Round WT，WS 交叉残
                # 留）：头槽不足四（shape 缺失，
                # 如 (pad "1" smd)/(pad "2")）整
                # 焊盘丢弃计 malformed_footprint_
                # pad 一，不入 pad_unknown；shape
                # 槽在场但畸形（未知标量 WS/列表
                # 占位 WR）计 pad_unknown 一，焊
                # 盘按无铜/照绑口径继续，不入
                # malformed 账。两账不双计。
                if len(pad_child) < 4:
                    malformed_footprint_pad_count += 1
                    continue
                pad_id = str(pad_child[1])
                pad_type = str(pad_child[2]) if len(pad_child) > 2 else ""
                shape = str(pad_child[3]).lower() if len(pad_child) > 3 else ""
                # pad layers 声明仲裁（Round WC）：
                # 此前只取首个 (layers ...) 节点、
                # token 原样 str() 入表——重复节点
                # 静默丢弃，空节点阻断后续合法致
                # 整焊盘铜消失，未知层/非铜-only/
                # 空白层名/列表或数值 token 全静
                # 默丢铜（smd）或回退全铜
                # （thru_hole）零信号。现按文档序
                # 首合法节点胜（节点含至少一铜层
                # 名或 *.Cu；畸形/无铜节点不阻断
                # 后续合法），重复节点/空节点/未
                # 知层名/重复层名/畸形 token 逐项
                # 计 pad_layers_unknown_count；已
                # 知非铜层（F.Paste/F.Mask/*.Mask
                # 等标准名，含未入板层表的标准名
                # 如 sht40 的 F.Paste）为 pad 合法
                # 声明不计数、原样保留层名表，层
                # 名首尾空白去空白绑定并计数，
                # *.Cu 与具名铜层并存时具名铜层
                # 逐个计冗余（非铜层保留）；无铜
                # 层声明计一，声明铜层全不在板层
                # 表计一，缺节点 thru_hole 旧式不
                # 计数、非 thru_hole 缺节点计一。
                # 仲裁先于 at/size 畸形跳过，整焊
                # 盘丢弃时层声明偏差仍有信号（同
                # WB via 口径）。
                layer_names: tuple[str, ...] = ()
                layers_nodes = _children(
                    pad_child, "layers")
                if not layers_nodes and not \
                        pad_type.startswith("thru_hole"):
                    pad_layers_unknown_count += 1
                for layers_item in layers_nodes:
                    # 重复节点内部逐项计数同 via
                    # 口径（Round WC，WB 交叉残
                    # 留）：重复计一、内部畸形另
                    # 行逐项计，绑定不变。
                    duplicate_layers = bool(layer_names)
                    if duplicate_layers:
                        pad_layers_unknown_count += 1
                    if len(layers_item) <= 1:
                        if not duplicate_layers:
                            pad_layers_unknown_count += 1
                        continue
                    names: list[str] = []
                    has_copper = False
                    for token in layers_item[1:]:
                        if not isinstance(token, str) \
                                or not token.strip():
                            pad_layers_unknown_count += 1
                            continue
                        name = token.strip()
                        layer = name_to_layer.get(name)
                        copper_name = name == "*.Cu" or (
                            layer is not None
                            and layer.is_copper) or (
                            name.endswith(".Cu") and (
                                name[:-3] in ("F", "B")
                                or (name[:-3].startswith(
                                        "In")
                                    and name[:-3][2:]
                                    .isdigit())))
                        standard_name = copper_name or (
                            layer is not None) or name in (
                            "Edge.Cuts", "Margin",
                            "*.Adhes", "*.Paste",
                            "*.SilkS", "*.Mask",
                            "*.CrtYd", "*.Fab",
                            "Dwgs.User", "Cmts.User",
                            "Eco1.User", "Eco2.User") or (
                            len(name) > 2
                            and name[1] == "."
                            and name[0] in "FB"
                            and name[2:] in (
                                "Adhes", "Paste",
                                "SilkS", "Mask",
                                "CrtYd", "Fab")) or (
                            name.startswith("User.")
                            and name[5:].isdigit())
                        if not standard_name:
                            pad_layers_unknown_count += 1
                            continue
                        if name in names:
                            pad_layers_unknown_count += 1
                            continue
                        if name != token:
                            pad_layers_unknown_count += 1
                        names.append(name)
                        if copper_name:
                            has_copper = True
                    if "*.Cu" in names:
                        redundant = [
                            n for n in names
                            if n != "*.Cu" and (
                                n.endswith(".Cu"))]
                        if redundant:
                            pad_layers_unknown_count += \
                                len(redundant)
                            names = [
                                n for n in names
                                if n not in redundant]
                    if has_copper and not duplicate_layers:
                        layer_names = tuple(names)
                    elif names and not has_copper \
                            and not duplicate_layers:
                        pad_layers_unknown_count += 1
                layer_ids = copper_ids_for_layer_names(
                    layer_names)
                if layer_names and not layer_ids:
                    pad_layers_unknown_count += 1
                if not layer_ids and pad_type.startswith(
                        "thru_hole"):
                    # Older footprints may omit (layers); plated TH pads are
                    # copper on every layer by definition.
                    layer_ids = all_copper_ids
                # pad net 仲裁前移（Round WM，
                # Discovery Qwen3.8-Flash 席 B4）：
                # 此前 net 仲裁在 at/size 丢弃
                # continue 之后，被丢弃焊盘的 net
                # 畸形不可见。现前移至 at 仲裁之
                # 前，丢弃焊盘 net 偏差照计。
                # pad net 声明仲裁（Round WH）：此
                # 前只取首个 (net ...) 节点——重复
                # 静默丢弃，畸形首节点阻断后续合
                # 法致网名成 None（无网铜假绿），
                # 小数/负 id 经 float 截断静默改
                # 写网归属，未知 id 绑幻影网/无名
                # 成 None 全零信号。现按文档序首
                # 合法 id 胜，逐项计
                # pad_net_unknown_count：畸形 id
                # 计一不绑定不阻断后续合法（多余
                # token 逐个同计），重复节点计一
                # 且内部照核（未知 id 另计一，多
                # 余/冲突/空白经 _net_name 计
                # netclass unknown 同账），未知 id
                # 计一内联名照绑保守入判定；缺节
                # 点为未连接合法形态不计数。
                nid = None
                net = None
                net_bound = False
                for net_node in _children(
                        pad_child, "net"):
                    cand = _strict_net_id(net_node)
                    if cand is None:
                        pad_net_unknown_count += 1 + max(
                            0, len(net_node) - 3)
                        continue
                    if net_bound:
                        pad_net_unknown_count += 1
                        if cand not in nets:
                            pad_net_unknown_count += 1
                        _net_name(
                            net_node, nets,
                            inline_blank_by_net)
                        continue
                    net_bound = True
                    nid = cand
                    if cand not in nets:
                        pad_net_unknown_count += 1
                    net = _net_name(
                        net_node, nets,
                        inline_blank_by_net)
                # pad at 声明仲裁（Round WF）：此前
                # 只取首个 (at ...) 节点——重复节
                # 点静默丢弃，畸形首节点阻断后续
                # 合法致整焊盘铜消失，畸形角度静
                # 默回 0，多余 token/缺节点/缺分
                # 量零信号。现按文档序首合法坐标
                # 胜，逐项计 pad_at_unknown_count：
                # 坐标分量缺失/畸形/超界逐槽计且
                # 不绑定不阻断后续合法，角度畸形
                # 计一回 0 坐标照绑，多余 token
                # 逐个计，重复节点计一且内部逐项
                # 照核，缺节点计一；无合法坐标时
                # 整焊盘仍按 malformed 丢弃不猜
                # 位置（同 VK 口径）。
                pos = None
                pad_angle = 0.0
                at_nodes = _children(pad_child, "at")
                if not at_nodes:
                    pad_at_unknown_count += 1
                for at_node in at_nodes:
                    if pos is not None:
                        pad_at_unknown_count += 1
                    vals = at_node[1:]
                    coords = [
                        _signed_mm(vals[i])
                        if i < len(vals) else None
                        for i in (0, 1)]
                    bad = sum(1 for c in coords
                              if c is None)
                    pad_at_unknown_count += bad
                    node_angle = 0.0
                    if len(vals) > 2:
                        parsed_angle = _signed_mm(vals[2])
                        if parsed_angle is None:
                            pad_at_unknown_count += 1
                        else:
                            node_angle = parsed_angle
                    pad_at_unknown_count += max(
                        0, len(vals) - 3)
                    if not bad and pos is None:
                        pos = Point(coords[0], coords[1])
                        pad_angle = node_angle
                # at/size 双畸形双计（Round WM，
                # Discovery 书生-A1.5 席残留）：此前
                # at 无合法坐标即 continue，size
                # 畸形不再计——同一焊盘两处声明偏
                # 差只披露一处。现 at 丢弃判定推迟
                # 到 size 仲裁之后，两账逐项双计，
                # malformed 丢弃仍逐焊盘计一。
                # pad size 声明仲裁（Round WG）：
                # 此前只取首个 (size ...) 节点——
                # 重复节点静默丢弃，畸形首节点阻
                # 断后续合法致整焊盘铜消失，多余
                # token/缺节点/缺分量/负值零信
                # 号。现按文档序首合法双分量胜，
                # 逐项计 pad_size_unknown_count：
                # 分量缺失/畸形/负值/超界逐槽计
                # 且不绑定不阻断后续合法，多余
                # token 逐个计，重复节点计一且内
                # 部逐项照核，缺节点计一；无合法
                # 尺寸时整焊盘仍按 malformed 丢
                # 弃不猜尺寸（同 WF at 口径，零尺
                # 寸同 _size_mm 非负口径合法）。
                width = None
                height = None
                size_nodes = _children(pad_child, "size")
                if not size_nodes:
                    pad_size_unknown_count += 1
                for size_child in size_nodes:
                    if width is not None:
                        pad_size_unknown_count += 1
                    vals = size_child[1:]
                    dims = [
                        _size_mm(vals[i])
                        if i < len(vals) else None
                        for i in (0, 1)]
                    bad = sum(1 for d in dims
                              if d is None)
                    pad_size_unknown_count += bad
                    pad_size_unknown_count += max(
                        0, len(vals) - 2)
                    if not bad and width is None:
                        width, height = dims
                # 逐焊盘 clearance 覆盖仲裁
                # （Round VY）：此前只取首声明、
                # 畸形首声明阻断后续合法、重复/
                # 多余 token 静默，footprint 级
                # 默认整段忽略。现逐项计
                # pad_clearance_unknown_count 首
                # 合法胜；焊盘声明（含零）在场
                # 胜，缺失/畸形无合法声明时继
                # 承 footprint 默认，有效值入
                # Pad 照常入判定阈值。
                # pad clearance/margins/rratio/
                # rect_delta 仲裁前移（Round XA）：
                # 此前四仲裁在 at/size 丢弃之后
                # （rratio/rect_delta/margins 更
                # 在无铜丢弃之后），被丢弃焊盘
                # 四账偏差整段静默；已绑定后重
                # 复只计一、内部畸形/多余整段
                # 跳过，多余 token 整项只计一
                # （footprint 级 margins WU 已逐
                # 项、pad 级未扩）。现四仲裁前移
                # 至丢弃判定之前（同 net/layers
                # 口径），重复计一且内部照核、
                # 多余逐个计；绑定仍只认单合法
                # 槽首合法胜，有效值计数仍只计
                # 入模焊盘（clearance 计 at/size
                # 存活者、margins 计有铜存活者，
                # 口径不变）。存活口径差异明示
                # （Round XB，XA 交叉残留）：
                # clearance 有效值计数只要求
                # pos/width/height 在场（无铜
                # 层焊盘仍计，阈值声明本身有
                # 效），margins 有效值计数要求
                # _pad_survives（含 layer_ids
                # 非空，无铜焊盘不计）；两账
                # unknown 均含丢弃焊盘。
                pad_clearance = None
                for clearance_child in _children(
                        pad_child, "clearance"):
                    if pad_clearance is not None:
                        pad_clearance_unknown_count += 1
                    clearance_vals = clearance_child[1:]
                    parsed_clearance = _size_mm(
                        clearance_vals[0]) \
                        if clearance_vals else None
                    if parsed_clearance is None:
                        pad_clearance_unknown_count += 1
                    pad_clearance_unknown_count += max(
                        0, len(clearance_vals) - 1)
                    if pad_clearance is None and len(
                            clearance_vals) == 1 and \
                            parsed_clearance is not None:
                        pad_clearance = parsed_clearance
                if pad_clearance is None:
                    pad_clearance = footprint_clearance
                if pad_clearance is not None and \
                        pos is not None and \
                        width is not None and \
                        height is not None:
                    pad_clearance_count += 1
                # roundrect_rratio 仲裁（Round
                # VX）：超 [0, 0.5]/畸形/多余
                # token 此前整焊盘铜静默消失或静
                # 默回退，重复静默首胜。现逐项计
                # pad_roundrect_ratio_unknown_count
                # 首合法胜，无合法声明为 None 回退
                # 默认 0.25 照常产铜。
                roundrect_ratio = None
                for ratio_child in _children(
                        pad_child, "roundrect_rratio"):
                    if roundrect_ratio is not None:
                        pad_roundrect_ratio_unknown_count += 1
                    ratio_vals = ratio_child[1:]
                    parsed_ratio = _signed_mm(
                        ratio_vals[0]) \
                        if ratio_vals else None
                    if parsed_ratio is None or not (
                            0 <= parsed_ratio <= 0.5):
                        pad_roundrect_ratio_unknown_count += 1
                    pad_roundrect_ratio_unknown_count += \
                        max(0, len(ratio_vals) - 1)
                    if roundrect_ratio is None and len(
                            ratio_vals) == 1 and \
                            parsed_ratio is not None and \
                            0 <= parsed_ratio <= 0.5:
                        roundrect_ratio = parsed_ratio
                # trapezoid rect_delta 仲裁（Round
                # VY）：此前只取首声明，缺分量/非
                # 数/多余 token/重复静默回退矩形
                # 或首胜（外扩舌形铜消失/幻影角
                # 铜零信号），|dx| 超宽或 |dy| 超
                # 高四边形自交亦静默。现逐项计
                # pad_rect_delta_unknown_count 首
                # 合法胜（畸形首声明不阻断后续
                # 合法）；超范围数值照常绑定产铜
                # （铜包络不猜消失），拆独立键
                # pad_rect_delta_out_of_range_
                # count 披露不计 unknown（Round
                # VZ，VY 交叉残留），无合法声明
                # 回退矩形。
                rect_delta = None
                for delta_child in _children(
                        pad_child, "rect_delta"):
                    if rect_delta is not None:
                        pad_rect_delta_unknown_count += 1
                    delta_vals = delta_child[1:]
                    dx = _signed_mm(delta_vals[0]) \
                        if delta_vals else None
                    dy = _signed_mm(delta_vals[1]) \
                        if len(delta_vals) > 1 else None
                    # rect_delta 双槽逐槽计（Round
                    # XA）：缺槽/畸形逐槽计一、多
                    # 余逐个计（此前整项只计一）；
                    # size 畸形时超范围无从判定不
                    # 虚构，unknown 照计。
                    # out_of_range 分账明示（Round
                    # XB，XA 交叉残留）：只在首合
                    # 法槽绑定时判一次——重复合法
                    # 超范围声明只计重复 unknown、
                    # 不再计 out_of_range；仲裁在
                    # 丢弃判定之前，at 畸形/无铜
                    # 被丢弃焊盘只要 size 合法仍
                    # 计 out_of_range（声明偏差
                    # 不随焊盘丢弃消失），size 畸
                    # 形则不虚构。
                    if dx is None:
                        pad_rect_delta_unknown_count += 1
                    if dy is None:
                        pad_rect_delta_unknown_count += 1
                    pad_rect_delta_unknown_count += max(
                        0, len(delta_vals) - 2)
                    if rect_delta is None and len(
                            delta_vals) == 2 and \
                            dx is not None and \
                            dy is not None:
                        rect_delta = (dx, dy)
                        if width is not None and \
                                height is not None and (
                                abs(dx) > width or
                                abs(dy) > height):
                            pad_rect_delta_out_of_range_count \
                                += 1
                # 逐焊盘余量声明绑定（Round VW）：
                # solder_mask_margin /
                # solder_paste_margin / ratio 此前
                # 整段忽略。带符号解析（负值合法），
                # 畸形/重复/多余 token 逐项计
                # pad_margin_unknown_count，首合法
                # 胜、畸形首声明不阻断后续合法，
                # 多余 token 整项不绑定（同 setup
                # 声明口径）。合法重复声明（含同
                # 值）亦计 unknown：冗余声明披露
                # 口径、非冲突才计（Round VX，VW
                # 交叉残留语义对齐）。unknown 现
                # 含丢弃焊盘（Round XA 前移），
                # 有效值计数只计入模焊盘。
                pad_margins: dict[str, float | None] = {}
                for margin_name in (
                        "solder_mask_margin",
                        "solder_paste_margin",
                        "solder_paste_margin_ratio"):
                    margin_value = None
                    for margin_child in _children(
                            pad_child, margin_name):
                        if margin_value is not None:
                            pad_margin_unknown_count += 1
                        margin_vals = margin_child[1:]
                        parsed_margin = _signed_mm(
                            margin_vals[0]) \
                            if margin_vals else None
                        if parsed_margin is None:
                            pad_margin_unknown_count += 1
                        pad_margin_unknown_count += max(
                            0, len(margin_vals) - 1)
                        if margin_value is None and len(
                                margin_vals) == 1 and \
                                parsed_margin is not None:
                            margin_value = parsed_margin
                    pad_margins[margin_name] = margin_value
                # 逐焊盘覆盖仲裁（Round VX）：焊
                # 盘声明在场（含零声明）胜，缺失
                # /畸形无合法声明时继承 footprint
                # 默认；有效值入 Pad 与 pad_*_count
                # （有效值在场焊盘数）。畸形声明
                # 继承语义明示（Round VY，VX 交叉
                # 残留）：畸形声明本身不产生有效
                # 值、也不阻断继承（只计 unknown
                # 披露），只有合法声明（含零）才
                # 覆盖 footprint 默认；clearance
                # 仲裁同口径。
                for margin_name in pad_margins:
                    if pad_margins[margin_name] is None:
                        pad_margins[margin_name] = \
                            footprint_margins[margin_name]
                _pad_survives = pos is not None and \
                    width is not None and \
                    height is not None and bool(layer_ids)
                if _pad_survives and pad_margins[
                        "solder_mask_margin"] is not None:
                    pad_solder_mask_margin_count += 1
                if _pad_survives and pad_margins[
                        "solder_paste_margin"] is not None:
                    pad_solder_paste_margin_count += 1
                if _pad_survives and pad_margins[
                        "solder_paste_margin_ratio"] \
                        is not None:
                    pad_solder_paste_margin_ratio_count += 1
                # pad drill 仲裁（Round VZ）：oval
                # 长圆孔 (drill oval w h) 此前
                # _size_mm("oval") 为 None 整孔静
                # 默消失，孔距/孔铜距/环宽判定全
                # 假绿；圆孔 (drill d [(offset x
                # y)]) 的 offset/重复/畸形/多余
                # token 亦全静默。现首合法胜（畸
                # 形首声明不阻断后续合法），畸形/
                # 重复/未知形态逐项计
                # pad_drill_unknown_count；oval
                # (w, h) 与 offset 绑定入 Pad 入
                # 判定，零尺寸不绑（非真孔同圆孔
                # drill=0 守卫口径）。畸形 offset
                # 连坐口径明示（Round WA，VZ 交
                # 叉残留）：offset 畸形/重复/未知
                # 子节点使整条 drill 声明不绑定
                # （不只拒 offset 保留尺寸——孔位
                # 不明时按焊盘中心猜孔位入判定是
                # 假几何），计数披露，后续合法
                # drill 声明照常绑定。
                drill = None
                drill_oval = None
                drill_offset = None
                for drill_child in _children(
                        pad_child, "drill"):
                    if drill is not None \
                            or drill_oval is not None:
                        pad_drill_unknown_count += 1
                        continue
                    tokens = drill_child[1:]
                    offset = None
                    offset_nodes = [
                        token for token in tokens
                        if isinstance(token, list)]
                    scalars = [
                        token for token in tokens
                        if not isinstance(token, list)]
                    bad = 0
                    # offset 值槽逐槽审计（Round
                    # XE）：此前 offset 整项只计
                    # 一——(offset) 缺双槽、
                    # (offset 0.1 0 extra more)
                    # 多余二、(offset bogus also)
                    # 双畸形、重复 offset 内部畸
                    # 形全同计一无槽级归因；drill
                    # 仲裁在 at/size 丢弃之后，
                    # 丢弃焊盘 offset 偏差整段静
                    # 默。现仲裁前移至丢弃判定之
                    # 前（oval 有效计数只计入模
                    # 焊盘），offset 缺槽逐槽计、
                    # 畸形坐标逐槽计、多余 token
                    # 逐个计，重复计一且内部照
                    # 核；未知子节点整项计一不
                    # 变，绑定/连坐口径不变。
                    seen_offset = False
                    for node in offset_nodes:
                        if not node or str(node[0]) \
                                != "offset":
                            bad += 1
                            continue
                        if seen_offset:
                            bad += 1
                        seen_offset = True
                        vals = node[1:]
                        bad += max(0, 2 - len(vals))
                        bad += max(0, len(vals) - 2)
                        coords = [_signed_mm(v)
                                  for v in vals[:2]]
                        bad += sum(
                            1 for c in coords
                            if c is None)
                        if offset is None and len(
                                vals) == 2 and all(
                                c is not None
                                for c in coords):
                            offset = Point(
                                coords[0], coords[1])
                    if scalars and str(scalars[0]) \
                            == "oval":
                        dims = [_size_mm(token)
                                for token in scalars[1:]]
                        if len(scalars) != 3 or any(
                                dim is None or dim <= 0
                                for dim in dims):
                            bad += 1
                        elif not bad:
                            drill_oval = (dims[0], dims[1])
                            drill_offset = offset
                    elif len(scalars) == 1:
                        parsed_drill = _size_mm(scalars[0])
                        if parsed_drill is None \
                                or parsed_drill <= 0:
                            bad += 1
                        elif not bad:
                            drill = parsed_drill
                            drill_offset = offset
                    else:
                        bad += 1
                    pad_drill_unknown_count += bad
                if pos is None or width is None \
                        or height is None:
                    # 畸形焊盘丢弃计数（Round VK）：
                    # at/size 畸形整焊盘含 custom
                    # anchor+gr_line 舌形铜静默消失。
                    malformed_footprint_pad_count += 1
                    continue
                if drill_oval is not None and _pad_survives:
                    pad_oval_drill_count += 1
                if not layer_ids:
                    # 无铜丢弃专用计数（Round WM B6）。
                    pad_no_copper_count += 1
                    continue
                custom_anchor = "rect"
                # 未知 anchor 形态计数（Round UY）：
                # 重复 options/anchor、anchor 缺值/
                # 多余项/未知值此前静默首胜或回退
                # rect。逐项计数（UY 交叉残留）：重
                # 复 options 逐个计、其内 anchor 逐
                # 项计（首 options 口径、后续不应
                # 用）；首 options 内 anchor 首合法
                # 补位（首声明畸形不阻断后续合法，
                # 重复 anchor 逐个计、首合法胜）。
                options_children = _children(
                    pad_child, "options")
                for extra_options in options_children[1:]:
                    custom_primitive_unknown_count += 1
                    # 非首 options 内 anchor 值核查
                    # （Round WW，WV 交叉残留）：此前
                    # 只按节点个数计、畸形值与合法值
                    # 同账无从区分。现逐 anchor 节点
                    # 计一，值缺失/未知/多余 token
                    # 另逐项计（同首 options 口径）。
                    for _anchor in _children(
                            extra_options, "anchor"):
                        custom_primitive_unknown_count += 1
                        if len(_anchor) < 2 or str(
                                _anchor[1]) not in (
                                _CUSTOM_ANCHOR_SHAPES):
                            custom_primitive_unknown_count \
                                += 1
                        custom_primitive_unknown_count \
                            += max(0, len(_anchor) - 2)
                    custom_primitive_unknown_count += len(
                        _children(
                            extra_options, "clearance"))
                # options 内部必备槽完整性披露
                # （Round WV）：合法附属仅 anchor/
                # clearance，此前未知子节点、裸
                # token、clearance 值槽畸形/重复
                # /多余、options 无 anchor（锚形
                # 静默回退 rect）全零信号。现逐
                # options 节点审计（重复节点内部
                # 照核）：未知/裸逐个计，clearance
                # 只认单 outline/convexhull 槽
                # （缺值/未知值计一、多余逐个
                # 计、同节点重复计一且内部照
                # 核），首 options 无 anchor 计一。
                for options_node in options_children:
                    clearance_seen = 0
                    for sub in options_node[1:]:
                        if not isinstance(sub, list) \
                                or not sub:
                            custom_primitive_unknown_count \
                                += 1
                            continue
                        sub_name = str(sub[0])
                        if sub_name == "anchor":
                            continue
                        if sub_name != "clearance":
                            custom_primitive_unknown_count \
                                += 1
                            continue
                        clearance_seen += 1
                        if clearance_seen > 1:
                            custom_primitive_unknown_count \
                                += 1
                        if len(sub) < 2 or str(
                                sub[1]) not in (
                                "outline", "convexhull"):
                            custom_primitive_unknown_count \
                                += 1
                        custom_primitive_unknown_count \
                            += max(0, len(sub) - 2)
                if options_children and not _children(
                        options_children[0], "anchor"):
                    custom_primitive_unknown_count += 1
                if options_children:
                    anchor_children = _children(
                        options_children[0], "anchor")
                    custom_primitive_unknown_count += max(
                        0, len(anchor_children) - 1)
                    for anchor_child in anchor_children:
                        if len(anchor_child) < 2 or str(
                                anchor_child[1]) not in (
                                _CUSTOM_ANCHOR_SHAPES):
                            custom_primitive_unknown_count += 1
                            continue
                        if len(anchor_child) > 2:
                            custom_primitive_unknown_count += 1
                        custom_anchor = str(anchor_child[1])
                        break
                custom_primitives = []

                def fill_none_declared(item) -> bool:
                    # 重复 fill 逐项计数（UY 交叉残
                    # 留）：此前只取首 fill、重复声明
                    # 与多余 token 全静默。首声明胜，
                    # 重复逐个计、多余 token 逐个计，
                    # 未知/缺值计一并保守按实心。
                    nonlocal custom_primitive_unknown_count
                    fill_children = _children(item, "fill")
                    custom_primitive_unknown_count += max(
                        0, len(fill_children) - 1)
                    if not fill_children:
                        return False
                    fill_child = fill_children[0]
                    if len(fill_child) <= 1 or str(
                            fill_child[1]) not in (
                            "solid", "none"):
                        custom_primitive_unknown_count += 1
                        return False
                    custom_primitive_unknown_count += max(
                        0, len(fill_child) - 2)
                    return str(fill_child[1]) == "none"

                # 重复 primitives 节点合并计数
                # （Round VK）：此前只取首节点，后续
                # 节点内 gr_line 舌形铜整段静默消失。
                # 现逐重复节点计 unknown、图元全合
                # 并入判定（铜不丢，保守方向）。
                primitives_children = _children(
                    pad_child, "primitives")
                custom_primitive_unknown_count += max(
                    0, len(primitives_children) - 1)
                # primitives 必备性披露（Round
                # WV）：custom 焊盘无 primitives
                # 节点、或节点为空，此前只剩锚
                # 点铜整段静默——声明的自定义铜
                # 形缺失无信号。现 custom 缺节点
                # 计一、空节点逐个计一，锚点铜
                # 口径不变不猜图元。非 custom 空
                # primitives 口径（Round WW，WV
                # 交叉残留明示）：空节点照计一
                # （声明在场却无图元属偏差披露，
                # 不因形状非 custom 豁免），非
                # custom 缺节点不虚构必备性。
                if shape == "custom" \
                        and not primitives_children:
                    custom_primitive_unknown_count += 1
                custom_primitive_unknown_count += sum(
                    1 for node in primitives_children
                    if len(node) < 2)
                primitives_items = [
                    item for node in primitives_children
                    for item in node[1:]]
                if primitives_children:
                    for item in primitives_items:
                        if not isinstance(item, list) or not item:
                            custom_primitive_unknown_count += 1
                            continue
                        kind = str(item[0])
                        if kind not in (
                                "gr_line", "gr_arc", "gr_circle",
                                "gr_rect", "gr_poly"):
                            # 未知图元 kind 计数（Round
                            # UY）：此前整图元静默丢弃。
                            custom_primitive_unknown_count += 1
                            continue
                        # 图元裸标量 token 计数（Round
                        # VK，VJ 交叉残留）：(gr_line
                        # bogus (start ...) ...) 裸词
                        # 此前静默忽略，图元形态无从
                        # 归因。逐个计 unknown，几何
                        # 口径不变。
                        custom_primitive_unknown_count += sum(
                            1 for sub in item[1:]
                            if not isinstance(sub, list))
                        # 图元 stroke/fill 节点必备性
                        # 披露（Round WV）：KiCad pad
                        # primitives 图元恒写 stroke
                        # （含 width），arc/circle/
                        # rect/poly 另恒写 fill，此前
                        # 节点整体缺失静默——描边宽
                        # 按零、fill 按实心猜，舌形
                        # 铜形态偏差无信号。现非
                        # gr_line 无 stroke 且无直挂
                        # width 计一（gr_line 缺失已
                        # 由零宽无铜退化计数不双
                        # 计），arc/circle/rect/poly
                        # 无 fill 节点计一；节点在场
                        # 畸形已由 width/fill 仲裁计
                        # 数不叠加，几何口径不变。
                        # stroke 在场无 width 声明
                        # 必备性 (Round ABA, WU-WW
                        # Qwen 残留): 此前 (stroke)
                        # 空节点/(stroke (type
                        # solid)) 零计, 描边宽按零
                        # 猜无信号, 与板框无 width
                        # 声明计一口径不一致。现非
                        # gr_line 无 width 声明
                        # (直挂与 stroke 内皆无)
                        # 计一; width 在场畸形已由
                        # 下方仲裁计不叠加。
                        # 多 stroke 逐节点计 (Round
                        # ABE, AAZ-ABC Qwen 残留):
                        # 此前 any() 只判任一
                        # stroke 有 width, 第二
                        # stroke 无 width 声明被
                        # 首 stroke 洗白只计重复
                        # 一。现逐 stroke 节点判
                        # width 声明, 无声明逐个
                        # 计一与重复计数叠加; 无
                        # stroke 且无直挂 width
                        # 仍计一不变。
                        if kind != "gr_line":
                            _stroke_nodes = _children(
                                item, "stroke")
                            if not _stroke_nodes \
                                    and not _children(
                                        item, "width"):
                                custom_primitive_unknown_count \
                                    += 1
                            else:
                                custom_primitive_unknown_count \
                                    += sum(
                                        1
                                        for stroke_node
                                        in _stroke_nodes
                                        if not _children(
                                            stroke_node,
                                            "width"))
                        if kind in (
                                "gr_arc", "gr_circle",
                                "gr_rect", "gr_poly") \
                                and not _children(
                                    item, "fill"):
                            custom_primitive_unknown_count \
                                += 1
                        # width 声明畸形计数（Round
                        # VI）：重复 width/stroke、width
                        # 多余 token、width 值畸形此前
                        # 全静默，值畸形还整图元丢弃
                        # 零信号（舌形铜消失无从归
                        # 因）。现逐项计 unknown，首声
                        # 明胜、值畸形仍整图元不猜。
                        width_children = _children(
                            item, "width")
                        stroke_children = _children(
                            item, "stroke")
                        custom_primitive_unknown_count += max(
                            0, len(width_children) - 1)
                        custom_primitive_unknown_count += max(
                            0, len(stroke_children) - 1)
                        if width_children and stroke_children:
                            custom_primitive_unknown_count += 1
                        # stroke 子节点仲裁（Round VM）：
                        # 合法子节点仅 width/type/color，
                        # 此前 (stroke bogus ...)、未知
                        # type 值、type 多 token、color
                        # 分量数畸形全静默，描边声明形态
                        # 无从归因。现逐项计 unknown，
                        # width 取值口径不变；重复
                        # type/color 逐个计、首声明胜。
                        # 多 stroke 内部畸形逐项展开
                        # （Round VN，VM 交叉残留）：此
                        # 前只仲裁首 stroke，重复
                        # stroke 只计节点数、其内未知
                        # 子节点/type/color 畸形全静
                        # 默。现逐 stroke 节点仲裁（重
                        # 复节点计数不变、width 取值仍
                        # 首 stroke）；color 分量范围
                        # 校验（R/G/B ≤255、alpha ≤1，
                        # 此前 alpha 2/RGB 300 静默通
                        # 过），畸形 color 每节点计一。
                        for stroke_node in stroke_children:
                            seen_stroke_kinds = set()
                            for sub in stroke_node[1:]:
                                if not isinstance(sub, list) \
                                        or not sub:
                                    custom_primitive_unknown_count += 1
                                    continue
                                sub_kind = str(sub[0])
                                if sub_kind not in (
                                        "width", "type",
                                        "color"):
                                    custom_primitive_unknown_count += 1
                                    continue
                                if sub_kind in seen_stroke_kinds:
                                    if sub_kind != "width" \
                                            or stroke_node \
                                            is not stroke_children[0]:
                                        custom_primitive_unknown_count += 1
                                    continue
                                seen_stroke_kinds.add(sub_kind)
                                if sub_kind == "type" and (
                                        len(sub) != 2
                                        or str(sub[1]) not in (
                                            "solid", "dash",
                                            "dot", "dash_dot",
                                            "dash_dot_dot",
                                            "default")):
                                    custom_primitive_unknown_count += 1
                                elif sub_kind == "color":
                                    # 显式长度守卫（Round
                                    # VO，VN 交叉残留）：
                                    # 此前 len!=5 与
                                    # components[3] 靠 or
                                    # 短路耦合防越界，重排
                                    # 条件即 IndexError。
                                    # 现长度先判、合规才
                                    # 查分量，计数口径不变
                                    # （畸形每节点计一）。
                                    components = [
                                        _size_mm(token)
                                        for token in sub[1:]]
                                    if len(components) != 4:
                                        custom_primitive_unknown_count += 1
                                    elif any(
                                            value is None
                                            for value
                                            in components) \
                                            or any(
                                                value > 255
                                                for value in
                                                components[:3]) \
                                            or components[3] > 1:
                                        custom_primitive_unknown_count += 1
                        width_child = width_children[0] \
                            if width_children else None
                        if width_child is None \
                                and stroke_children:
                            stroke_widths = _children(
                                stroke_children[0], "width")
                            custom_primitive_unknown_count += \
                                max(0, len(stroke_widths) - 1)
                            width_child = stroke_widths[0] \
                                if stroke_widths else None
                        if width_child is not None:
                            custom_primitive_unknown_count += \
                                max(0, len(width_child) - 2)
                            if len(width_child) <= 1:
                                # (width) 缺值计数
                                # （Round VJ，VI 交叉残
                                # 留）：此前缺值回退零宽
                                # 静默，gr_poly fill
                                # solid 铜照常、描边宽
                                # 消失零信号。计 unknown
                                # 披露，零宽口径不变；
                                # 无铜退化计数不重复叠
                                # 加（见 width_missing_
                                # counted）。
                                custom_primitive_unknown_count += 1
                        width_missing_counted = \
                            width_child is not None \
                            and len(width_child) <= 1
                        prim_width = _size_mm(width_child[1]) \
                            if width_child is not None \
                            and len(width_child) > 1 else 0.0
                        if prim_width is None:
                            custom_primitive_unknown_count += 1
                            continue
                        if kind == "gr_poly":
                            # pts 畸形计数（Round VI）：
                            # 重复 pts 只取首个、pts 内
                            # 非 xy 项（arc 等）静默删
                            # 除改写凹多边形舌形、xy 多
                            # 余 token 静默忽略、pts 缺
                            # 失/空/单点零宽/两点零宽
                            # 整图元静默消失，此前全零
                            # 信号。现重复 pts 逐个计
                            # unknown（首胜），非 xy 项
                            # 计 malformed point 并整图
                            # 元丢弃不猜形状，xy 多余
                            # token 逐个计 malformed
                            # point（点几何照常，同 wire
                            # xy 口径），无铜退化计
                            # unknown 披露。
                            pts_children = _children(
                                item, "pts")
                            custom_primitive_unknown_count += \
                                max(0, len(pts_children) - 1)
                            # 未知子节点白名单核查
                            # （Round VJ，VI 交叉残
                            # 留）：pad primitives 内
                            # gr_poly 合法附属节点仅
                            # pts/width/stroke/fill；
                            # layer/uuid 属 fp_* 图形
                            # 项节点，在 pad 图元内出
                            # 现计 unknown 披露、图元
                            # 照常入判定不丢铜（其余
                            # gr_* 同口径，见下方命名
                            # 点分支）。
                            for extra_child in item[1:]:
                                if isinstance(
                                        extra_child, list) \
                                        and extra_child \
                                        and str(extra_child[0]) \
                                        not in ("pts", "width",
                                                "stroke",
                                                "fill"):
                                    custom_primitive_unknown_count += 1
                            pts_child = pts_children[0] \
                                if pts_children else None
                            points = []
                            malformed_point = False
                            if pts_child is not None:
                                for xy in pts_child[1:]:
                                    # pts 裸 token 口径明示
                                    # （Round VJ，VI 交叉残
                                    # 留）：pts 内裸标量与非
                                    # xy 子节点同计
                                    # malformed point 并整图
                                    # 元丢弃不猜形状（不静
                                    # 默删 token 改写舌形，
                                    # 同 UW 畸形点口径）。
                                    if not isinstance(xy, list) \
                                            or not xy \
                                            or xy[0] != "xy":
                                        malformed_point = True
                                        custom_primitive_malformed_point_count += 1
                                        continue
                                    if len(xy) > 3:
                                        custom_primitive_malformed_point_count += \
                                            len(xy) - 3
                                    point = _coord(
                                        ["xy", xy[1], xy[2]]) \
                                        if len(xy) > 2 else None
                                    if point is not None:
                                        points.append(point)
                                    else:
                                        malformed_point = True
                                        custom_primitive_malformed_point_count += 1
                            # 未知/重复 fill 计数（Round
                            # UY/UZ）：保守按实心判。
                            prim_fill = not \
                                fill_none_declared(item)
                            # 畸形点整图元丢弃（Round UW）：
                            # 此前静默删点改写多边形舌形
                            # （四边形删一角成三角形、舌
                            # 尖消失假绿）；不猜坐标，整
                            # 图元不入判定（锚点铜仍在）。
                            # 2 点/1 点描边此前整图元静默
                            # 消失，现按线段/圆盘入表。
                            if malformed_point:
                                pass
                            elif len(points) >= 3 or (
                                    len(points) == 2
                                    and prim_width > 0):
                                custom_primitives.append(
                                    CustomPrimitive(
                                        kind, tuple(points),
                                        prim_width,
                                        fill=prim_fill))
                            elif len(points) == 1 \
                                    and prim_width > 0:
                                custom_primitives.append(
                                    CustomPrimitive(
                                        kind, tuple(points),
                                        prim_width,
                                        fill=prim_fill))
                            else:
                                # 无铜退化（Round VI）：
                                # pts 缺失/空、单点零宽、
                                # 两点零宽此前整图元静默
                                # 消失。计 unknown 披露，
                                # 不猜铜形。
                                custom_primitive_unknown_count += 1
                            continue
                        names = {
                            "gr_line": ("start", "end"),
                            "gr_rect": ("start", "end"),
                            "gr_arc": ("start", "mid", "end"),
                            "gr_circle": ("center", "end"),
                        }[kind]
                        # 非 gr_poly 图元畸形计数泛化
                        # （Round VJ，VI gr_poly 口径扩
                        # 至 gr_line/gr_rect/gr_arc/
                        # gr_circle）：命名点缺失/畸
                        # 形此前整图元静默丢弃、重复
                        # 命名点静默首胜、点节点额外
                        # token 静默、未知子节点静默，
                        # 舌形铜消失零信号。现缺失/畸
                        # 形逐点计 malformed_point 并
                        # 整图元丢弃不猜，重复命名点
                        # 逐个计 unknown（首胜），额外
                        # token 逐个计 malformed_
                        # point（几何照常），未知子节
                        # 点逐个计 unknown。
                        for extra_child in item[1:]:
                            if isinstance(extra_child, list) \
                                    and extra_child \
                                    and str(extra_child[0]) \
                                    not in names + (
                                        "width", "stroke",
                                        "fill"):
                                custom_primitive_unknown_count += 1
                        points = []
                        malformed_named_point = False
                        for name in names:
                            named = _children(item, name)
                            custom_primitive_unknown_count += \
                                max(0, len(named) - 1)
                            node = named[0] if named else None
                            if node is not None \
                                    and len(node) > 3:
                                custom_primitive_malformed_point_count += \
                                    len(node) - 3
                            point = _coord(node)
                            if point is None:
                                malformed_named_point = True
                                custom_primitive_malformed_point_count += 1
                            else:
                                points.append(point)
                        if malformed_named_point:
                            continue
                        if kind == "gr_arc" and (
                                points[1] == points[0]
                                or points[1] == points[2]):
                            # mid 与端点重合（Round
                            # VL）：三点定圆退化、弧向
                            # 不可判，此前入表后元素层
                            # 共线分支整扇区/描边静默
                            # 消失零信号。计 malformed
                            # point 整图元丢弃不猜；
                            # start==end 且 mid 对径是
                            # 整圆合法形态照常入表。
                            custom_primitive_malformed_point_count += 1
                            continue
                        # fill 声明捕获扩至 gr_circle/
                        # gr_rect（Round UX）：此前只
                        # gr_poly 认 (fill none)，圆/
                        # 矩形 fill none 解析期即丢、
                        # 恒按实心入判定。gr_arc fill
                        # solid 为扇区填充（Round UZ，
                        # 此前同 gr_line 当无填充语义、
                        # 扇区内腔幻影空洞假绿）；gr_
                        # line 无填充语义恒 True。
                        # 未知/重复 fill 计数（Round
                        # UY/UZ）：保守按实心判（gr_arc
                        # 未知 fill 按扇区填充保守）；
                        # gr_line (fill none) 无填充语
                        # 义，描边铜照常（pin 锁定）。
                        # gr_line 未知/重复 fill 计数
                        # （Round VA，UZ 交叉残留）：此
                        # 前短路不调用计数函数，gr_line
                        # 畸形 fill 全静默、与其它图元
                        # 分裂。现全图元同计数，none
                        # 只对有填充语义图元生效；
                        # gr_arc 缺省无 fill 按 solid
                        # 扇区（pin 锁定）。
                        fill_none = fill_none_declared(item)
                        prim_fill = not (
                            kind in ("gr_circle", "gr_rect",
                                     "gr_arc")
                            and fill_none)
                        if prim_width == 0 \
                                and not width_missing_counted \
                                and (kind == "gr_line"
                                     or not prim_fill
                                     or (kind == "gr_circle"
                                         and points[0]
                                         == points[1])):
                            # 无铜退化计数（Round VJ，
                            # VI gr_poly 口径泛化）：零
                            # 宽 gr_line、fill none 零
                            # 宽描边、零半径零宽圆此前
                            # 入表但不产铜、静默消失。
                            # 计 unknown 披露，图元照
                            # 常入表、元素口径不变。
                            custom_primitive_unknown_count += 1
                        if kind == "gr_circle":
                            custom_primitives.append(
                                CustomPrimitive(
                                    kind, (), prim_width, points[0],
                                    math.hypot(
                                        points[1].x - points[0].x,
                                        points[1].y - points[0].y),
                                    fill=prim_fill))
                        else:
                            custom_primitives.append(
                                CustomPrimitive(
                                    kind, tuple(points), prim_width,
                                    fill=prim_fill))
                padstack_layers = []
                # padstack 内部必备槽完整性披露
                # （Round WW）：此前 layer 条目缺
                # 名/shape/size、值槽畸形、重复
                # padstack/shape/size、未知子节
                # 点/裸 token 全部静默跳过，逐层
                # 铜形声明与实际绑定偏差无信号。
                # 现逐 padstack 节点审计（重复节
                # 点计一且内部照核，绑定仍只认首
                # 节点）：无 layer 条目计一，未知
                # 子节点/裸 token 逐个计；layer
                # 名缺失/列表/空白计一不绑定，名
                # 后裸 token 逐个计，未知子节点
                # 逐个计，同名 layer 重复计一；
                # shape 缺失计一、重复计一且内部
                # 照核，只认单合法形状槽（缺值/
                # 未知形状计一、多余逐个计）；
                # size 缺失计一、重复计一且内部
                # 照核，两槽须有限正数（缺槽/畸
                # 形/非正逐槽计、多余逐个计）。
                # 绑定口径不变：首合法 shape/size
                # 胜，畸形条目不入 padstack_
                # layers。三处口径明示（Round WX，
                # WW 交叉残留）：重复叠加——重复
                # padstack/shape/size 的重复计数
                # 与其内部畸形计数叠加（各计各
                # 的偏差，不合并去重）；首畸形不
                # 阻断——首 shape/size 畸形只计
                # 披露，后续合法声明照常绑定
                # （首合法胜）；缺名仍审计——
                # layer 名缺失/畸形的条目只不绑
                # 定，其 shape/size 仍逐项审计
                # 计数，不因缺名整条跳过。
                _padstack_nodes = _children(
                    pad_child, "padstack")
                padstack_unknown_count += max(
                    0, len(_padstack_nodes) - 1)
                for _ps_index, padstack_child in \
                        enumerate(_padstack_nodes):
                    _layer_entries = _children(
                        padstack_child, "layer")
                    if not _layer_entries:
                        padstack_unknown_count += 1
                    for _sub in padstack_child[1:]:
                        if not isinstance(_sub, list) \
                                or not _sub or str(
                                    _sub[0]) != "layer":
                            padstack_unknown_count += 1
                    _seen_layer_names = set()
                    for layer_entry in _layer_entries:
                        _entry_name = None
                        if len(layer_entry) < 2 or \
                                not isinstance(
                                    layer_entry[1], str) \
                                or not layer_entry[1].strip():
                            padstack_unknown_count += 1
                        else:
                            _entry_name = layer_entry[1]
                            if _entry_name in \
                                    _seen_layer_names:
                                padstack_unknown_count += 1
                            _seen_layer_names.add(
                                _entry_name)
                        for _sub in layer_entry[2:]:
                            if not isinstance(_sub, list):
                                padstack_unknown_count += 1
                            elif not _sub or str(
                                    _sub[0]) not in (
                                        "shape", "size"):
                                padstack_unknown_count += 1
                        _shape_nodes = _children(
                            layer_entry, "shape")
                        if not _shape_nodes:
                            padstack_unknown_count += 1
                        padstack_unknown_count += max(
                            0, len(_shape_nodes) - 1)
                        _shape_value = None
                        for _shape_child in _shape_nodes:
                            _vals = _shape_child[1:]
                            if not _vals or not isinstance(
                                    _vals[0], str) or str(
                                        _vals[0]).lower() \
                                    not in (
                                        "circle", "rect",
                                        "oval", "trapezoid",
                                        "roundrect",
                                        "custom"):
                                padstack_unknown_count += 1
                            elif _shape_value is None:
                                _shape_value = str(
                                    _vals[0]).lower()
                            padstack_unknown_count += max(
                                0, len(_vals) - 1)
                        _size_nodes = _children(
                            layer_entry, "size")
                        if not _size_nodes:
                            padstack_unknown_count += 1
                        padstack_unknown_count += max(
                            0, len(_size_nodes) - 1)
                        _size_value = None
                        for _psize_child in _size_nodes:
                            _vals = _psize_child[1:]
                            _parsed = []
                            for _slot in range(2):
                                _num = _size_mm(
                                    _vals[_slot]) \
                                    if _slot < len(
                                        _vals) else None
                                if _num is None \
                                        or _num <= 0:
                                    padstack_unknown_count \
                                        += 1
                                    _parsed.append(None)
                                else:
                                    _parsed.append(_num)
                            padstack_unknown_count += max(
                                0, len(_vals) - 2)
                            if _size_value is None and \
                                    all(v is not None
                                        for v in _parsed):
                                _size_value = tuple(_parsed)
                        if _ps_index or _entry_name is None \
                                or _shape_value is None \
                                or _size_value is None:
                            continue
                        padstack_layers.append((
                            _entry_name, _shape_value,
                            _size_value))
                        # 未识别列明层计数（Round TT）：
                        # "*.Cu" 通配在展开期处理；其余
                        # 层名不在焊盘铜层内者不生效、
                        # 计数披露，不静默回退。
                        if _entry_name != "*.Cu":
                            entry_layer = name_to_layer.get(
                                _entry_name)
                            if entry_layer is None or \
                                    entry_layer.id not in layer_ids:
                                padstack_unrecognized_layer_count += 1
                pads.append(Pad(
                    id=pad_id,
                    shape=shape,
                    at=pos,
                    size=(width, height),
                    drill=drill,
                    drill_oval=drill_oval,
                    drill_offset=drill_offset,
                    net=net,
                    net_number=nid,
                    layer_names=layer_names,
                    copper_layer_ids=layer_ids,
                    copper_layer_names=copper_names_for_ids(layer_ids),
                    footprint=fprint_name,
                    footprint_at=origin,
                    footprint_angle=angle,
                    pad_angle=pad_angle,
                    footprint_mirrored=footprint_mirrored,
                    roundrect_ratio=roundrect_ratio,
                    rect_delta=rect_delta,
                    custom_anchor=custom_anchor,
                    custom_primitives=tuple(custom_primitives),
                    padstack_layers=tuple(padstack_layers),
                    clearance_mm=pad_clearance,
                    reference=reference,
                    footprint_index=len(footprints) - 1,
                    pad_type=pad_type,
                    solder_mask_margin_mm=pad_margins[
                        "solder_mask_margin"],
                    solder_paste_margin_mm=pad_margins[
                        "solder_paste_margin"],
                    solder_paste_margin_ratio=pad_margins[
                        "solder_paste_margin_ratio"],
                ))

    # 内联网名空白计数合并（Round VJ）：逐处
    # 计数入板级 netclass unknown 总数与逐网
    # 归因，priority detail 逐侧披露同账。
    for _blank_name, _blank_count in \
            inline_blank_by_net.items():
        netclass_unknown_count += _blank_count
        netclass_unknown_by_net[_blank_name] = \
            netclass_unknown_by_net.get(
                _blank_name, 0) + _blank_count

    # 退化零长板框段计 unknown（Round VT，VS
    # 交叉残留）：gr_line/fp_line 起终重合、
    # poly 相邻重合点此前成零长段入表，铜边
    # 距按点距离判定且零信号。现逐段计数并
    # 剔除（全零长则无板框段，声明边距的无
    # 板框 unknown 照常叠加）。采样重合段已
    # 在入表前静默剔除不计数（Round VU，VT
    # 交叉残留：解析重合与采样重合区分），
    # 此处剩余零长段均为解析声明退化。
    _edge_kept = []
    for _first, _second in board_edge_segments:
        if _first == _second:
            board_edge_unknown_count += 1
        else:
            _edge_kept.append((_first, _second))
    board_edge_segments = _edge_kept

    # 板框未闭合端点（Round VU）：段表端点
    # 度数奇偶计数。闭合环/多环挖孔全偶度
    # 为零；缺边矩形两悬空端计二、单段槽孔
    # 计二，只披露不猜意图。端点归并改容差
    # 聚类（Round VV，VU 交叉残留）：此前坐
    # 标 0.1μm 舍入归并，角点落在舍入边界
    # 两侧（相距 20nm）被拆成两悬空端误计
    # 未闭合。聚类口径收紧（Round VW，VV 交
    # 叉残留）：旧并查集链式传递合并，端点
    # 每步 0.09μm 链移可并任意远端点掩盖悬
    # 空，且切比雪夫方形容差对角 0.127μm
    # 亦合并。现代表点（簇首点）+ 欧氏
    # 0.1μm 判定（网格桶只存代表点预筛），
    # 链移不传递、对角不合并；轴向容差内与
    # 弧采样首尾浮点差照常合并，超容差真悬
    # 空照计。代表点取段表序首点，口径确定。
    _edge_points = [
        _point for _seg in board_edge_segments
        for _point in _seg]
    _edge_tol = 1e-4
    _edge_reps: list = []
    _edge_degree: list[int] = []
    _edge_buckets: dict[
        tuple[int, int], list[int]] = {}
    for _point in _edge_points:
        _cell = (math.floor(_point.x / _edge_tol),
                 math.floor(_point.y / _edge_tol))
        _cluster = None
        for _dx in (-1, 0, 1):
            for _dy in (-1, 0, 1):
                for _rep_idx in _edge_buckets.get(
                        (_cell[0] + _dx,
                         _cell[1] + _dy), ()):
                    _rep = _edge_reps[_rep_idx]
                    if math.hypot(
                            _rep.x - _point.x,
                            _rep.y - _point.y) \
                            <= _edge_tol:
                        _cluster = _rep_idx
                        break
                if _cluster is not None:
                    break
            if _cluster is not None:
                break
        if _cluster is None:
            _cluster = len(_edge_reps)
            _edge_reps.append(_point)
            _edge_degree.append(0)
            _edge_buckets.setdefault(
                _cell, []).append(_cluster)
        _edge_degree[_cluster] += 1
    board_edge_open_endpoint_count = sum(
        1 for _degree in _edge_degree
        if _degree % 2)

    # 板框自交计数（Round VV）：bowtie 自交
    # 环/双环相交端点度数全偶、未闭合计数
    # 为零，与完好闭合环不可区分。逐对计真
    # 交叉（交点在两段内部，方向符号严格反
    # 号；端点相接是闭合环常态、共线重叠另
    # 属重复段，均不计不猜）。按 x 包围盒排
    # 序预筛（同 VS 铜边距预筛口径）；复杂度
    # 降级明示（Round VW，VV 交叉残留）：预
    # 筛只剪 x 区间不交叠对，同 x 区间密集
    # 段（竖线阵/长横段穿全宽）y 方向无剪
    # 枝、最坏仍 O(n^2) 逐对比较，不宣称近
    # 线性；正确性不依赖预筛。
    def _orient(_a, _b, _c):
        return ((_b.x - _a.x) * (_c.y - _a.y)
                - (_b.y - _a.y) * (_c.x - _a.x))

    _edge_sorted = sorted(
        board_edge_segments,
        key=lambda _seg: min(_seg[0].x, _seg[1].x))
    board_edge_self_intersection_count = 0
    for _i, (_a, _b) in enumerate(_edge_sorted):
        _max_x = max(_a.x, _b.x)
        _min_y = min(_a.y, _b.y)
        _max_y = max(_a.y, _b.y)
        for _c, _d in _edge_sorted[_i + 1:]:
            if min(_c.x, _d.x) > _max_x:
                break
            if min(_c.y, _d.y) > _max_y or \
                    max(_c.y, _d.y) < _min_y:
                continue
            _o1 = _orient(_a, _b, _c)
            _o2 = _orient(_a, _b, _d)
            _o3 = _orient(_c, _d, _a)
            _o4 = _orient(_c, _d, _b)
            if ((_o1 > 0) != (_o2 > 0)
                    and _o1 and _o2
                    and (_o3 > 0) != (_o4 > 0)
                    and _o3 and _o4):
                board_edge_self_intersection_count += 1

    # 板框重复/共线重叠段计数（Round VW）：
    # 整框复制端点全偶、自交为零，与完好单
    # 环不可区分；单边重复/共线部分重叠只表
    # 现为未闭合端点，误读为缺边。完全重复
    # （端点无序全等）逐冗余份计数；去重后
    # 逐对计共线正长度重叠（投影交叠大于容
    # 差，端点相接/延续交叠为零不计，完全重
    # 复已去重不双计）。x 包围盒排序预筛同
    # 自交口径（最坏 O(n^2) 降级说明同上）。
    # 只披露，段表不变。
    _edge_seen: set = set()
    _edge_unique = []
    board_edge_duplicate_segment_count = 0
    for _seg in board_edge_segments:
        # 去重键量化归一（Round VX，VW 交叉残
        # 留）：坐标量化到 1e-6mm 网格再无序
        # 比较，十进制书写微差（<0.5e-6mm）的
        # 同段判重复；量化边界两侧微差仍判异
        # 段（随后共线重叠计数兜底披露），不
        # 做传递聚类避免链式合并异段。舍入口
        # 径明示（Round VY，VX 交叉残留）：
        # round(x, 6) 为半偶舍入且受二进制浮
        # 点表示影响，恰在 0.5e-6mm 网格边界
        # 的十进制书写值归入哪一格由浮点表
        # 示决定（如 5e-7 归 0 格、1.5e-6 归
        # 2e-6 格）；同书写值恒同键，跨格微
        # 差判异段不静默、共线重叠兜底。
        _key = tuple(sorted(
            ((round(_seg[0].x, 6),
              round(_seg[0].y, 6)),
             (round(_seg[1].x, 6),
              round(_seg[1].y, 6)))))
        if _key in _edge_seen:
            board_edge_duplicate_segment_count += 1
        else:
            _edge_seen.add(_key)
            _edge_unique.append(_seg)
    _edge_unique_sorted = sorted(
        _edge_unique,
        key=lambda _seg: min(_seg[0].x, _seg[1].x))
    board_edge_collinear_overlap_count = 0
    for _i, (_a, _b) in enumerate(
            _edge_unique_sorted):
        _max_x = max(_a.x, _b.x)
        _min_y = min(_a.y, _b.y)
        _max_y = max(_a.y, _b.y)
        _dx = _b.x - _a.x
        _dy = _b.y - _a.y
        _len = math.hypot(_dx, _dy)
        for _c, _d in _edge_unique_sorted[_i + 1:]:
            if min(_c.x, _d.x) > _max_x:
                break
            if min(_c.y, _d.y) > _max_y or \
                    max(_c.y, _d.y) < _min_y:
                continue
            # 共线判定长度归一容差（Round VX，
            # VW 交叉残留）：_orient 精确零对斜
            # 线十进制坐标漏计（端点 6 位小数书
            # 写使叉积 ~1e-5 非零）。改垂距
            # |orient|/段长 <= 1e-6mm 判共线，
            # 平行偏移 >1e-6mm 不计。
            if abs(_orient(_a, _b, _c)) > 1e-6 * _len \
                    or abs(_orient(_a, _b, _d)) \
                    > 1e-6 * _len:
                continue
            _proj = sorted((
                ((_c.x - _a.x) * _dx
                 + (_c.y - _a.y) * _dy) / _len,
                ((_d.x - _a.x) * _dx
                 + (_d.y - _a.y) * _dy) / _len))
            _overlap = min(_len, _proj[1]) - max(
                0.0, _proj[0])
            if _overlap > 1e-6:
                board_edge_collinear_overlap_count += 1

    return KicadBoard(
        pads=tuple(pads),
        footprints=tuple(footprints),
        traces=tuple(traces),
        vias=tuple(vias),
        zones=tuple(zones),
        layers=tuple(layer_map.values()),
        nets=nets,
        net_clearances=net_clearances,
        net_diff_pair_gaps=net_diff_pair_gaps,
        net_track_widths=net_track_widths,
        net_diff_pair_widths=net_diff_pair_widths,
        net_via_dias=net_via_dias,
        net_via_drills=net_via_drills,
        net_microvia_dias=net_microvia_dias,
        net_microvia_drills=net_microvia_drills,
        padstack_unrecognized_layer_count=(
            padstack_unrecognized_layer_count),
        padstack_unknown_count=padstack_unknown_count,
        zone_rule_conflict_count=zone_rule_conflict_count,
        malformed_zone_priority_count=(
            malformed_zone_priority_count),
        keepout_unknown_restriction_count=(
            keepout_unknown_restriction_count),
        zone_unknown_layer_count=zone_unknown_layer_count,
        zone_unknown_fill_count=zone_unknown_fill_count,
        zone_unknown_connect_pads_count=(
            zone_unknown_connect_pads_count),
        zone_unknown_hatch_count=zone_unknown_hatch_count,
        zone_unknown_polygon_count=zone_unknown_polygon_count,
        zone_unknown_net_layer_count=(
            zone_unknown_net_layer_count),
        zone_unknown_meta_count=zone_unknown_meta_count,
        zone_unknown_attr_count=zone_unknown_attr_count,
        footprint_reference_conflict_count=(
            footprint_reference_conflict_count),
        footprint_property_conflict_count=(
            footprint_property_conflict_count),
        footprint_unknown_attr_count=(
            footprint_unknown_attr_count),
        via_unknown_type_count=via_unknown_type_count,
        via_drill_unknown_count=via_drill_unknown_count,
        via_layers_unknown_count=(
            via_layers_unknown_count),
        via_net_unknown_count=via_net_unknown_count,
        via_at_unknown_count=via_at_unknown_count,
        via_size_unknown_count=via_size_unknown_count,
        via_unknown_count=via_unknown_count,
        trace_net_unknown_count=(
            trace_net_unknown_count),
        trace_width_unknown_count=(
            trace_width_unknown_count),
        trace_layer_unknown_count=(
            trace_layer_unknown_count),
        trace_point_unknown_count=(
            trace_point_unknown_count),
        trace_unknown_count=(
            trace_unknown_count),
        malformed_footprint_pad_count=(
            malformed_footprint_pad_count),
        custom_primitive_malformed_point_count=(
            custom_primitive_malformed_point_count),
        custom_primitive_unknown_count=(
            custom_primitive_unknown_count),
        netclass_unknown_count=netclass_unknown_count,
        netclass_unknown_by_net=netclass_unknown_by_net,
        setup_min_clearance=setup_rules.get(
            "min_clearance"),
        setup_min_track_width=setup_rules.get(
            "min_track_width"),
        setup_min_via_diameter=setup_rules.get(
            "min_via_diameter"),
        setup_min_via_drill=setup_rules.get(
            "min_via_drill"),
        setup_min_microvia_diameter=setup_rules.get(
            "min_microvia_diameter"),
        setup_min_microvia_drill=setup_rules.get(
            "min_microvia_drill"),
        setup_min_copper_edge_clearance=(
            setup_rules.get(
                "min_copper_edge_clearance")),
        setup_min_hole_to_hole=setup_rules.get(
            "min_hole_to_hole"),
        setup_min_hole_clearance=setup_rules.get(
            "min_hole_clearance"),
        setup_min_annular_width=setup_rules.get(
            "min_annular_width"),
        setup_pad_to_mask_clearance=setup_rules.get(
            "pad_to_mask_clearance"),
        setup_solder_mask_min_width=setup_rules.get(
            "solder_mask_min_width"),
        board_setup_unknown_count=(
            board_setup_unknown_count),
        board_edge_segments=tuple(board_edge_segments),
        # 声明铜边距却无板框段（Round VS）：边
        # 距判定无从执行此前假绿，现计 unknown
        # 披露（顶层 gr_* 与 footprint fp_* 板
        # 框均已绑定，Round VT；仍无段即真缺
        # 板框，不猜几何）。
        board_edge_unknown_count=(
            board_edge_unknown_count + (
                1 if setup_rules.get(
                    "min_copper_edge_clearance", 0.0)
                and not board_edge_segments else 0)),
        root_unknown_count=root_unknown_count,
        board_edge_open_endpoint_count=(
            board_edge_open_endpoint_count),
        board_edge_text_count=board_edge_text_count,
        board_edge_dimension_count=(
            board_edge_dimension_count),
        board_edge_self_intersection_count=(
            board_edge_self_intersection_count),
        board_edge_duplicate_segment_count=(
            board_edge_duplicate_segment_count),
        board_edge_collinear_overlap_count=(
            board_edge_collinear_overlap_count),
        pad_solder_mask_margin_count=(
            pad_solder_mask_margin_count),
        pad_solder_paste_margin_count=(
            pad_solder_paste_margin_count),
        pad_solder_paste_margin_ratio_count=(
            pad_solder_paste_margin_ratio_count),
        pad_margin_unknown_count=(
            pad_margin_unknown_count),
        footprint_solder_mask_margin_count=(
            footprint_solder_mask_margin_count),
        footprint_solder_paste_margin_count=(
            footprint_solder_paste_margin_count),
        footprint_solder_paste_margin_ratio_count=(
            footprint_solder_paste_margin_ratio_count),
        footprint_margin_unknown_count=(
            footprint_margin_unknown_count),
        board_edge_nonzero_stroke_count=(
            board_edge_nonzero_stroke_count),
        pad_roundrect_ratio_unknown_count=(
            pad_roundrect_ratio_unknown_count),
        footprint_clearance_count=(
            footprint_clearance_count),
        footprint_clearance_unknown_count=(
            footprint_clearance_unknown_count),
        pad_clearance_count=pad_clearance_count,
        pad_clearance_unknown_count=(
            pad_clearance_unknown_count),
        pad_layers_unknown_count=(
            pad_layers_unknown_count),
        footprint_layer_unknown_count=(
            footprint_layer_unknown_count),
        footprint_at_unknown_count=(
            footprint_at_unknown_count),
        footprint_at_missing_count=(
            footprint_at_missing_count),
        pad_at_unknown_count=pad_at_unknown_count,
        pad_size_unknown_count=pad_size_unknown_count,
        pad_net_unknown_count=pad_net_unknown_count,
        pad_no_copper_count=pad_no_copper_count,
        board_edge_non_none_fill_count=(
            board_edge_non_none_fill_count),
        pad_rect_delta_unknown_count=(
            pad_rect_delta_unknown_count),
        pad_rect_delta_out_of_range_count=(
            pad_rect_delta_out_of_range_count),
        pad_oval_drill_count=pad_oval_drill_count,
        pad_drill_unknown_count=(
            pad_drill_unknown_count),
        pad_unknown_count=pad_unknown_count,
        footprint_unknown_count=(
            footprint_unknown_count),
        footprint_mount_type_mismatch_count=(
            footprint_mount_type_mismatch_count),
        footprint_unknown_pad_type_count=(
            footprint_unknown_pad_type_count),
        decode_replacement_count=(
            decode_replacement_count),
        version=version,
        generator=generator,
    )


# ---------------------------------------------------------------------------
# 判定入口（复用 check3.scan_elements）
# ---------------------------------------------------------------------------


def check_kicad_pcb(
    file_path: Union[str, Path],
    min_spacing: float = 6.0,
    pour_clearance: float = 6.0,
    track_width: str = CENTRELINE_TRACKS,
) -> list:
    """解析 file_path 并跑 check3 的异网短路/间距判定。

    ``min_spacing`` / ``pour_clearance`` 与 check3 相同（mil）。默认使用
    ``centerline``；需要把 KiCad 的走线宽度纳入铜包络时传
    ``track_width="copper"``。结果条目带 ``kind``（``FOREIGN_NET_SHORT``
    或 ``SPACING_VIOLATION``）与 ``level``（HARD/WARN）。
    """
    board = parse_kicad_pcb(file_path)
    return check_board(board, min_spacing, pour_clearance,
                       track_width)


def check_board(
    board: KicadBoard,
    min_spacing: float = 6.0,
    pour_clearance: float = 6.0,
    track_width: str = CENTRELINE_TRACKS,
) -> list:
    """对已解析的 :class:`KicadBoard` 跑同一套判定。"""
    from .check3 import Polygon as Check3Polygon
    from .check3 import Segment as Check3Segment
    from .check3 import (PourFinding, _anchor, _bbox_gap,
                         _distance, _element_bbox,
                         scan_elements)

    elements = board.to_check3_elements(track_width=track_width)
    # netclass clearance（Round TR）：按最大规则阈值
    # 扫描候选，再逐 finding 以两网规则阈值
    # max(全局, 两网 netclass) 过滤间距项；接触
    # SHORT 恒保留。无 netclass 时与此前逐字一致。
    # Round TS 扩：pad 级 clearance 与差分对
    # diff_pair_gap 同入对阈值。pad 以 primitive_id
    # 定位（同封装同号多实例取最大声明，保守不假
    # 绿）；diff_pair_gap 只在两网互为差分对时计。
    net_clearances = board.net_clearances or {}
    diff_pair_gaps = board.net_diff_pair_gaps or {}
    pad_clearances: dict[str, float] = {}
    for pad in board.pads:
        if pad.clearance_mm is not None:
            primitive = f"pad:{pad.footprint or ''}:{pad.id}"
            pad_clearances[primitive] = max(
                pad_clearances.get(primitive, 0.0),
                pad.clearance_mm * MIL_PER_MM)
    # board setup min_clearance（Round VR）：全局
    # 声明入对阈值取大，此前整段忽略假绿；未声
    # 明/零声明口径不变（零不降低全局门槛）。
    setup_clearance = board.setup_min_clearance or 0.0
    scan_threshold = max(
        [min_spacing, setup_clearance,
         *net_clearances.values(),
         *diff_pair_gaps.values(), *pad_clearances.values()])
    findings = scan_elements(
        elements, scan_threshold, pour_clearance)
    # setup 声明在场即披露（Round VS，VR 交叉
    # 残留）：此前 setup ≤ min_spacing 且无其
    # 余声明时整块跳过，间距 detail 无
    # board_min_clearance——声明在场却不可见，
    # 与 POUR 处 >0 口径不一致。现 setup>0 即
    # 入块披露（对阈值取大口径不变）。
    if net_clearances or diff_pair_gaps or pad_clearances \
            or setup_clearance > 0:
        kept = []
        for finding in findings:
            detail = finding.detail or {}
            net_a = detail.get("net_a") or ""
            net_b = detail.get("net_b") or ""
            pair_gap = 0.0
            if net_a and _diff_pair_counterpart(net_a) == net_b:
                pair_gap = max(
                    diff_pair_gaps.get(net_a, 0.0),
                    diff_pair_gaps.get(net_b, 0.0))
            netclass_value = max(
                net_clearances.get(net_a, 0.0),
                net_clearances.get(net_b, 0.0))
            pad_value = max(
                pad_clearances.get(
                    detail.get("primitive_id_a") or "", 0.0)
                if detail.get("kind_a") == "PAD" else 0.0,
                pad_clearances.get(
                    detail.get("primitive_id_b") or "", 0.0)
                if detail.get("kind_b") == "PAD" else 0.0)
            pair_threshold = max(
                min_spacing, setup_clearance,
                netclass_value, pair_gap, pad_value)
            if finding.kind == "SPACING_VIOLATION" and not (
                    detail.get("clearance", 0.0)
                    < pair_threshold):
                continue
            # netclass 与 pad 声明并存披露（Round
            # UL）：对阈值取大生效此前 detail 只剩
            # threshold，冲突归因无从区分哪项声明
            # 占优。两声明皆在场时逐项披露（同 UK
            # zone 组合口径，不计规则冲突）。
            if finding.kind == "SPACING_VIOLATION" and \
                    netclass_value > 0 and pad_value > 0:
                detail["netclass_clearance"] = netclass_value
                detail["pad_clearance"] = pad_value
            # setup 声明披露（Round VR）：setup 间隙
            # 在场时逐项入 detail，阈值归因可区分
            # 全局声明与 netclass/pad 声明。
            if finding.kind == "SPACING_VIOLATION" and \
                    setup_clearance > 0:
                detail["board_min_clearance"] = \
                    setup_clearance
            # zone priority 降级与声明组合披露
            # （Round UM）：priority WARN 此前 detail
            # 无 netclass/diff 声明值、message 又被
            # 下方间距文案覆写（见下），fill 裁决须
            # 维持的声明间隙无从归因。现降级项逐项
            # 披露声明值，level 仍 WARN（优先级裁决
            # 口径不变）。
            priority_resolved = detail.get("tag") == \
                "zone-priority-resolved"
            if priority_resolved:
                if netclass_value > 0:
                    detail["netclass_clearance"] = \
                        netclass_value
                if pair_gap > 0:
                    detail["diff_pair_gap"] = pair_gap
            # threshold 只写 SPACING_VIOLATION（Round
            # TT，TR 交叉残留）：SHORT 的 detail
            # threshold 还原全局 min_spacing，不被
            # netclass 抬高的 scan_threshold 污染。
            # message 仲裁（Round UM）：此前 SHORT
            # 分支误把 message 覆写成间距文案——声
            # 明在场时接触/重叠与 priority 裁决语
            # 义全丢（实测 priority WARN 与 pad-pad
            # SHORT 皆报「间距 0.000 小于阈值」）。
            # 现 SHORT 保留原 message，SPACING 按对
            # 阈值重写（scan_threshold 为全场最大
            # 声明、非本对阈值），priority 降级项
            # message 明示裁决。
            if finding.kind == "SPACING_VIOLATION":
                detail["threshold"] = pair_threshold
                finding.message = (
                    f"异网间距 {detail.get('clearance', 0.0):.3f} "
                    f"mil 小于阈值 {pair_threshold:g} mil："
                    f"{detail.get('net_a')!r} 的 "
                    f"{detail.get('kind_a')} 与 "
                    f"{detail.get('net_b')!r} 的 "
                    f"{detail.get('kind_b')}")
                if priority_resolved:
                    finding.message += (
                        f"；zone priority "
                        f"{detail.get('zone_priority_a')} 与 "
                        f"{detail.get('zone_priority_b')} "
                        f"不同，fill 按优先级裁决、"
                        f"低优先级被切，待人工复核")
            elif "threshold" in detail:
                detail["threshold"] = max(
                    min_spacing, setup_clearance)
            kept.append(finding)
        findings = kept
    # zone connect_pads clearance（Round TS）：POUR
    # 外框内异网元素假定 anti-pad 余量按 zone 声明
    # 间隙重判降级——声明大于全局 pour_clearance
    # 时余量不足者恢复 HARD（此前误降 WARN 假
    # 绿），声明更小时余量达标者降 WARN（此前误
    # 报 HARD）。filled 实际铜皮（FILL）不适用。
    # netclass clearance 组合（Round UK）：重判余
    # 量要求此前只看 connect_pads 声明（无声明时
    # 只看全局 pour_clearance），两网 netclass 间
    # 隙更大时余量不足仍降 WARN 假绿——connect
    # 0.05mm + netclass 0.2mm、余量 3.9mil 实测
    # WARN。现要求取 connect（仅 PAD）/全局假设
    # 与两网 netclass 对阈值之大，netclass 占优
    # 时 detail 披露两声明值；LINE/VIA 不受
    # connect 约束但受 netclass 约束（Round TT
    # 口径不变）。
    # pad clearance / diff_pair_gap 组合（Round
    # UL）：余量重判此前同样不看异网焊盘 pad 级
    # clearance 与差分对 diff_pair_gap——pad 声明
    # 0.5mm、余量 15.7mil 实测 WARN 假绿（无
    # connect/netclass 时整段不入）。现要求取
    # connect（仅 PAD）/全局假设与 netclass、pad、
    # diff_pair_gap 之大，占优声明逐项 detail
    # 披露；无 connect 时全局假设值同披露（UK
    # 交叉残留）。
    # zone 结构化索引（Round UO，UN 交叉残
    # 留）：connect 余量重判与 priority 声明
    # 披露此前各建一份映射（序号->zone 与
    # "zone:<序号>"->zone），primitive_id 解
    # 析口径分裂。现单一序号索引复用，id 只
    # 在 _zone_from_primitive 一处解析。
    zone_by_index_all = {
        zone_index + 1: zone
        for zone_index, zone in enumerate(board.zones)}

    def _zone_from_primitive(primitive_id):
        parts = str(primitive_id or "").split(":")
        # 段数限定（Round UP，UO 交叉残留）：
        # 现行两段 zone:<序号> 与旧三段形态同认，
        # 四段以上不是本引擎生成的 id，不猜。
        if len(parts) < 2 or len(parts) > 3 \
                or parts[0] != "zone":
            return None
        try:
            return zone_by_index_all.get(int(parts[1]))
        except ValueError:
            return None

    def _zone_index_from_primitive(primitive_id):
        # 逐 zone 标记定位（Round UU）：与
        # _zone_from_primitive 同段数口径，返回
        # zones 序号（0 起），不猜形态返 None。
        parts = str(primitive_id or "").split(":")
        if len(parts) < 2 or len(parts) > 3 \
                or parts[0] != "zone":
            return None
        try:
            index = int(parts[1]) - 1
        except ValueError:
            return None
        return index if 0 <= index < len(board.zones) \
            else None

    zone_by_index = {
        index: zone
        for index, zone in zone_by_index_all.items()
        if not zone.filled and not zone.keepout}
    if zone_by_index and (
            net_clearances or diff_pair_gaps
            or pad_clearances
            # setup 在场即入遍披露（Round VS，VR
            # 交叉残留：此前须 > pour_clearance
            # 才入，setup ≤ base 时声明不可见）。
            or setup_clearance > 0 or any(
                zone.connect_pads_clearance_mm is not None
                for zone in zone_by_index.values())):
        for finding in findings:
            detail = finding.detail or {}
            pour_id = detail.get("pour_id") or ""
            # zone 共享 primitive_id（Round TX）：
            # "zone:<序号>" 两段，旧三段形态同认；
            # 解析复用结构化索引（Round UO），
            # filled/keepout zone 不入余量重判。
            zone = _zone_from_primitive(pour_id)
            if zone is None or zone.filled \
                    or zone.keepout:
                continue
            margin = detail.get("containment_margin")
            # connect_pads 间隙只管焊盘（Round TT，TS
            # 交叉残留）：LINE/VIA 维持全局
            # pour_clearance 口径；detail pour_clearance
            # 只在 FOREIGN_NET_SHORT 且 margin 有效
            # 分支内赋值，不污染其余 finding。
            if finding.kind != "FOREIGN_NET_SHORT" \
                    or margin is None:
                continue
            # priority 裁决不被余量重判覆写（Round
            # UN）：zone-zone priority WARN 的
            # margin 即使可算，fill 按优先级切低
            # 优先级者，connect 余量口径不得把裁
            # 决项翻 HARD 或改 tag。
            if detail.get("tag") == \
                    "zone-priority-resolved":
                continue
            connect_required = None
            if detail.get("foreign_kind") == "PAD" and \
                    zone.connect_pads_clearance_mm is not None:
                connect_required = \
                    zone.connect_pads_clearance_mm * MIL_PER_MM
            base_required = connect_required \
                if connect_required is not None \
                else pour_clearance
            net_a = detail.get("net_a") or ""
            net_b = detail.get("net_b") or ""
            netclass_required = max(
                net_clearances.get(net_a, 0.0),
                net_clearances.get(net_b, 0.0))
            pad_required = max(
                pad_clearances.get(
                    detail.get("primitive_id_a") or "", 0.0)
                if detail.get("kind_a") == "PAD" else 0.0,
                pad_clearances.get(
                    detail.get("primitive_id_b") or "", 0.0)
                if detail.get("kind_b") == "PAD" else 0.0)
            diff_required = 0.0
            if net_a and _diff_pair_counterpart(net_a) == net_b:
                diff_required = max(
                    diff_pair_gaps.get(net_a, 0.0),
                    diff_pair_gaps.get(net_b, 0.0))
            # setup min_clearance 同入余量要求
            # （Round VR）：全局声明大于 connect/
            # 全局假设时余量不足此前降 WARN 假绿。
            required = max(
                base_required, netclass_required,
                pad_required, diff_required,
                setup_clearance)
            if connect_required is None and \
                    not pad_required and not diff_required \
                    and required == base_required:
                # 无 connect/pad/diff 声明且 netclass
                # 不占优：check3 全局假设口径已判，
                # 不改写。setup 声明在场仍披露
                # board_min_clearance（Round VS，VR
                # 交叉残留：与间距处统一 >0 口径，
                # 此前 setup ≤ base 时声明不可见）。
                if setup_clearance > 0:
                    detail["board_min_clearance"] = \
                        setup_clearance
                continue
            detail["pour_clearance"] = required
            if connect_required is not None:
                detail["connect_pads_clearance"] = \
                    connect_required
            else:
                # 全局假设值披露（Round UK 交叉残
                # 留）：netclass/pad/diff 占优无
                # connect 时，此前 detail 只剩占优
                # 值，被取代的全局假设无从归因。
                detail["global_pour_clearance"] = \
                    base_required
            if netclass_required > 0:
                detail["netclass_clearance"] = \
                    netclass_required
            if pad_required > 0:
                detail["pad_clearance"] = pad_required
            if diff_required > 0:
                detail["diff_pair_gap"] = diff_required
            if setup_clearance > 0:
                detail["board_min_clearance"] = \
                    setup_clearance
            # 占优标签相等口径（Round UM，UL 交叉
            # 残留；setup 位次 Round VS 明示，VR
            # 交叉残留）：多声明相等同为 required
            # 时 message 标签按 pad > diff_pair_gap
            # > setup > netclass > connect_pads >
            # 全局假设优先序取一（setup 与 netclass
            # 相等同占优时标签归 setup；setup 须
            # 严格大于 base 才入标签，等于 base
            # 时归 connect/全局，同 netclass 口
            # 径）；detail 逐项披露全部声明值，
            # 标签不承载唯一归因。
            if pad_required >= required and pad_required > 0:
                required_label = (
                    f"pad clearance 间隙 {required:g} mil")
            elif diff_required >= required \
                    and diff_required > 0:
                required_label = (
                    f"diff_pair_gap 间隙 {required:g} mil")
            elif setup_clearance >= required \
                    and setup_clearance > base_required:
                required_label = (
                    f"board setup min_clearance 间隙 "
                    f"{required:g} mil")
            elif netclass_required > base_required:
                required_label = (
                    f"netclass 间隙 {required:g} mil")
            elif connect_required is not None:
                required_label = (
                    f"zone 声明 connect_pads 间隙 "
                    f"{required:g} mil")
            else:
                required_label = (
                    f"全局 pour_clearance 假设 "
                    f"{required:g} mil")
            if margin + 1e-6 >= required:
                finding.level = "WARN"
                detail["level"] = "WARN"
                detail["tag"] = "pour-clearance-assumed"
                detail["pour_clearance_assumed"] = True
                detail["assumed_keepout_mil"] = required
                finding.message = (
                    f"POUR {pour_id!r} 的 "
                    f"{detail.get('pour_net')!r} 铜包络与 "
                    f"{detail.get('foreign_kind')} "
                    f"重叠；按 {required_label} 处理由 "
                    f"fill 意图叠合，待人工复核")
            else:
                finding.level = "HARD"
                detail["level"] = "HARD"
                detail.pop("tag", None)
                detail.pop("pour_clearance_assumed", None)
                detail.pop("assumed_keepout_mil", None)
                finding.message = (
                    f"异网元素 POUR {detail.get('pour_net')!r} "
                    f"与 {detail.get('foreign_kind')} "
                    f"接触/重叠，包络余量 {margin:.3f} mil "
                    f"小于 {required_label}")
    # zone priority 降级与 connect/thermal 声明
    # 组合仲裁（Round UN）：UM 的裁决文案与声明
    # 披露只在 netclass/pad/diff 在场分支内——
    # 只有 connect_pads/thermal 声明（或无声明）
    # 时 priority SPACING message 无裁决文案、
    # detail 无声明值，fill 裁决须维持的间隙无
    # 从归因。现独立 pass：SPACING 裁决项补文
    # 案后缀（已带不重复），两 zone 的 connect/
    # thermal 声明逐侧披露；level/threshold 口
    # 径不变（connect/thermal 不管 zone-zone 间
    # 距，只披露不改判）。
    for finding in findings:
        detail = finding.detail or {}
        if detail.get("tag") != "zone-priority-resolved":
            continue
        for side in ("a", "b"):
            zone = _zone_from_primitive(
                detail.get(f"primitive_id_{side}"))
            if zone is None:
                continue
            if zone.connect_pads_clearance_mm is not None:
                detail[f"connect_pads_clearance_{side}"] = (
                    zone.connect_pads_clearance_mm
                    * MIL_PER_MM)
            if zone.thermal_gap_mm is not None:
                detail[f"thermal_gap_{side}"] = (
                    zone.thermal_gap_mm * MIL_PER_MM)
            if zone.thermal_bridge_width_mm is not None:
                detail[
                    f"thermal_bridge_width_mm_{side}"] = (
                    zone.thermal_bridge_width_mm)
            # min_thickness 声明逐侧披露（Round
            # UO）：UN 披露 connect/thermal 时漏
            # min_thickness，fill 裁决后辐条/最小
            # 铜宽声明无从归因。None 为未声明，
            # 不虚构键；只披露不改判。
            if zone.min_thickness_mm is not None:
                detail[f"min_thickness_mm_{side}"] = (
                    zone.min_thickness_mm)
            # hatch/island/smoothing 声明逐侧披露
            # （Round UP）：此前只计数不入 Zone，
            # priority 裁决后孤岛去留/轮廓平滑/
            # hatch 显示声明无从归因。None 为未
            # 声明/畸形，不虚构键；只披露不改判。
            if zone.hatch_style is not None:
                detail[f"hatch_style_{side}"] = (
                    zone.hatch_style)
            if zone.hatch_pitch_mm is not None:
                detail[f"hatch_pitch_mm_{side}"] = (
                    zone.hatch_pitch_mm)
            if zone.island_removal_mode is not None:
                detail[f"island_removal_mode_{side}"] = (
                    zone.island_removal_mode)
            if zone.island_area_min_mm2 is not None:
                detail[f"island_area_min_mm2_{side}"] = (
                    zone.island_area_min_mm2)
            if zone.smoothing is not None:
                detail[f"smoothing_{side}"] = zone.smoothing
            if zone.smoothing_radius_mm is not None:
                detail[f"smoothing_radius_mm_{side}"] = (
                    zone.smoothing_radius_mm)
            # filled_areas_thickness/attr 声明逐侧
            # 披露（Round UQ）：同 UP，None 为未声
            # 明/畸形，不虚构键；只披露不改判。
            if zone.filled_areas_thickness is not None:
                detail[
                    f"filled_areas_thickness_{side}"] = (
                    zone.filled_areas_thickness)
            if zone.teardrop_type is not None:
                detail[f"teardrop_type_{side}"] = (
                    zone.teardrop_type)
            # name/locked/uuid meta 声明逐侧披露
            # （Round UR）：同 UP/UQ，None 为未声
            # 明/畸形，不虚构键；只披露不改判
            # （locked 不改变 priority 降级口径，
            # 锁定区 fill 是否随裁决由人工复核）。
            if zone.name is not None:
                detail[f"zone_name_{side}"] = zone.name
            if zone.locked is not None:
                detail[f"zone_locked_{side}"] = (
                    zone.locked)
            if zone.uuid is not None:
                detail[f"zone_uuid_{side}"] = zone.uuid
            # net/net_name/layer 声明逐侧披露（Round
            # US）：priority 裁决 detail 此前只有元素
            # 级 net_a/layer_a（单层 id），zone 声明的
            # 多层/通配层集与 net 编号无从归因——多
            # 层 zone 在哪几层被裁决、net_name 与
            # net 编号冲突时以谁为准（编号胜、冲突
            # 计 zone_unknown_net_layer_count）不可见。
            # 现逐侧披露声明 net/编号/层名集；未声明
            # 不虚构键，只披露不改判。
            if zone.net is not None:
                detail[f"zone_net_{side}"] = zone.net
            if zone.net_number is not None:
                detail[f"zone_net_number_{side}"] = (
                    zone.net_number)
            if zone.layer_names:
                detail[f"zone_layers_{side}"] = list(
                    zone.layer_names)
            # outline/filled 层声明逐侧披露（Round
            # UT）：US 披露声明层集，但 filled 实际
            # 落在哪几层、outline 是否在场无从归
            # 因——filled 层与声明层集不一致（改层
            # 未重填）时裁决对象是陈旧铜还是意图
            # 外框不可见。现披露 filled 层名集（声
            # 明序去重）与 outline 在场性；无 filled
            # 不虚构键，只披露不改判。
            filled_layers = list(dict.fromkeys(
                name for name, _ring in zone.filled))
            if filled_layers:
                detail[f"zone_filled_layers_{side}"] = \
                    filled_layers
            if len(zone.outline) >= 3:
                detail[f"zone_outline_present_{side}"] = True
            # 陈旧/面积不一致逐侧披露（Round UU）：
            # 板级计数此前无从归因到裁决对象——
            # filled 点落外框外（层集一致亦陈旧）、
            # 面积比 <0.5/>1 时降级 WARN 的对象是
            # 陈旧铜还是意图不可见。现逐 zone 标记
            # 真值才入 detail，未标记不虚构键，
            # 只披露不改判（计数口径不变）。
            zone_index = _zone_index_from_primitive(
                detail.get(f"primitive_id_{side}"))
            if zone_index is not None:
                if zone_index < len(
                        board.zone_stale_fill_flags) \
                        and board.zone_stale_fill_flags[
                            zone_index]:
                    detail[f"zone_stale_fill_{side}"] = True
                if zone_index < len(
                        board.zone_fill_area_mismatch_flags) \
                        and board.zone_fill_area_mismatch_flags[
                            zone_index]:
                    detail[
                        f"zone_fill_area_mismatch_{side}"] = True
                # 岛重叠/自交逐侧披露（Round UV）：
                # 同 UU 陈旧/面积口径，真值才入
                # detail，未标记不虚构键，只披露
                # 不改判（计数口径不变）。
                if zone_index < len(
                        board.zone_fill_island_overlap_flags) \
                        and board.zone_fill_island_overlap_flags[
                            zone_index]:
                    detail[
                        f"zone_fill_island_overlap_{side}"] = True
                if zone_index < len(
                        board.zone_fill_self_intersecting_flags) \
                        and board.zone_fill_self_intersecting_flags[
                            zone_index]:
                    detail[
                        f"zone_fill_self_intersecting_{side}"] = True
            # 未知层/keepout 限制逐侧披露（Round
            # UW）：声明层不在层表时该层裁决整段
            # 缺席、keepout 未知限制被丢弃后限制
            # 集不完整，此前 detail 只有声明层集
            # 与板级计数无从归因。空集不虚构键，
            # 只披露不改判。
            if zone.unknown_layer_names:
                detail[f"zone_unknown_layers_{side}"] = list(
                    zone.unknown_layer_names)
            if zone.keepout:
                detail[f"zone_keepout_restrictions_{side}"] = \
                    sorted(zone.keepout)
            if zone.keepout_unknown_restrictions:
                detail[
                    f"zone_keepout_unknown_restrictions_{side}"] = \
                    list(zone.keepout_unknown_restrictions)
            # fill/connect_pads 声明与未知形态逐侧
            # 披露（Round UX）：fill yes/no 此前不入
            # detail（裁决对象有铜是声明还是未知值
            # 当 yes 不可见），未知 fill/connect 形
            # 态只有板级计数无从归因到裁决对象，
            # connect 模式（thru_hole_only 等）同
            # 不可见。现 fill 恒披露、模式合法才披
            # 露、未知计数非零才披露，只披露不改
            # 判（未知 fill 保守有铜、畸形 clearance
            # 回退口径不变）。
            detail[f"zone_fill_{side}"] = zone.fill
            if zone.connect_pads_mode is not None:
                detail[f"zone_connect_pads_mode_{side}"] = \
                    zone.connect_pads_mode
            if zone.unknown_fill_count:
                detail[f"zone_unknown_fill_count_{side}"] = \
                    zone.unknown_fill_count
            if zone.unknown_connect_pads_count:
                detail[
                    f"zone_unknown_connect_pads_count_{side}"] = \
                    zone.unknown_connect_pads_count
            # polygon/filled 未知形态逐侧披露
            # （Round UY）：同 UX，未知计数非零才
            # 披露，只披露不改判。
            if zone.unknown_polygon_count:
                detail[
                    f"zone_unknown_polygon_count_{side}"] = \
                    zone.unknown_polygon_count
            # keepout/netclass 未知形态逐侧披露
            # （Round UZ）：keepout 逐区只有未知限
            # 制名集、重复/空/同名重复计数无从归
            # 因；zone 网所属 netclass 声明畸形
            # （规则被跳过/首畸形）时裁决间隙依据
            # 不可见。非零才披露，只披露不改判。
            if zone.unknown_keepout_count:
                detail[
                    f"zone_unknown_keepout_count_{side}"] = \
                    zone.unknown_keepout_count
            netclass_unknown = \
                board.netclass_unknown_by_net.get(
                    zone.net or "", 0)
            if netclass_unknown:
                detail[
                    f"zone_netclass_unknown_count_{side}"] = \
                    netclass_unknown
        if finding.kind == "SPACING_VIOLATION" and \
                "fill 按优先级裁决" not in finding.message:
            finding.message += (
                f"；zone priority "
                f"{detail.get('zone_priority_a')} 与 "
                f"{detail.get('zone_priority_b')} "
                f"不同，fill 按优先级裁决、"
                f"低优先级被切，待人工复核")
    # zone-zone 非裁决项逐侧披露（Round VL）：
    # priority 降级（tag zone-priority-resolved）
    # 已有逐侧披露，但两区分离间距违 diff_pair_
    # gap、或 filled 实际铜重叠 SHORT（priority
    # 不裁决）时 detail 无 priority/diff_pair_
    # gap/netclass unknown 归因——内联空白网名
    # 计数（VK 回退绑定）只在板级、逐区查无，
    # 间距阈值由哪项声明抬高不可见。现两 primitive
    # 均为 zone 者逐侧补 priority、差分对
    # diff_pair_gap、netclass unknown（非零），
    # 只披露不改判；已披露键不覆写。
    # 账本语义（VM，VL 交叉残留注释）：zone_
    # netclass_unknown_count_{a,b} 是该网的
    # per-net 总账（内联空白/空名回退绑定、
    # netclass 声明畸形摊派、跨类冲突精确归
    # 因之和），不是本 zone 单次出现计数；同
    # 网多条 finding 重复带同一总账，跨 finding
    # 求和会重复计。diff_pair_width 同理为差
    # 分对声明值披露（VM），不参与间距判定。
    for finding in findings:
        detail = finding.detail or {}
        zone_a = _zone_from_primitive(
            detail.get("primitive_id_a"))
        zone_b = _zone_from_primitive(
            detail.get("primitive_id_b"))
        if zone_a is None or zone_b is None:
            continue
        for side, zone in (("a", zone_a), ("b", zone_b)):
            detail.setdefault(
                f"zone_priority_{side}", zone.priority)
            netclass_unknown = \
                board.netclass_unknown_by_net.get(
                    zone.net or "", 0)
            if netclass_unknown:
                detail.setdefault(
                    f"zone_netclass_unknown_count_{side}",
                    netclass_unknown)
            # via 规则逐侧披露（Round VN）：同
            # diff_pair_width 口径，zone 网声明
            # via_dia/via_drill 时逐侧带值（内联
            # 空白回退绑定后规则照常生效，逐区
            # 查无此前只剩板级 unknown 总账）。
            # 只披露不参与间距判定。
            via_dia = (board.net_via_dias or {}).get(
                zone.net or "", 0.0)
            if via_dia > 0:
                detail.setdefault(
                    f"via_dia_{side}", via_dia)
            via_drill = (board.net_via_drills or {}).get(
                zone.net or "", 0.0)
            if via_drill > 0:
                detail.setdefault(
                    f"via_drill_{side}", via_drill)
            # microvia 规则逐侧披露（Round VQ）：
            # 同 via 口径，zone 网声明 microvia_
            # dia/microvia_drill 时逐侧带值，内联
            # 空白回退绑定后规则是否生效逐区可
            # 查。只披露不参与间距判定。
            microvia_dia = (
                board.net_microvia_dias or {}).get(
                    zone.net or "", 0.0)
            if microvia_dia > 0:
                detail.setdefault(
                    f"microvia_dia_{side}", microvia_dia)
            microvia_drill = (
                board.net_microvia_drills or {}).get(
                    zone.net or "", 0.0)
            if microvia_drill > 0:
                detail.setdefault(
                    f"microvia_drill_{side}",
                    microvia_drill)
            # clearance 逐侧披露（Round VO）：同
            # via/diff_pair_width 口径，zone 网
            # 声明 netclass clearance 时逐侧带
            # 值。此前 zone-zone 间距 detail 只
            # 剩取大 threshold（netclass_
            # clearance 最大值仅 pad 共存或
            # priority 裁决时披露），两网声明
            # 不对称（HV 0.5/GND 0.2）时哪侧
            # 抬高门槛、内联空白回退绑定后规
            # 则是否生效逐区查无。只披露不改
            # 判；零声明不虚构键（clearance 零
            # 为合法最小值、与未声明同不带键，
            # threshold 口径不变）。
            # zone.net 空跳过查表（Round VP，VO
            # 交叉残留）：空网名 zone 以 "" 键查
            # net_clearances 会误绑 add_net ""
            # 声明的 clearance 到无名区，逐侧披
            # 露归因错误；空网不查不披露。
            clearance = net_clearances.get(
                zone.net, 0.0) if zone.net else 0.0
            if clearance > 0:
                detail.setdefault(
                    f"clearance_{side}", clearance)
            # track_width 逐侧披露（Round VP）：
            # 同 via/clearance 口径，zone 网声明
            # netclass track_width 时逐侧带值。
            # 此前 zone-zone detail 有 via_dia/
            # via_drill/clearance/diff_pair_width
            # 逐侧/逐对披露，唯 track_width 缺席
            # ——内联空白回退绑定后线宽规则是否
            # 生效、两网声明不对称（HV 0.4/GND
            # 0.25）逐区查无，只剩板级 unknown
            # 总账。只披露不参与间距判定；未声
            # 明不虚构键。
            track_width = (board.net_track_widths
                           or {}).get(zone.net, 0.0) \
                if zone.net else 0.0
            if track_width > 0:
                detail.setdefault(
                    f"track_width_{side}", track_width)
        net_a = detail.get("net_a") or ""
        net_b = detail.get("net_b") or ""
        if net_a and _diff_pair_counterpart(net_a) == net_b:
            pair_gap = max(
                diff_pair_gaps.get(net_a, 0.0),
                diff_pair_gaps.get(net_b, 0.0))
            if pair_gap > 0:
                detail.setdefault("diff_pair_gap", pair_gap)
            pair_width = max(
                (board.net_diff_pair_widths or {}).get(
                    net_a, 0.0),
                (board.net_diff_pair_widths or {}).get(
                    net_b, 0.0))
            if pair_width > 0:
                detail.setdefault(
                    "diff_pair_width", pair_width)
    # netclass 线宽（Round TS）：走线（含 arc 采样段，
    # 同 identifier 前缀只报一条）窄于声明
    # track_width（差分对网另比 diff_pair_width 取
    # 大）此前整段忽略假绿，现报
    # TRACK_WIDTH_VIOLATION。等宽不报。
    track_widths = board.net_track_widths or {}
    diff_pair_widths = board.net_diff_pair_widths or {}
    # setup min_track_width（Round VR）：全局线宽
    # 下限入 required 取大，此前整段忽略假绿。
    setup_track_width = board.setup_min_track_width or 0.0
    if track_widths or diff_pair_widths \
            or setup_track_width:
        seen_width = set()
        for trace in board.traces:
            required = max(
                track_widths.get(trace.net, 0.0),
                diff_pair_widths.get(trace.net, 0.0),
                setup_track_width)
            if not required:
                continue
            width_mil = trace.width_mm * MIL_PER_MM
            if width_mil >= required - 1e-6:
                continue
            group = trace.identifier.rsplit(":", 1)[0] \
                if trace.identifier.startswith("arc:") \
                else trace.identifier
            if group in seen_width:
                continue
            seen_width.add(group)
            # 声明逐项披露（Round VM）：threshold
            # 此前只剩 track_width/diff_pair_width
            # 取大结果，内联空白网名回退绑定计数
            # 只在板级——哪项声明抬高门槛、该网
            # 有无空白名回退无从归因。现非零逐项
            # 入 detail（netclass_unknown_count
            # 同 zone 账本 per-net 总账语义），判
            # 定与 threshold 不变。
            width_detail = {
                "kind_a": "LINE",
                "primitive_id_a": trace.identifier,
                "net_a": trace.net,
                "layer": trace.layer,
                "width": round(width_mil, 3),
                "threshold": required,
            }
            if track_widths.get(trace.net, 0.0) > 0:
                width_detail["track_width"] = \
                    track_widths[trace.net]
            if diff_pair_widths.get(trace.net, 0.0) > 0:
                width_detail["diff_pair_width"] = \
                    diff_pair_widths[trace.net]
            if setup_track_width > 0:
                width_detail["board_min_track_width"] = \
                    setup_track_width
            netclass_unknown = \
                board.netclass_unknown_by_net.get(
                    trace.net, 0)
            if netclass_unknown:
                width_detail["netclass_unknown_count"] = \
                    netclass_unknown
            findings.append(PourFinding(
                "TRACK_WIDTH_VIOLATION",
                f"走线 {trace.identifier!r}（{trace.net!r}）"
                f"线宽 {width_mil:.3f} mil 小于声明 "
                f"{required:g} mil",
                net=trace.net,
                x=trace.start.x * MIL_PER_MM,
                y=trace.start.y * MIL_PER_MM,
                level="HARD",
                detail=width_detail))
    # netclass via 规则（Round TT）：via_dia /
    # via_drill 声明此前整段忽略，小于声明的过孔
    # 外径/钻孔假绿，现报 VIA_DIAMETER_VIOLATION /
    # VIA_DRILL_VIOLATION。等值不报；钻孔未声明不猜。
    via_dias = board.net_via_dias or {}
    via_drills = board.net_via_drills or {}
    microvia_dias = board.net_microvia_dias or {}
    microvia_drills = board.net_microvia_drills or {}
    # setup min_via_*（Round VR）：全局 via 下限
    # 入 required 取大（micro via 不受约束，同
    # VQ 分流），此前整段忽略假绿。
    setup_via_dia = board.setup_min_via_diameter or 0.0
    setup_via_drill = board.setup_min_via_drill or 0.0
    # setup min_microvia_*（Round VS）：全局
    # microvia 下限入 micro via required 取大
    # （通孔不受约束，分流反向同 VQ），此前
    # 整段忽略假绿。
    setup_microvia_dia = \
        board.setup_min_microvia_diameter or 0.0
    setup_microvia_drill = \
        board.setup_min_microvia_drill or 0.0
    if via_dias or via_drills or microvia_dias \
            or microvia_drills or setup_via_dia \
            or setup_via_drill or setup_microvia_dia \
            or setup_microvia_drill:
        for via in board.vias:
            # micro 分流（Round VQ）：micro via 只
            # 按 microvia_* 判定（无声明不回退
            # via_*，此前按通孔规则假 HARD/假
            # 绿）；blind/buried/通孔按 via_*。
            is_micro = via.via_type == "micro"
            dia_table = microvia_dias if is_micro \
                else via_dias
            drill_table = microvia_drills if is_micro \
                else via_drills
            # 声明逐项披露（Round VN）：同 VM
            # track-width 口径，detail 此前只剩
            # 本项 threshold，配对声明（via_dia
            # 与 via_drill 哪项在场）与内联空白
            # 网名回退计数逐网多少全不可见。现
            # 非零逐项入 detail（netclass_
            # unknown_count 同 zone 账本 per-net
            # 总账语义），判定不变。
            def via_detail(via=via):
                detail = {
                    "kind_a": "VIA",
                    "primitive_id_a": f"via:{via.net_number}",
                    "net_a": via.net,
                    "layer": (via.copper_layer_ids[0]
                              if via.copper_layer_ids
                              else None),
                }
                if via.via_type:
                    detail["via_type"] = via.via_type
                if via_dias.get(via.net, 0.0) > 0:
                    detail["via_dia"] = via_dias[via.net]
                if via_drills.get(via.net, 0.0) > 0:
                    detail["via_drill"] = \
                        via_drills[via.net]
                if microvia_dias.get(via.net, 0.0) > 0:
                    detail["microvia_dia"] = \
                        microvia_dias[via.net]
                if microvia_drills.get(via.net, 0.0) > 0:
                    detail["microvia_drill"] = \
                        microvia_drills[via.net]
                if via.via_type != "micro":
                    if setup_via_dia > 0:
                        detail["board_min_via_diameter"] = \
                            setup_via_dia
                    if setup_via_drill > 0:
                        detail["board_min_via_drill"] = \
                            setup_via_drill
                else:
                    if setup_microvia_dia > 0:
                        detail[
                            "board_min_microvia_diameter"
                        ] = setup_microvia_dia
                    if setup_microvia_drill > 0:
                        detail[
                            "board_min_microvia_drill"
                        ] = setup_microvia_drill
                netclass_unknown = \
                    board.netclass_unknown_by_net.get(
                        via.net, 0)
                if netclass_unknown:
                    detail["netclass_unknown_count"] = \
                        netclass_unknown
                return detail

            required_dia = max(
                dia_table.get(via.net, 0.0),
                setup_microvia_dia if is_micro
                else setup_via_dia)
            dia_mil = via.diameter_mm * MIL_PER_MM
            if required_dia and dia_mil < required_dia - 1e-6:
                findings.append(PourFinding(
                    "VIA_DIAMETER_VIOLATION",
                    f"过孔（{via.net!r}）"
                    f"外径 {dia_mil:.3f} mil 小于声明 "
                    f"{required_dia:g} mil",
                    net=via.net,
                    x=via.center.x * MIL_PER_MM,
                    y=via.center.y * MIL_PER_MM,
                    level="HARD",
                    detail={
                        **via_detail(),
                        "diameter": round(dia_mil, 3),
                        "threshold": required_dia,
                    }))
            required_drill = max(
                drill_table.get(via.net, 0.0),
                setup_microvia_drill if is_micro
                else setup_via_drill)
            if required_drill and via.drill_mm is not None:
                drill_mil = via.drill_mm * MIL_PER_MM
                if drill_mil < required_drill - 1e-6:
                    findings.append(PourFinding(
                        "VIA_DRILL_VIOLATION",
                        f"过孔（{via.net!r}）"
                        f"钻孔 {drill_mil:.3f} mil 小于 "
                        f"netclass 声明 {required_drill:g} mil",
                        net=via.net,
                        x=via.center.x * MIL_PER_MM,
                        y=via.center.y * MIL_PER_MM,
                        level="HARD",
                        detail={
                            **via_detail(),
                            "drill": round(drill_mil, 3),
                            "threshold": required_drill,
                        }))
    # thermal bridge（Round TT）：辐条宽窄于 zone
    # min_thickness 时编辑器不生成辐条、热焊盘连接
    # 意图失效，现报 THERMAL_BRIDGE_WIDTH_VIOLATION。
    # thermal_gap 是同网热焊盘间隙，不改异网
    # anti-pad 余量口径（connect_pads clearance）。
    for zone_index, zone in enumerate(board.zones):
        bridge = zone.thermal_bridge_width_mm
        thickness = zone.min_thickness_mm
        if bridge is None or thickness is None \
                or zone.keepout:
            continue
        if not (math.isfinite(bridge)
                and math.isfinite(thickness)):
            continue
        if bridge >= thickness - 1e-9:
            continue
        findings.append(PourFinding(
            "THERMAL_BRIDGE_WIDTH_VIOLATION",
            f"zone:{zone_index + 1}（{zone.net!r}）thermal "
            f"bridge 宽 {bridge:g} mm 小于 min_thickness "
            f"{thickness:g} mm，辐条不生成",
            net=zone.net,
            level="HARD",
            detail={
                "kind_a": "POUR",
                "primitive_id_a": f"zone:{zone_index + 1}",
                "net_a": zone.net,
                "layer": (zone.layer_names[0]
                          if zone.layer_names else None),
                # 单位标注统一（Round TU，TT 交叉残
                # 留）：此前 bridge/thickness 为 mm、
                # threshold 为 mil 同 dict 混用。现键
                # 名带单位后缀，数值口径不变。
                "thermal_bridge_width_mm": bridge,
                "min_thickness_mm": thickness,
                "threshold_mil": thickness * MIL_PER_MM,
            }))
    # keepout 区（Round TP）：限制项 not_allowed 的铜元素
    # 与区多边形同层接触/重叠即 KEEPOUT_VIOLATION；
    # 此前 keepout 整段不可见。footprints 限制以焊盘
    # 铜皮为代理（封装本体几何不在本模块）。
    restriction_kinds = {
        "tracks": {"LINE"}, "vias": {"VIA"}, "pads": {"PAD"},
        "copperpour": {"POUR", "FILL"}, "footprints": {"PAD"},
    }
    layer_id_by_name = {layer.name: layer.id
                        for layer in board.layers if layer.is_copper}
    # keepout 合并口径（Round TR 文档化，TQ 交叉
    # 残留）：同一图元、同一限制集的多个 keepout
    # 区（含通配多层展开、重复区）合并为一条
    # KEEPOUT_VIOLATION，detail.layer 取首个命中
    # 层；限制集不同才分开报。
    seen_keepout = set()
    for zone_index, zone in enumerate(board.zones):
        if not zone.keepout or len(zone.outline) < 3:
            continue
        banned = set().union(*(
            restriction_kinds.get(name, set())
            for name in zone.keepout)) if zone.keepout else set()
        if not banned:
            continue
        points = tuple(
            (point.x * MIL_PER_MM, point.y * MIL_PER_MM)
            for point in zone.outline)
        # "*.Cu" 通配展开全部铜层（Round TQ）。
        zone_layers = []
        for name in zone.layer_names:
            zone_layers.extend(layer_id_by_name
                               if name == "*.Cu" else [name])
        for layer_name in zone_layers:
            layer_id = layer_id_by_name.get(layer_name)
            if layer_id is None:
                continue
            keepout_element = Check3Polygon(
                "", points, layer_id,
                f"keepout:{zone_index + 1}", "KEEPOUT",
                (layer_id,))
            for element in elements:
                if element.kind not in banned:
                    continue
                element_layers = set(element.layers) or (
                    {element.layer} if element.layer is not None
                    else set())
                if layer_id not in element_layers:
                    continue
                if _distance(element, keepout_element) <= 1e-6:
                    # keepout finding 去重（Round TQ，TP
                    # 交叉残留）：通配多层/重复区同元素
                    # 只报一条。去重键带网名与锚点
                    # （Round TZ）：pad primitive_id 是
                    # pad:<封装名>:<脚号>，同封装多实例
                    # 同脚号此前共用键——第二实例落另
                    # 一 keepout 区的违规被吞。POUR/FILL
                    # 岛组共享 id 口径不变（TX/TY），仍
                    # 只按 id 合并；padstack 同焊盘逐层
                    # 元素锚点/网名相同，仍合并一条。
                    anchor = _anchor(element)
                    # 锚点取精确坐标（Round UA，TZ 交叉
                    # 残留）：此前 round 到 0.001 mil，
                    # 同封装同脚号同网两实例锚点相距
                    # 小于舍入粒度时仍共用去重键、第二
                    # 实例违规被吞。同焊盘逐层元素锚点
                    # 精确相同，合并口径不变。
                    dedup_key = (
                        element.kind,
                        element.primitive_id,
                        tuple(sorted(zone.keepout)),
                        None if element.kind in (
                            "POUR", "FILL") else (
                            element.net,
                            anchor[0],
                            anchor[1]))
                    if dedup_key in seen_keepout:
                        continue
                    seen_keepout.add(dedup_key)
                    # priority/fill 声明披露（Round
                    # UO）：keepout 限制不被 zone
                    # priority 裁决（与 zone-zone
                    # 外框重叠降 WARN 口径不同），
                    # 此前 detail 无两区 priority/
                    # fill 声明，HARD 归因易误读为
                    # 裁决漏判。现逐项披露，判定
                    # 不变；文案只在两 priority 不
                    # 同（裁决本可生效形态）时明示。
                    element_priority = getattr(
                        element, "zone_priority", None)
                    keepout_message = (
                        f"{element.kind} "
                        f"{element.primitive_id!r}"
                        f"（{element.net!r}）落入 keepout 区"
                        f"（层 {layer_name}，限制 "
                        f"{sorted(zone.keepout)}）")
                    if element_priority is not None \
                            and element_priority \
                            != zone.priority:
                        keepout_message += (
                            f"；zone priority "
                            f"{element_priority} 与 "
                            f"{zone.priority} 不同亦不"
                            f"裁决 keepout 限制")
                    findings.append(PourFinding(
                        "KEEPOUT_VIOLATION",
                        keepout_message,
                        net=element.net, x=anchor[0], y=anchor[1],
                        level="HARD",
                        detail={
                            "kind_a": element.kind,
                            "primitive_id_a": element.primitive_id,
                            "net_a": element.net,
                            "layer": layer_name,
                            "keepout_restrictions":
                                sorted(zone.keepout),
                            "keepout_zone_priority":
                                zone.priority,
                            "keepout_zone_fill": zone.fill,
                            **({
                                "keepout_unknown_restrictions":
                                    list(zone
                                         .keepout_unknown_restrictions)}
                               if zone
                               .keepout_unknown_restrictions
                               else {}),
                            **({
                                "keepout_unknown_layers":
                                    list(zone.unknown_layer_names)}
                               if zone.unknown_layer_names
                               else {}),
                            **({
                                "zone_priority_a":
                                    element_priority}
                               if element_priority
                               is not None else {}),
                        }))
    # setup min_copper_edge_clearance（Round
    # VS）：铜元素到 Edge.Cuts 板框段距离小
    # 于声明边距此前整段忽略假绿（焊盘压板
    # 边零 finding），现报
    # COPPER_EDGE_CLEARANCE_VIOLATION。POUR
    # 外框是意图轮廓（常贴板边）不判、FILL
    # 实铜照判；同图元多层/弧段组去重同
    # keepout 口径。无板框段时解析期已计
    # board_edge_unknown_count 披露不猜。
    edge_clearance = \
        board.setup_min_copper_edge_clearance or 0.0
    if edge_clearance > 0 and board.board_edge_segments:
        edge_elements = [
            Check3Segment(
                "", (first.x * MIL_PER_MM,
                     first.y * MIL_PER_MM),
                (second.x * MIL_PER_MM,
                 second.y * MIL_PER_MM),
                None, f"edge:{index + 1}", "EDGE",
                (), 0.0)
            for index, (first, second) in enumerate(
                board.board_edge_segments)]
        # 包围盒预筛（Round VT，VS 交叉残留）：
        # 圆板框采样段数千 × 铜元素全对精确距
        # 离大板约 22s。包围盒间隔是精确距离
        # 下界，≥ 声明边距者不可能违规，先筛
        # 后算，判定不变。
        edge_boxes = [_element_bbox(edge)
                      for edge in edge_elements]
        seen_edge = set()
        for element in elements:
            if element.kind == "POUR":
                continue
            element_box = _element_bbox(element)
            candidates = [
                edge for edge, box in zip(
                    edge_elements, edge_boxes)
                if _bbox_gap(element_box, box)
                < edge_clearance]
            if not candidates:
                continue
            gap = min(
                _distance(element, edge)
                for edge in candidates)
            if not math.isfinite(gap) \
                    or gap >= edge_clearance - 1e-6:
                continue
            anchor = _anchor(element)
            group = element.primitive_id.rsplit(
                ":", 1)[0] \
                if element.primitive_id.startswith(
                    "arc:") else element.primitive_id
            dedup_key = (
                element.kind, group,
                None if element.kind == "FILL" else (
                    element.net, anchor[0], anchor[1]))
            if dedup_key in seen_edge:
                continue
            seen_edge.add(dedup_key)
            findings.append(PourFinding(
                "COPPER_EDGE_CLEARANCE_VIOLATION",
                f"{element.kind} "
                f"{element.primitive_id!r}"
                f"（{element.net!r}）铜到板边距离 "
                f"{gap:.3f} mil 小于声明 "
                f"{edge_clearance:g} mil",
                net=element.net, x=anchor[0],
                y=anchor[1], level="HARD",
                detail={
                    "kind_a": element.kind,
                    "primitive_id_a": group,
                    "net_a": element.net,
                    "layer": element.layer,
                    "gap": round(gap, 3),
                    "threshold": edge_clearance,
                    "board_min_copper_edge_clearance":
                        edge_clearance,
                }))
    # setup min_hole_to_hole/min_hole_clearance
    # （Round VT）：孔边距/孔铜距声明此前整段
    # 静默假绿，现报 HOLE_TO_HOLE_VIOLATION /
    # HOLE_CLEARANCE_VIOLATION。孔表取 pad/via
    # 钻孔；oval 长圆孔胶囊入表（Round VZ：
    # 长轴段端点±(|w-h|/2) 沿焊盘本地长轴、
    # 半径短边/2，offset 孔心偏移与镜像/旋
    # 转变换同 pad transform 口径，段段距离
    # 精确不猜等效圆）；孔铜距只判异网铜，
    # POUR 外框不判、FILL 照判（同铜边距口
    # 径），同图元组去重。孔表项：(中心x,
    # 中心y, 半径, 网, id, 段端a, 段端b, 伸
    # 展半径) mil，圆孔段端同中心。
    hole_to_hole = board.setup_min_hole_to_hole or 0.0
    hole_clearance = \
        board.setup_min_hole_clearance or 0.0
    if hole_to_hole > 0 or hole_clearance > 0:
        from .check3 import _segment_segment_distance
        holes = []
        for pad in board.pads:
            if pad.drill_oval is not None:
                oval_w, oval_h = pad.drill_oval
                radius = min(oval_w, oval_h) \
                    * MIL_PER_MM / 2.0
                half_axis = abs(oval_w - oval_h) / 2.0
                axis = (half_axis, 0.0) \
                    if oval_w >= oval_h else \
                    (0.0, half_axis)
            elif pad.drill and pad.drill > 0:
                radius = pad.drill * MIL_PER_MM / 2.0
                axis = (0.0, 0.0)
            else:
                continue
            offset = pad.drill_offset or Point(0.0, 0.0)

            def _hole_point(local, pad=pad,
                            offset=offset):
                x = offset.x + local[0]
                y = offset.y + local[1]
                if pad.footprint_mirrored:
                    y = -y
                angle = pad.pad_angle \
                    + pad.footprint_angle
                if abs(angle) > 1e-12:
                    rad = math.radians(angle)
                    cos_r, sin_r = math.cos(rad), \
                        math.sin(rad)
                    x, y = (x * cos_r - y * sin_r,
                            x * sin_r + y * cos_r)
                return (pad.at.x * MIL_PER_MM
                        + x * MIL_PER_MM,
                        pad.at.y * MIL_PER_MM
                        + y * MIL_PER_MM)

            center = _hole_point((0.0, 0.0))
            end_a = _hole_point(
                (-axis[0], -axis[1]))
            end_b = _hole_point(axis)
            extent = math.hypot(
                end_b[0] - center[0],
                end_b[1] - center[1]) + radius
            holes.append((
                center[0], center[1], radius,
                pad.net or "",
                f"pad:{pad.footprint or ''}:{pad.id}",
                end_a, end_b, extent))
        for via in board.vias:
            if via.drill_mm and via.drill_mm > 0:
                center = (
                    via.center.x * MIL_PER_MM,
                    via.center.y * MIL_PER_MM)
                radius = via.drill_mm \
                    * MIL_PER_MM / 2.0
                holes.append((
                    center[0], center[1], radius,
                    via.net or "",
                    f"via:{via.net_number}",
                    center, center, radius))
        if hole_to_hole > 0 and len(holes) > 1:
            ordered = sorted(holes, key=lambda h: h[0])
            max_extent = max(h[7] for h in ordered)
            for i, first in enumerate(ordered):
                for second in ordered[i + 1:]:
                    if second[0] - first[0] >= \
                            first[7] + max_extent \
                            + hole_to_hole:
                        break
                    gap = _segment_segment_distance(
                        first[5], first[6],
                        second[5], second[6]) \
                        - first[2] - second[2]
                    if gap >= hole_to_hole - 1e-6:
                        continue
                    findings.append(PourFinding(
                        "HOLE_TO_HOLE_VIOLATION",
                        f"孔 {first[4]!r} 与 {second[4]!r} "
                        f"孔边距 {gap:.3f} mil 小于声明 "
                        f"{hole_to_hole:g} mil",
                        net=first[3] or None,
                        x=first[0], y=first[1],
                        level="HARD",
                        detail={
                            "kind_a": "HOLE",
                            "primitive_id_a": first[4],
                            "net_a": first[3],
                            "kind_b": "HOLE",
                            "primitive_id_b": second[4],
                            "net_b": second[3],
                            "gap": round(gap, 3),
                            "threshold": hole_to_hole,
                            "board_min_hole_to_hole":
                                hole_to_hole,
                        }))
        if hole_clearance > 0 and holes:
            from .check3 import Circle as Check3Circle
            from .check3 import Segment as Check3Segment
            seen_hole = set()
            element_boxes = [_element_bbox(element)
                             for element in elements]
            for hx, hy, hr, hnet, hid, end_a, end_b, \
                    extent in holes:
                # oval 胶囊以宽 2r 的 Segment 入
                # _distance（Round VZ）：段铜包络
                # 即胶囊精确距离；圆孔同旧 Circle。
                hole_circle = Check3Segment(
                    hnet, end_a, end_b, 0, hid,
                    "HOLE", (0,), width=2.0 * hr) \
                    if end_a != end_b else \
                    Check3Circle(
                        hnet, (hx, hy), hr, 0, hid,
                        "HOLE", (0,))
                hole_box = (hx - extent, hy - extent,
                            hx + extent, hy + extent)
                for element, element_box in zip(
                        elements, element_boxes):
                    # element.net 归一空串再比同网
                    # （Round VU，VT 交叉残留）：
                    # zone FILL 等元素 net 可为
                    # None，未连接孔 hnet 为空串，
                    # 直比不等会把同为未连接的铜
                    # 误判孔铜距。
                    if element.kind == "POUR" \
                            or (element.net or "") == hnet:
                        continue
                    # 包围盒预筛同铜边距口径
                    # （Round VT）。
                    if _bbox_gap(element_box, hole_box) \
                            >= hole_clearance:
                        continue
                    gap = _distance(element, hole_circle)
                    if not math.isfinite(gap) \
                            or gap >= hole_clearance - 1e-6:
                        continue
                    group = element.primitive_id.rsplit(
                        ":", 1)[0] \
                        if element.primitive_id.startswith(
                            "arc:") else \
                        element.primitive_id
                    dedup_key = (
                        hid, element.kind, group,
                        None if element.kind == "FILL"
                        else element.net)
                    if dedup_key in seen_hole:
                        continue
                    seen_hole.add(dedup_key)
                    findings.append(PourFinding(
                        "HOLE_CLEARANCE_VIOLATION",
                        f"孔 {hid!r}（{hnet!r}）到异网铜 "
                        f"{element.kind} "
                        f"{element.primitive_id!r}"
                        f"（{element.net!r}）距离 "
                        f"{gap:.3f} mil 小于声明 "
                        f"{hole_clearance:g} mil",
                        net=hnet or None, x=hx, y=hy,
                        level="HARD",
                        detail={
                            "kind_a": "HOLE",
                            "primitive_id_a": hid,
                            "net_a": hnet,
                            "kind_b": element.kind,
                            "primitive_id_b": group,
                            "net_b": element.net,
                            "layer": element.layer,
                            "gap": round(gap, 3),
                            "threshold": hole_clearance,
                            "board_min_hole_clearance":
                                hole_clearance,
                        }))
    # setup min_annular_width（Round VU）：环宽
    # 声明此前整段静默假绿，现报
    # ANNULAR_WIDTH_VIOLATION。via 环宽=
    # (外径-钻孔)/2；通孔焊盘=(短边-钻孔)/2
    # （padstack 逐层取最小短边保守口径）。
    # NPTH 无铜环、smd 无环、custom 锚点尺寸
    # 非铜外廓不判；钻孔未声明不猜。等值不报。
    # padstack 短边只取铜层（Round VV，VU 交
    # 叉残留）：F.Mask 等非铜/未识别层尺寸此
    # 前参与取小、铜环合格亦假 HARD；现只认
    # 焊盘铜层名与 "*.Cu" 通配（同元素展开口
    # 径），非铜层不参与。connect 焊盘同 smd
    # 排除（金手指无电镀环，带 drill 亦不判，
    # 口径明示）。via drill 缺失/零同焊盘侧
    # 守卫跳过不猜（drill=0 非真孔，环宽按
    # 外径/2 判定是假 HARD）。
    # oval/offset 环宽逐轴（Round VZ）：环宽=
    # min((w-dw)/2-|ox|, (h-dh)/2-|oy|)（圆孔
    # dw=dh=drill，padstack 铜层逐层同式取
    # 小）；此前 oval 整孔消失、offset 静默，
    # 小环全假绿。detail diameter/drill 圆孔
    # 同旧口径（短边/钻孔），oval 另带
    # drill_oval 双维披露。oval detail 逐轴
    # （Round WA，VZ 交叉残留）：diameter/
    # drill 单值（短边/长轴）无法复算逐轴环
    # 宽，现另带 diameter_oval（铜层逐轴最
    # 小尺寸）与 annular_width_axes（逐轴环
    # 宽，annular_width 为其小者）；offset
    # 非零另带 drill_offset 双维。
    # diameter_oval 跨层包络口径明示（Round
    # WB，WA 交叉残留）：逐轴最小分别取自焊
    # 盘本体尺寸与各铜层 padstack 尺寸，双轴
    # 最小可来自不同层，diameter_oval 是逐
    # 轴跨层包络、未必对应任一单层实际尺
    # 寸；与 ring_axes 同源逐轴取小，故
    # (diameter_oval[i]-drill_oval[i])/2-
    # |offset_i| 逐轴精确复算 annular_width_
    # axes[i]，消费方不得按单层外形解读。
    annular_width = board.setup_min_annular_width or 0.0
    if annular_width > 0:
        annular_items = []
        for via in board.vias:
            if via.drill_mm is not None \
                    and via.drill_mm > 0:
                annular_items.append((
                    "VIA", f"via:{via.net_number}",
                    via.net, via.center,
                    (via.diameter_mm
                     - via.drill_mm) / 2.0,
                    via.diameter_mm, via.drill_mm,
                    None, None, None))
        for pad in board.pads:
            if pad.shape == "custom" \
                    or pad.pad_type in (
                        "np_thru_hole", "smd",
                        "connect"):
                continue
            if pad.drill_oval is not None:
                drill_w, drill_h = pad.drill_oval
            elif pad.drill and pad.drill > 0:
                drill_w = drill_h = pad.drill
            else:
                continue
            offset = pad.drill_offset or Point(0.0, 0.0)
            sizes = [pad.size]
            for _layer, _shape, _size in \
                    pad.padstack_layers:
                if _layer != "*.Cu" and _layer \
                        not in pad.copper_layer_names:
                    continue
                sizes.append(_size)
            ring_axes = (
                min((size_w - drill_w) / 2.0
                    - abs(offset.x)
                    for size_w, _size_h in sizes),
                min((size_h - drill_h) / 2.0
                    - abs(offset.y)
                    for _size_w, size_h in sizes))
            ring_mm = min(ring_axes)
            diameter_oval = (
                min(size_w for size_w, _h in sizes),
                min(size_h for _w, size_h in sizes),
            ) if pad.drill_oval is not None else None
            annular_items.append((
                "PAD",
                f"pad:{pad.footprint or ''}:{pad.id}",
                pad.net or "", pad.at, ring_mm,
                min(pad.size), max(drill_w, drill_h),
                pad.drill_oval, diameter_oval,
                (ring_axes, offset)
                if pad.drill_oval is not None
                or offset.x or offset.y else None))
        for kind, pid, net, at, ring_mm, outer, \
                drill, drill_oval, diameter_oval, \
                axes_detail in annular_items:
            ring_mil = ring_mm * MIL_PER_MM
            if ring_mil >= annular_width - 1e-6:
                continue
            detail = {
                "kind_a": kind,
                "primitive_id_a": pid,
                "net_a": net,
                "annular_width": round(ring_mil, 3),
                "diameter": round(
                    outer * MIL_PER_MM, 3),
                "drill": round(
                    drill * MIL_PER_MM, 3),
                "threshold": annular_width,
                "board_min_annular_width":
                    annular_width,
            }
            if drill_oval is not None:
                detail["drill_oval"] = [
                    round(drill_oval[0]
                          * MIL_PER_MM, 3),
                    round(drill_oval[1]
                          * MIL_PER_MM, 3)]
                detail["diameter_oval"] = [
                    round(diameter_oval[0]
                          * MIL_PER_MM, 3),
                    round(diameter_oval[1]
                          * MIL_PER_MM, 3)]
            if axes_detail is not None:
                ring_axes, offset = axes_detail
                if drill_oval is not None:
                    detail["annular_width_axes"] = [
                        round(ring_axes[0]
                              * MIL_PER_MM, 3),
                        round(ring_axes[1]
                              * MIL_PER_MM, 3)]
                if offset.x or offset.y:
                    detail["drill_offset"] = [
                        round(offset.x
                              * MIL_PER_MM, 3),
                        round(offset.y
                              * MIL_PER_MM, 3)]
            findings.append(PourFinding(
                "ANNULAR_WIDTH_VIOLATION",
                f"{kind} {pid!r}（{net!r}）环宽 "
                f"{ring_mil:.3f} mil 小于声明 "
                f"{annular_width:g} mil",
                net=net or None,
                x=at.x * MIL_PER_MM,
                y=at.y * MIL_PER_MM,
                level="HARD",
                detail=detail))
    return findings


# zone 披露计数键显式枚举（Round UT，US 交叉
# 残留）：cli/report 合并 summarize_board 此前
# 以排除 pads/traces 等基础键的方式取剩余键，
# summary 新增基础键时会静默漏入结果。现三处
# 合并统一按本枚举取键，新增披露计数须先入列。
ZONE_DISCLOSURE_KEYS = (
    "stale_zone_fill_count",
    "zone_fill_area_mismatch_count",
    "zone_fill_island_overlap_count",
    "zone_fill_self_intersecting_count",
    "malformed_zone_priority_count",
    "zone_rule_conflict_count",
    "padstack_unrecognized_layer_count",
    "padstack_unknown_count",
    "keepout_unknown_restriction_count",
    "zone_unknown_layer_count",
    "zone_unknown_fill_count",
    "zone_unknown_connect_pads_count",
    "zone_unknown_hatch_count",
    "zone_unknown_polygon_count",
    "zone_unknown_net_layer_count",
    "zone_unknown_meta_count",
    "zone_unknown_attr_count",
    "footprint_reference_conflict_count",
    "footprint_property_conflict_count",
    "footprint_unknown_attr_count",
    "via_unknown_type_count",
    "via_drill_unknown_count",
    "via_layers_unknown_count",
    "via_net_unknown_count",
    "via_at_unknown_count",
    "via_size_unknown_count",
    "via_unknown_count",
    "trace_net_unknown_count",
    "trace_width_unknown_count",
    "trace_layer_unknown_count",
    "trace_point_unknown_count",
    "trace_unknown_count",
    "malformed_footprint_pad_count",
    "custom_primitive_malformed_point_count",
    "custom_primitive_unknown_count",
    "netclass_unknown_count",
    "board_setup_unknown_count",
    # setup 阻焊声明值（Round VV，mil）：非零
    # 声明动态披露，零/未声明不虚构键（同计
    # 数非零口径）。
    "setup_pad_to_mask_clearance",
    "setup_solder_mask_min_width",
    "board_edge_unknown_count",
    "root_unknown_count",
    "board_edge_open_endpoint_count",
    "board_edge_text_count",
    "board_edge_dimension_count",
    "board_edge_self_intersection_count",
    "board_edge_duplicate_segment_count",
    "board_edge_collinear_overlap_count",
    "pad_solder_mask_margin_count",
    "pad_solder_paste_margin_count",
    "pad_solder_paste_margin_ratio_count",
    "pad_margin_unknown_count",
    "footprint_solder_mask_margin_count",
    "footprint_solder_paste_margin_count",
    "footprint_solder_paste_margin_ratio_count",
    "footprint_margin_unknown_count",
    "board_edge_nonzero_stroke_count",
    "pad_roundrect_ratio_unknown_count",
    "footprint_clearance_count",
    "footprint_clearance_unknown_count",
    "pad_clearance_count",
    "pad_clearance_unknown_count",
    "pad_layers_unknown_count",
    "footprint_layer_unknown_count",
    "footprint_at_unknown_count",
    "footprint_at_missing_count",
    "pad_at_unknown_count",
    "pad_size_unknown_count",
    "pad_net_unknown_count",
    "pad_no_copper_count",
    "board_edge_non_none_fill_count",
    "pad_rect_delta_unknown_count",
    "pad_rect_delta_out_of_range_count",
    "pad_oval_drill_count",
    "pad_drill_unknown_count",
    "pad_unknown_count",
    "footprint_unknown_count",
    "footprint_mount_type_mismatch_count",
    "footprint_unknown_pad_type_count",
    "decode_replacement_count",
)


def summarize_board(board: KicadBoard) -> dict[str, int]:
    """语料盘点：焊盘、走线、过孔、网络数。

    zone 披露计数非零时动态入 summary（Round TX，
    TW 交叉残留）：stale/面积比/岛重叠/自交/
    priority 畸形等计数此前只在 board 字段、cli
    输出不可见；全零时 schema 不变。stale/面积
    类计数在 to_check3_elements 计算，先触发再读。
    """
    board.to_check3_elements()
    summary = {
        "pads": len(board.pads),
        "traces": len(board.traces),
        "vias": len(board.vias),
        "nets": len(board.nets),
        "copper_layers": len(board.copper_layer_ids),
    }
    for key in ZONE_DISCLOSURE_KEYS:
        value = getattr(board, key, 0)
        if value:
            summary[key] = value
    return summary


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) < 2:
        raise SystemExit("usage: python -m geotruth.kicad <file.kicad_pcb>")
    board = parse_kicad_pcb(sys.argv[1])
    print(json.dumps({
        "pads": len(board.pads),
        "traces": len(board.traces),
        "vias": len(board.vias),
        "nets": len(board.nets),
        "summary": summarize_board(board),
    }, indent=2))
