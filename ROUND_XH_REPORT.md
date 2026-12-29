# Round XH 报告（queue H step 235）

基线 `d86fcac`（XG 报告提交）；代码
提交 `392fe27` 在基线之上，结案门提
交版树为 `git archive 392fe27` 解包
树（52 字符等长路径），本报告提交在
代码提交之上、只含本文件。三面实质
复核：KiCad footprint model offset/
rotate xyz 值域界完整性披露 + 板框
dimension style arrow_direction/
text_position_mode 必备性披露 +
check3 anchor circle 与 gr_rect fill
solid 偏移舌形 gap。追加 XG 交叉验
证窄残留（§4）。

## 1. footprint model offset/rotate 值域界

合成证明改前真洞：rotate 只认有限带
符号三槽，(rotate (xyz 720 0 0))/
(xyz 0 -720 0)/(xyz 360 360 360) 超
一整圈分量与合法姿态同零计数静默，
模型姿态声明未归一无从归因。现
rotate 分量只认 [-360,360] 度、超界
逐槽计一入 `footprint_unknown_count`
（三超界各三、重复 rotate 内部照核、
路径畸形时内部照计不叠加必备性，
360 整圈本身合法）；offset 分量界沿
`_signed_mm` 1e9 含界合法、超界计一
（pin 锁定），零/负合法不变。只入披
露账、非 finding。

## 2. dimension style arrow/text 必备性

合成证明改前真洞：WU 只把 thickness
列必备，style 缺 arrow_direction/
text_position_mode 与 KiCad 写出全形
态同零计数静默，标注箭头/文本声明无
从归因。现非空 style 缺两槽逐个计一
入 `board_edge_unknown_count`（缺两
槽二、缺一槽一、空节点已计一不叠加、
畸形在场不叠加缺失、重复 style 逐个
判共三）；arrow_length/extension 两
槽可选不虚构，非 Edge.Cuts 不计数。
既有 fixture 补全形态保原计数（WA/
WC/WU/XA/XD/XF/XG 等 style fixture
补 arrow_direction/text_position_
mode 合法槽），WI 串槽案计数 3→5
（style 缺三必备槽）注明。只入披露
账、非 finding。

## 3. anchor circle × gr_rect fill solid 偏移

几何 sound pin 锁定（XF 为锚 oval 同
矩块面、VE 为同锚 gr_rect fill none
面）：锚圆 r5（pad 30x10 短边半宽）
+ SW 偏移矩 (-26.5,-16.5)..(-16.5,
-6.5) 描边宽 2 fill solid。硬编码坐
标推导注释在位：矩块中心 (-21.5,
-11.5)、半宽 5+描边半宽 1 => 实心
外廓 -27.5..-15.5/-17.5..-5.5，舌探
针圆 r2 圆心距外廓面 2.5 => gap 精
确 0.5（南/西舌），锚圆顶/西舌
(0,7.5)/(-7.5,0) 距圆心 7.5-锚半径
5-探针半径 2=0.5（区别于 oval 西端
帽舌）；块心负 gap（fill none 腔心舌
2.0 对照证实心）；宽描边 4 南舌外
移、零宽 solid 仍成块，旋转 90° 矩
块随转、锚圆旋转不变顶舌仍 0.5。元
素 type/锚圆心半径/包围盒逐项断言，
文件解析零 unknown，二元素。

## 4. XG 交叉验证窄残留

三项全落地：负 scale 镜像合法性口径
明示（KiCad 模型缩放分量为正、镜像
经 rotate/offset 表达，负分量非写出
形态，计披露 unknown 非 finding，代
码注释+XH 测试注释）；README 总数分
项可复算（20 脚本逐项列数、合计
792）；check3 硬编码坐标推导注释
（§3 推导链写入测试注释）。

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
check3 158→159 / check4 132 /
kicad 167→169，总函数 789→792，
coverage audit rc=0。结案门：提交版
树 `git archive 392fe27` 解包 52 字
符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. XI 提案

KiCad footprint model hide/opacity 必
备性与值域完整性披露 + 板框
dimension style keep_text_aligned/
arrow_length 必备性披露 + check3
anchor circle 与 gr_poly fill solid
偏移舌形 gap，三面实质复核。
