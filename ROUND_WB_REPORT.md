# Round WB 报告（queue H step 203）

基线 `c16ee47`。三面实质复核：KiCad via
layers 声明仲裁（重复/畸形层名/空 layers/
未知层披露）+ 板框 Edge.Cuts 标注
effects/font/justify 内部畸形完整性披露 +
check3 anchor rect 与 gr_rect fill solid
舌形 gap；含 WA 交叉验证窄残留四项。

## 1. via layers 声明仲裁

合成证明改前真洞：只取首个 `(layers ...)`
节点、token 原样 `str()` 入表——重复节点
静默丢弃，空 layers/未知层名/非铜层/列
表或数值 token/空白层名全静默回退全铜层
判定（盲孔错层声明扩成通孔、层集偏差无
信号），重复层名与 `*.Cu` 并具名层亦零
计数。

现按文档序首合法节点胜（节点含至少一合
法铜层名或 `*.Cu`；畸形节点不阻断后续
合法），重复节点/空节点/未知或非铜层名/
重复层名/畸形 token 逐项计新键
`via_layers_unknown_count` 入披露白名单
动态入 summary/scan；层名首尾空白去空白
绑定并计数，`*.Cu` 与具名层并存时具名
层逐个计冗余只绑通配；部分合法只绑合法
层不扩全铜。无合法层名回退全铜口径不变
（保守判定+计数披露）；缺 layers 节点为
旧式通孔不计数。仲裁先于 center/size 畸
形跳过，整 via 丢弃时层声明偏差仍有信号
（同 WA drill 口径）。

## 2. 板框标注 effects 内部畸形披露

合成证明改前真洞：WA 只核 effects 内子
节点名（font/justify/hide）与重复，font
内部与 justify token 整段静默——
`(font (size x y) (bogus 1))`、`(justify
bogus left left)`、空 font/justify/effects
均零计数。

现逐项计 `board_edge_unknown_count` 同
账，条数/段表不变，非 Edge.Cuts 标注不
计数，dimension 嵌套 gr_text 同口径：未
知子节点/裸标量/重复声明逐项计；font 内
face/size/thickness/bold/italic/
line_spacing/color 数值槽缺失/畸形/多余
逐槽计（size 双正数、thickness 非负、
line_spacing 正数、color 四槽 0..255），
bold/italic/hide 只认裸声明或 yes/no；
justify 只认 left/right/top/bottom/mirror，
重复与对向并存（left+right、top+bottom）
逐项计；空 effects/font/justify 各计一。

## 3. check3 anchor rect × gr_rect fill solid 舌形 gap

几何 sound pin 锁定（VF 只 pin 同心 solid
与 fill none 描边）：偏移实心矩形间隙带
双相切 gap 0、右/上/角对角舌尖精确
0.5、矩内负 gap（实心不挖腔）；宽描边
4 外扩舌尖仍 0.5、间隙带被吞没负 gap；
零宽 solid 仍成矩两元素、fill none 零宽
只剩锚点；反序角点同矩；旋转 90° 随转；
文件解析 anchor rect + gr_rect fill solid
零 unknown、锚点+矩两元素。

## 4. WA 交叉验证窄残留四项

- 重复 drill/size 声明内部逐项计数：重复
  声明计一，内部多余 token/未知子节点/畸
  形值同首声明口径另行逐项计（重复 drill
  空声明/畸形值、重复 size 多余 token/第
  二值畸形、首 size 第二值在 drill 已绑时
  重复与畸形分账），绑定值不变，pin 锁
  定逐 via 计数；
- 重复 size 无第二值计一：此前零计数，现
  同重复声明计一，干净重复 drill/size 各
  一不变；
- dimension 内嵌 gr_text layer 判断：显式
  非空层名全非 Edge.Cuts 时整段不入板框
  账（同顶层标注先筛 layer 口径）；无
  layer/空 layer 继承 dimension 的
  Edge.Cuts 照核（空 layer 畸形计数在
  内），任一 layer 为 Edge.Cuts 照核，条
  数不变；
- `diameter_oval` 逐轴跨层包络口径明示：
  逐轴最小分别取自焊盘本体与各铜层
  padstack 尺寸、双轴最小可来自不同层，
  是逐轴跨层包络未必对应任一单层实际尺
  寸；与 ring_axes 同源逐轴取小，逐轴环
  宽可由包络精确复算，代码注释与 padstack
  双层 pin 明示（本体 2.0x1.0、F.Cu
  1.8x1.2、B.Cu 2.2x0.9 包络 1.8x0.9）。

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
/ check2 69 / check3 126→127 / check4 132
/ kicad 94→97，总函数 684→688，coverage
audit rc=0。结案门：提交版树
`git archive 0cc862c` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WC 提案

KiCad pad layers 声明仲裁（重复节点/空
layers/未知层/非铜层披露）+ 板框
dimension format/style 内部畸形完整性披
露 + check3 anchor circle 与 gr_rect fill
solid 舌形 gap，三面实质复核。
