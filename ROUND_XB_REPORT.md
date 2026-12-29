# Round XB 报告（queue H step 229）

基线 `310e3b2`。三面实质复核：KiCad
footprint pad property 内部 at/layer/
effects 必备性披露 + 板框 dimension
override_value 值槽完整性披露 +
check3 anchor circle 与 gr_poly fill
solid 偏移舌形 gap。追加 XA 交叉验
证窄残留（§4）。

## 1. property 必备性与 pad property 值槽

合成证明改前真洞：footprint property
的 at/layer/effects 只核在场附属内部
偏差，三节点整体缺失整段静默——裸
`(property "Reference" "R1")` 与全形
态同零计数（KiCad 写出 property 恒
带 at/layer/effects）；pad property
节点只在白名单、值槽整段静默，
`(property bogus_token)`、空节点、多
余 token、重复、列表槽均零计数。

现名/值双标量在场时缺失 at/layer/
effects 逐个计一入
`footprint_unknown_count`（空节点在
场只计内部畸形不叠加，重复附属既有
口径不变；名/值缺失或列表移位已计
冲突账一、不叠加必备性，WS 分账口
径）。pad property 只认单 pad_prop_*
枚举 token（bga/fiducial_glob/
fiducial_local/testpoint/heatsink/
castellated，none 同合法），缺槽/未
知/列表槽计一、多余逐个计、重复计
一且内部照核，入 `pad_unknown_count`。
绑定口径不变。

既有 fixture 更新注明：WQ 合法形态
property 补 at/layer/effects 全形态保
零计数；WR property 容器内部案缺
effects 必备一，总数 9→10。

## 2. dimension override_value 值槽

合成证明改前真洞：override_value 节
点在场却空/纯空白与合法覆盖同零计
数静默（无覆盖声明冒充覆盖）。现空
值计一入 `board_edge_unknown_count`；
prefix/suffix 空串为恒写形态合法不
变，纯数值文本 "10" 为合法覆盖文本
不收紧（引号形态解析后不可分），缺
槽/列表/多余/重复既有口径不变，非
Edge.Cuts dimension 不计数。

## 3. anchor circle × gr_poly fill solid 偏移

几何 sound pin 锁定（WF 为 fill solid
东舌面、WG 为 fill none 面、XA 为锚
rect 偏移面）：锚圆短边半径 5 + SW
偏移方块 gr_poly 四点
(-26.5,-16.5)..(-16.5,-6.5) 描边宽
2 fill solid（实心外廓
-27.5..-15.5/-17.5..-5.5），块南/西
舌尖精确 0.5、块心负 gap（fill none
腔心舌 2.0 对照证实心）、锚圆顶舌
0.5；宽描边 4 南舌外移、零宽 solid
仍成块（锚圆+块二元素），旋转 90°
块随转。元素 type 有序断言（锚圆
Circle + 块 Polygon + 环边/角帽交
替十元素），文件解析零 unknown。

## 4. XA 交叉验证窄残留

四项全落地：多 pts 节点超需求组合
pin（aligned 三点+四点共四：超需求
一+一、WD 超三一、重复 pts 一；
center 二点+三点共四：超需求一+二、
重复一；center 合法单点双节点只计
重复一）；rect_delta out_of_range
分账注释（只首合法槽绑定时判一次、
重复合法超范围只计重复、丢弃焊盘
size 合法仍计、size 畸形不虚构）；
clearance 与 margins 存活口径差异注
释（clearance 有效值不要求铜层、
margins 要求 _pad_survives 含
layer_ids，两账 unknown 均含丢弃焊
盘）；新增测试空行收敛为两空行。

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
check3 152→153 / check4 132 /
kicad 155→157，总函数 771→774，
coverage audit rc=0。结案门：提交版
树 `git archive a18c9b6` 解包 52 字
符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. XC 提案

KiCad footprint attr 值槽完整性披露
+ 板框 dimension units/units_format/
precision 枚举范围完整性披露 +
check3 anchor oval 与 gr_poly fill
solid 偏移舌形 gap，三面实质复核。
