# Round ZV 报告（queue H step 301）

基线 `d101e99`，代码+测试+README 提交
`91cf843`（4 文件 +648/−2），本报告为末
提交。提交版树为 `git archive 91cf843`。

## 1. footprint model 路径段首希腊形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首希腊（现代希腊/扩
展希腊/古体字母）为标识符字面形态合法零计
（`μοντέλο.step`、`dir/μοντέλο/c.step`、单
字基名 `μ.step`、`${FOO}/μοντέλο.step`），
扩展希腊/古体/符号字母字面合法；不设段首
字符账、不与段首合并账双计（口径同 YZ/
ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL/
ZM/ZN/ZO/ZP/ZQ/ZR/ZS/ZT/ZU），段首连字
符/竖线/裸 $ 各入本账一不因希腊漂移，希
腊组合记号段首照孤儿账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名
`μοντέλο`/`μ` 无扩展名账计一、尾随空格/
首空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字 `μοντέλ~1` 计一、七字 `μοντέλο~1` 合
法零计对照），重复 model 逐个判。只入披
露账、非 finding。无代码改动（仅混合分隔
账处口径注释），既有期望无更新。README
账目枚举补段首希腊口径。

## 2. 板框标注 dimension 重复 pts 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZR 重复 pts 仲裁口径的
类型/错挂扩展面）。各 dimension 类型重复
pts 均在单 pts 基线上加一（aligned/
orthogonal/radial/leader，center 单二重复
共四），类型必备槽缺失另计不吞重复账；重
复 pts 内部照核叠加：字符串数值 xy 只计重
复一（既有数值口径），true/nan/单值/四值/
嵌套 xy 各共二；首/重复同点退化 pts 只计
重复一（退化本身不入披露账对照）；三重复
含畸形共三。非 Edge.Cuts dimension 重复
pts 不计条数不计数。gr_text 直挂 pts 逐个
计一入板框账、重复共二；fp_text 直挂 pts
在其基线一上逐个加一；property 直挂 pts
入 footprint 账逐个计一；footprint 内
dimension 本体入 footprint 账一、重复 pts
不另计。无代码改动，pin 防仲裁判定漂移。
既有期望无更新。

## 3. anchor rect × gr_arc SW 偏移

几何精确 pin（ZC 同几何断言强化面）：矩锚
30x10 + SW 偏移四分之一弧 center
(-30,-20) r10 描边宽 2 fill solid，实心扇
区在圆心 SE 象限。内存元素精确二十（矩
Polygon + 两端帽 Circle + 弧带/扇区十七
Polygon，type 序逐项断言），端帽心/半径/
hole_radius 逐项断言，扇区填腔多边形包围
盒 x-30..-19/y-31..-20 逐项断言，东/南端
帽舌、对角外壁舌、扇区径向边北/西舌、矩
四边舌精确 0.5，锚角判别探针 (-15,-5) 精
确 -2（oval 锚则正小量），圆心/扇区内舌精
确 -2；fill none 精确十九元素、圆心舌约
6.99、内壁对角舌约 0.496 对照；宽描边 4
东舌外移精确 0.5，零宽 solid 仍成扇区二元
素、东舌 1.5，旋转 90° 矩转竖弧随转、端帽
心转 (20,-20)/(30,-30) 与 type 序逐项断
言。文件解析同 mm 几何（size
0.762x0.254、弧 start (-0.508,-0.508) mid
(-0.5823948776,-0.6876051224) end
(-0.762,-0.762)、描边宽 0.0508）零
unknown、精确二十元素，多边形包围盒
-30.0491..15/-31..5 与端帽/舌探针精确断
言。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 224→225 / check4 132 /
kicad 302→304，总函数 990→993。结案门：
提交版树 `git archive 91cf843` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZW 提案

KiCad footprint model 路径段首希伯来形态
（希伯来标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复 height
节点内部完整性披露 + check3 anchor rect
与 gr_rect SW 偏移舌形 gap 精确 pin，三面
实质复核。
