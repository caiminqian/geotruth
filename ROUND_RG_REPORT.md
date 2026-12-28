# Round RG 报告（队列 H step 78）

基线 HEAD 46a5c65（Round RF 报告，已核验同步）。代码提交 151c3ce
（本报告单独提交，no push）。本轮由协调方直接完成，未用
opencode/pi/玻尔链。范围：check4.py 工具表、钻孔坐标、
aperture 参数三组 float() 站点；candidate/point、tolerance、
PnP 站点留 RH，本轮未碰。

## 1. 逐站点审计（修复前行号，实测 pin）

- L3168 工具表 `float(m.group(2))`（`_parse_drill_text`）：**有洞**。
  正则只放行数字/小数点，inf/nan/bool 字面量进不来；但超长
  数字串 `T1C9…9.0`（400 位）静默得 inf 并进入工具表，
  实测 `DrillPoint(diameter=inf)`。调用方 `_read_gerber_package`
  无事后检查。另同函数超长工具编号（5000 位）`int()` 抛
  未捕获 `ValueError`（int 字符串转换上限），整批钻孔解析中断。
- L3185-3186 钻孔坐标 `float(cm.group(..))`：**有洞**。同款
  超长串实测 `DrillPoint(x=inf, …)` 进入几何，metric 与
  inch（inf/25.4 仍 inf）均然；Y 轴同。负坐标为既有口径，
  不在本轮非有限范围内，未改（负直径同）。
- L3546 aperture 参数 `float(part)`（`_aperture_size_mm`）：
  **必需参数已守卫**。`part` 恒为字符串，float() 不抛
  OverflowError（超长串/1e400 静默 inf）；其后
  `math.isfinite(value) or value <= 0` 检查覆盖必需参数，
  实测 inf/nan/400 位串/-1/`True` 均降级
  `unparsable_aperture_params`，额外参数（如 R 的第三参 inf）
  按既有口径忽略。但**缩放后有洞**：有限参数 inch 缩放
  `1e308×25.4` 溢出 inf，实测返回 `((inf, inf), "")` 当作
  有效尺寸进入几何。另 parse_gerber 的 `%ADD` 超长光圈编号
  `int()` 同款未捕获 ValueError，中断整批解析。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check4.py`：
- `_parse_drill_text` 工具表：非有限直径不入表，后续点
  `diameter=None` 沿用既有未定义工具回退；超长工具编号
  定义跳过、选用时 `current_tool=None`，不中断解析。
- `_parse_drill_text` 坐标：x/y 任一非有限整点不记录，
  后续正常点照常（不猜 0 坐标，同 RF 口径）。
- `_aperture_size_mm`：缩放结果再验 `math.isfinite`，
  溢出沿用既有降级 `unparsable_aperture_params`；必需参数
  既有守卫未改代码、由测试 pin 住。
- parse_gerber `%ADD`：超长光圈编号跳过该定义（后续
  `undefined_aperture` 既有降级），不中断解析。

`tests/test_check4.py`：新增
`test_drill_and_aperture_numeric_sites_reject_non_finite_and_overflow`
（工具直径 inf 回退 None + 正常工具回归；坐标 inf
metric/inch/双轴整点跳过 + 正常点回归；超长工具编号
定义/选用不中断；aperture 必需参数 inf/nan/超长串/负/
`True` 降级 pin、额外参 inf 忽略、inch 缩放溢出降级、
正常 mm/inch 值；超长光圈编号跳过 + 后续正常定义）。
plain runner 计数自动汇总，46→47。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 22、check2 49、check3 54、
check4 47、kicad 13、report_html 21 PASS、inject 15 PASS、
attribute 17 PASS、check4 coverage audit rc=0。
与基线计数对账：仅 check4 +1（本轮新增 pin 测试），余不变。

## 4. 下轮提案（RH，队列 H step 79）

check4 其余 float 站点最后一片：L3685-3686 candidate
`float(candidate[..])`、L3937-3938 point `float(point[..])`、
L5691 tolerance `float(tolerance_mm)`、L5837/5858-5859/5874
PnP `float(value[..])`/`float(x)`/`float(y)`，审计
inf/nan/bool/超大 int（10**400 OverflowError）/超长数字串
是否进入几何或未捕获中断，先查调用方已有守卫再窄修 +
pin 测试 + 计数对账，两提交，no push。
