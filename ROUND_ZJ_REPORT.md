# Round ZJ 报告（queue H step 289）

基线 `d600496`，代码+测试+README 提交
`f3a6227`（4 文件 +545/−3），本报告为
第二提交。提交版树为 `git archive f3a6227`。

## 1. footprint model 路径段首星号形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。星号属 XS Win32 禁用
集非法字符账逐字计一：段首星号
（`*a.step`、`dir/*a/b.step`、`*model.step`）
逐个计一、多星号逐字计（`**` 共二、与段
首合并账多字符仍一分账）、两段段首共二，
段内星号同计（`a*b.step` 一、`a*b*c` 共
二），全角星号合法。段首连字符/单引号/右
花括号/逗号后星号两账叠加共二（非法字符
独立账不并入段首合并账防双计，口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI），段首竖
线/双引号/冒号/小于号/大于号/问号后星号
非法字符一与星号一共二、星号后竖线/双引
号/冒号/小于号/大于号/问号同共二。与路径
首空白/盘符/变量邻接/扩展名/混合分隔符/
`%VAR%`/glob 字符类/花括号展开组/scheme/
UNC 逐项叠加，重复 model 逐个判。只入披
露账、非 finding。无代码改动（仅非法字符
集处口径注释），既有期望无更新。README 账
目枚举补星号口径。XS 非法字符集
`<>\"|?*` 段首六形态至此闭合。

## 2. 板框标注 dimension 重复 type 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 type 重复
第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复同型一、重复
异型一（首 type 胜、必备槽按首型判：
orthogonal 首配齐 height/orientation、
aligned 首只挂 height、radial 首配
leader_length、diameter 首无必备槽，各只
计重复一）、三重复二、重复空 type/畸形值/
多余 token/嵌套 token 共二；单空/单畸形/
缺 type 必备性一对照（WL 口径）。直挂
type 非 dimension 槽位（gr_text/fp_text/
dimension 嵌套 gr_text）逐个计一入同账且
不深核内部（直挂合法同计一、直挂重复共
二），footprint property 直挂重复入
footprint 账共二，非 Edge.Cuts dimension
重复不计数不计条数。无代码改动，pin 防重
复判定漂移。既有期望无更新。

## 3. anchor circle × gr_rect SE 偏移

几何精确 pin（几何为 ZI NW 面双轴镜像，锚
圆短边半径 5 + SE 偏移矩 gr_rect
(16.5,-16.5)..(26.5,-6.5) 描边宽 2 fill
solid，实心外廓 15.5..27.5/-17.5..-5.5；
同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI 精确口径，circle×gr_rect 四向闭
合）：内存元素精确二（锚圆 Circle + 矩
Polygon，type 序逐项断言），南/东舌心、
锚圆顶舌心精确 0.5，锚圆对角舌心
(7.5/√2,-7.5/√2) 精确 0.5 为 circle 判别
探针（rect/oval 锚则负 gap），块心实心精
确 -2；fill none 腔心舌 2.0 对照；宽描边
4 南舌外移精确 0.5、原舌心精确 -0.5，零宽
solid 二元素南舌 1.5、块心 -2，旋转 90°
块随转至 NE（北舌 0.5、块心 -2，旋转后
元素数/type 序/包围盒 5.5..17.5/15.5..27.5
逐项断言）。包围盒 15.5..27.5/-17.5..-5.5
逐项断言，文件解析同 mm 几何（size
0.762x0.254、起终点与描边宽 0.0508）零
unknown、精确二元素并补南/东舌与文件分支
包围盒精确断言。

## 4. 追加残留处置

ZI 交叉验证窄残留三项：文件分支包围盒断
言（入 §3 测试）；扩展名叠加分类独立最小
用例（`a.xyz`/`a` 各自单独计一，与段首星
号叠加共二，入 §1 测试）；旋转后元素数/
type 序/包围盒断言（入 §3 测试）。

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
check2 69 / check3 212→213 / check4 132 /
kicad 277→279，总函数 953→956。结案门：
提交版树 `git archive f3a6227` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZK 提案

KiCad footprint model 路径段首美元号形态
（变量展开式段首，裸 $ 账口径）完整性披
露 + 板框标注 dimension 重复 uuid 节点内部
完整性披露 + check3 anchor circle 与
gr_circle NE 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/
ZI/ZJ 精确口径），三面实质复核。
