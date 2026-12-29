# Round XI 报告（queue H step 236）

基线 `6589e52`（XH 报告提交）；代码
提交 `e33f078` 在基线之上，结案门提
交版树为 `git archive e33f078` 解包
树（52 字符等长路径），本报告提交在
代码提交之上、只含本文件。三面实质
复核：KiCad footprint model hide/
opacity 必备性与值域完整性披露 + 板
框 dimension style keep_text_aligned/
arrow_length 必备性披露 + check3
anchor circle 与 gr_poly fill solid
NE 偏移舌形 gap。追加 XH 交叉验证窄
残留（§4）。

## 1. footprint model hide/opacity 必备性与值域

合成证明改前真洞：XF 只把 offset/
scale/rotate 列必备、hide/opacity 可
选不虚构，路径合法却缺 hide/opacity
（全缺/只挂其一）与 KiCad 写出全形态
同零计数静默，可见性/不透明度声明无
从归因。现路径合法时缺失逐个计一入
`footprint_unknown_count`（全缺二、缺
一槽一、畸形在场不叠加缺失、重复计
一且内部照核、路径畸形只计路径一不
叠加必备性但内部畸形照计）；值域既
有口径 pin 锁定：hide 只认裸声明或单
yes/no，opacity 只认单 [0,1] 数（0 全
透明/1 全不透明合法，界外/负/畸形计
一）。格式上可选、KiCad 写出恒全形
态，只计披露 unknown、非 finding（同
XF 口径）。既有 fixture 补 hide/opacity
全形态保原计数（WQ/WR/WS/XF/XG/XH
等），XF 裸路径案计数 3→5、只挂 hide
3→4、只挂 offset 2→4、缺 offset
1→3 注明。

## 2. dimension style keep/arrow 必备性

合成证明改前真洞：XH 只把 thickness/
arrow_direction/text_position_mode 列
必备，style 缺 keep_text_aligned/
arrow_length 与 KiCad 写出全形态同零
计数静默。现非空 style 缺两槽逐个计
一入 `board_edge_unknown_count`（缺两
槽二、缺一槽一、空节点已计一不叠加、
畸形在场不叠加缺失、重复 style 逐个
判共五）；extension 两槽可选不虚构，
非 Edge.Cuts 不计数。既有 fixture 补
全形态保原计数（WA/WC/WI/WU/XD/XF/
XG/XH 等 canonical style 补
arrow_length/keep_text_aligned 合法
槽），WC 畸形案 7→9、重复案 6→8，WI
串槽案 5→7，XG 缺 arrow_length 案计
数 +1，XH 各案 +2（arrow_length 案
+1）、重复 style 案 3→5，均注明。只入
披露账、非 finding。

## 3. anchor circle × gr_poly fill solid NE 偏移

几何 sound pin 锁定（XB 为同锚 SW 偏
移面，本轮 NE 镜像面防方向符号漂
移）：锚圆 r5（pad 30x10 短边半宽）
+ NE 偏移方块 (16.5,6.5)..(26.5,
16.5) 描边宽 2 fill solid。硬编码坐
标推导注释在位：块中心 (21.5,11.5)、
半宽 5+描边半宽 1 => 实心外廓
15.5..27.5/5.5..17.5，舌探针半径 2：
北舌心 (21.5,20)/东舌心 (30,11.5)
距外廓 2.5、减探针半径得 gap 精确
0.5，锚圆底舌 (0,-7.5) 同 0.5，块心
负 gap（fill none 腔心舌 2.0 对照证
实心）；宽描边 4 北舌外移、零宽
solid 仍成块（锚圆+块二元素），旋转
90° 块随转至 NW 西舌 0.5。元素 type
有序断言（锚圆+块+环四边+四角帽十
元素），文件解析零 unknown。

## 4. XH 交叉验证窄残留

四项全落地：rotate 界口径明示（披露
界非归一判定，720 度几何等价 0 度但
非写出形态照计、不取模放行，注释写
入常量处）；XD dim() 补槽改显式传参
（text_position_mode/arrow_direction
具名参数，不再子串探测补槽）；畸形在
场+缺槽组合 pin（model hide 畸形+缺
opacity 共二、opacity 畸形+缺 hide 共
二；style keep 畸形+缺 arrow_length
共二、arrow_length 畸形+缺 keep 共
二，不合并）；rotate 界抽命名常量
`_MODEL_ROTATE_LIMIT_DEG = 360`。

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
check3 159→160 / check4 132 /
kicad 169→171，总函数 792→795，
coverage audit rc=0。结案门：提交版
树 `git archive e33f078` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已
清理。

## 6. XJ 提案

KiCad footprint model 路径扩展名/
${KICAD*_3DMODEL_DIR} 变量形态完整性
披露 + 板框 dimension style extension
两槽必备性披露 + check3 anchor oval
与 gr_poly fill solid NE 偏移舌形
gap，三面实质复核。
