# Round ZX 报告（queue H step 303）

基线 `786d07e`，代码+测试+README 提交
`2023806`（4 文件 +630/−2），本报告为末
提交。提交版树为 `git archive 2023806`。

## 1. footprint model 路径段首阿拉伯形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首阿拉伯（字母/表意
形式/连字/阿拉伯-印度数字）为标识符字面
形态合法零计（`نموذج.step`、
`dir/نموذج/c.step`、单字基名 `ن.step`、
`${FOO}/نموذج.step`），表意形式/连字/组
合记号后置/延展符/阿拉伯逗号字面合法；不
设段首字符账、不与段首合并账双计（口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/
ZL/ZM/ZN/ZO/ZP/ZQ/ZR/ZS/ZT/ZU/ZV/
ZW），段首连字符/竖线/裸 $ 各入本账一不
因阿拉伯漂移，阿拉伯组合记号段首照孤儿账
计一，ZWJ/ZWNJ/ALM/RLM 照 Cf 账计一，
全角空格 U+3000 与 NBSP 照空白账计一。基
名 `نموذج`/`ن` 无扩展名账计一、尾随空格/
首空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字 `نموذجن~1` 计一、七字 `نموذجنو~1` 合
法零计对照），重复 model 逐个判。只入披
露账、非 finding。无代码改动（仅混合分隔
账处口径注释），既有期望无更新。README
账目枚举补段首阿拉伯口径。

## 2. 板框标注 dimension 重复 orientation 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZH/ZT 重复
orientation 口径的类型/错挂扩展面）。
orthogonal 重复 orientation 只计重复一
（必备槽在场，三重复二）；
radial/leader/diameter 的 orientation
为非专属槽逐节点计一、重复另计一（单挂
一、重复共三、三重复共五），center 在其单
基线一上同口径叠加（单挂共二、重复共
四）；重复内部照核叠加：空/畸形/超一整圈
重复在错挂与重复外另计一（共四/双畸形共
五），字符串数值重复只计错挂与重复共三
（既有数值口径）。非 Edge.Cuts
dimension 重复 orientation 不计条数不计
数。gr_text/fp_text 直挂 orientation 逐
个计一入板框账、重复共二；property 直挂
入 footprint 账逐个计一；footprint 内
dimension 本体入 footprint 账一、重复
orientation 不另计。无代码改动，pin 防仲
裁判定漂移。既有期望无更新。

## 3. anchor rect × gr_line SW 偏移

几何精确 pin（YE 同锚同图元同偏移弱断言强
化面、YD SE 面横轴镜像）：矩锚 30x10 +
SW 偏移水平描边线段 (-25,-12.5)-
(-5,-12.5) 宽 2，线矩 x-25..-5/
y-13.5..-11.5、两端帽心
(-25,-12.5)/(-5,-12.5) r1。内存元素精
确四（锚 Polygon + 线 Polygon + 两端帽
Circle，type 序与包围盒/端帽心半径逐项断
言），线顶/线底/左端帽/右端帽/对角舌与矩
顶/底/左/右/角对角舌精确 0.5，线心与锚
角 (-15,-5) 精确 -2；宽描边 4 外移舌精
确 0.5、原线顶舌精确 -0.5，零宽只剩矩锚
一元素、原线顶舌 2.0，旋转 90° 线转竖至
SE（线矩 x11.5..13.5/y-25..-5）、线左/
线右/底端帽舌精确 0.5、线心 -2。文件解析
同 mm 几何（size 0.762x0.254、线 start
(-0.635,-0.3175) end (-0.127,-0.3175)、
描边宽 0.0508）零 unknown、精确四元素，
包围盒/端帽与线顶/左端帽/线心探针精确断
言。

## 4. 零案例对账与测试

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
check2 69 / check3 226→227 / check4 132 /
kicad 306→308，总函数 996→999。结案门：
提交版树 `git archive 2023806` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZY 提案

KiCad footprint model 路径段首天城文形态
（天城文标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复
leader_length 节点内部完整性披露 + check3
anchor rect 与 gr_line NW 偏移舌形 gap 精
确 pin，三面实质复核。
