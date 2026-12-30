# Round YR 报告（queue H step 271）

基线 `b23174a`，代码提交 `73c2dc2`（4 文件
+552/−5，含 YQ 交叉验证窄残留处置），本
报告为第二提交。提交版树为
`git archive 73c2dc2`。

## 1. footprint model 路径历史展开段内形态

合成探针证明真洞并修复：段内 `!!`
（`a!!b.step`、`dir/a!!b.step`、
`echo!!.step`）此前与合法段内单感叹号同零
计数静默（YF 只扩段首感叹号）——`!!` 为交
互 shell 历史展开记号、段内出现同样被展开
改写。现剥离 scheme/盘符后的段逐处计一入
`footprint_unknown_count`：段内 `!!` 非重
叠逐处计（`a!!!!b` 两处、`a!!!b` 一
处）；段首感叹号连串只入 YF 段首账不双计
（`!!!.step` 仍一、`!!x!!` 段首一与段内
一共二），段首连字符后 `!!` 照计段内一
（`-!!.step` 共二）。`!$` 段内形态由裸
`$` 账计一不另设账（`a!$.step` 一，同 YL
`$(...)` 口径），段首 `!$` 段首一与裸
`$` 一共二、`!$!!` 另叠段内 `!!` 一共
三；段内单感叹号、全角感叹号合法。与盘
符/变量邻接/扩展名/混合分隔符/尾随空格逐
项叠加，重复 model 逐个判。只入披露账、非
finding。既有期望无更新（无既有用例含段内
`!!`）。README 账目枚举补历史展开口径。

## 2. 板框标注 font 内重复 bold 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 的 bold
重复第二起逐个计一入
`board_edge_unknown_count`，值域照核叠
加：重复合法一、三重复二、重复畸形 token/
多余 token/数值/嵌套 token 共二；裸
`(bold)`/`(italic)` 为 KiCad 合法标志写
出（WB fixture 明示）零计、重复裸标志只计
重复一；缺 bold 必备性计一对照；重复 font
与重复 bold 叠加照计（两 font 均重复 bold
共三）。直挂 font 非合法子节点逐个计一、内
部不深核。跨 gr_text/fp_text/gr_text_box/
fp_text_box/dimension 嵌套 gr_text 同账，
footprint property 入 footprint 账，非
Edge.Cuts 不计数不计条数。对照 YI 重复
stroke 曾整段静默真洞，font 内 bold 面已
计、无代码改动，pin 防重复判定漂移（同 YO
重复 font/YP 重复 size/YQ 重复 thickness
面对照）。既有期望无更新。

## 3. anchor rect × gr_poly SE 偏移

几何 sound pin 锁定（XS NE、XA SW，本轮
SE 镜像防方向符号漂移；YQ 为 oval 锚同图
元 SE 面对照）：矩锚 30x10 + SE 偏移方块
gr_poly 四点 (16.5,-16.5)..(26.5,-6.5)
描边宽 2 fill solid。实心外廓
15.5..27.5/-17.5..-5.5，舌探针半径 2：
南/东舌心与矩锚顶/西舌心精确 0.5；块心实
心精确 -2（fill none 腔心舌 2.0 对照）；
宽描边 4 南舌外移、原舌心精确 -0.5，零宽
solid 仍成块，旋转 90° 块随转至 NE、矩锚
转 10x30。矩判别探针锚角舌心 (15,-5) 精
确 -2（oval 锚则正小量）。元素 type 有序
断言（十元素），文件解析零 unknown、十元
素并补 type 序与整体 bbox
-15..27.5/-17.5..5 几何断言，文件尺寸与
内存口径同 mm 值。

## 4. YQ 交叉验证窄残留

三项全落地：文件侧 bbox 三处（YP/YQ/YR
用例）`hasattr` 改显式
`isinstance(Polygon/Circle)` 类型判断、未
知类型断言失败；`("$[]].step", 2)` 注释固
化首个 `]` 为字面成员约定（glob 字符类紧
跟 `[` 的 `]` 不闭合、第二个 `]` 才闭合成
类）；精确负 gap 补几何依据注释（舌心落多
边形实心铜内恒返 -舌半径 -2、与埋入深度无
关，舌心在铜外穿入返穿深负值，宽描边原南
舌心精确 -0.5）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 194→195 / check4 132 /
kicad 239→241，总函数 897→900。结案门：
提交版树 `git archive 73c2dc2` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YS 提案

KiCad footprint model 路径历史替换段
（`!^` 式段内形态）完整性披露 + 板框标注
font 内重复 italic 节点内部完整性披露 +
check3 anchor rect 与 gr_poly NW 偏移舌形
gap（rect×gr_poly 四向闭合），三面实质复
核。
