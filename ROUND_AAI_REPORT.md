# Round AAI 报告（queue H step 314）

基线 `d1338ab`，代码+测试+README 提交
`147d7a3`（4 文件 +578/−5），本报告与
残留 pin 为末提交。提交版树为
`git archive 147d7a3`。

## 1. footprint model 路径段首泰卢固文形态

合成探针复核结论：段首泰卢固文本身无静
默洞，本轮为 sound pin 锁定，并修复一处
残留真洞（见下）。段首泰卢固文（字母/独
立元音/泰卢固数字）为标识符字面形态合法
零计（`తెలుగు.step`、`dir/తెలుగు/c.step`、
单字基名 `క.step`、`${FOO}/తెలుగు.step`），
virama/元音符号后置合法；不设段首字符账、
不与段首合并账双计（口径同 YZ..AAH），段
首连字符/竖线/裸 $ 各入本账一不因泰卢固
文漂移，泰卢固文组合记号（Mn/Mc，含
visarga U+0C03 为 Mc，与泰米尔 visarga
Lo 合法零计分账）段首照孤儿账计一，ZWJ/
ZWNJ 照 Cf 账计一，全角空格 U+3000 与
NBSP 照空白账计一。基名无扩展名账计一、
尾随空格/首空格/尾随点照计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/空段/
扩展名/内部点段/上跳/8.3 别名逐项叠加
（8.3 前缀恰六字计一、七字合法零计对照，
六码点词 `తెలుగు~1.step` 照计一），重复
model 逐个判。只入披露账、非 finding。
README 账目枚举补段首泰卢固文口径，测试
计数行同步更新（见 §4）。

残留处置（Discovery XJ–XK 两席，探针裁
决）：① DeepSeek 席 nit（chat/4066644）小
写环境变量为真洞——畸形小写/混合 KICAD
变体（`${kicad6_3dmodel}` 缺 _DIR、
`${kicad_3dmodel_dir}` 无数字、
`${kicad6_3dmodel_dir2}` 多尾缀）修复前
静默零计，现 KICAD 畸形变体判定按
`var.upper()` 比较同计一，正确形态小写/
混合（`${kicad6_3dmodel_dir}`）同认合法
零计，pin 锁定；中段盘符 `dir/C:/a.step`
照冒号账计一（盘符只在路径首剥离，中段
不豁免），小写盘符/双字/数字冒号同计一，
pin 并注明口径。nit3-5 表述/完整性级不强
制。② Qwen 席 NEEDS_WORK（chat/4066599）
家目录 `~/models/a.step` 与 `~user/` 段首
照波浪号账计一、中段 `~` 段合法零计，实
测 pin；相对路径 `a:b.step` 照冒号账计一
（单字冒号不作盘符豁免，与 `C:a.step` 同
口径），`ab:`/`1:` 同计一，pin 并注明口
径。P0-1 WA 计数、P0-2 必备槽前提、
P1-3/5、P2 完整性级不强制。

## 2. 板框标注 dimension 重复 style 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZE 重复 style 口径的
类型/内部畸形扩展面）。六类型 aligned/
orthogonal/radial/diameter 单挂合法零计、
重复一、重复畸形共二、三节点共二、缺失
一；leader/center 非专属槽单基线一上同
口径（单挂一、重复共二、重复畸形共三、
三节点共三、缺失共二）。重复内部畸形逐
项叠加：负/零/字符串厚度、枚举错、mode
超界、keep 非布尔、空 style、内部重复
槽、未知子节点、多余 token 单挂一、重复
共二、首畸形重复合法不救共二；单槽缺六
槽单挂六、重复共七。非 Edge.Cuts
dimension 重复 style 不计条数不计数。
gr_text/fp_text/gr_text_box/fp_text_box
直挂逐个计一、重复共二不深核内部，
property 直挂重复共二入 footprint 账。
无代码改动，pin 防仲裁判定漂移。既有期
望无更新。

## 3. check3 anchor circle 与 gr_poly SE 偏移舌

几何精确 pin（AAB 同几何点列逆序归一强化
面，文件分支同 mm 几何）：锚圆短边半径
5 + SE 偏移方块四点逆序
(16.5,-6.5)..(16.5,-16.5) 描边宽 2 fill
solid。实心外廓 15.5..27.5/-17.5..-5.5
与正序逐项相同，南/东舌心与锚圆顶/西/对
角舌心精确 0.5 为 circle 判别探针，块心
与锚心实心精确 -2；fill none 九元素腔心
舌 2.0 对照；宽描边 4 南舌外移精确 0.5、
原舌心精确 -0.5，零宽 solid 二元素仍成
块南舌 1.5、块心 -2，旋转 90° 块随转至
NE 北/东舌 0.5、块心 -2。整体包围盒
-5..27.5/-17.5..5 与元素 type 序十元素
逐项断言。文件解析逆序点列同 mm 几何零
unknown，十元素并补南/东舌与文件分支包
围盒精确断言。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同，cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 237→238 / check4 132 /
kicad 332→334，总函数 1033→1036。结案门：
提交版树 `git archive 147d7a3` 解包 52 字
符等长路径复跑全套全 rc=0（首跑 51 字符
路径致 report_html 确定性断言假 FAIL，已
按等长路径重跑全绿），验证树已清理。残
留 pin 随本报告提交，test_kicad 复跑
334 全绿。

## 5. AAJ 提案

KiCad footprint model 路径段首卡纳达文形
态（卡纳达文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 重复
format 节点内部完整性披露 + check3 anchor
circle 与 gr_line SE 偏移舌形 gap 精确
pin，三面实质复核。
