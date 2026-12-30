# Round YJ 报告（queue H step 263）

基线 `6aeb8de`，代码提交 `40f4790`（5 文件
+463/−15，含 coverage audit 处置文件），
本报告为第二提交。提交版树为
`git archive 40f4790`。

## 1. footprint model 路径 glob 括号段形态

合成证明改前真洞：`model[12].step`、
`dir/[abc]/a.step`、`[a-z]model.step`
字符类形态与合法字面段同零计数静默
（`* ?` 通配符已由 XS 非法字符账逐字
计，括号字符类未扩）；字符类在
shell/glob 工具链中被展开匹配，字面括
号文件名跨工具不可复现。

现剥离 scheme/盘符后的段逐个字符类计
一入 `footprint_unknown_count`：`[` 后
可选 `!`/`^` 否定、紧跟的 `]` 为字面
成员（`[]]`、`[!]]` 照计），其后须有
非空内容与闭合 `]` 才成类（多类/多段
逐项叠加，`[a-z][0-9]` 共二）；未闭合
`[abc`、空 `[]`、孤 `]` 字面合法不收
紧（glob 同口径不展开），全角括号合法。
与既有各账逐项叠加不合并（盘符/协议/
上跳/UNC/扩展名/段首/变量邻接/混合分
隔）；保留名带字符类主干非保留名只计
类一。只入披露账、非 finding。既有期
望更新一案（限定：除此一案外既有期望
无更新）：XS 合法清单 `a[b].step` 移出
（YJ 起计一）。

## 2. 板框图形直挂 width 与 stroke 并存形态

合成证明改前真洞：直挂 `(width 0)` 与
无 width 的 stroke（type-only/空/
color-only）并存零计数静默——旧式直挂
与新版 stroke 声明混写、哪份生效跨工
具不一致（只认 stroke 的读者丢直挂宽
度），偏差无从归因。

现 `_edge_stroke_width` 并存计一入
`board_edge_unknown_count`（书写序无
关）；stroke 内已有 width 时直挂已计重
复（YH 内部照核叠加）、不另计并存防双
计，stroke 内 width 畸形一、直挂补位绑
定不变（收集序 stroke 在前），绑定/非
零判定不变；内部畸形/重复逐项叠加，
非 Edge.Cuts 不计数，fp_* 同核。只入
披露账、非 finding。既有期望更新一案
（限定：除此一案外既有期望无更新）：
YI 直挂+type-only 期望 0→1。

## 3. anchor oval × gr_arc SW 偏移

几何 sound pin 锁定（YI 为同锚同图元
SE 面、XR 为 NE 面，本轮 SW 镜像防方
向符号漂移）：横长胶囊 30x10（段
x-10..10 半径 5）+ SW 偏移四分之一弧
center (-30,-20) r10 描边宽 2，实心扇
区填腔（扇区在圆心 SE 象限）。端帽半
径 1、舌探针半径 2：东端帽舌心
(-16.5,-20)、南端帽舌心 (-30,-33.5)、
对角外壁舌心圆心 + (13.5,-13.5)/sqrt2、
胶囊东/西/北/南舌心精确 0.5；圆心与
扇区内舌负 gap（实心证据）；宽描边 4
东舌外移、零宽 solid 仍成扇区，旋转
90° 胶囊转竖弧随转至 SE。元素 type/端
帽/胶囊外廓逐项断言，文件解析零
unknown，元素数精确 30（YI 弱断言同改
精确，YI 交叉残留）。

## 4. coverage audit 既有失败处置（YI §5）

根因：`test_check4_coverage_audit.py` 无
`__main__` 入口、plain runner 直跑为空
转 rc=0，72 条用例长期未真跑，三条陈
旧期望未暴露（非代码真洞，逐条实测现
行口径有据）：

1. 跨 SR 续画 `drawn == ()` 为 TX 前口
   径；TX 起基础段照常记录、实例不展
   开计 `step_repeat_unexpanded_draws`。
   期望改基础段一 + 未展开一 + 抑制保
   留。
2. SR 上限边界 31/32 flash 为环集计 1
   的 NR 口径；UO 起 region 按环点计，
   27 flash + 5 环点 = 32 基础图元恰达
   8192 上限展开、28 flash 超限降级。
   期望改 27/28。
3. O obround 未覆盖为 NF 口径；现已纳
   入尺寸对账（宽 X 高，1.6X1.6 对 0.8
   方焊盘报 2 条 mismatch），未知形状
   案改 Z 并 pin O 错配 finding。

处置：三条期望按现行口径修正并注明，
文件补 `__main__` 自动收集 `test_*` 全
跑（同 test_kicad 口径），plain runner
72 条真跑全绿；README 全绿表述加限定
词（coverage audit 自 YJ 起真跑、此前
为空转，YI 交叉残留）。

## 5. YI 交叉验证窄残留

四项落地：全绿表述限定词（§4/README）；
段首字符互斥、单段至多计一注释与
README 限定词（glob 字符类逐类计不受
此限）；`_edge_unknown_subnodes` seen
作用域注释（单图元单次调用、跨图元不
累计）；check3 文件解析弱断言 `> 2` 改
精确 `== 30`（YI/YJ 两处）。

## 6. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps
(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：
check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改
前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；
限定：coverage audit 72 本轮起真跑、
非空转）：check1 51 / check2 69 /
check3 186→187 / check4 132 / kicad
223→225，总函数 873→876。结案门：提
交版树 `git archive 40f4790` 解包 52
字符等长路径复跑全套全 rc=0，验证树已
清理。

## 7. YK 提案

KiCad footprint model 路径花括号展开段
（`{a,b}` 式段）形态完整性披露 + 板框
标注重复 effects 节点内部完整性披露 +
check3 anchor oval 与 gr_arc NW 偏移舌
形 gap（oval×gr_arc 四向闭合），三面
实质复核。
