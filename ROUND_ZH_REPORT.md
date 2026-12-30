# Round ZH 报告（queue H step 287）

基线 `56a8e29`，代码+测试+README 提交
`990bf1a`（4 文件 +519/−17），本报告为
第二提交。提交版树为 `git archive 990bf1a`。

## 1. footprint model 路径段首大于号形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。大于号属 XS Win32 禁用
集非法字符账逐字计一：段首大于号
（`>a.step`、`dir/>a/b.step`、`>model.step`）
逐个计一、多大于号逐字计（`>>` 共二、与段
首合并账多字符仍一分账）、两段段首共二，
段内大于号同计（`a>b.step` 一、`a>b>c` 共
二），全角大于号合法。段首连字符/单引号/右
花括号/逗号后大于号两账叠加共二（非法字符
独立账不并入段首合并账防双计，口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG），段首竖线/双引号/
冒号/小于号后大于号非法字符一与大于号一共
二、大于号后竖线/双引号/冒号/小于号同共二
（`><` 进程替换式同逐字计）。与路径首空白/
盘符/变量邻接/扩展名/混合分隔符/`%VAR%`/
glob 字符类/花括号展开组/scheme/UNC 逐项
叠加，重复 model 逐个判。只入披露账、非
finding。无代码改动（仅非法字符集处口径
注释），既有期望无更新。README 账目枚举补
大于号口径。

## 2. 板框标注 dimension 重复 orientation 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。orthogonal dimension 内
orientation 重复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复合法一、三重
复二、重复空 orientation/畸形值/多余
token/嵌套 token/超整圈共二；0/±360 整圈
合法不收紧（YC 口径，重复整圈只计重复
一），单超整圈/空 orientation/orientation
整体缺失必备性一对照。aligned 错挂
orientation 重复逐节点错挂二与重复一共三
（XA/WR 口径不合并）。直挂 orientation 非
dimension 槽位（gr_text/fp_text/dimension
嵌套 gr_text）逐个计一入同账且不深核内部
（直挂合法同计一、直挂重复共二），
footprint property 直挂重复入 footprint 账
共二，非 Edge.Cuts dimension 重复不计数不
计条数。无代码改动，pin 防重复判定漂移。
既有期望无更新。

## 3. anchor circle × gr_poly NW 偏移

几何精确 pin（几何为 ZG SW 面纵轴镜像，锚
圆短边半径 5 + NW 偏移方块 gr_poly 四点
(-26.5,6.5)..(-16.5,16.5) 描边宽 2 fill
solid，实心外廓 -27.5..-15.5/5.5..17.5；
同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG 精确
口径，circle×gr_poly 四向闭合）：内存元素
精确十（锚圆 Circle + 方块描边/填充九元
素，type 序逐项断言），北/西舌心、锚圆底
舌心精确 0.5，锚圆对角舌心
(-7.5/√2,7.5/√2) 精确 0.5 为 circle 判别
探针（rect/oval 锚则负 gap），块心实心精确
-2；fill none 腔心舌 2.0 对照；宽描边 4 北
舌外移精确 0.5、原舌心精确 -0.5，零宽
solid 二元素北舌 1.5、块心 -2，旋转 90°
块随转至 SW（南舌 0.5、块心 -2）。包围盒
-27.5..5/-5..17.5 逐项断言，文件解析同 mm
几何（size 0.762x0.254、四点与描边宽
0.0508）零 unknown、精确十元素并补北/西舌
精确断言。

## 4. 追加残留处置

ZG 交叉验证窄残留三项：format 文本三槽名
单单一常量派生——`text_slot_names` 元组同
源派生 `text_slots` 集合与值域 elif 守卫，
防两处名单漂移，扩员须同步三槽全成员
fixture、值域随名单同步扩及新槽为显式决策
（ZG 显式三槽口径不变，无行为改动，三槽
fixture 复跑全绿）；ZG 新增 check3 测试前三
空行收敛两空行；text_slots 前置依赖注释口
径更新（单一常量派生）。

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
check2 69 / check3 210→211 / check4 132 /
kicad 273→275，总函数 947→950。结案门：
提交版树 `git archive 990bf1a` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZI 提案

KiCad footprint model 路径段首问号形态
（glob 单字符式段首，XS 非法字符账口径）
完整性披露 + 板框标注 dimension 重复
leader_length 节点内部完整性披露 + check3
anchor circle 与 gr_rect NW 偏移舌形 gap
精确 pin（同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/
ZF/ZG/ZH 精确口径），三面实质复核。
