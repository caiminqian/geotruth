# Round YP 报告（queue H step 269）

基线 `9ffe8af`，代码提交 `336218d`（5 文件
+440/−6，含 YO 交叉验证窄残留处置），残留
提交 `93f8136`（1 文件 +19/−4，Discovery
Qwen 席 YH–YI 批窄残留），本报告为第三提
交。提交版树为 `git archive 93f8136`。

## 1. footprint model 路径算术展开段形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。`$((...))` 的 `$` 非
`${NAME}` 形态、由 XJ 裸 `$` 账逐个计一，
括号字面合法不另设形态账（`((1)).step`/
全角 `$` 零计）；段首/中间段/扩展名前同计
一，扩展名非白名单另计一叠加
（`$((1+2)).xyz` 共二）。未闭合/空/三层括
号同账，并列/嵌套逐个裸 `$` 计，内含裸变
量另计一、合法 `${NAME}` 不计但邻接账照
计（`$(( ${FOO} ))` 共三 = 裸 `$` 一 + 变
量邻接二）。与盘符/段首/变量邻接/内部制
表/首尾空白逐项叠加，重复 model 逐个判。
与 YL `$(...)`/YM `<(...)`/YN `$'...'`/YO
`$"..."` 同理不双计形态账。只入披露账、非
finding。既有期望无更新。README 账目枚举
补算术展开口径，kicad.py 裸 `$` 注释就近
固化。

## 2. 板框标注 font 内重复 size 节点内部

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 的 size
重复第二起逐个计一入
`board_edge_unknown_count`，内部两槽值域
照核叠加：重复合法一、三重复二、重复畸形
（零/文本/负值）两槽共三、单槽重复共二、
空 size 重复共三；缺 size 必备性计一对照；
重复 font 与重复 size 叠加照计（两 font
均重复 size 共三）。直挂 font 非合法子节
点逐个计一、内部不深核。跨 gr_text/
fp_text/gr_text_box/fp_text_box/dimension
嵌套 gr_text 同账，footprint property 入
footprint 账，非 Edge.Cuts 不计数不计条
数。对照 YI 重复 stroke 曾整段静默真洞，
font 内 size 面已计、无代码改动，pin 防重
复判定漂移（同 YO 重复 font 面对照）。既
有期望无更新。

## 3. anchor oval × gr_poly NW 偏移

几何 sound pin 锁定（XJ NE、XC SW，本轮
NW 防方向符号漂移；YO 为同锚 gr_rect NW
面）：横胶囊 30x10 + NW 偏移方块 gr_poly
四点 (-26.5,6.5)..(-16.5,16.5) 描边宽 2
fill solid。实心外廓 -27.5..-15.5/
5.5..17.5，舌探针半径 2：北/西舌心与胶
囊底/东端帽舌心精确 0.5；块心实心负 gap
（fill none 腔心舌 2.0 对照）；宽描边 4
北舌外移、零宽 solid 仍成块，旋转 90° 块
随转至 SW、胶囊转竖。oval 判别探针舌心
(15,5) 正小量区间（矩锚则 -2）。元素
type 有序断言（十元素），文件解析零
unknown、十元素，文件尺寸与内存口径同
mm 值。

## 4. YO 与 Qwen YH–YI 批窄残留

YO 交叉验证三项（可选，均落地）：判别探
针注释固化采样密度假设（端帽弧采样足够密
使多边形 gap 落 0.07–0.10、采样变粗须重
测区间）；YO 旋转注释方向词核对（NW 块
心旋转后在 SW 象限、南舌心在其正南，词与
坐标一致，注释明示）；coverage 计数对账
降级原因一句（名字集须另维护清单、收益仅
防等量增删互换，故降为计数门）。Qwen
YH–YI 批三项（前三条已 YJ 修）：YH/YI 路
径计数非零循环补 `len(board.pads)==1` 断
言；尾部畸形/重复 model 例补 scan 键一致
断言（与 pads 断言同补）；YI 表补
`("a.step@frag", 1)` pin（同 YH
`a.step#frag` 口径）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无 malformed/
unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 192→193 / check4 132 /
kicad 235→237，总函数 891→894。结案门：
提交版树 `git archive 93f8136` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YQ 提案

KiCad footprint model 路径旧式算术段
（`$[...]` 式段）形态完整性披露 + 板框标
注 font 内重复 thickness 节点内部完整性
披露 + check3 anchor oval 与 gr_poly SE
偏移舌形 gap（oval×gr_poly 四向闭合），
三面实质复核。
