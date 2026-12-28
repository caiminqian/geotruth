# Round RL 报告（队列 H step 83）

基线 HEAD 37d3e3d（Round RK 报告）。代码提交 4b9ffa9
（本报告单独提交，no push）。范围：RK §4 候选 (d)
第一片——check1.py 全部 float() 转换站点审计：源
PCB/原理图 token 中的 inf/nan/bool/超大 int
（10**400 OverflowError）/超长数字串（静默 inf）
是否进入几何/比较/JSON 输出或未捕获中断。
check2/check3/源 token 其余站点留后续轮（§4 清单）。

上游 parse.py 用 json.loads 无损解析：`1e999`/
`Infinity`/`NaN` 字面量变 inf/nan float，400 位整数
变 int，字符串原样保留——守卫责任全在各消费站点。

## 1. check1 float 站点清单与逐个判定（修复前实测）

float() 共三处（修复前行号）：

- L124 `_transform_angle`（COMPONENT `rotation`）：
  **真洞**。守卫 `math.isfinite(value)` 本身对超大 int
  抛 OverflowError（与 float() 同），`rotation` 为
  ±10**400 的源文件使 check_connectivity 未捕获中断
  整批（原始 JSON token 与直调均实测复现）。其余形态
  已守卫：inf/nan/bool/字符串数字计数
  `malformed_rotation_inputs` 回退 0.0，None 未设不
  计数（NU 已 pin）；超大有限角 1e308/10**308 照常
  接受（radians 缩小不溢出，有界安全，本轮 pin）。
- L336 `_line_endpoint_coordinate` 数值分支（LINE
  端点/PIN/COMPONENT x/y 共用，QT/QW）：已守卫。
  bool 先拒，float() 的 OverflowError 已捕获，
  inf/nan 经 isfinite 拒，返回 None 由调用方整条
  跳过并逐记录计数。负超大 int 此前未 pin，本轮补。
- L341 同函数字符串分支：已守卫。`"inf"`/`"nan"`/
  `"1e999"`/5000 位数字串 float() 静默得 inf/nan，
  isfinite 拒后 None 跳过计数；非数字串 ValueError
  捕获。`"1e999"`/`"-1e999"`/超长串此前未 pin，
  本轮补。数字字符串合法接受口径不变（含
  `" 1_000 "`/`.5` 等 float() 语法）。

相邻实测（不在本片 float 站点范围，记 §4）：坐标为
超大有限值（1.7e308）时 `_transform` 平移溢出得 inf
引脚点，进入 PIN_UNCONNECTED 的 x 与 JSON 输出
（非法 `Infinity`）；`point_on_segment` 叉积
inf−inf=nan 时比较恒假、落入包围盒判定可误判附着。
修法涉及非有限引脚点的降级语义（跳过/计数/照报），
不新造语义，留后续轮定口径。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check1.py`：`_transform_angle` 改与
check4 Round RF 同款——先 float() 转换（捕获
OverflowError）再判 isfinite，超大 int 按既有畸形
口径计数 `malformed_rotation_inputs` 回退 0.0；
计数改 `stats.get` 懒创建（与 check3/check4 同口径，
零畸形不新增键）。合法角、None、既有畸形形态行为
逐一不变。

`tests/test_check1.py`：新增
`test_rl_check1_float_sites_overflow_and_overlong_strings`：
rotation ±10**400 端到端不抛、回退角 0 零发现、
计数一次、cli.check1 动态键在位；1e308/10**308/-90
接受不计数；坐标负超大 int/`"±1e999"`/5000 位串
helper 拒，LINE/PIN/COMPONENT 三调用方跳过计数
pin。plain runner 计数 22→23。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 23、check2 49、check3 54、
check4 51、kicad 13、report_html 21 PASS、inject
15 PASS、attribute 17 PASS、check4 coverage audit
72 全过 rc=0（逐个调用 test_* 核验）。与基线
22/49/54/51/13、21、15、17、72 对账：仅 check1
+1（本轮新增 pin 测试），余不变。

## 4. 下轮提案（step 84）与剩余清单

step 84：check2.py float 站点同款审计（9 处
float() 含注释）。已知同款嫌疑：check2 L615、
check3 L1204/L1354、extract L44 的
`math.isfinite(value)` 守卫对超大 int 同样抛
OverflowError（check1 本轮真洞的同型，待逐个实测
判定，不预判）。其余剩余：check3 float 站点
（19 处）、extract float 站点（6 处）、check4 源
token 站点（L1671/L1703/L1781 等 Gerber/钻孔
token，38 处 float() 含注释，RF/RJ 已修部分）、
check1 超大有限坐标几何溢出（§1 相邻实测：inf
引脚点进 JSON、nan 叉积误判附着，须先定降级
口径）。两提交，no push。
