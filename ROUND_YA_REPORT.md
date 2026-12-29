# Round YA 报告（queue H step 254）

基线 `169440d`，代码提交 `45e772c`（4 文件
+395/−11），本报告为第二提交。提交版树为
`git archive 45e772c`。

## 1. footprint model 路径变量前紧跟非分隔符形态

合成证明改前真洞：`pre${FOO}/a.step`、
`dir/pre${FOO}/a.step`、`-${FOO}/a.step`
字面前缀拼接与 `${FOO}/a.step` 段界形态同
零计数静默（XZ 只核变量后邻接）；KiCad 写
出变量恒占整段、前跟分隔符或路径首，拼接
形态展开边界（变量值前导分隔符与否）不可
复现、偏差无从归因。

现合法变量前紧跟字符非 `/`、`\`、`.` 且
非路径首逐个计一入
`footprint_unknown_count`（双前缀拼接逐个
计，`.` 为段界/扩展名界、
`.${FOO}/a.step` 隐藏段变量合法不变）；
前字为 `}` 时相邻双变量已由 XZ 后邻接计
一不双计，前字为 `{` 时嵌套外层畸形账已
计不叠加，前后双拼接 `a${FOO}b.step` 两账
共二（XZ 期望一更新注明），嵌套
`${FOO${BAR}}/a.step` 内层前字面 FOO 另计
前缀一共三（XZ 期望二更新注明）；坏 KICAD
变量前缀拼接同叠加共二。只入披露账、非
finding。既有 fixture 计数不变（XZ 两案期
望更新如上）。

## 2. 板框 dimension 嵌套 gr_text render_cache 文本值域

合成证明改前真洞：WF 只核 render_cache 文
本槽单标量在场，dimension 嵌套 gr_text 缓
存文本零宽/私有区/未分配码点/控制字符/
NBSP 与合法字形缓存文本同零计数静默，标注
字形声明不可见偏差无从归因（XY/XZ 只扩标
注文本本体）。

现同 XY 值域计一入
`board_edge_unknown_count`（单槽一计、多缺
陷不叠加）：非普通空格空白（多行换行/制
表/回车合法同 XY）或非空白 Cc/Cf/Co/Cn
字符任一在场计一；空串/纯普通空格为无字
形合法形态不变（WF pin），可打印非 ASCII/
纯数值合法。值域与角度畸形、重复
render_cache 逐项叠加；本函数为标注共享口
径，顶层 gr_text render_cache 同核，非
Edge.Cuts 不计数。只入披露账、非 finding。
既有 fixture 计数不变。

## 3. anchor oval × gr_line NW 偏移

几何 sound pin 锁定（XU 为同锚同图元 NE
面、XZ 为 circle 锚 NW 面，本轮 oval 锚
NW 镜像防方向符号漂移）：横长胶囊 30x10
（段 x-10..10 半径 5）+ NW 偏移水平描边
线段 (-25,12.5)-(-5,12.5) 宽 2（矩
x-25..-5/y11.5..13.5、两端帽 r1）。gap
公式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距外
廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖
与胶囊右端帽/顶/左端帽/底舌尖精确 0.5，
线心交叠舌负 gap；宽描边 4 外扩、零宽只
剩胶囊、旋转 90° 线转竖至 SW。元素
type/端帽心半径/矩外廓/胶囊外廓极值逐项
断言，文件解析零 unknown 四元素。

## 4. XZ 交叉验证窄残留

三项全落地：`}` 走邻接账注释（变量后紧跟
`}` 计后邻接一不另设闭合括号账，变量前
`}` 为相邻变量界前账豁免防双计，两向分账
不对称明示）；`${FOO}${BAR}baz/a.step` 叠
加 pin（首变量后邻接一 + 次变量后再拼接一
共二）；test_check3 局部 cli/kicad 导入收敛
至文件头（XZ/YA 两用例去局部导入，文件头
一次绑定）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件 sha256
改前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3 177→178 /
check4 132 / kicad 205→207，总函数
846→849，coverage audit rc=0。结案门：提
交版树 `git archive 45e772c` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. YB 提案

KiCad footprint model 路径 Windows 环境变
量 `%VAR%` 前后邻接拼接形态完整性披露 +
板框标注 at 角度值域界完整性披露 + check3
anchor oval 与 gr_line SW 偏移舌形 gap，三
面实质复核。
