# Round RE 报告（队列 H step 76）

基线 HEAD 9c26ddb（Round RD 报告，已同步）。代码提交 44cbf72
（本报告单独提交，no push）。

## 1. 审计（float/数值站点）

- `check4.py:806` `_parse_length_mm`：`float(match.group(0))` 对超长
  数字串可返回 `inf`（或抛 `OverflowError`），此前非有限值会乘
  `0.0254` 后进入 Gerber 端点几何。
- `check4.py:1661` `_parse_source_pour_ring`：仅检查 `isinstance(int,float)`
  与 bool，未排除 `nan`/`inf`/溢出大整数，非有限坐标静默进入多边形环。
- `check4.py:1770-1792` `_parse_source_arc_pour_probe` 与 L1693 的
  `_is_number`：`_is_number` 对超大 int 调 `float(token)` 会抛未捕获
  `OverflowError`（程序中断而非回退 None）；弧段/点坐标转换靠其守卫。
- `attribute.py:287` `float(timeout)`：`timeout` 为 `inf`/`nan`/超长
  数字串时静默存入模型对象（`10**400` 抛未捕获 `OverflowError`），
  之后才在网络调用处传入。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check4.py`：
- `_parse_length_mm`：捕获 `OverflowError` 且 `not math.isfinite` 时
  回退既有默认 `None`。
- `_is_number`：捕获 `OverflowError`，非有限/溢出返回 `False`。
- `_parse_source_pour_ring`：坐标检查改用 `_is_number`，非有限/溢出
  回退既有默认 `None`（弧探针已用 `_is_number`，一并受护）。

`src/geotruth/attribute.py`：
- `BohriumAttributionModel.__init__`：`import math`；`float(timeout)`
  捕获 `OverflowError` 且 `not math.isfinite` 时抛既有配置错误
  `AttributionModelConfigError("invalid timeout")`，拒绝无效配置。

`tests/test_check4.py`：新增
`test_gerber_numeric_sites_reject_non_finite_and_overflow`（覆盖
`inf`/`nan`/`10**400` 与正常值回归），计数 44 → 45。
`tests/test_attribute.py`：新增
`test_bohrium_model_rejects_non_finite_and_overflow_timeout`。

## 3. 测试（协调方独立实测）

plain runner（`TMPDIR=/tmp/gtverify PYTHONPATH=src`，无 pytest）全绿：
check1 22、check2 49、check3 54、check4 45（bumped）、kicad 13、
report_html PASS、inject PASS、check4 coverage audit rc=0。
`test_attribute.py` 亦全绿（含新增 timeout pin）。

## 4. 下轮提案（RF，队列 H step 77）

`check4.py` 其余 `float(...)` 直转站点（L2132-2145 PAD 坐标/尺寸、
L2261/2266 字符串数值、L3132/3149-3150 Gerber 工具/坐标、L3510/3621/
3622/3873-3874/5627/5773-5795/5810 等）审计非有限/溢出是否进入几何，
按 RD/RE 同款窄修 + pin 测试 + 计数对账，两提交，no push。
