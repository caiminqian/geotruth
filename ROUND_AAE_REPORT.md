# Round AAE 报告（queue H step 310）

基线 `4c1172e`，代码+测试+README 提交
`48506d5`（4 文件 +521/−2），本报告为末
提交。提交版树为 `git archive 48506d5`。

## 1. footprint model 路径段首藏文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首藏文（字母/音节唵/
垂符/藏文数字）为标识符字面形态合法零计
（`བོད་ཡིག.step`、`dir/བོད་ཡིག/c.step`、
单字基名 `ཀ.step`、`${FOO}/བོད་ཡིག.step`），
音节间隔点/蛇垂符/藏文数字字面合法，元音
符号后置合法；不设段首字符账、不与段首合
并账双计（口径同 YZ..AAD），段首连字符/竖
线/裸 $ 各入本账一不因藏文漂移，藏文组合
记号（Mn，含下加字母）段首照孤儿账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格 U+3000
与 NBSP 照空白账计一。基名 `བོད་ཡིག`/`ཀ`
无扩展名账计一、尾随空格/首空格/尾随点照
计一，与绝对/UNC/盘符/scheme/%VAR%/glob/
保留名/空段/扩展名/内部点段/上跳/8.3 别名
逐项叠加（8.3 前缀恰六字计一、七字合法零
计对照），重复 model 逐个判。只入披露账、
非 finding。无代码改动（仅混合分隔账处口
径注释），既有期望无更新。README 账目枚举
补段首藏文口径，测试计数行同步更新（见
§4）。

## 2. 板框标注 dimension 重复 height 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（AAA 必备槽内部值/ZW 类
型错挂口径的非专属槽内部扩展面）。
radial/diameter 非专属槽 height 逐节点计
一、重复另计一（单挂一、重复共三），重复内
部畸形（零/畸形值/inf）另计一共四，重复字
符串数值/负值只计节点与重复共三，三节点末
畸形共六；leader/center 在各自单基线一上
同口径（单挂共二、重复共四、重复畸形
（零/nan/空/多余 token）共五、三节点末畸
形共七）。非 Edge.Cuts dimension 重复
height 不计条数不计数。gr_text/fp_text 直
挂 height 逐个计一入板框账、重复共二，
property 直挂入 footprint 账一。无代码改
动，pin 防仲裁判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_line SE 偏移舌

几何精确 pin（XX 同几何强化，文件分支同
mm 几何）：锚圆短边半径 5 + SE 偏移水平描
边线段 (5,-12.5)-(25,-12.5) 宽 2（矩
x5..25/y-13.5..-11.5、两端帽 r1）。线顶/
线底/左端帽/右端帽/双对角舌与锚圆顶/底/
左/右/对角舌精确 0.5，线心与锚心精确
-2，宽描边 4 外移舌精确 0.5、原舌精确
-0.5，零宽只剩锚圆、锚顶舌 0.5，旋转
90° 线转竖至 NE 含 type 序/矩外廓/端帽心
逐项断言；文件解析同 mm 几何（size
0.762x0.254、线段 0.127/-0.3175 至
0.635/-0.3175、描边宽 0.0508）零
unknown，精确四元素 type 序/矩外廓/端帽心
半径/南东舌精确断言。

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
check2 69 / check3 233→234 / check4 132 /
kicad 324→326，总函数 1021→1024。结案门：
提交版树 `git archive 48506d5` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. AAF 提案

KiCad footprint model 路径段首僧伽罗文形
态（僧伽罗文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 重复
orientation 节点内部完整性披露 + check3
anchor circle 与 gr_rect SE 偏移舌形 gap
精确 pin，三面实质复核。
