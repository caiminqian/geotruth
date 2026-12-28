# Round RN 报告（队列 H step 85）

基线 HEAD 11b5747（Round RM 报告）。代码提交 8bd326e
（本报告单独提交，no push）。范围：RM §4 候选 (d)
第三片——check3.py 全部 float() 转换站点审计：源
PCB token 中的 inf/nan/bool/超大 int（10**400
OverflowError）/超长数字串（静默 inf）是否进入几何/
间距比较/JSON 输出或未捕获中断。extract/check4 源
token 与超大有限坐标几何溢出降级口径留后续轮
（§4 清单）。

上游 parse.py 用 json.loads 无损解析：`1e999`/
`Infinity`/`NaN` 字面量变 inf/nan float，400 位整数
变 int，字符串原样保留——守卫责任全在各消费站点。

## 1. check3 float 站点清单与逐个判定（修复前实测）

`float(` 共 19 处含注释/函数名，另 `math.isfinite`
守卫 3 处（修复前行号）：

- L1204/L1208 `_transform_angle`（十个严格 wrapper
  共用：PAD padAngle/center/size/hole、COMPONENT
  x/y/angle、VIA center/diameter、LINE 端点/width、
  折线 path/ARC token）：**真洞**。守卫
  `math.isfinite(value)` 本身对超大 int 抛
  OverflowError（与 float() 同），±10**400 源 token
  使 PAD/VIA/LINE 等未包裹调用方与 load_elements
  端到端未捕获中断整批（原始 JSON token 与直调均
  实测复现）；COMPONENT 调用方有构造 try 包裹，
  不中断但整行丢弃（元素 12→8、计
  `malformed_check3_component_inputs`），与其余畸形
  形态（字符串/bool/NaN/inf：按字段计数回退 0.0、
  器件保留）口径不一致。其余形态已守卫：inf/nan/
  bool/字符串（含超长数字串、`"1e999"`，严格判定
  不解析）计数回退 0.0，None 未设不计数；超大有限
  值 1e308/10**308 照常接受（radians 缩小不溢出，
  有界安全，本轮 pin）。
- L1354 `_layer_id`（PAD layerId、LAYER body 回退、
  netted LINE、netted POLY/POUR/FILL 入场门共用）：
  **真洞**，同型。`math.isfinite(value)` 对超大 int
  抛 OverflowError，PAD/LINE 调用方未包裹整批中断
  （实测复现）；LAYER 的 try 只捕
  Type/Value/IndexError，同样不兜。其余形态已守卫：
  字符串/bool/1.5/NaN 计数回退各调用点既有默认，
  None/缺失未设计数；10**308 照常接受为层号
  （比较与 JSON 序列化均安全，本轮 pin）。
- L1183 `_float` 及 L525/L668/L815 三处 clearance
  消费：已守卫。bool 先拒，float() 的 OverflowError
  已捕获，`"inf"`/`"nan"`/`"1e999"`/5000 位数字串
  静默得 inf/nan 后 isfinite 拒回默认；clearance
  内部唯一写入点是 round(d, 3)。负超大 int/超长串/
  `"±1e999"` 此前未 pin，本轮补。数字字符串合法
  接受口径不变。
- L313 `_pour_containment_margin` 与 L2753
  `_line_half_width` 的 `float(element.width)`：上游
  已守卫。Segment.width 唯一源头是 `_line_width`
  严格判定返回的有限 float（或 dataclass 默认 0.0；
  KiCad 侧构造不传 width 用默认），超大 int/inf/nan
  无源 token 路径。LINE width=10**400 端到端 pin
  （计数回退 0）。
- L434 `_resolve_indexed_element` 的
  `float(center[0/1])`：内部值。center 来自 finding
  detail 的 center_a/b（round(anchor, 3) 的 float），
  无源 token 直达路径；anchor 本身溢出 inf 属超大
  有限坐标几何溢出，留 §4。
- L2797 `_candidate_indices` 的 `float(threshold)`、
  L2959/L2960 `scan_elements` 的
  `float(min_spacing/pour_clearance)`：参数非源
  token。CLI 侧 `_parse_nonnegative_finite` 已守卫
  （Round RK：inf/nan/溢出串用法错误拒绝，超大有限
  阈值照常放行）；内部调用传常量/已转换 float。
- L2901 `_round3` 的 `round(float(value), 3)`：内部
  几何 float（坐标/width/radius/hole_radius 均经
  严格 helper 或几何运算），无源 token 直达路径。
- L436/L991/L1013/L2868 `float("inf")`：常量哨兵，
  与源 token 无关。

相邻实测（不在本片 float 站点范围，记 §4）：坐标为
超大有限值时变换/距离运算溢出得 inf/nan，可进
finding detail 与 JSON 输出（非法 `Infinity`），
`_point_on_segment` 叉积 inf−inf=nan 时比较恒假可
误判；修法涉及非有限几何结果的降级语义（跳过/
计数/照报），不新造语义，留后续轮定口径（与
check1/check2 同项合并）。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check3.py`：`_transform_angle` 与
`_layer_id` 改与 check1 RL/check2 RM/check4 RF 同款
——先 float() 转换（捕获 OverflowError）再判
isfinite，超大 int 按各字段既有畸形键计数回退
（角度族回退 0.0，layerId 回退调用方默认）；两
helper 文档串补溢出口径。合法值、None、既有畸形
形态行为逐一不变。唯一行为变化：COMPONENT 超大
int 由 RC 的整行丢弃改为与其余畸形形态同口径的
按字段计数回退、器件保留；构造 try 与
`malformed_check3_component_inputs` 计数键保留作
防御（现无源形态可达，cli 零值过滤，基线输出
不变）。

`tests/test_check3.py`：新增
`test_rn_check3_float_sites_overflow_and_overlong_strings`：
两 helper ±10**400/5000 位串/`"±1e999"` 计数回退、
1e308/10**308 接受不计数，`_float` 负超大 int/超长
串补 pin；COMPONENT angle、PAD padAngle/centerX/
layerId、LINE width/layerId/startX、VIA diameter/
centerX 超大 int 端到端计数与回退几何（VIA 直径
回退 0 后跳过，同垃圾直径口径）；合成 POUR
layerId/path token、LAYER body layerId 超大 int
计数；cli 动态键在位且输出可 JSON 序列化。RC 测试
改名 `test_malformed_component_huge_int_counted_not_dropped`
并按新口径更新断言。plain runner 计数 54→55。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 23、check2 50、check3 55、
check4 51、kicad 13、report_html 21 PASS、inject
15 PASS、attribute 17 PASS、check4 coverage audit
72 全过 rc=0（逐个调用 test_* 核验）。与基线
23/50/54/51/13、21、15、17、72 对账：仅 check3
+1（本轮新增 pin 测试），余不变。

## 4. 下轮提案（step 86）与剩余清单

step 86：extract.py + check4.py 源 token float 站点
同款审计（extract 6 处 float()、L44 `math.isfinite`
同款嫌疑；check4 38 处 float() 含注释，Gerber/钻孔
token L1671/L1703/L1781 等，RF/RJ 已修部分，逐个
实测判定不预判）。其余剩余：check1/check2/check3
超大有限坐标几何溢出降级口径（§1 相邻实测：inf
坐标/引脚点进 JSON、nan 叉积误判，须先定降级
口径再修）。两提交，no push。
