# Round AAP 报告（queue H step 321）

基线 `2ece02e`，代码+测试+README 提交
`069ea79`（4 文件 +638/−2），本报告为末
提交。提交版树为 `git archive 069ea79`。

## 1. footprint model 路径段首马尔代夫文形态

合成探针复核结论：段首马尔代夫文本身无
静默洞，本轮为 sound pin 锁定。段首马尔
代夫文（字母 U+0780..U+07A5 与 U+07B1，
无本族数字）为标识符字面形态合法零计
（六码点词 U+078B U+07A8 U+0788 U+07AC
U+0780 U+07A8 基名、内部段、单字基名、
保留名邻接、变量段后），元音记号后置合
法；不设段首字符账、不与段首合并账双计
（口径同 YZ..AAO），段首连字符/竖线/裸
$ 各入本账一不因马尔代夫文漂移，马尔代
夫文元音记号（Mn U+07A6..U+07B0，含
abafili U+07A6、ibifili U+07A8、ubufili
U+07AA、sukun U+07B0）段首照孤儿账计
一，ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无扩展
名账计一、尾随空格/首空格/尾随点照计
一，与绝对/UNC/盘符/scheme/%VAR%/glob/
保留名/空段/扩展名/内部点段/上跳/8.3 别
名逐项叠加（8.3 前缀恰六字计一、七字合
法零计对照，六码点词照计一），重复
model 逐个判。只入披露账、非 finding。
README 账目枚举补段首马尔代夫文口径，测
试计数行同步更新（见 §5）。

## 2. 板框标注 dimension 内 gr_text effects 重复 font

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。aligned 单挂 font 零
计条数一，重复逐个计一、三节点共二；缺失
一、裸 font 原子未知+缺失共二、空节点
一、重复空/首空共二不救。重复节点内部畸
形逐个判：重复 face 畸形/首 face 畸形各
另计一共二，重复仅 face 缺六槽共七。
justify 畸形单挂一、重复 font 共二；仅
font 缺 justify/hide 单挂二、重复共三。
leader/center/radial 单基线一/二/二上同
口径（重复另计一、缺失另计一）。非
Edge.Cuts 的 dimension 内 gr_text 重复
font 零计（effects 校验按板框层门控，同
AAO 口径）。gr_text/fp_text 直挂重复
font 逐个计一，property 重复 font 入
footprint 账一。无 effects 判定改动，pin
防仲裁判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_arc SE 偏移舌

几何精确 pin（AAL 同几何正序起终点+旋转
270° 强化面，文件分支同 mm 几何）：锚圆
短边半径 5 + SE 偏移四分之一弧 center
(30,-20) r10 描边宽 2 fill solid，实心扇
区在圆心 SW 象限，正序 start (20,-20)
mid 对角 end (30,-30)。内存元素精确二十
（锚圆 Circle + 两端帽 Circle + 扇区十
七 Polygon，扇区填腔多边形十八点），西/
南端帽舌心、对角外壁舌心、锚圆顶/西/东/
底舌心精确 0.5，锚圆对角舌心精确 0.5 为
circle 判别探针，圆心/扇区内舌精确 -2，
包围盒 -5..31/-31..5；fill none 精确十
九元素、圆心舌距弧带内缘约 6.99 区间对
照；宽描边 4 西舌外移精确二十元素、零宽
solid 二元素，旋转 270° 精确二十元素、弧
随转至 SW 东/北端帽舌精确 0.5、圆心转
(-20,-30) 舌精确 -2、包围盒
-31..5/-31..5。元素 type 序/端帽/锚圆逐
项断言，文件解析正序 start/end 同 mm 几
何（size 0.762x0.254、弧三点与描边宽
0.0508）零 unknown，精确二十元素并补包
围盒与端帽/舌几何断言。

## 4. Discovery XF-XG 批 Qwen 残留处置

F2 height -5 对照 pin 落地：aligned
height 负值合法零计（-5 与 5 同零计、0
计一、重复 -5 只计重复一），leader_length
-5 在 leader 基线一上另计一共二（长度非
负口径对照）。F3 model 必备子节点
present-but-degenerate seen 口径实测
pin：空节点 (offset)/(scale)/(rotate) 在
场计一与缺失同数不叠加，(xyz) 空三元组
畸形在位共三，二元组共一，裸 offset 原子
未知+缺失共二。F4/F5 完整性级（文件探针
坐标断言、负 gap 量级）本轮 check3 文件
分支已带包围盒/端帽/舌坐标断言、负 gap
-2 精确断言，报告注明不另加强。F1 轮次
归因/F6/F7 口径文档级注明，不改代码。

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
check2 69 / check3 244→245 / check4 132 /
kicad 346→349，总函数 1054→1058。结案门：
提交版树 `git archive 069ea79` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清
理。

## 6. AAQ 提案

KiCad footprint model 路径段首叙利亚文形
态（叙利亚文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 内
gr_text effects 重复 justify 节点内部完整
性披露 + check3 anchor circle 与 gr_circle
SE 偏移舌形 gap 精确 pin，三面实质复核。
