# Round YM 报告（queue H step 266）

基线 `bbaf824`，代码提交 `b79300c`（4 文件
+428/−17，含 YL 交叉验证窄残留处置），
本报告为第二提交。提交版树为
`git archive b79300c`。

## 1. footprint model 路径进程替换段形态

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。`<` 与 `>` 此前
已由 XS Windows 非法字符账逐字计一，
进程替换形态 `<(cmd)/a.step`、
`>(cmd)/a.step`、段内/空/未闭合/含空格/
含分隔符同计一，并列/嵌套逐个 `< >`
计二，与 YL `$(...)` 裸 `$` 账同理不
双计、不另设形态账（披露计数已覆盖，
重复计会使同一形态双账）。普通 `a<b`、
`< (cmd)` 非进程替换同账一；全角
`＜/＞`、裸括号字面合法零计不虚构键。
与盘符/协议/段首/扩展名/裸 `$`/变量体
内/转义形态既有各账逐项叠加不合并
（`C:/<(x)/a.step` 共二、`-<(x).step`
共二、`\<(cmd)` 转义形态共三）。重复
model 逐个判。只入披露账、非 finding。
既有期望无更新。README 账目枚举补进程
替换口径（`< 与 >` 非法字符账逐字计）。

## 2. 板框标注重复 hide 节点内部

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。直挂 hide 与
effects 内 hide 重复第二起逐个计一入
`board_edge_unknown_count`，内部畸形
照核叠加（WI/WJ 值槽共用校验、WB
effects 重复内部照核既有口径）：单合法/
裸 `(hide)` 零计，重复合法一、三重复
二、重复畸形共二、重复裸声明只计重复
一不叠加内部、重复多余 token/嵌套共
二，引号值/大写值/裸 token 逐项计；
effects 缺 hide 必备性与直挂重复不合并
（共二）。跨 gr_text/fp_text/
gr_text_box/fp_text_box/dimension 嵌套
gr_text 同账，footprint property 入
footprint 账，非 Edge.Cuts 不计数不计
条数。对照 YI 重复 stroke 曾整段静默
真洞，hide 面已计、无代码改动，pin 防
重复判定漂移。既有期望无更新。

## 3. anchor oval × gr_circle SE 偏移

几何 sound pin 锁定（XM 为同锚同图元
NE 面、XG 为 SW 面、YL 为 NW 面，本轮
SE 镜像四向闭合、防方向符号漂移）：
横胶囊 30x10 + SE 偏移圆盘 center
(21.5,-11.5) r5 描边宽 2 fill solid。
实心外缘 r6、舌探针半径 2：南/东/SE
对角舌心与胶囊顶/西端帽舌心精确 0.5；
盘心实心负 gap（fill none 环心舌 2.0
对照）；宽描边 4 南舌外移、零宽 solid
仍成盘 r5，旋转 90° 盘随转至 NE、胶囊
转竖。元素 type/盘心/半径/包围盒逐项
断言，文件解析零 unknown、二元素。

## 4. YL 交叉验证窄残留

三项落地：字母范围恢复可选带符号步长
计数（YL 收窄纠正，bash 实测
`{a..z..2}`/`{a..z..+2}`/`{a..z..-2}`
均展开，期望 0→1 注明，混合端点仍不
计，README 花括号口径明示字母/整数范
围可选带符号步长）；反引号注释贪婪改顺
序配对；check3 文件侧尺寸统一（YL/YM
文件解析胶囊/圆心/半径/描边改与内存口
径同尺寸 mm 值）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps
(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：
check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改
前改后相同；无 malformed/unclosed/
discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；
限定：coverage audit 72 真跑）：check1
51 / check2 69 / check3 189→190 /
check4 132 / kicad 229→231，总函数
882→885。结案门：提交版树
`git archive b79300c` 解包 52 字符等长
路径复跑全套全 rc=0，验证树已清理。

## 6. YN 提案

KiCad footprint model 路径 ANSI-C 引号段
（`$'...'` 式段）形态完整性披露 + 板框
标注重复 justify 节点内部完整性披露 +
check3 anchor oval 与 gr_rect SE 偏移舌
形 gap，三面实质复核。
