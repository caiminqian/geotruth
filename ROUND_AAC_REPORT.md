# Round AAC 报告（queue H step 308）

基线 `1f8f533`，代码+测试+README 提交
`6972686`（4 文件 +490/−2），本报告为末
提交。提交版树为 `git archive 6972686`。

## 1. footprint model 路径段首高棉文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首高棉文（字母/独立元
音/小节记号/高棉数字）为标识符字面形态合
法零计（`ម៉ូដែល.step`、
`dir/ម៉ូដែល/c.step`、单字基名 `ក.step`、
`${FOO}/ម៉ូដែល.step`），下标叠字后置/高棉
数字字面合法；不设段首字符账、不与段首合
并账双计（口径同 YZ..AAB），段首连字符/竖
线/裸 $ 各入本账一不因高棉文漂移，高棉文
组合记号（Mn/Mc，含前置元音符 U+17C1）段
首照孤儿账计一，ZWJ/ZWNJ 照 Cf 账计一，
全角空格 U+3000 与 NBSP 照空白账计一。基
名 `ម៉ូដែល`/`ក` 无扩展名账计一、尾随空
格/首空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字计一、七字合法零计对照），重复 model
逐个判。只入披露账、非 finding。无代码改
动（仅混合分隔账处口径注释），既有期望无
更新。README 账目枚举补段首高棉文口径，
测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 leader_length 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZI/ZU 首畸形仲裁/ZY 类
型错挂口径的内部值扩展面）。radial 必备槽
重复内部照核叠加：重复 inf/nan/溢出指数/
负值/零值/多余 token/嵌套/空在重复一外另
计一共二，重复字符串数值只计重复一（单字
符串数值零计、单负值/单零值一对照）；首畸
形/首空/首零值时重复合法不救必备性共二，
三节点末畸形共三。aligned/center 重复畸形
在单基线与错挂上同口径叠加共五。非
Edge.Cuts dimension 重复 leader_length 不
计条数不计数。gr_text_box 直挂
leader_length 逐个计一入板框账、重复共
二；fp_text_box 直挂在其基线一上逐个加
一，footprint 账不计。无代码改动，pin 防仲
裁判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_rect SE 偏移舌

几何精确 pin（ZJ 同几何强化面，
circle×gr_rect 四向闭合）：锚圆短边半径 5
+ SE 偏移矩 (16.5,-16.5)..(26.5,-6.5) 描
边宽 2 fill solid，实心外廓
15.5..27.5/-17.5..-5.5。南/东/北/西四舌
与锚圆顶舌精确 0.5，锚圆对角舌
(7.5/√2,-7.5/√2) 精确 0.5 为 circle 判别
探针，SE 角外判别探针 (29.5,-19.5) 距圆
角心 (26.5,-16.5) 为 3√2、减圆角半径 1
与探针半径 2 得 3√2−3 正小量；块心精确
-2（fill none 腔心舌 2.0 对照），宽描边 4
南舌外移、原舌精确 -0.5，零宽 solid 仍成
二元素、原南舌 1.5，旋转 90° 块随转至
NE、北/东舌精确 0.5。元素 type 序/锚圆/
包围盒逐项断言；文件解析同 mm 几何
（anchor circle 0.762x0.254 + SE 偏移
gr_rect 起终点 (0.4191,-0.4191)..
(0.6731,-0.1651) 描边宽 0.0508 fill
solid）零 unknown、精确二元素 type 序与
锚圆半径/包围盒/南东舌精确断言。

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
check2 69 / check3 231→232 / check4 132 /
kicad 320→322，总函数 1015→1018。结案门：
提交版树 `git archive 6972686` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. AAD 提案

KiCad footprint model 路径段首蒙古文形态
（蒙古文标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复 pts 节
点内部完整性披露 + check3 anchor circle
与 gr_circle SE 偏移舌形 gap 精确 pin，三
面实质复核。
