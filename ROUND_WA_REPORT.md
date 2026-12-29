# Round WA 报告（queue H step 202）

基线 `fdd7e9a`。三面实质复核：KiCad via
drill 声明仲裁（重复/畸形/多余 token/
offset 形态披露）+ 板框 Edge.Cuts
gr_text/fp_text/dimension 未知子节点完整
性披露 + check3 anchor rect 与 gr_circle
fill solid 舌形 gap；含 VZ 交叉验证窄残
留三项。

## 1. via drill 声明仲裁

合成证明改前真洞：规范形态 `(drill d2)`
与旧式 `(size d d2)` 第二值只取首声明静
默首胜——重复异值零信号、畸形首声明
（bogus/负值/缺值/oval）阻断后续合法整
孔消失，声明环宽 0.15mm/孔距 0.5mm 下
drill 0.5 的 via 全假绿；多余 token/
offset/未知子节点整段忽略。

现按文档序逐声明仲裁首合法胜（畸形不阻
断后续合法），畸形/重复/多余 token 逐项
计新键 `via_drill_unknown_count` 入披露
白名单动态入 summary/scan；offset 非 via
规范形态逐项计数披露，钻孔值照常绑定于
via 中心不猜孔位偏移（与 pad drill
offset 入几何口径区分明示）；显式零钻孔
合法绑定 0.0 同 UT 口径、规则下照判违
规不作畸形。仲裁先于 center/size 畸形
跳过执行，整 via 丢弃时 drill 声明偏差
仍有信号；diameter 畸形整条跳过、drill
畸形单独回退 None 铜元素保留口径不变。

## 2. 板框标注未知子节点披露

合成证明改前真洞：Edge.Cuts 上 gr_text/
fp_text/dimension 只计标注条数，未知子
节点/裸标量/重复附属节点整段静默、
unknown 为零，标注声明与实际解析偏差无
从归因（VZ 只扩图形图元）。

现逐项计 `board_edge_unknown_count` 同
账，标注条数与段表口径不变，非
Edge.Cuts 标注不计数。合法附属：gr_text
at/layer/effects/uuid/render_cache，
fp_text 另 hide，dimension type/layer/
uuid/pts/height/orientation/
leader_length/gr_text/format/style；
effects 内合法仅 font/justify/hide，
format/style 内合法集同 KiCad 尺寸标注
形态，dimension 嵌套 gr_text 同口径核
未知子节点（条数不叠加）。裸标量 gr_text
首个为文本、fp_text 前二为类型+文本，其
余逐个计数；gr_text 文本缺失计一
（fp_text 值槽畸形已计 property 冲突账
不叠加）。

## 3. check3 anchor rect × gr_circle fill solid 舌形 gap

几何 sound pin 锁定：锚点 20x10 与实心
盘 r10 间隙带双相切 gap 0、盘外侧/上方/
对角舌尖精确 0.5（圆精确非采样）、盘内
负 gap（实心不挖腔）；宽描边 4 外扩
r12 后舌尖仍 0.5、间隙带被吞没负 gap；
零宽 solid 仍成盘两元素、fill none 零
宽只剩锚点；旋转 90° 盘随转；文件解析
anchor rect + gr_circle fill solid 零
unknown、锚点+盘两元素。

## 4. VZ 交叉验证窄残留三项

- `(layer)` 空值计 unknown：图形图元与
  标注两 helper 同口径，缺值/空串/空白
  逐项计 `board_edge_unknown_count`，重
  复与空值分账（重复空 layer 计二），多
  余 token 照常逐项计，段表/条数不变，
  pin 锁定；
- 畸形 offset 连坐口径明示：pad drill
  offset 畸形/重复/未知子节点使整条声明
  不绑定（不只拒 offset 保留尺寸——孔位
  不明时按焊盘中心猜孔位入判定是假几
  何），计数披露、后续合法 drill 照常绑
  定，代码注释与 pin 明示；
- oval 环宽 detail 逐轴披露：detail
  diameter/drill 单值（短边/长轴）无法复
  算逐轴环宽，现另带 `diameter_oval`
  （铜层逐轴最小尺寸）与
  `annular_width_axes`（逐轴环宽，
  annular_width 为其小者），offset 非零
  另带 `drill_offset` 双维，逐值 pin 可
  复算。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，
四文件 sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先清
`/tmp/gtverify`，TMPDIR 指定）：check1 51
/ check2 69 / check3 125→126 / check4 132
/ kicad 91→94，总函数 680→684，coverage
audit rc=0。结案门：提交版树
`git archive 0a04785` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WB 提案

KiCad via layers 声明仲裁（重复/畸形层
名/空 layers/未知层披露）+ 板框
Edge.Cuts 标注 effects/font/justify 内
部畸形完整性披露 + check3 anchor rect
与 gr_rect fill solid 舌形 gap，三面实
质复核。
