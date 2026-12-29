# Round XC 报告（queue H step 230）

基线 `c0c5c46`。三面实质复核：KiCad
footprint attr 值槽完整性披露 + 板框
dimension units/units_format/precision
枚举范围完整性披露 + check3 anchor
oval 与 gr_poly fill solid 偏移舌形
gap。追加 XB 交叉验证窄残留（§4）。

## 1. footprint attr 值槽

合成证明改前真洞：空 `(attr)` 无
token 可核、与合法声明同零计数静默
（KiCad 写出 attr 恒带至少一 token，
无属性时整节点省略）；官方 token
`board_only` 不在已知集、合法声明反
计未知一。现逐空节点计一入
`footprint_unknown_attr_count`（重复
空节点另计重复一不合并），
`board_only` 入已知集只认不绑（重复
照计）；合法 token 绑定、未知/重复
token/列表项、mount 冲突既有口径不
变，scan 动态键非零才入。

## 2. dimension format 枚举范围

合成证明改前真洞：units/units_
format/precision 只认非负整数，
`(units 99)`/`(units_format 3)`/
`(precision 99)` 越界枚举与合法值同
零计数静默。现按 KiCad 枚举集逐槽核
范围：units 0..3（inch/mils/mm/
auto）、units_format 0..2（无后缀/
裸后缀/括号后缀）、precision 0..9
（X..X_XXXXX/V_VV..V_VVVVV），越界
计一入 `board_edge_unknown_count`；
边界合法、整值小数形态（2.0）合法口
径不变，重复越界逐节点计，非
Edge.Cuts dimension 不计数。style
text_position_mode 不在此面不收紧。

## 3. anchor oval × gr_poly fill solid 偏移

几何 sound pin 锁定（WL 为竖胶囊斜
偏移面、XB 为锚 circle SW 偏移
面）：横胶囊 30x10（段 x-10..10 半
径 5）+ SW 偏移方块 gr_poly 四点
(-26.5,-16.5)..(-16.5,-6.5) 描边宽
2 fill solid（实心外廓
-27.5..-15.5/-17.5..-5.5），块南/西
舌尖精确 0.5、块心负 gap（fill none
腔心舌 2.0 对照证实心）、胶囊顶/西
端帽舌 0.5；宽描边 4 南舌外移、零
宽 solid 仍成块，旋转 90° 随转。元
素 type 有序断言（锚胶囊 Polygon +
块 Polygon + 环边/角帽交替十元素，
胶囊包围盒 x[-15,15]/y[-5,5]），文
件解析零 unknown。

## 4. XB 交叉验证窄残留

三项全落地：pad property 枚举按
KiCad 官方文件格式文档核对——本地
基准 token 为 `pad_prop_fiducial_loc`
（XB 误写 `fiducial_local`，现修正、
误写形态计未知一），
`pad_prop_mechanical` 不在官方枚举
集、计未知一，合法集其余不变并逐
token pin；footprint property 多余裸
标量逐个计冲突账 pin（一个计一、两
个计二，必备性不叠加、
footprint_unknown 不虚构）；pad
property 列表槽 isinstance 注释明示
（列表槽经 str() 形态与枚举集必不
等、计一，无需前置守卫）。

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
（先 `rm -rf /tmp/gtverify`，TMPDIR
指定）：check1 51 / check2 69 /
check3 153→154 / check4 132 /
kicad 157→159，总函数 774→777，
coverage audit rc=0。结案门：提交版
树 `git archive fef94a1` 解包 52 字
符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. XD 提案

KiCad footprint locked/placed/tedit/
uuid 值槽完整性披露 + 板框 dimension
style text_position_mode/arrow_
direction 枚举范围完整性披露 +
check3 anchor circle 与 gr_arc fill
solid 偏移舌形 gap，三面实质复核。
