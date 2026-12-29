# Round XZ 报告（queue H step 253）

基线 `dc1374b`，代码提交 `16e7fc7`（4 文件
+420/−4），本报告为第二提交。提交版树为
`git archive 16e7fc7`。

## 1. footprint model 路径变量嵌套/后紧跟非分隔符形态

合成证明改前真洞：`${FOO}bar/a.step`、
`${KICAD6_3DMODEL_DIR}models/a.step`、
`${FOO}${BAR}/a.step` 变量后紧跟非分隔符
拼接与 `${FOO}/a.step` 段界形态同零计数静
默；KiCad 写出变量恒占整段后跟分隔符，拼
接形态展开边界（变量值尾随分隔符与否）不
可复现、偏差无从归因。

现合法变量后紧跟字符非 `/`、`\`、`.` 且
非路径结尾逐个计一入
`footprint_unknown_count`（双拼接逐个计，
相邻双变量首变量计一）；`.` 为扩展名界、
`${FOO}.step` 变量作主干合法不变（XK
pin），变量前字面缀 `pre${FOO}/a.step` 非
本面合法零计。嵌套形态 `${${FOO}}/a.step`
外层 `$` 非合法变量已由畸形账计一、内层变
量后紧跟 `}` 再计邻接一共二，逐项叠加不
合并；坏 KICAD 变量拼接同叠加共二，多余
闭合括号 `${FOO}}/a.step` 计一。只入披露
账、非 finding。既有 fixture 计数不变。

## 2. 板框标注 gr_text_box/fp_text_box 文本值域

合成证明改前真洞：XY 只扩 gr_text/fp_text，
gr_text_box/fp_text_box 首标量空/纯空白文
本、零宽/私有区/未分配码点/控制字符与合
法标注文本同零计数静默，板框文字不可见偏
差无从归因。

现 text_box 首标量同 XY 口径值域外计一入
`board_edge_unknown_count`（单槽一计、多
缺陷不叠加）：空/纯空白计一，非普通空格空
白或非空白 Cc/Cf/Co/Cn 字符任一在场计
一；多行换行/制表/回车、首尾普通空格、
可打印非 ASCII、纯数值合法不变。非
Edge.Cuts 不计数。只入披露账、非
finding。既有 fixture 计数不变。

## 3. anchor circle × gr_line NW 偏移

几何 sound pin 锁定（XY 为同锚同图元 SW
面，本轮 NW 镜像防方向漂移）：锚圆短边半
径 5 + NW 偏移水平描边线段
(-25,12.5)-(-5,12.5) 宽 2（矩 x-25..-5/
y11.5..13.5、两端帽 r1）。gap 公式/容差
同 XT：舌探针异网半径 2 圆，min_gap 为铜
外廓到舌心距离减 2，舌心距外廓 2.5 得
0.5，坐标 .5 精确分数、容差 1e-9。线顶/
线底/左端帽/右端帽/对角舌尖与锚圆顶/底/
左/右/对角舌尖精确 0.5，线心交叠舌负
gap；宽描边 4 外扩、零宽只剩锚圆、旋转
90° 线转竖至 SW、锚圆不变。元素 type/圆
心半径/端帽心半径/矩外廓逐项断言，文件解
析零 unknown 四元素。

## 4. XY 交叉验证窄残留

四项全落地：fp_text 文本槽必备性披露（只
挂类型/零标量计板框账一，property 冲突账
另计一逐项叠加，非 Edge.Cuts 板框账不
计）；波浪号用户名形态口径明示（首段 `~`
后任意非分隔符串均计一、不核用户名合法
性，`~user.name/`、`~123/`、`~~/` pin）；
`http:\h` 与 `http:\/h` pin 差异注释（`\/`
权威双分隔符对剥离只计协议一，`\h` 单分
隔符不剥离、协议与混合共二）；文本槽耦合
注释（scalar_slots 与值域/必备性判定耦合，
fp_text 第二标量为文本、余 kind 首标量，
改槽数须同步）。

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
check1 51 / check2 69 / check3 176→177 /
check4 132 / kicad 203→205，总函数
843→846，coverage audit rc=0。结案门：提
交版树 `git archive 16e7fc7` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. YA 提案

KiCad footprint model 路径变量前紧跟非分隔
符（字面前缀拼接）形态完整性披露 + 板框
dimension 嵌套 gr_text render_cache 文本值
域完整性披露 + check3 anchor oval 与
gr_line NW 偏移舌形 gap，三面实质复核。
