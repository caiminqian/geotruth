# Round ZN 报告（queue H step 293）

基线 `a5f613a`，代码+测试+README 提交
`9d32c19`（4 文件 +481/−7），残留提交
`e5a48a9`、`8700b1d` 及 fp_* 裸图元/键帽/gr_text 等价 pin 残留，本报告为末提交。
提交版树为 `git archive 2a4cc4b`。

## 1. footprint model 路径段首点形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首点后接非点字符为隐
藏段合法零计（`.hidden/a.step`、
`dir/.hidden/a.step`、`.a.step`、
`.hidden.step`、`..hidden/a.step`、
`.CON/a.step`），全角点字面合法；纯点段只
入内部点段账（首段 `./` 合法、次点段与内
部点段逐个计一、`..` 上跳逐个计一、
`...`/`....` 非点段尾随点计一），不设段
首字符账、不与段首合并账双计（口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL/
ZM）。隐藏段尾随点/尾随空格/首空格照计
一，基名 `.step` 扩展名账计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/空段/
扩展名逐项叠加，重复 model 逐个判（隐藏
段零计与内部点段一共一，注释与断言对
齐）。只入披露账、非 finding。无代码改动
（仅混合分隔账处口径注释），既有期望无更
新。README 账目枚举补段首点口径。

## 2. 板框标注 dimension 重复 effects 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 gr_text 重
复 effects 第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复同形态一、三
重复二、重复空节点共二（重复一与必备缺失
一）、重复仅 font 共三（重复一与
justify/hide 缺失二）、重复未知子节点/畸
形 hide/畸形 justify 共二；单缺 effects 必
备性一、单空节点一对照，dimension 直挂
effects 错挂逐个计一，非 Edge.Cuts
dimension 重复不计数不计条数。顶层 gr_text
重复 effects 计一入板框账，footprint 直挂
gr_text 与 property 重复 effects 计一入
footprint 账。无代码改动，pin 防重复判定
漂移。既有期望无更新。

## 3. anchor oval × gr_circle SW 偏移

几何精确 pin（YM SE 纵轴镜像；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM 精确口径，
oval×gr_circle 四向闭合）：横胶囊 30x10 +
SW 偏移圆盘 center (-21.5,-11.5) r5 描边
宽 2 fill solid，实心外缘 r6。内存元素精
确二（胶囊 Polygon + 盘 Circle，type 序逐
项断言），南/西舌心、胶囊顶/东端帽舌心
精确 0.5，SW 对角舌心精确 0.5 为判别探
针，盘心实心精确 -2；fill none 环心舌 2.0
对照；宽描边 4 南舌外移精确 0.5、原舌心
精确 -0.5，零宽 solid 盘 r5 南舌 1.5、盘
心 -2，旋转 90° 盘随转至 SE（东舌 0.5、
盘心 -2，胶囊转竖底舌 0.5，旋转后元素
数/type 序/盘包围盒 5.5..17.5/-27.5..-15.5
逐项断言）。包围盒胶囊 -15..15/-5..5、盘
-27.5..-15.5/-17.5..-5.5 逐项断言，文件
解析同 mm 几何（size 0.762x0.254、圆心
-0.5461/-0.2921、终点 -0.6731/-0.2921、
描边宽 0.0508，坐标负号逐项核对）零
unknown、精确二元素并补南/西舌与文件分
支包围盒精确断言。

## 4. 追加残留

ZM 交叉验证窄残留：surrogatepass 段长
254 pin 改真边界钉——探针实测 241 前缀
+9+5=255 界内零计、242 前缀 256 计一，
246 前缀实测 260 已超限计一非边界，故按
探针落 241/242 真钉（与追加指令 246 前缀
数值不一致，实测为准）；报告坐标负号核对
（本轮 SW 圆心 -0.5461/-0.2921、终点
-0.6731/-0.2921；ZM 报告 §4 所述 ZL NW
坐标 -0.5461/0.2921 的 y 正号无误）。
Discovery DeepSeek 席 XR–XS 批窄残留：
footprint property effects 缺 justify 入
footprint 账计一 pin（缺 hide 同计一、两缺
共二、全形态零计对照）。Discovery Qwen 席
XR–XS 批窄残留：CLOCK$ 裸 $ 账计一不另
设保留账、COM0/LPT0/CLOCK 非保留合法零
计、COM1 保留计一、无分隔盘符 `C:a.step`
盘符账计一 pin；重复 model 注释与断言对
齐核对无误。Discovery 书生席 XP–XQ 批指
控探针：fp_line/fp_arc/fp_circle/fp_rect/
fp_poly 裸图元缺 uuid 实测各计一入板框账
（带 uuid 零计对照），指控称不入账为假，
与既有期望一致，pin 锁定。Discovery
DeepSeek 席 XP–XQ 批窄残留：键帽形态段
首 #/* 加 U+20E3 或 VS15 U+FE0E 只入段
首账计一 pin；被删 gr_text 用例等价补回
（dimension 内 gr_text 全形态零计、缺
render_cache/缺 effects/缺文本/空文本各计
一）。

## 5. 零案例对账与测试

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
check2 69 / check3 216→217 / check4 132 /
kicad 286→288，总函数 966→969。结案门：
提交版树 `git archive 2a4cc4b` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（代码树 `9d32c19` 与残留树 `e5a48a9` 亦
先行同门全绿）。

## 6. ZO 提案

KiCad footprint model 路径段首下划线形态
（标识符式段首，段首合并账口径）完整性披
露 + 板框标注 dimension 重复 render_cache
节点内部完整性披露 + check3 anchor oval 与
gr_rect NW 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN 精确口径），三面实
质复核。
