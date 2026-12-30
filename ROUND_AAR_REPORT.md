# Round AAR 报告（queue H step 323）

基线 `46c9f18`，代码+测试+README 提交
`a6eceef`（4 文件 +513/−2），残留提交
`43b00a8`（2 文件 +120/−1），本报告为末
提交。提交版树为 `git archive 43b00a8`。

## 1. footprint model 路径段首撒马利亚文形态

合成探针复核结论：段首撒马利亚文本身无
静默洞，本轮为 sound pin 锁定。段首撒马
利亚文（字母 U+0800..U+0815 与修饰字母
Lm U+081A/U+0824/U+0828，无本族数字）为
标识符字面形态合法零计（四码点词
U+0805 U+0801 U+0800 U+0814 基名、内部
段、单字基名、保留名邻接、变量段后），
元音记号后置合法；不设段首字符账、不与
段首合并账双计（口径同 YZ..AAQ），段首
连字符/竖线/裸 $ 各入本账一不因撒马利
亚文漂移，撒马利亚文组合记号（Mn
U+0816..U+0819 与 U+081B..U+0823/
U+0825..U+0827/U+0829..U+082D，含 mark
in U+0816、vowel sign long e U+081C、
sukun U+082C）段首照孤儿账计一，未分配
码点 U+082E/U+083F（Cn）段首照未分配账
计一，段首标点 U+0830（Po）合法零计，
ZWJ/ZWNJ 照 Cf 账计一，全角空格 U+3000
与 NBSP 照空白账计一。基名无扩展名账计
一、尾随空格/首空格/尾随点照计一，与绝
对/UNC/盘符/scheme/%VAR%/glob/保留名/
空段/扩展名/内部点段/上跳/8.3 别名逐项
叠加（8.3 前缀恰六字计一、七字合法零计
对照，四码点词照计一），重复 model 逐
个判。只入披露账、非 finding。README 账
目枚举补段首撒马利亚文口径，测试计数行
同步更新（见 §5）。

## 2. 板框标注 dimension 内 gr_text effects 重复 hide

合成探针复核结论：现行口径无静默洞，本
轮为 sound pin 锁定。aligned 单挂 hide
（yes/no/裸声明）零计条数一，重复逐个
计一、三节点共二；缺失一、裸 hide 原子
未知+缺失共二。重复节点内部畸形逐个
判：重复 bogus/首 bogus 各另计一共二，
多余 token 单挂一、重复共二，嵌套
(hide (no)) 一。仅 hide 缺 justify 单挂
一、重复共二。leader/center/radial 单
基线一/二/二上同口径（重复另计一、缺失
另计一）。非 Edge.Cuts 的 dimension 内
gr_text 重复 hide 零计（effects 校验按
板框层门控，同 AAO..AAQ 口径）。gr_text/
fp_text 直挂重复 hide 逐个计一，property
重复 hide 入 footprint 账一。无 effects
判定改动，pin 防仲裁判定漂移。既有期望
无更新。

## 3. check3 anchor circle 与 gr_poly SE 偏移舌

几何精确 pin（AAN 同几何点列逆序归一+旋
转 90° 强化面，文件分支同 mm 几何）：锚
圆短边半径 5 + SE 偏移方块四点逆序
(16.5,-6.5) 起描边宽 2 fill solid。实
心外廓 15.5..27.5/-17.5..-5.5 与正序
逐项相同，南/东舌心与锚圆顶/西/对角舌
心精确 0.5，块心/锚心精确 -2，fill
none 九元素腔心舌 2.0 对照，宽描边 4
南舌外移精确 0.5、原舌心精确 -0.5，零
宽 solid 二元素仍成块南舌 1.5、块心
-2，旋转 90° 块随转至 NE 北/东舌精确
0.5、块心 -2、包围盒 -5..17.5/
-5..27.5。元素 type 序十元素/整体包围
盒 -5..27.5/-17.5..5 逐项断言，文件解
析逆序轮换点列同 mm 几何零 unknown，十
元素并补南/东舌与包围盒几何断言。

## 4. Discovery XD-XE 残留裁决

DeepSeek NEEDS_WORK 与 Kimi FAIL 指控实
测均假，pin 锁定（残留提交 `43b00a8`）：
_pad_survives 为 diff 外既有定义（pad 仲
裁段 pos/width/height/layer_ids 四条
件），无 NameError、无静默压制，存活焊
盘 oval drill 计数一、at/size 畸形丢弃
焊盘 oval 计数零；tedit 全数字时间戳
12345678/00000001/0 合法零计（tokenizer
保留原始 token 串、十六进制正则 1-8
位），九位计一；text_position_mode 畸形
（3/99/-1/x）scan 键与 board 同值一、合
法零计键不虚构；圆形 drill offset 期望
现行即成立（(drill 0.6 (offset 0.1 0))
pad_drill_unknown_count 零、(offset) 空
二、(offset bogus 0) 一，scan 键同值），
Kimi 指控为 diff 上下文盲区。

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
check2 69 / check3 246→247 / check4 132 /
kicad 351→354，总函数 1061→1065。结案
门：提交版树 `git archive 43b00a8` 解包
52 字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. AAS 提案

KiCad footprint model 路径段首曼达文形
态（曼达文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 内
gr_text 重复 render_cache 节点内部完整
性披露 + check3 anchor circle 与 gr_rect
SE 偏移舌形 gap 精确 pin，三面实质复核。
