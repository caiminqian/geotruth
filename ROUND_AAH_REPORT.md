# Round AAH 报告（queue H step 313）

基线 `705adb8`，代码+测试+README 提交
`bdcca35`（4 文件 +495/−2），本报告为末
提交。提交版树为 `git archive bdcca35`。

## 1. footprint model 路径段首泰米尔文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首泰米尔文（字母/独
立元音/visarga 记号/泰米尔数字）为标识符
字面形态合法零计（`தமிழ்.step`、
`dir/தமிழ்/c.step`、单字基名 `க.step`、
`${FOO}/தமிழ்.step`），独立元音/visarga/
泰米尔数字字面合法，virama/元音符号后置
合法；不设段首字符账、不与段首合并账双计
（口径同 YZ..AAG），段首连字符/竖线/裸 $
各入本账一不因泰米尔文漂移，泰米尔文组
合记号（Mn/Mc）段首照孤儿账计一，ZWJ/
ZWNJ 照 Cf 账计一，全角空格 U+3000 与
NBSP 照空白账计一。基名无扩展名账计一、
尾随空格/首空格/尾随点照计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/空段/
扩展名/内部点段/上跳/8.3 别名逐项叠加
（8.3 前缀恰六字计一、七字合法零计对照，
五码点词 `தமிழ்~1.step` 照计一），重复
model 逐个判。只入披露账、非 finding。无
代码改动（仅混合分隔账处口径注释），既有
期望无更新。README 账目枚举补段首泰米尔
文口径，测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 pts 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZR aligned/orthogonal
仲裁口径的其余类型扩展面）。
aligned/orthogonal/radial/diameter 必备
槽重复 pts 只计重复一，重复内部畸形（畸
形 xy/空/三点过量）另计一共二，首空重复
合法不救共二，三节点重复共二；leader 单
基线一上同口径（单挂一、重复共二、重复
畸形共三、首空重复合法共三）；center 非
专属槽逐节点计一（单挂一、重复共三、三
节点共五），重复畸形 xy/空不另叠共三、重
复三点过量另计一共四，首空重复合法共
三。非 Edge.Cuts dimension 重复 pts 不计
条数不计数。gr_text/fp_text 直挂逐个计一
入板框账、重复共二，property 直挂重复共
二入 footprint 账。无代码改动，pin 防仲裁
判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_circle SE 偏移舌

几何精确 pin（AAD 同几何终点北向半径方向
归一强化面，文件分支同 mm 几何）：锚圆短
边半径 5 + SE 偏移圆盘 center (21.5,-11.5)
r5 描边宽 2 fill solid。实心外缘 r6，南/
东舌心与锚圆顶/西/对角舌心、盘对角舌心
精确 0.5 为 circle 判别探针，盘心与锚心
实心精确 -2；fill none 环心舌 2.0 对照；
宽描边 4 南舌外移精确 0.5、原舌心精确
-0.5，零宽 solid 仍成盘 r5 南舌 1.5、盘
心 -2，旋转 90° 盘随转至 NE 北/东舌
0.5、盘心 -2。包围盒锚圆 -5..5/-5..5、盘
15.5..27.5/-17.5..-5.5 逐项断言，元素
type 序二 Circle。文件解析终点北向
（圆心 0.5461/-0.2921、终点
0.5461/-0.1651、描边宽 0.0508，size
0.762x0.254）同 mm 几何零 unknown，二元
素并补南/东舌与文件分支包围盒精确断言。

## 4. 零案例对账与测试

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
check2 69 / check3 236→237 / check4 132 /
kicad 330→332，总函数 1030→1033。结案门：
提交版树 `git archive bdcca35` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. AAI 提案

KiCad footprint model 路径段首泰卢固文形
态（泰卢固文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 重复
style 节点内部完整性披露 + check3 anchor
circle 与 gr_poly SE 偏移舌形 gap 精确
pin，三面实质复核。
