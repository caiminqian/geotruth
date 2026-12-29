# Round WC 报告（queue H step 204）

基线 `bc4c4be`。三面实质复核：KiCad pad
layers 声明仲裁（重复节点/空 layers/未知
层/非铜层披露）+ 板框 dimension
format/style 内部畸形完整性披露 + check3
anchor circle 与 gr_rect fill solid 舌形
gap；含 WB 交叉验证窄残留四项。

## 1. pad layers 声明仲裁

合成证明改前真洞：只取首个 `(layers ...)`
节点、token 原样 `str()` 入表——重复节点
静默丢弃，空节点阻断后续合法致整焊盘铜
消失，未知层/非铜-only/空白层名/列表或
数值 token 全静默丢铜（smd）或回退全铜
（thru_hole），声明与判定层集偏差无信号。

现按文档序首合法节点胜（节点含至少一铜
层名或 `*.Cu`；畸形/无铜节点不阻断后续
合法），重复节点/空节点/未知层名/重复层
名/畸形 token 逐项计新键
`pad_layers_unknown_count` 入披露白名单
动态入 summary/scan；已知非铜层
（F.Paste/F.Mask/*.Mask 等标准名，含未入
板层表的标准名如 sht40 的 F.Paste）为
pad 合法声明不计数、层名表原样保留，层
名首尾空白去空白绑定并计数，`*.Cu` 与
具名铜层并存时具名铜层逐个计冗余（非铜
层保留）；无铜层声明计一（mask-only th
回退全铜口径不变、层名表不绑），声明铜
层全不在板层表计一，缺节点 thru_hole 旧
式不计数、非 thru_hole 缺节点计一。仲裁
先于 at/size 畸形跳过，整焊盘丢弃时层声
明偏差仍有信号（同 WB via 口径）。

## 2. 板框 dimension format/style 内部披露

合成证明改前真洞：WA 只核 format/style
内子节点名与重复，值槽整段静默——
`(units bogus)`、`(precision -1)`、
`(thickness -1)`、`(arrow_direction
sideways)`、空 format/style、多余槽均零
计数；合法 `(override_value "10mm")` 反
被当未知子节点误计。

现逐项计 `board_edge_unknown_count` 同
账，条数/段表不变，非 Edge.Cuts
dimension 不计数：空节点计一，裸标量/未
知子节点/重复声明逐项计（重复内部照核，
同 WB effects 口径）；format 文本槽
prefix/suffix/override_value 只认单字符
串（空串合法），units/units_format/
precision 只认单非负整数，
suppress_zeroes/keep_text_aligned 只认
yes/no；style thickness/arrow_length/
extension_height/extension_offset 只认单
非负数，text_position_mode 只认单非负整
数，arrow_direction 只认 inward/outward。
缺槽/畸形/多余逐槽计。

## 3. check3 anchor circle × gr_rect fill solid 舌形 gap

几何 sound pin 锁定（VE 只 pin fill none
描边）：锚点圆短边半径 5、偏移实心矩形
间隙带双相切 gap 0、右/上/角对角舌尖精
确 0.5、锚点圆 45 度舌尖精确 0.5、矩内
负 gap（实心不挖腔）；宽描边 4 外扩舌尖
仍 0.5、间隙带被吞没负 gap；零宽 solid
仍成矩两元素、fill none 零宽只剩锚点；
反序角点同矩；旋转 90° 矩随转（锚点圆
旋转不变）；文件解析 anchor circle +
gr_rect fill solid 零 unknown、锚点+矩两
元素。

## 4. WB 交叉验证窄残留四项

- 重复 layers 节点内部逐项计数：via/pad
  同口径，重复节点计一，内部未知层/重复
  层名/空白/畸形 token 同首节点口径另行
  逐项计，绑定不变，pin 锁定逐计数；
- dimension 内嵌 gr_text layer 全 token
  遍历：多余 token 里的 Edge.Cuts 照核
  （多余计一），非字符串/纯数值 token 计
  unknown（照核时由递归 layer 分账计、整
  段跳过时在预扫计，不重复），标注 layer
  首 token 非字符串/纯数值同计；
- font size 零值口径明示：size 双正数，
  零值与畸形同计 unknown，与 thickness
  非负（零合法）区分，注释+pin；
- 重复 size 列表 token 分账注释：占第二
  值槽的列表 token 按第二值畸形计一，第
  二值之后列表 token 按多余 token 逐个
  计，不另计未知子节点，pin 锁定。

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
/ check2 69 / check3 127→128 / check4 132
/ kicad 97→100，总函数 688→692，coverage
audit rc=0。结案门：提交版树
`git archive 753075f` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WD 提案

KiCad footprint layer 声明仲裁（重复节点/
畸形层名/未知层披露）+ 板框 dimension
type/pts/height/orientation/leader_length
值槽畸形完整性披露 + check3 anchor oval
与 gr_rect fill solid 舌形 gap，三面实质
复核。
