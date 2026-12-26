# Round NA Report — check4 arc/pour/irregular 覆盖审计

Date: 2026-12-26
Baseline HEAD: `f91bb2e` (`docs: add Round MZ report`)
Commit: `a61b3f3` (`test(check4): audit arc/pour/irregular coverage`) + 本报告提交
Scope: tests-only 审计。新增 `tests/test_check4_coverage_audit.py`（17 条特征化
测试，断言当前实际行为并标注缺口/正确覆盖）；`src/` 零改动；no push。
既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）
未触碰、未提交。

## 1. check4 实际检查什么

check4 是生产包一致性对账（`src/geotruth/check4.py`，1504 行）：BOM 位号集合、
PnP 位号+Mid X/Y、Gerber 各铜层 Pad 区段 stroke 端点对源焊盘中心、Excellon
钻孔坐标。几何基元处理：

- Pad：只取每条 stroke 首尾端点作焊盘中心候选（`pad_endpoints`），
  不比较外形/面积；源焊盘 `width_mm/height_mm` 已加载但从不参与比较。
- Via / Track：只计数进 `counts` 与 `bbox_mm`，从不与源工程对账。
- Arc（G02/G03）、Pour/Region（G36/G37）、异形 pad：docstring 与报告
  `not_covered` 已声明未覆盖。本轮审计的问题是未覆盖项在解析层是
  「干净跳过」还是「误读成别的几何」。

## 2. 缺口清单（按严重度，全部有实证用例）

### S1 误读产生假 finding / 掩盖真几何

1. **闭合异形 pad 轮廓塌缩为一个角点**：Pad 区段内闭合五边形只取首尾点
   （同为 `(0,0)` 角点），bbox 塌缩为单点。端到端：把 D1 两焊盘 flash 换成
   闭合三角轮廓（首顶点恰在 pad2 中心）→ 1 条 `GERBER_PAD_MISSING`、
   0 条 EXTRA。轮廓式导出的异形焊盘被误报缺焊盘，而非如实报未覆盖。
2. **Region 出现在 Track 区段内被误读为走线**：G36/G37 多边形边记成
   3 条 `track_segments`，污染走线计数/bbox，与真走线不可区分
   （导出器区段划分不同即可触发）。
3. **Modal 坐标行被整行丢弃**：Gerber 允许省略未变轴；只带 X 或只带 Y 的行
   被丢弃，折线 `(0,0)->(1,0)->(1,1)->(2,1)` 被记成一条 `(0,0)->(2,1)`
   斜线。其他导出器的 arc/track/pour 只要用 modal 写法就被静默改写几何。
4. **Clear 极性 `%LPC*%` 被忽略**：浇铜挖空/keepout 的 clear flash 仍记为
   pad 端点候选，会产生假 `GERBER_PAD_EXTRA`。
5. **`%SR%` 步进重复不展开**：2x2 阵列只记 1 个 pad 端点，其余 3 个实例
   不可见，阵列式导出会假报 `GERBER_PAD_MISSING`。

### S2 静默不可见（0 findings 且报告无痕迹）

6. **Pour/region 整段丢弃**：无注释 G36/G37 与 EasyEDA `Polygon Model`
   区段行为一致——counts 全 0、bbox None。端到端注入 90x90mm 浇铜，
   counts/bbox/findings 与基线逐项相同。浇铜缺失/多余/移位不可检，
   且除 `not_covered` 静态文案外报告不提示「本包含浇铜」。
7. **Arc 弦近似、隆起丢失**：半圆弧 `(0,0)->(2,0)`（弧顶 y=+1）只记弦段，
   bbox ymax=0。端到端注入远离板区的弧走线：`track_segments` 9->10、
   bbox 扩到 (90,90)，findings 仍 0。Pad 区段内弧同理只剩端点。
8. **走线/过孔几何从不对账**：删光全部走线（`track_segments` 9->0）或
   Gerber 过孔挪 4mm，findings 均为 0（过孔仅靠钻孔文件间接覆盖）。
9. **光圈尺寸不比较**：D10 光圈 0.8x0.8 改 8x8（10 倍），findings 0；
   焊盘尺寸错误不可检。
10. **多点 pad stroke 中间点丢弃**：3 点 stroke 中间点 `(1, 0.5)` 不进入
    对账，多焊脚/异形 pad 的中间焊脚不可见。
11. **光圈宏 `%AM%` 定义忽略**：宏光圈只记名字+参数串
    （`{"shape": "RoundRect", "raw": "1X2"}`），异形轮廓原语不入对账。

### 正确覆盖（声明层）

- 报告 `not_covered` 如实声明 G02/G03、FILL/POUR、异形 pad 三类未覆盖，
  「0 findings」不会被误读为已验证（有用例固化）。

## 3. 实证数字

- 新增 `tests/test_check4_coverage_audit.py`：17 条，17 通过。
- 现有 `tests/test_check4.py`：23 条，23 通过（无回归）。
- 沙箱无 pytest，用仓库纯 python 跑法（逐个调用 `test_*` 函数）实跑；
  数字为实跑结果，非估算。
- 端到端变异均在真实生产包 fixture 的临时副本上进行，原件未改。

## 4. 下一轮 NB 最小修复建议（按性价比）

1. **Modal 坐标补全**（解析层小改，收益最大）：`parse_gerber` 维护
   `last_x/last_y`，单轴行用另一轴的上一值补全。消除 S1-3 的几何改写，
   同时让其他导出器的 arc/track/pour 至少端点正确。
2. **Region/极性/SR 显式计数进报告**（不做几何对账，先做到不静默）：
   解析时统计 G36/G37 region 数、`%LPC*%` clear 图元数、`%SR%` 块数，
   写进 `coverage`/`not_covered` 动态文案（如「本包含 2 个 pour region，
   未对账」）；clear 图元不进 pad 候选集。消除 S1-4 与 S2-6 的静默性。
3. **闭合/多点 pad stroke 降级声明**：Pad 区段内点数 >2 或首尾重合的
   stroke 不取端点作中心候选，改为计入 `pad_comparison` 的
   `outline_strokes_uncovered` 计数，避免 S1-1 的假 MISSING。
4. 其后（NB 之后）：arc 按 I/J 采样折线进 bbox；光圈尺寸与源
   `width_mm/height_mm` 做容差比较；track/via 与源工程对账需源侧
   TRACK/VIA 几何加载，工作量大，单独立项。
