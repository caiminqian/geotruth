# Round ZK 报告（queue H step 290）

基线 `bee2ed7`，代码+测试+README 提交
`9c64b31`（4 文件 +527/−3），本报告为
第二提交。提交版树为 `git archive 9c64b31`。

## 1. footprint model 路径段首美元号形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。KiCad 变量展开只认
`${NAME}`，段首裸 $（`$a.step`、
`dir/$a/b.step`、`$model.step`）逐个计一、
多裸 $ 逐字计（`$$` 共二）、两段段首共
二，段内裸 $ 同计（`a$b.step` 一、`a$b$c`
共二），全角美元号合法，`${FOO}` 与
`${KICAD6_3DMODEL_DIR}` 段首合法零计。段
首连字符/单引号/右花括号/逗号后裸 $ 两账
叠加共二（裸 $ 独立账不并入段首合并账防
双计，口径同 YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ），段首竖线/双引号/冒号/小于号/
大于号/问号/星号后裸 $ 非法字符一与裸 $
一共二、裸 $ 后同集字符同共二。裸变量/
空名/未闭合/命令替换/算术展开段首同裸 $
账计一，畸形变量 `${a,b}` 只计一不与花括
号展开组双计。与路径首空白/盘符/变量邻
接/扩展名/混合分隔符/`%VAR%`/glob 字符
类/scheme/UNC 逐项叠加，重复 model 逐个
判。只入披露账、非 finding。无代码改动
（仅裸 $ 账处口径注释），既有期望无更
新。README 账目枚举补段首美元号口径。

## 2. 板框标注 dimension 重复 uuid 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 uuid 重复
第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复同值一、重复
异值一（首 uuid 胜）、三重复二、重复空
uuid/畸形值/多余 token/嵌套 token/空串共
二；单空/单空串/缺 uuid 必备性一对照。
uuid 为各标注合法槽位，gr_text/fp_text/
dimension 嵌套 gr_text 重复 uuid 各计一入
同账，footprint property 重复 uuid 计一入
footprint 账，非 Edge.Cuts dimension 重复
不计数不计条数。无代码改动，pin 防重复判
定漂移。既有期望无更新。

## 3. anchor circle × gr_circle NE 偏移

几何精确 pin（XN 同几何弱断言强化：盘心/
锚心负 gap 精确 -2、对角舌精确 0.5、包围
盒与文件分支舌精确断言；同 YV/YW/YX/YY/
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ 精确口
径）：锚圆短边半径 5 + NE 偏移圆盘
center (21.5,11.5) r5 描边宽 2 fill
solid，实心外缘 r6。内存元素精确二（锚圆
Circle + 盘 Circle，type 序逐项断言），
北/东舌心、锚圆底/西舌心精确 0.5，锚圆
对角舌心 (7.5/√2,7.5/√2) 与盘对角舌心
精确 0.5 为 circle 判别探针（rect/oval
锚则负 gap），盘心与锚心实心精确 -2；
fill none 环心舌 2.0 对照；宽描边 4 北舌
外移精确 0.5、原舌心精确 -0.5，零宽
solid 盘 r5 北舌 1.5、盘心 -2，旋转 90°
盘随转至 NW（西舌 0.5、盘心 -2，旋转后
元素数/type 序/盘包围盒
-17.5..-5.5/15.5..27.5 逐项断言）。包围
盒锚圆 -5..5/-5..5、盘
15.5..27.5/5.5..17.5 逐项断言，文件解析
同 mm 几何（size 0.762x0.254、圆心
0.5461/0.2921、终点 0.6731/0.2921、描边
宽 0.0508）零 unknown、精确二元素并补
北/东舌与文件分支包围盒精确断言。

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
check2 69 / check3 213→214 / check4 132 /
kicad 279→281，总函数 956→959。结案门：
提交版树 `git archive 9c64b31` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZL 提案

KiCad footprint model 路径段首反斜杠形态
（Windows 分隔式段首，混合分隔符/UNC 账口
径）完整性披露 + 板框标注 dimension 重复
layer 节点内部完整性披露 + check3 anchor
circle 与 gr_circle NW 偏移舌形 gap 精确
pin（同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/
ZF/ZG/ZH/ZI/ZJ/ZK 精确口径），三面实质
复核。
