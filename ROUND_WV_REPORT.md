# Round WV 报告（queue H step 223）

基线 `9e5f32c`。三面实质复核：KiCad
footprint pad options/primitives 内部
必备槽完整性披露 + 板框 gr_arc/
gr_circle stroke/fill 节点必备性披露
+ check3 anchor rect 与 gr_poly fill
none 偏移舌形 gap。追加 WU 交叉验证
窄残留三项（§4）。

## 1. pad options/primitives 内部必备槽

合成证明改前真洞：options 未知子节点
`(options (anchor rect) (bogus 1))`、裸
token `(options bogus ...)`、clearance
值槽畸形 `(clearance bogus)`、重复+
多余 `(clearance outline) (clearance
convexhull extra)`、options 无 anchor
（锚形静默回退 rect）、空 `(options)`、
custom 焊盘无 primitives、空
`(primitives)`、图元无 stroke/fill 节
点（gr_circle/gr_arc 裸形态）全部
custom_primitive_unknown 零计数——自
定义焊盘声明与实际绑定铜形偏差无从
归因。

现逐 options 节点审计（重复节点内部照
核，重复 options 计数扩至其内
clearance 逐项）：合法附属仅 anchor/
clearance，未知子节点/裸 token 逐个
计；clearance 只认单 outline/
convexhull 槽（缺值/未知值计一、多余
逐个计、同节点重复计一且内部照核）；
首 options 无 anchor 计一。custom 焊盘
缺 primitives 节点计一、空 primitives
节点逐个计一（非 custom 不虚构）；图
元 stroke/fill 必备性：非 gr_line 无
stroke 且无直挂 width 计一（gr_line 缺
失已由零宽无铜退化计数不双计），
gr_arc/gr_circle/gr_rect/gr_poly 无
fill 节点计一；节点在场畸形已由
width/fill 仲裁计数不叠加。锚点/图元
绑定与几何口径不变。既有 fixture 更
新注明：VA gr_arc 无 fill 计数 3→4、
check3 VJ gr_arc 无 fill unknown 0→1。

## 2. 板框 gr_arc/gr_circle stroke/fill 必备性

合成证明改前真洞：Edge.Cuts 裸
gr_arc/gr_circle（无 stroke/fill 节
点）board_edge_unknown 零计数，描边
宽按零、fill 按缺省猜，板框段表与声
明偏差无信号。

现 `_edge_arc_circle_necessity` 共用
顶层 gr_* 与 footprint fp_* 两路：
gr_arc/gr_circle/fp_arc/fp_circle 无
width 声明（stroke 内与直挂皆无）计
一、无 fill 节点计一，入
board_edge_unknown 同账；节点在场畸
形已由 _edge_stroke_width/_edge_fill
计数不叠加（stroke 在场无 width 计必
备一、fill 畸形只计畸形一）。gr_line/
gr_rect/gr_poly 不虚构必备性，非
Edge.Cuts 不计数，段表绑定不变。既有
fixture 更新注明：VS 裸 gr_arc 计数
2→4、VT fp_arc 无 fill 与畸形 fp_arc
裸形态 2→5、VU 裸 fp_circle 2→4、
VX gr_arc 无 fill 1→2，WJ/WN 合法
gr_circle/fp_arc/gr_arc hide 形态补
stroke/fill 合法节点保持零/原计数。

## 3. anchor rect × gr_poly fill none 偏移

几何 sound pin 锁定（WP 为 oval 偏移
面）：矩锚 30x10（x-15..15/y-5..5）+
SW 偏移方环 gr_poly 四点
(-26.5,-16.5)..(-16.5,-6.5) 描边宽 2
fill none（环带外廓 -27.5..-15.5/
-17.5..-5.5，内腔 -25.5..-17.5/
-15.5..-7.5 不填），环南/西舌尖精确
0.5、腔心舌 2.0 无幻影填腔、锚南舌
0.5，宽描边 4 腔舌收至 1.0/南舌外移
一，零宽 fill none 只剩矩一 Polygon、
solid 腔舌负 gap 对照，旋转 90° 矩转
竖环随转同值。元素 type 有序断言（锚
矩 + 环四边 Polygon 与四角帽 Circle
交替共九），文件解析零 unknown、九元
素，footprint_unknown 不虚构键。

## 4. WU 交叉验证窄残留

三项全落地：dimension format/style 必
备槽 `required_inner` 改显式映射
`{"format": "units", "style":
"thickness"}`（原三元 else 默认
thickness，非 format/style 调用不再
误判）；clearance/余量首畸形不占重复
位口径注释明示 + pin（首声明畸形未绑
定时后续合法只绑不计重复，绑定后重
复才计一）；footprint margins 分支重
复计数耦合注释明示（重复一来自通用
seen 账，分支只核四槽不另计重复，改
名单/seen 口径须同步期望）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；
无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0
（TMPDIR 指定、先清 /tmp/gtverify）：
check1 51 / check2 69 / check3 146→147
/ check4 132 / kicad 142→144，总函数
752→755，coverage audit rc=0。结案
门：提交版树 `git archive 6b3516c` 解
包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. WW 提案

KiCad footprint pad padstack 内部
layer/shape/size 必备槽完整性披露 +
板框 gr_rect/gr_poly stroke/fill 与
gr_line stroke 节点必备性披露 +
check3 anchor rect 与 gr_line 偏移舌
形 gap，三面实质复核。
