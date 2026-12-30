# Round ZY 报告（queue H step 304）

基线 `9aa8545`，代码+测试+README 提交
`c673be7`（4 文件 +556/−1），本报告为末
提交。提交版树为 `git archive c673be7`。

## 1. footprint model 路径段首天城文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首天城文（字母/独立元
音/辅音连字/天城数字）为标识符字面形态合
法零计（`नमूना.step`、`dir/नमूना/c.step`、
单字基名 `न.step`、`${FOO}/नमूना.step`），
独立元音/辅音连字/组合记号后置/天城数字
字面合法；不设段首字符账、不与段首合并账
双计（口径同 YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/ZR/ZS/
ZT/ZU/ZV/ZW/ZX），段首连字符/竖线/裸 $
各入本账一不因天城文漂移，天城文组合记号
（Mn/Mc）段首照孤儿账计一，ZWJ/ZWNJ 照
Cf 账计一，全角空格 U+3000 与 NBSP 照空
白账计一。基名 `नमूना`/`न` 无扩展名账计
一、尾随空格/首空格/尾随点照计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/空段/
扩展名/内部点段/上跳/8.3 别名逐项叠加
（8.3 前缀恰六字 `नमून~1` 计一、七字
`नमूनानमू~1` 合法零计对照），重复 model 逐
个判。只入披露账、非 finding。无代码改动
（仅混合分隔账处口径注释），既有期望无更
新。README 账目枚举补段首天城文口径。

## 2. 板框标注 dimension 重复 leader_length 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZI/ZU 重复
leader_length 口径的类型/错挂扩展面）。
radial 必备槽重复只计重复一（缺失必备性一
对照，三重复二）；orthogonal/leader/
diameter 的 leader_length 为非专属槽逐节
点计一、重复另计一（单挂一、重复共三、三
重复共五）；aligned/center 在其单基线一上
同口径叠加（无挂一、单挂共二、重复共四、
三重复共六）。重复内部照核叠加（aligned
为例）：空/畸形/零值/负值重复在基线、错挂
与重复外另计一（共五，双畸形共六），字符
串数值重复只计基线、错挂与重复共四（既有
数值口径）。非 Edge.Cuts dimension 重复
leader_length 不计条数不计数。gr_text/
fp_text 直挂 leader_length 逐个计一入板框
账、重复共二；property 直挂入 footprint
账逐个计一；footprint 内 dimension 本体入
footprint 账一、重复 leader_length 不另
计。无代码改动，pin 防仲裁判定漂移。既有
期望无更新。

## 3. check3 anchor rect 与 gr_line NW 偏移舌

几何精确 pin（YF 同锚同图元同偏移弱断言强
化面、ZX SW 面横轴镜像）：矩锚 30x10 + NW
偏移水平描边线段 (-25,12.5)-(-5,12.5) 宽
2。线矩 x-25..-5/y11.5..13.5、两端帽心
(-25,12.5)/(-5,12.5) r1，线底/线顶/左端
帽/右端帽/对角舌与矩锚顶/底/左/右/角对角
舌精确 0.5，线心与锚角 (-15,5) 精确 -2；
宽描边 4 外扩、原线底舌精确 -0.5，零宽只
剩矩锚、原线底舌 2.0，旋转 90° 线转竖至
SW（x=-12.5/y-25..-5）、矩锚转 10x30。
元素 type 有序/包围盒/端帽心半径逐项断
言；文件解析同 mm 几何（anchor rect
0.762x0.254 + NW 偏移 gr_line start
(-0.635,0.3175) end (-0.127,0.3175) 描边
宽 0.0508）零 unknown、精确四元素，包围
盒/端帽与线底/左端帽/线心探针精确断言。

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
check2 69 / check3 227→228 / check4 132 /
kicad 308→310，总函数 999→1002。结案门：
提交版树 `git archive c673be7` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZZ 提案

KiCad footprint model 路径段首泰文形态
（泰文标识符式段首，段首合并账口径）完整
性披露 + 板框标注 dimension 重复 pts 节点
内部完整性披露 + check3 anchor rect 与
gr_rect NW 偏移舌形 gap 精确 pin，三面实
质复核。
