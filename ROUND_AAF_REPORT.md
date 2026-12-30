# Round AAF 报告（queue H step 311）

基线 `e867769`，代码+测试+README 提交
`a972aae`（4 文件 +537/−2），本报告为末
提交。提交版树为 `git archive a972aae`。

## 1. footprint model 路径段首僧伽罗文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首僧伽罗文（字母/独立
元音/小节记号/僧伽罗数字）为标识符字面形
态合法零计（`සිංහල.step`、
`dir/සිංහල/c.step`、单字基名 `ක.step`、
`${FOO}/සිංහල.step`），独立元音/小节记
号/僧伽罗数字字面合法，元音符号/杀音符后
置合法；不设段首字符账、不与段首合并账双
计（口径同 YZ..AAE），段首连字符/竖线/裸
$ 各入本账一不因僧伽罗文漂移，僧伽罗文组
合记号（Mn/Mc）段首照孤儿账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格 U+3000
与 NBSP 照空白账计一。基名 `සිංහල`/`ක`
无扩展名账计一、尾随空格/首空格/尾随点照
计一，与绝对/UNC/盘符/scheme/%VAR%/glob/
保留名/空段/扩展名/内部点段/上跳/8.3 别名
逐项叠加（8.3 前缀恰六字计一、七字合法零
计对照，五字词 `සිංහල~1.step` 照计一），
重复 model 逐个判。只入披露账、非
finding。无代码改动（仅混合分隔账处口径注
释），既有期望无更新。README 账目枚举补段
首僧伽罗文口径，测试计数行同步更新（见
§4）。

## 2. 板框标注 dimension 重复 orientation 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（AAB 必备槽内部值/ZX 类
型错挂口径的非专属槽内部扩展面）。
radial/diameter 非专属槽 orientation 逐节
点计一、重复另计一（单挂一、重复共三），
重复内部畸形（超一整圈/畸形值/inf/空/多余
token）另计一共四，重复字符串数值/整圈界
只计节点与重复共三，首畸形重复合法不救共
四，三节点末畸形共六；leader/center 在各
自单基线一上同口径（单挂共二、重复共四、
重复畸形共五、三节点末畸形共七）。非
Edge.Cuts dimension 重复 orientation 不计
条数不计数。gr_text/fp_text/gr_text_box/
fp_text_box 直挂逐个计一入板框账、重复共
二（直挂超界值只计节点一、不核值域），
property 直挂入 footprint 账一。无代码改
动，pin 防仲裁判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_rect SE 偏移舌

几何精确 pin（AAC 同几何起终点逆序归一强
化面，文件分支同 mm 几何）：锚圆短边半径
5 + SE 偏移矩 start (26.5,-6.5) end
(16.5,-16.5) 逆序对角、描边宽 2 fill
solid，归一后实心外廓与正序逐项相同
15.5..27.5/-17.5..-5.5。南/东/北/西四舌
与锚圆顶/对角舌精确 0.5，SE 角外判别探
针 (29.5,-19.5) 精确 3√2-3，块心实心精
确 -2；fill none 逆序九元素腔心舌 2.0，
宽描边 4 南舌外移、零宽 solid 仍成二元
素，旋转 180° 块随转至 NW 北/西舌精确
0.5、包围盒 -27.5..-15.5/5.5..17.5。元素
type 序/锚圆/包围盒逐项断言，文件解析逆
序 start/end 同 mm 几何（size
0.762x0.254、起终点与描边宽 0.0508）零
unknown，二元素 type 序与锚圆半径/包围
盒/南东舌精确断言。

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
check2 69 / check3 234→235 / check4 132 /
kicad 326→328，总函数 1024→1027。结案门：
提交版树 `git archive a972aae` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. AAG 提案

KiCad footprint model 路径段首马拉雅拉姆
文形态（马拉雅拉姆文标识符式段首，段首合
并账口径）完整性披露 + 板框标注 dimension
重复 leader_length 节点内部完整性披露 +
check3 anchor circle 与 gr_arc SE 偏移舌
形 gap 精确 pin，三面实质复核。
