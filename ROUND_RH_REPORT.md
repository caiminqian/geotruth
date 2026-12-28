# Round RH 报告（队列 H step 79）

基线 HEAD 9a29877（Round RG 报告）。代码提交 8d8e03b
（本报告单独提交，no push）。范围：check4.py 其余 float()
站点最后一片——candidate/point、tolerance、PnP；RF/RG
已提交代码未改。

## 1. 逐站点审计（修复前行号，实测 pin）

- L3685-3686 candidate `float(candidate[..])` 与
  L3937-3938 point `float(point[..])`：**站点本身已守卫、
  上游有洞**。candidate/point 恒为 float 型 Point，基点经
  `_decode_axis` 有限守卫（RF），bool/数值字符串/超大 int
  进不来；但 step-repeat 展开算术可溢出：有限基点 1e308 +
  有限步距 1e308 实测展开端点 `(inf, 1.0)` 进
  `pad_endpoints`、展开 via 点 `(inf, 1.0)` 进
  `via_points`，继而 EXTRA finding 的 x/detail/bbox 带 inf。
  附带同路径两洞：`_parse_step_repeat_params` 超长重复数
  （5000 位）`int()` 未捕获 `ValueError` 中断整批；空块
  超大重复数（未超 int 上限，如 10^20）展开上限检查因
  `base_objects == 0` 不触发，网格循环空转死循环。
- L5691 tolerance `float(tolerance_mm)`：**大部已守卫、
  一洞**。inf/nan/超长数字串（静默 inf）/负/None 均走
  既有 `ValueError`；唯超大 int `10**400` 的 `float()`
  抛未捕获 `OverflowError`，与既有错误口径不一致。
  bool/数值字符串的 `float()` 强转（True→1.0、"0.01"→0.01）
  为既有 API 口径，本轮 pin 不改、不新造语义。
- L5837 PnP `float(value[..])` 与 L5858-5859/5874
  `float(x)`/`float(y)`：**生产方已守卫、入账守卫不严**。
  `parse_pick_and_place` 经 `_parse_length_mm`（正则只放行
  数字、事后 `math.isfinite`、mil 缩放只缩小），文件侧
  inf/nan/True/超长数字串实测均不入 `positions_mm`；
  但入账处 `isinstance(value, (int, float))` 放行 bool
  （int 子类）、inf/nan（nan 的 deviation 比较恒假、掩盖
  缺失）、超大 int（`float()` OverflowError 中断整批）。
  L5858-5859/5874 的 x/y 来自入账后的 pnp_positions，
  入账严判后恒为有限 float，该两处 float() 安全。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check4.py`：
- step-repeat 展开：非有限展开端点/via 点整点不记录
  （同 RF/RG 不猜坐标口径），展开计数随实际入账点数；
  超长重复数畸形降级 `None`（既有 malformed 计数）；
  空块不进网格循环（实例/pitch 入账与未展开披露不变）。
- tolerance：`OverflowError` 并入既有 `ValueError`
  （"tolerance_mm 必须是数字"）。
- PnP 入账：`type(...) in (int, float)` 严判（拒 bool/
  数值字符串），捕获 `OverflowError`，非有限不入账；
  未入账者沿用既有 `PICKPLACE_DEVICE_MISSING` 降级。

`tests/test_check4.py`：新增
`test_candidate_point_tolerance_pnp_numeric_sites_reject_non_finite`
（SR 展开溢出 pad/via 双路整点不记录 + 正常展开回归；
超长重复数降级 + 空块超大重复数不死循环；tolerance
inf/nan/超长串/负/None/超大 int 统一 ValueError +
bool/数值字符串强转 pin；PnP 生产方 inf/nan/True/超长串
不入 positions + 正常 mm/mil 值；入账 bool/inf/nan/
超大 int/数值字符串走 DEVICE_MISSING + 正常位置无
deviation/missing）。plain runner 计数自动汇总，47→48。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 22、check2 49、check3 54、
check4 48、kicad 13、report_html 21 PASS、inject 15 PASS、
attribute 17 PASS、check4 coverage audit 72 全过 rc=0
（该文件无 plain runner 入口，逐个调用 test_* 核验）。
与基线计数对账：仅 check4 +1（本轮新增 pin 测试），余不变。

## 4. 下轮提案（step 80 候选方向）

check4 float 站点审计至此收官；候选：(a) step-repeat
展开的 drawn 段/region 环同款溢出 inf（本轮只修
candidate/point 两路，track/pour 匹配仍可能吃 inf 段/环点）；
(b) parse_gerber D 码 `int(match.group(1))` 超长编号
未捕获 ValueError（同 RG/RH 的 int 上限类，站点未扫完）；
(c) CLI `_parse_tolerance` 放行 inf/nan 后
`check_production` 的 ValueError 裸抛 traceback，
应归 rc=2 用法错误；(d) 转 check1/2/3 或源 PCB token
float 站点（check4 L1671/L1781 等）同款审计。
两提交，no push。
