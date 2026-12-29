# Round XM 报告（queue H step 240）

基线 `6592940`，代码提交 `c212445`（4 文件 +380/−13），
本报告为第二提交。提交版树为 `git archive c212445`。

## 1. footprint model 路径空白/百分号编码形态

合成证明改前真洞：路径先 strip 再核扩展名/变量/目录，
首尾空白被静默吞掉，内部制表与 `a%20b.step`、
`%41.step` 百分号编码形态与字面路径同零计数静默。

现逐项计 `footprint_unknown_count`：首空白、尾空白
各计一，内部非普通空格空白（制表/换行等）逐字计，
每个 `%XX` 百分号编码序列逐个计；内部普通空格为
合法文件名形态不收紧，裸 `%` 非编码序列（如
`100%.step`、`a%2.step`）合法不计，与扩展名/变量/
目录/协议账逐项叠加不合并（`a%2Fb.txt` 共二、
首空白协议路径共二），路径畸形只计路径一，重复
model 逐个判。只入披露账、非 finding。

## 2. dimension gr_text effects font/size 必备性

合成证明改前真洞：板框 dimension 嵌套 gr_text 的
effects 只挂 justify/hide 缺 font、font 只挂
face/thickness/bold 缺 size，均与 KiCad 写出全形态
同零计数静默（WT/WQ 只核 effects 节点必备与内部
在场槽）。

现非空 effects 缺 font 计一、非空 font 缺 size 计一
入 `board_edge_unknown_count`（空 effects/font 已计
一不叠加、畸形在场不叠加缺失、重复 effects/font
逐个判）；本函数为标注/property effects 共享口径，
justify/hide 可选不虚构，非板框不计数。只入披露账、
非 finding。

既有 fixture 更新注明：WI effects 内 hide 案 1→2、
WJ effects 内 hide 案 2→3（均缺 font 另计一）。

## 3. anchor oval × gr_circle fill solid NE 偏移

几何 sound pin（XG 为同锚同图元 SW 面、XK 为同锚
gr_rect NE 面，本轮 NE 镜像防方向符号漂移）：横胶囊
30x10 + NE 偏移圆盘 center (21.5,11.5) r5 描边宽 2
fill solid，盘北/东舌尖、胶囊底/西端帽舌尖精确
0.5，盘心负 gap（fill none 环心舌 2.0 对照），宽
描边/零宽成盘 r5/旋转 90° 至 NW，元素 type/盘心/
半径/包围盒断言，文件解析零 unknown 二元素。

## 4. XL 交叉验证窄残留

三项全落地：scheme 口径明示（不设协议白名单，长度
大于一的 scheme 前缀一律计一，foo/git+ssh/a.b-c
pin 锁定）；混合分隔/单斜杠形态 pin（http:/ 与
混合双分隔只计协议一）；查询串分账注释（无协议
`a.step?dl=1`/`a.step#frag` 只计扩展名一、与协议
叠加共二，不另设查询串账）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 163→164 / check4 132 / kicad
177→179，总函数 804→807，coverage audit rc=0。
结案门：提交版树 `git archive c212445` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XN 提案

KiCad footprint model 路径控制字符/非 ASCII 形态
完整性披露 + 板框 dimension 嵌套 gr_text uuid
必备性披露 + check3 anchor circle 与 gr_circle
fill solid NE 偏移舌形 gap，三面实质复核。
