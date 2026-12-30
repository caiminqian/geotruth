# Round AAD 报告（queue H step 309）

基线 `c085a3f`，代码+测试+README 提交
`5913583`（4 文件 +508/−2），本报告为末
提交。提交版树为 `git archive 5913583`。

## 1. footprint model 路径段首蒙古文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首蒙古文（字母/独立元
音/小节记号/蒙古数字）为标识符字面形态合
法零计（`ᠮᠣᠳᠧᠯ.step`、
`dir/ᠮᠣᠳᠧᠯ/c.step`、单字基名 `ᠠ.step`、
`${FOO}/ᠮᠣᠳᠧᠯ.step`），涅鲁古/托多软连字
符/阿礼伽利字母/蒙古数字字面合法，自由变
体选择符后置合法；不设段首字符账、不与段
首合并账双计（口径同 YZ..AAC），段首连字
符/竖线/裸 $ 各入本账一不因蒙古文漂移，
自由变体选择符（Mn）段首照孤儿账计一，元
音分隔符 U+180E 照 Cf 账计一（段内同计），
ZWJ/ZWNJ 照 Cf 账计一，全角空格 U+3000
与 NBSP 照空白账计一。基名 `ᠮᠣᠳᠧᠯ`/`ᠠ`
无扩展名账计一、尾随空格/首空格/尾随点照
计一，与绝对/UNC/盘符/scheme/%VAR%/glob/
保留名/空段/扩展名/内部点段/上跳/8.3 别名
逐项叠加（8.3 前缀恰六字计一、七字合法零
计对照），重复 model 逐个判。只入披露账、
非 finding。无代码改动（仅混合分隔账处口
径注释），既有期望无更新。README 账目枚举
补段首蒙古文口径，测试计数行同步更新（见
§4）。

## 2. 板框标注 dimension 重复 pts 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZR/ZV/ZZ 重复 pts 仲裁
口径的类型/xy 内部扩展面）。leader/radial
重复 pts 在各自单基线上加一（leader 单基
线一、重复共二，空重复共三；radial 单基线
零、重复一），center 重复空 pts 在单基线一
上共三、重复单 xy 共二。重复 pts 的 xy 内
部照核叠加：字符串数值 xy 只计重复一，单
值/三值/嵌套/nan xy 各共二，同点退化只计
重复一，三节点末空共三；首 pts xy 畸形时
重复合法不救必备性共三。非 Edge.Cuts
dimension 重复 pts 不计条数不计数。
gr_text_box 直挂 pts 逐个计一入板框账、重
复共二；fp_text_box 直挂在其基线一上逐个
加一，footprint 账不计。无代码改动，pin
防仲裁判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_circle SE 偏移舌

几何精确 pin（ZM SW 纵轴镜像，
circle×gr_circle 四向闭合）：锚圆短边半径
5 + SE 偏移圆盘 center (21.5,-11.5) r5 描
边宽 2 fill solid，实心外缘 r6。南/东舌与
锚圆顶/西舌精确 0.5，锚圆对角舌
(7.5/√2,-7.5/√2) 与盘对角舌精确 0.5 为
circle 判别探针；盘心与锚心精确 -2（fill
none 环心舌 2.0 对照），宽描边 4 南舌外移
精确 0.5、原舌心精确 -0.5，零宽 solid 仍
成盘 r5 南舌 1.5、盘心 -2，旋转 90° 盘随
转至 NE、北/东舌精确 0.5。元素 type 序/
锚圆/包围盒逐项断言；文件解析同 mm 几何
（anchor circle 0.762x0.254 + SE 偏移
gr_circle 圆心 0.5461/-0.2921、终点
0.6731/-0.2921、描边宽 0.0508 fill
solid）零 unknown、精确二元素 type 序与包
围盒/南东舌精确断言。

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
check2 69 / check3 232→233 / check4 132 /
kicad 322→324，总函数 1018→1021。结案门：
提交版树 `git archive 5913583` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. AAE 提案

KiCad footprint model 路径段首藏文形态（藏
文标识符式段首，段首合并账口径）完整性披
露 + 板框标注 dimension 重复 height 节点
内部完整性披露 + check3 anchor circle 与
gr_line SE 偏移舌形 gap 精确 pin，三面实
质复核。
