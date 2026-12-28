# Round RM 报告（队列 H step 84）

基线 HEAD e10ad6b（Round RL 报告）。代码提交 d73ed57
（本报告单独提交，no push）。范围：RL §4 候选 (d)
第二片——check2.py 全部 float() 转换站点审计：源
PCB/原理图 token 中的 inf/nan/bool/超大 int
（10**400 OverflowError）/超长数字串（静默 inf）
是否进入几何/比较/JSON 输出或未捕获中断。
check3/extract/check4 源 token 与超大有限坐标几何
溢出等相邻项留后续轮（§4 清单）。

上游 parse.py 用 json.loads 无损解析：`1e999`/
`Infinity`/`NaN` 字面量变 inf/nan float，400 位整数
变 int，字符串原样保留——守卫责任全在各消费站点。

## 1. check2 float 站点清单与逐个判定（修复前实测）

float() 共 9 处含注释/文档串，实代码三处（修复前
行号）：

- L619 `_transform_angle`（原理图 PIN `rotation`
  L1783、原理图 COMPONENT `rotation` L1803、PCB
  COMPONENT `angle`/`rotation` 回退 L2024 共用）：
  **真洞**。守卫 `math.isfinite(value)`（L615）本身
  对超大 int 抛 OverflowError（与 float() 同），
  ±10**400 的源文件使三调用方与 check_pin_mapping
  端到端未捕获中断整批（原始 JSON token 与直调均
  实测复现）。其余形态已守卫：inf/nan/bool/字符串
  数字计数 `malformed_rotation_inputs` 回退 0.0，
  None 未设不计数（NT 已 pin）；超大有限角
  1e308/10**308 照常接受（radians 缩小不溢出，
  有界安全，本轮 pin）。
- L651 `_line_endpoint_coordinate` 数值分支（原理图
  PIN/COMPONENT x/y、LINE 四端点、PCB PAD
  centerX/centerY、PCB COMPONENT x/y 共用，
  QS/QU/QV）：已守卫。bool 先拒，float() 的
  OverflowError 已捕获，inf/nan 经 isfinite 拒，
  返回 None 由调用方整条跳过并逐记录计数。负超大
  int 此前未 pin，本轮补。
- L656 同函数字符串分支：已守卫。`"inf"`/`"nan"`/
  `"1e999"`/5000 位数字串 float() 静默得 inf/nan，
  isfinite 拒后 None 跳过计数；非数字串 ValueError
  捕获。`"±1e999"`/超长串此前未 pin，本轮补。数字
  字符串合法接受口径不变（含 `" 1_000 "`/`.5` 等
  float() 语法）。

相邻实测（不在本片 float 站点范围，记 §4）：坐标为
超大有限值（原理图 COMPONENT x 与 PIN 本地 x 均为
1.7e308）时 `_transform` 平移溢出得 inf 引脚点，
进入 components 的 symbol_pins position 与 JSON
输出（非法 `Infinity`）；point_on_segment（check1
共用）叉积 inf−inf=nan 时比较恒假、落入包围盒判定
可误判附着（RL 已记）。修法涉及非有限引脚点的降级
语义（跳过/计数/照报），不新造语义，留后续轮定口径。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check2.py`：`_transform_angle` 改与
check1 RL/check4 RF 同款——先 float() 转换（捕获
OverflowError）再判 isfinite，超大 int 按既有畸形
口径计数 `malformed_rotation_inputs` 回退 0.0；
计数改 `stats.get` 懒创建（与 check1/check3/check4
同口径，零畸形不新增键；check_pin_mapping 预置 0
经 coverage 非零过滤，基线输出不变）。模块文档串
变换形态条补「溢出超大 int」。合法角、None、既有
畸形形态行为逐一不变。

`tests/test_check2.py`：新增
`test_rm_check2_float_sites_overflow_and_overlong_strings`：
原理图 COMPONENT/PIN rotation 与 PCB angle/rotation
回退 ±10**400 三调用方不抛、回退角 0、计数一次，
check_pin_mapping 与 cli.check2 coverage 动态键在
位；1e308/10**308/-90 接受不计数；坐标负超大
int/`"±1e999"`/5000 位串 helper 拒，原理图
LINE/PIN/COMPONENT 与 PCB PAD/COMPONENT 五调用方
跳过计数 pin。plain runner 计数 49→50。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 23、check2 50、check3 54、
check4 51、kicad 13、report_html 21 PASS、inject
15 PASS、attribute 17 PASS、check4 coverage audit
72 全过 rc=0（逐个调用 test_* 核验）。与基线
23/49/54/51/13、21、15、17、72 对账：仅 check2
+1（本轮新增 pin 测试），余不变。

## 4. 下轮提案（step 85）与剩余清单

step 85：check3.py float 站点同款审计（19 处
float() 含注释）。已知同款嫌疑：check3
L1204/L1354、extract L44 的 `math.isfinite(value)`
守卫对超大 int 同样抛 OverflowError（check1 RL/
check2 本轮真洞的同型，待逐个实测判定，不预判）。
其余剩余：extract float 站点（6 处）、check4 源
token 站点（L1671/L1703/L1781 等 Gerber/钻孔
token，38 处 float() 含注释，RF/RJ 已修部分）、
check1/check2 超大有限坐标几何溢出（§1 相邻实测：
inf 引脚点进 JSON、nan 叉积误判附着，须先定降级
口径）。两提交，no push。
