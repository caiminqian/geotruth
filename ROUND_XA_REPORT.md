# Round XA 报告（queue H step 228）

基线 `43eeb52`。三面实质复核：KiCad
footprint pad clearance/margins/
roundrect_rratio/rect_delta 值槽完整
性披露 + 板框 dimension leader_length
与 center/radial 专属槽完整性披露 +
check3 anchor rect 与 gr_poly fill
solid 偏移舌形 gap。追加 WZ 交叉验
证窄残留（§4）。

## 1. pad clearance/margins/rratio/rect_delta 值槽

合成证明改前真洞：四仲裁（clearance、
solder 三余量、roundrect_rratio、
rect_delta）位于 at/size 丢弃之后，
rratio/rect_delta/margins 更在无铜丢
弃之后——at 畸形或无铜焊盘四账偏差
整段静默为零；已绑定后重复声明只计
重复一、内部畸形/多余整段跳过；多
余 token 整项只计一（footprint 级
margins WU 已逐项、pad 级未扩）；
rect_delta 双槽畸形整项只计一。

现四仲裁前移至丢弃判定之前（同
net/layers 口径）：重复计一且内部照
核，多余 token 逐个计，rect_delta
缺槽/畸形逐槽计（size 畸形时超范围
无从判定不虚构、unknown 照计）；绑
定仍只认单合法槽首合法胜，有效值计
数仍只计入模焊盘（clearance 计
at/size 存活者、margins 计有铜存活
者）。pad 直挂 (margins ..) 非 KiCad
pad 节点，照计未知一不入白名单（同
WR B1 非 text_box 口径，pin 锁定）。
既有 fixture 更新注明：VW 重复畸形余
量 1→2（重复一+畸形一）。

## 2. dimension leader_length 与 center/radial 专属槽

合成证明改前真洞：pts 合法点超 type
需求整段静默——center 挂两三点、其
余类型挂三点均零计数（WD 只计超三
点）；错挂专属槽重复节点只按存在性
计一，第二错挂节点本身静默（leader
双 height 只计二）。

现超需求点逐 pts 节点逐个计（与 WD
超三点分账不双计：每节点计
min(valid,3)-need 正部，center 四点
共三、aligned 四点共二），错挂槽按
seen 节点数逐个计（aligned/
orthogonal 同口径，重复账另计不合
并）；radial 缺 leader_length、center/
leader 错挂 leader_length 既有口径
pin 锁定，非板框不计。既有 fixture
更新注明：WD 合法 aligned 三点改两
点（三点现超需求计一）。

## 3. anchor rect × gr_poly fill solid 偏移

几何 sound pin 锁定（WV 为 fill none
偏移面、VZ 为 fill solid 居中面）：矩
锚 30x10（x-15..15/y-5..5）+ SW 偏
移方块 gr_poly 四点
(-26.5,-16.5)..(-16.5,-6.5) 描边宽
2 fill solid，块南/西舌尖精确 0.5、
块心负 gap（WV 腔心舌 2.0 对照证实
心）、锚南舌 0.5；宽描边 4 南舌外移
至 -21 处 gap 仍 0.5、原南舌负 gap，
零宽 solid 仍成方块（南舌 1.5、块心
负 gap，与 WV 零宽 fill none 只剩矩
对照），旋转 90° 矩转竖块随转、东舌
0.5。元素 type 有序断言（锚矩+块+
环四边+四角帽十元素），文件解析零
unknown、footprint_unknown 不虚构键。

## 4. WZ 交叉验证窄残留

四项全落地：arc 重复点畸形+多余组合
pin（重复一+畸形一+多余二共四，段照
绑）；chamfer_ratio/die_length 下界注
释明示（零合法、负值计一）；首 pts
arc 内部审计与绑定账分工注释明示
（缺点/点畸形归绑定账、未知/裸/重复
点/点内多余归审计账，重复 pts 内 arc
缺点才在审计账逐个计）；fp_poly arc/
重复 pts pin（arc 重复畸形+多余共
三、重复 pts 共五、重复 pts 内 arc 缺
点共三，同 gr_poly 口径）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化
（CLI 直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；
无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0
（TMPDIR 指定、先清 /tmp/gtverify）：
check1 51 / check2 69 / check3 151→152
/ check4 132 / kicad 152→155，总函数
767→771，coverage audit rc=0。结案
门：提交版树 `git archive 0b5c5d0` 解
包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. XB 提案

KiCad footprint pad property 内部
at/layer/effects 必备性披露 + 板框
dimension override_value 值槽完整性
披露 + check3 anchor circle 与
gr_poly fill solid 偏移舌形 gap，三面
实质复核。
