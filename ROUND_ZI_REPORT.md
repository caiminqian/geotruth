# Round ZI 报告（queue H step 288）

基线 `6d01ae0`，代码+测试+README 提交
`e5644c1`（4 文件 +511/−5），本报告为
第二提交。提交版树为 `git archive e5644c1`。

## 1. footprint model 路径段首问号形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。问号属 XS Win32 禁用
集非法字符账逐字计一：段首问号
（`?a.step`、`dir/?a/b.step`、`?model.step`）
逐个计一、多问号逐字计（`??` 共二、与段
首合并账多字符仍一分账）、两段段首共二，
段内问号同计（`a?b.step` 一、`a?b?c` 共
二），全角问号合法。段首连字符/单引号/右
花括号/逗号后问号两账叠加共二（非法字符
独立账不并入段首合并账防双计，口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH），段首竖线/双
引号/冒号/小于号/大于号/星号后问号非法
字符一与问号一共二、问号后竖线/双引号/
冒号/小于号/大于号/星号同共二。与路径首
空白/盘符/变量邻接/扩展名/混合分隔符/
`%VAR%`/glob 字符类/花括号展开组/scheme/
UNC 逐项叠加，重复 model 逐个判。只入披
露账、非 finding。无代码改动（仅非法字符
集处口径注释），既有期望无更新。README 账
目枚举补问号口径。

## 2. 板框标注 dimension 重复 leader_length 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。radial dimension 内
leader_length 重复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复合法一、三重
复二、重复空 leader_length/畸形值/多余
token/嵌套 token/零值/负值共二；单零值/
单负值/单空/radial 缺 leader_length 必备
性一对照（WL/XE 口径，空节点存在不计缺失
只计值槽空一）。orthogonal/aligned/
diameter 错挂 leader_length 重复逐节点错挂
二与重复一共三（XA/WR 口径不合并）。
aligned 合法基准对照只挂 height 零计。直挂
leader_length 非 dimension 槽位（gr_text/
fp_text/dimension 嵌套 gr_text）逐个计一入
同账且不深核内部（直挂合法同计一、直挂重
复共二），footprint property 直挂重复入
footprint 账共二，非 Edge.Cuts dimension
重复不计数不计条数。无代码改动，pin 防重
复判定漂移。既有期望无更新。

## 3. anchor circle × gr_rect NW 偏移

几何精确 pin（几何为 XH SW 面纵轴镜像，锚
圆短边半径 5 + NW 偏移矩 gr_rect
(-26.5,6.5)..(-16.5,16.5) 描边宽 2 fill
solid，实心外廓 -27.5..-15.5/5.5..17.5；
同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH
精确口径，circle×gr_rect 四向闭合）：内存
元素精确二（锚圆 Circle + 矩 Polygon，type
序逐项断言），北/西舌心、锚圆底舌心精确
0.5，锚圆对角舌心 (-7.5/√2,7.5/√2) 精确
0.5 为 circle 判别探针（rect/oval 锚则负
gap），块心实心精确 -2；fill none 腔心舌
2.0 对照；宽描边 4 北舌外移精确 0.5、原
舌心精确 -0.5，零宽 solid 二元素北舌 1.5、
块心 -2，旋转 90° 块随转至 SW（南舌 0.5、
块心 -2）。包围盒 -27.5..-15.5/5.5..17.5
逐项断言，文件解析同 mm 几何（size
0.762x0.254、起终点与描边宽 0.0508）零
unknown、精确二元素并补北/西舌精确断言。

## 4. 追加残留处置

ZH 交叉验证窄残留两项：format 文本值域守
卫反斜杠续行改括号包裹（无行为改动）；
aligned 合法基准夹具对照 pin（只挂 height
零计、scan 无 unknown 键，入 §2 测试）。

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
check2 69 / check3 211→212 / check4 132 /
kicad 275→277，总函数 950→953。结案门：
提交版树 `git archive e5644c1` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZJ 提案

KiCad footprint model 路径段首星号形态
（glob 通配式段首，XS 非法字符账口径）完
整性披露 + 板框标注 dimension 重复 type 节
点内部完整性披露 + check3 anchor circle
与 gr_rect SE 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI
精确口径），三面实质复核。
