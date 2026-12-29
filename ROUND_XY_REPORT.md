# Round XY 报告（queue H step 252）

基线 `aeb22fd`，代码提交 `efb063e`（4 文件
+401/−2），本报告为第二提交。提交版树为
`git archive efb063e`。

## 1. footprint model 路径波浪号家目录展开形态

合成证明改前真洞：`~/a.step`、
`~user/a.step`、`~\a.step`、
`~user\models\a.step` 与字面相对路径同零
计数静默；KiCad 变量展开只认 `${NAME}`，
波浪号家目录为 shell 展开形态、KiCad 内不
展开，模型文件声明不可移植、偏差无从归因。

现路径首段为 `~` 或 `~user`（`~+`/`~-`
同）后跟分隔符计一入
`footprint_unknown_count`（形态一计）；无
分隔符的 `~model.step` 为字面文件名合法不
收紧（XW pin 不变），中段 `dir/~/a.step`
非 shell 展开位置、字面目录名合法零计。与
保留名/混合分隔账逐项叠加不合并
（`~/CON/a.step` 共二、`~/sub\a.step` 共
二）。只入披露账、非 finding。既有 fixture
计数不变。

## 2. 板框标注 gr_text/fp_text 文本值域

合成证明改前真洞：文本标量只核在场/个
数，空/纯空白文本、零宽/私有区/未分配码
点/控制字符与合法标注文本同零计数静默
（XW/XX 只扩 dimension format 文本槽），板
框文字不可见偏差无从归因。

现文本槽（gr_text 首标量、fp_text 第二标
量，dimension 嵌套 gr_text 递归同口径）值
域外计一入 `board_edge_unknown_count`（单
槽一计、多缺陷不叠加）：空/纯空白计一，非
普通空格空白（NBSP/全角空格/垂直制表等）
或非空白 Cc/Cf/Co/Cn 字符任一在场计一；
多行换行/制表/回车为标注合法形态不收紧
（与 format 文本槽分账），首尾/内部普通空
格、可打印非 ASCII、纯数值合法不变。非
Edge.Cuts 不计数（调用方先筛 layer，嵌套
显式非板框整段不核）。只入披露账、非
finding。既有 fixture 计数不变。

## 3. anchor circle × gr_line SW 偏移

几何 sound pin 锁定（XX 为同锚同图元 SE
面，本轮 SW 镜像防方向漂移）：锚圆短边半
径 5 + SW 偏移水平描边线段
(-25,-12.5)-(-5,-12.5) 宽 2（矩
x-25..-5/y-13.5..-11.5、两端帽 r1）。gap
公式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距外
廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖
与锚圆顶/底/左/右/对角舌尖精确 0.5，线心
交叠舌负 gap；宽描边 4 外扩、零宽只剩锚
圆、旋转 90° 线转竖至 SE、锚圆不变。元素
type/圆心半径/端帽心半径/矩外廓逐项断
言，文件解析零 unknown 四元素。

## 4. XX 交叉验证窄残留

两项全落地：text_slots/dir_path 前置依赖
注释（text_slots 分支顺序——缺槽/非字符串
守卫在前、override_value 空值账次之、值
域 elif 最后，空值不与值域双计靠 elif 链
前置短路；dir_path 混合判定读 scheme/盘
符剥离后路径，剥离分支须在判定之前）；
`http:\\h/a.step` 显式 pin（单反斜杠权威
分隔不剥离，协议一与混合一共二，同 XM 期
望，补入 XX 混合分隔用例）。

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
check1 51 / check2 69 / check3 175→176 /
check4 132 / kicad 201→203，总函数
840→843，coverage audit rc=0。结案门：提
交版树 `git archive efb063e` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XZ 提案

KiCad footprint model 路径变量嵌套/变量后
紧跟非分隔符形态完整性披露 + 板框标注
gr_text_box/fp_text_box 文本值域完整性披露
+ check3 anchor circle 与 gr_line NW 偏移
舌形 gap，三面实质复核。
