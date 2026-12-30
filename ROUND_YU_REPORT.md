# Round YU 报告（queue H step 274）

基线 `34fc0f2`，代码提交 `563af14`（4 文件
+509/−7），残留提交 `2146a28`（3 文件
+14/−9，YT 交叉验证窄残留处置）与
`355b122`（2 文件 +17/−2，Discovery Qwen
YD–YE 批 minor 处置），本报告为第三提交。
提交版树为 `git archive 355b122`。

## 1. footprint model 路径等号展开段首形态

合成探针证明真洞并修复：段首等号
（`=cmd.step`、`dir/=cmd/a.step`、
`=model.step`）此前与合法段内等号
（`a=b.step`、`dir/a=b.step`）同零计数静默
（YT 只扩段首脱字符）——段首等号在 zsh 等交
互 shell 中为等号展开记号（`=cmd` 展开为命
令全路径）、脚本工具链中易被展开改写。现并
入段首字符合并账逐段计一入
`footprint_unknown_count`：多等号仍一、目
录段/尾段同口径、两段段首共二；段内/全角
等号合法，段首连字符后等号只入段首账不双
计（`-=a.step` 仍一），路径首空白与段首等
号两账叠加共二。与盘符/变量邻接/扩展名/混
合分隔符/`%VAR%` 本体与前邻接逐项叠加，重
复 model 逐个判。只入披露账、非 finding。
既有期望无更新（无既有用例段首等号）。
README 账目枚举补等号展开口径。

## 2. 板框标注 font 内重复 color 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 的
color 重复第二起逐个计一入
`board_edge_unknown_count`，通道整数值域
照核叠加：重复合法一、三重复二、重复小数/
超界/负值/文本/三槽/五槽/嵌套 token 共二，
重复空 color 四槽全缺与重复一叠加共五；缺
color 必备性计一、单小数计一对照；重复
font 与重复 color 叠加照计（两 font 均重
复共三）。直挂 font 非合法子节点逐个计一、
内部不深核。跨 gr_text/fp_text/gr_text_box/
fp_text_box/dimension 嵌套 gr_text 同账，
footprint property 入 footprint 账，非
Edge.Cuts 不计数不计条数。对照 YI 重复
stroke 曾整段静默真洞，font 内 color 面已
计、无代码改动，pin 防重复判定漂移（同 YO
重复 font/YP 重复 size/YQ 重复
thickness/YR 重复 bold/YS 重复 italic/YT
重复 line_spacing 面对照）。既有期望无更
新。

## 3. anchor rect × gr_circle SE 偏移

几何 sound pin 锁定（YT 为同锚同图元 NW
面、YL 为 oval 锚同图元 SE 面、YR 为同锚
gr_poly SE 面，本轮 SE 镜像防方向符号漂
移、四向闭合）：矩锚 30x10 + SE 偏移圆盘
center (21.5,-11.5) r5 描边宽 2 fill
solid。实心外缘 r6，舌探针半径 2：南/东/SE
对角舌心与矩锚顶/西舌心精确 0.5；盘心实心
精确 -2（fill none 环心舌 2.0 对照）；宽描
边 4 南舌外移、原舌心精确 -0.5，零宽 solid
仍成盘 r5，旋转 90° 盘随转至 NE、矩锚转
10x30。矩判别探针锚角舌心 (15,-5) 精确
-2（oval 锚则正小量）。元素 type/盘心/半
径/包围盒逐项断言，文件解析零 unknown、二
元素并补包围盒/盘心/半径几何断言，文件尺
寸与内存口径同 mm 值。

## 4. 追加窄残留

YT 交叉验证三项全落地（残留提交
`2146a28`）：`("^a",2)` 注释明示第二项为
无扩展名账（非脱字符双计）；YT/YU 新增测试
前三空行收敛两空行（两文件四处）；段首脱字
符保守披露口径注释明示（非快速替换形态的单
脱字符段亦同计一、不按双脱字符形态收窄）。
Discovery Qwen YD–YE 批 minor 两项全落地
（残留提交 `355b122`）：整组嵌套
`(color (0 0 0 255))` pin 一行（重复一与四
槽全非原始 token 四叠加共五）；color 通道
口径注释核对 alpha 分数表述（alpha 槽同按
0..255 整数披露口径，KiCad 分数 alpha 计披
露一、非 finding，口径宽于写出形态）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 197→198 / check4 132 /
kicad 245→247，总函数 906→909。结案门：
提交版树 `git archive 355b122` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（首试 50 字符路径 report_html 确定性字节
假 FAIL、改 52 后全绿，已知等长口径）。

## 6. YV 提案

KiCad footprint model 路径段首左括号形态
（子 shell 式段首）完整性披露 + 板框标注
font 内重复 face 节点内部完整性披露 +
check3 anchor rect 与 gr_arc SE 偏移舌形
gap，三面实质复核。
