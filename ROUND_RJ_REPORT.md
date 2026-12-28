# Round RJ 报告（队列 H step 81）

基线 HEAD 35014e6（Round RI 报告）。代码提交 e78c6ca
（本报告单独提交，no push）。范围：RH §4 候选 (b)——
parse_gerber D 码超长编号 int 上限类，并扫完 check4.py
全部 int() 转换站点逐个判定；(c)(d) 留后续轮。

## 1. int() 站点清单与逐个判定（修复前行号，实测 pin）

字符串→int 站点：
- L2914 D 码选用 `int(match.group(1))`：**真洞**。
  `D` + 5000 位数字（独立行或坐标行内）未捕获
  ValueError（int 字符串转换上限 4300 位）中断整批
  解析；前导零超长串（值虽为 10）同抛。
- L2283/L2287 `_decode_axis` 两处 int：输入长度由
  decimals 界定（FS 单数字、默认 5），超长串走
  float 分支溢出 inf 降级 None（已有 pin）；但审计
  发现相邻**真洞**：decimals=0（`%FSLAX40Y40*%`）
  时 `text[:-0]` 为空串、`float("")` 裸抛 ValueError，
  任意坐标即中断整批（与数字串长度无关）。
- L2318/L2319 SR 重复数：RH 已守卫（畸形降级 None），
  已有 pin。
- L2521 FS decimals：正则 `X(\d)(\d)Y(\d)(\d)` 单数字
  有界，安全，本轮 pin X29Y29 解码。
- L2814 光圈定义编号：RG 已守卫（跳过定义、
  undefined_aperture 降级），已有 pin。
- L2926 G 插补码、L2941 D01/D02/D03 操作码：正则
  单字符 `[123]` 有界，安全，本轮 pin 超长 G 行。
- L3245 钻孔工具定义编号、L3257 工具选用编号：
  RG 已守卫（跳过定义 / 选用置 None、diameter
  回退 None），已有 pin。

非字符串站点：
- L1091 `int(value)`（float）：先经 `math.isfinite`
  判定，inf/nan 进不来；L1116/L1158 `str(int(value))`
  先经 `_is_legal_layer_id`（非 bool 整数或整数值
  有限 float），安全，本轮 pin inf/nan 回退与超大
  int 层号规范化。
- L5461 起约 20 处 `int(notes.get(..._count, 0))`：
  内部计数 dict 的 int 值求和，非外部字符串，无
  超长数字串入口，安全。
- `stroke.point(...)` 为方法调用，非 int 转换。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check4.py` 两处：
- D 码选用：超长编号 ValueError 时仿钻孔超长工具
  选用（RG）置 `current_aperture = None` 走
  missing_aperture 既有降级（pad 段先 flush），
  不保留旧光圈误归因后续 flash、不中断整批；
  后续正常 D 码选用照常恢复。坐标行内超长 D 码
  同口径，点照常记录。
- `_decode_axis`：decimals=0 时直接 `float(text)`
  （零小数位即整数单位），超长串溢出 inf 由既有
  有限守卫降级 None；except 扩为
  `(OverflowError, ValueError)` 使解码函数全域
  不裸抛，调用方既有降级不变。

`tests/test_check4.py`：新增
`test_gerber_d_code_and_int_sites_reject_overlong`
（D 超长独立行/坐标行/前导零降级 + missing_aperture
+ 正常选用恢复；decimals=0 解码与 FS40 解析 +
超长坐标降级；FS 单数字、超长 G 行、_layer_id
有限判定 pin）。plain runner 计数自动汇总，49→50。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 22、check2 49、check3 54、
check4 50、kicad 13、report_html 21 PASS、inject 15 PASS、
attribute 17 PASS、check4 coverage audit 72 全过 rc=0
（该文件无 plain runner 入口，逐个调用 test_* 核验）。
与基线计数对账：仅 check4 +1（本轮新增 pin 测试），余不变。

## 4. 下轮提案（step 82 候选方向）

check4 int() 站点审计至此收官；自 RH §4 余项选
(c)：CLI `_parse_tolerance` 放行 inf/nan 后
`check_production` 的 ValueError 裸抛 traceback，
应归 rc=2 用法错误。其后 (d) 转 check1/2/3 或源
PCB token float 站点（check4 L1671/L1781 等）
同款审计。两提交，no push。
