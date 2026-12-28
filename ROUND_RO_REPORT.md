# Round RO 报告（队列 H step 86）

基线 eb6156a，代码提交 ef2fc53。extract + check4 源
token float 站点严格有限收尾。

## 1. extract.py

`_transform_angle` 此前 `math.isfinite(value)` 对超大 int
（±10**400）本身抛 OverflowError，placements/cli.scan
未捕获中断整批。现先 float 转换捕获 OverflowError，
与 check1 RL/check4 RF 同口径按畸形计数回退 0.0、器件
保留；rotation/mirror 计数改 `.get` 累加，stats 未预置
键不抛 KeyError。坐标站点（QX）已守卫，补 pin 负超大
int、±1e999、超长数字串。合法值、None 未设、超大有限
角（1e308/10**308）行为不变。

## 2. check4.py 指数段

五处正则此前不捕获指数段，`1e999` 只匹配尾数 1、静默
变 1.0 进几何：PnP `_parse_length_mm`、Gerber 坐标
X/Y、圆弧 I/J、step-repeat I/J、钻孔工具直径与孔坐标。
现指数段整段捕获：溢出 inf 由既有有限守卫降级
（None/坐标行不记录/SR 畸形计数/直径不入工具表/孔跳过），
有限指数按真值解析（1e5=100000、1.5e-2=0.015、
SR I1e1 pitch 10.0）。`_decode_axis` 指数记法同小数点
记法整段 float，不按 FS 小数位缩放。

## 3. 测试

新增 pin：test_check1 RO（extract 溢出/超长串/端到端
计数、cli.scan 动态键可序列化），计数 23→24；
test_check4 RO（指数降级与真值解析五站点），51→52，
plain runner 自动注册。

全套 plain runner 全绿 rc=0（TMPDIR=tmp_verify）：
check1 24、check2 50、check3 55、check4 52、kicad 13、
report_html 21、inject 15、attribute 17、coverage
audit rc=0，其余 test_*.py 全过。

零案例四哈希逐字一致、无 malformed 键：check1 56B
a98f66e6…、check2 2159B ec26bbc6…、check3 369B
18d10b72…、check_production 5233B 2e6a60f3…。

## 4. 几何溢出降级口径选项建议

剩余：超大有限坐标（1e308 量级）进几何后乘法/平方溢出
inf、叉积 nan，JSON 输出 inf 非法。选项：
(a) 入口钳制：坐标绝对值超阈（如 1e9 mil）按畸形计数
跳过——口径最干净，与既有畸形披露一致，推荐；
(b) 几何层守卫：距离/叉积结果非有限时降级 finding——
站点多、易漏；
(c) 输出层清洗：JSON 前 inf/nan 替换 None——掩盖几何
误判，不推荐。
建议 (a)，阈值取物理板面量级上界并 pin 边界。

## 5. RP 提案（step 87）

按选项 (a) 落地 check1/check2/check3 超大有限坐标入口
钳制计数（先合成证明 inf/nan 进 JSON 与叉积误判，
阈值预注册），或若协调方改选 (b) 则先做几何站点审计
清单。两提交，no push。
