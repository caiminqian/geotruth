# Round RF 报告（队列 H step 77）

基线 HEAD d23432b（Round RE 报告，已核验同步）。代码提交 559bd83
（本报告单独提交，no push）。原 opencode 派工静默死亡零编辑，
本轮由协调方直接完成，未用 opencode/pi/玻尔链。

## 1. 逐站点审计（check4.py 现行行号）

- L2143-2144 PAD `float(local_x)`/`float(local_y)`：**已守卫**。
  `local` 来自 `_pad_center`（L1984-1985 入模处），严格判定只认
  有限 int/float（非 bool）；inf/nan/bool/数值字符串 `"1000"`
  计数（`malformed_check4_pad_center_inputs`）回退 0.0，
  `None` 未设不计数。直调 float() 的入参恒为有限 float。
- L2153-2156 PAD `float(raw["width"])`/`float(raw["height"])`/
  `float(raw["hole"])`：**已守卫**。width/height 来自
  `_pad_size`×0.0254、hole 来自 `_pad_hole_size` 两字段
  max×0.0254 或 None，同款严格判定与独立计数键
  （`malformed_check4_pad_size_inputs` /
  `malformed_check4_pad_hole_inputs`）。
- 上述守卫的共同洞：三 helper 共走 `_transform_angle`，其
  `math.isfinite(value)` 对超大 int（`10**400`）抛未捕获
  `OverflowError`——不是静默进几何，而是整批解析中断。
  实测 pin：修复前 `_pad_center(10**400)` 等三者全抛。
- L2281/L2286 字符串数值 `_decode_axis` 的 `float(text)` 与
  `float(text[:-decimals])`：**有洞**。三调用方正则只放行
  数字/小数点，inf/nan/bool 字面量进不来；但超长数字串
  `float("9"*400 + ".0")` 静默得 inf。step-repeat 调用方事后
  `math.isfinite` 检查已守卫（返回 None 畸形降级）；XY 坐标与
  I/J 弧偏移调用方无检查，实测 inf 进入 `pad_strokes` 几何。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check4.py`：
- `_transform_angle`：先 `float(value)` 并捕获 `OverflowError`，
  非有限/溢出/bool/非数字统一走既有计数回退 0.0。PAD 三族
  守卫随之闭合（同函数的 rotation/position 等调用方同受护，
  行为仅从崩溃变计数回退）。
- `_decode_axis` 返回 `float | None`：捕获 `OverflowError` 且
  `not math.isfinite` 时返回 None，不猜 0 坐标。三调用方沿用
  既有降级：step-repeat 返回 None（畸形）；I/J 非有限视为
  缺失（退弦近似，既有口径）；XY 非有限整行不记录、不更新
  该轴 modal 状态、且不拿 modal 旧轴拼点（有效轴的 modal
  状态照常更新）。

`tests/test_check4.py`：新增
`test_pad_and_string_numeric_sites_reject_non_finite_and_overflow`
（PAD 三 helper 的 inf/nan/bool/`"1000"`/`10**400` 计数回退 +
正常/None 回归；`_decode_axis` 带/不带小数点超长串拒 +
正常值；step-repeat 畸形 None + 正常参数；parse_gerber
非有限坐标行不进 pad 几何且不拼 modal 点、后续正常行照常）。
plain runner 计数自动汇总，44→45（RE）→46（本轮）。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿：check1 22、check2 49、check3 54、check4 46、kicad 13、
report_html 21 PASS、inject 15 PASS、attribute 17 PASS、
check4 coverage audit rc=0（均 rc=0）。
注：全量首跑 check4 因 /tmp tmpfs 512M 被历轮测试临时目录
填满报 ENOSPC（rc=1，环境因非代码因）；清 /tmp/gtverify 后
单跑复验 46 全绿 rc=0。

## 4. 下轮提案（RG，队列 H step 78）

check4 其余 float 站点下一片：L3168 Gerber 工具表
`float(m.group(2))`、L3185-3186 钻孔坐标 `float(cm.group(..))`、
L3546 aperture 参数 `float(part)`（L3519 已有 isfinite 检查，
核调用方顺序）审计超长数字串 inf 是否进几何/工具表，
按 RF 同款窄修 + pin 测试 + 计数对账，两提交，no push；
L3657-3658/3909-3910 candidate/point、L5663 tolerance、
L5809-5846 PnP 站点留 RH。
