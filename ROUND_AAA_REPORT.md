# Round AAA 报告（queue H step 306）

基线 `968e724`，代码+测试+README 提交
`1808347`（4 文件 +617/−7），本报告为末
提交。提交版树为 `git archive 1808347`。

## 1. footprint model 路径段首老挝文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首老挝文（字母/前置元
音/重复记号/老挝数字）为标识符字面形态合
法零计（`ແບບຈຳລອງ.step`、
`dir/ແບບຈຳລອງ/c.step`、单字基名 `ກ.step`、
`${FOO}/ແບບຈຳລອງ.step`），前置元音/缩略
记号/重复记号/组合记号后置/老挝数字字面
合法；不设段首字符账、不与段首合并账双计
（口径同 YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/
ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/ZR/ZS/ZT/ZU/ZV/
ZW/ZX/ZY/ZZ），段首连字符/竖线/裸 $ 各入
本账一不因老挝文漂移，老挝文组合记号
（Mn）段首照孤儿账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空白账
计一。基名 `ແບບຈຳລອງ`/`ກ` 无扩展名账计
一、尾随空格/首空格/尾随点照计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/空段/
扩展名/内部点段/上跳/8.3 别名逐项叠加
（8.3 前缀恰六字计一、七字合法零计对照），
重复 model 逐个判。只入披露账、非
finding。无代码改动（仅混合分隔账处口径
注释；多上标保留名真修见 §5），既有期望无
更新。README 账目枚举补段首老挝文口径，
测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 height 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZS 首畸形仲裁/ZW 类型
错挂口径的内部值扩展面）。aligned 必备槽
重复内部照核叠加：重复零/负零/inf/nan/溢
出指数/多余 token/嵌套/空在重复一外另计
一共二，重复负值合法带符号只计重复一（单
负值零计对照），重复字符串数值只计重复一
（单字符串数值零计对照）；首零/首负零/首
畸形时重复合法不救必备性共二，三节点末畸
形共三。orthogonal 同口径。非 Edge.Cuts
dimension 重复 height 不计条数不计数。
gr_text_box 直挂 height 逐个计一入板框
账、重复共二；fp_text_box 直挂 height 在
其基线一上逐个加一，footprint 账不计。无
代码改动，pin 防仲裁判定漂移。既有期望无
更新。

## 3. check3 anchor rect 与 gr_rect SE 偏移舌

几何精确 pin（ZZ NW 偏移面双轴镜像，
rect×gr_rect 四向闭合）：矩锚 30x10 + SE
偏移矩 (16.5,-16.5)..(26.5,-6.5) 描边宽
2 fill solid，实心外廓
15.5..27.5/-17.5..-5.5。南/东舌与矩锚
顶/西舌精确 0.5，块心与锚角 (15,-5) 精
确 -2；fill none 腔心舌 2.0 对照，宽描边
4 南舌外移、原舌精确 -0.5，零宽 solid 仍
成块、原南舌 1.5，旋转 90° 块随转至 NE
（外廓 x5.5..17.5/y15.5..27.5）、矩锚转
10x30。元素 type 有序/包围盒逐项断言；文
件解析同 mm 几何（anchor rect
0.762x0.254 + SE 偏移 gr_rect start
(0.4191,-0.4191) end (0.6731,-0.1651) 描
边宽 0.0508 fill solid）零 unknown、精确
二元素，包围盒与南/东/块心探针精确断言。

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
check2 69 / check3 229→230 / check4 132 /
kicad 312→315，总函数 1005→1009。结案门：
提交版树 `git archive 1808347` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. 残留处置

Discovery XP–XQ Qwen 席 NEEDS_WORK
（chat/4064861）逐条探针裁决：

1. graphic uuid 深核 elif 可达性指控证伪：
   板框图形节点（gr_line/gr_rect/gr_circle/
   gr_text）`(uuid)`/`(uuid 42)`/
   `(uuid "x" extra)`/缺 uuid 实测各计一，
   合法 `(uuid "u1")` 零计，深核分支可达
   不静默，pin 锁定。
2. 上标保留名多位窄洞真修：`COM¹¹.step`/
   `LPT²³.step` 此前只归一末位上标、残留
   上标致保留账漏计（实测零计）；现整段尾
   随上标序列归一后判，多上标 COM/LPT
   （归一数值非零）计一，`COM⁰.step`/
   `CLOCK¹.step` 不计对照，纯 ASCII
   `COM11.step`/`COM10.step` 仍合法不收
   紧，pin 锁定。
3. 纯十进制字符串 uuid 口径 pin：
   `(uuid "42")` 与裸 `(uuid 42)` 同计一，
   系 WE/XP 明示口径（只认单非空非数值字
   符串 token；S 表达式解析层引号数值与裸
   数值同 token 不可分，纯数值 uuid 声明偏
   差入披露账），非静默洞、不改判定；含字
   母 uuid 零计对照。
4. render_cache 必备前提与 README 字节一致
   范围两指控为口径/表述，已记录不改代码。

## 6. AAB 提案

KiCad footprint model 路径段首缅甸文形态
（缅甸文标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复
orientation 节点内部完整性披露 + check3
anchor circle 与 gr_poly SE 偏移舌形 gap
精确 pin，三面实质复核。
