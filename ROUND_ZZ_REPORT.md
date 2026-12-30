# Round ZZ 报告（queue H step 305）

基线 `5679a57`，代码+测试+README 提交
`037a906`（4 文件 +482/−2），本报告为末
提交。提交版树为 `git archive 037a906`。

## 1. footprint model 路径段首泰文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首泰文（字母/前置元
音/重复记号/泰文数字）为标识符字面形态合
法零计（`แบบจำลอง.step`、
`dir/แบบจำลอง/c.step`、单字基名 `ก.step`、
`${FOO}/แบบจำลอง.step`），前置元音/缩略
记号/重复记号/组合记号后置/泰文数字字面
合法；不设段首字符账、不与段首合并账双计
（口径同 YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/
ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/ZR/ZS/ZT/ZU/ZV/
ZW/ZX/ZY），段首连字符/竖线/裸 $ 各入本
账一不因泰文漂移，泰文组合记号（Mn）段首
照孤儿账计一，ZWJ/ZWNJ 照 Cf 账计一，全
角空格 U+3000 与 NBSP 照空白账计一。基名
`แบบจำลอง`/`ก` 无扩展名账计一、尾随空格/
首空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字 `แบบจำล~1` 计一、七字 `แบบจำลอ~1`
合法零计对照），重复 model 逐个判。只入披
露账、非 finding。无代码改动（仅混合分隔
账处口径注释），既有期望无更新。README 账
目枚举补段首泰文口径。

## 2. 板框标注 dimension 重复 pts 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZR/ZV 重复 pts 仲裁口
径的类型/内部扩展面）。orthogonal/diameter
重复 pts 在单 pts 基线零上加一；重复 pts
内部照核叠加（aligned 为例）：空 pts/三
xy/裸标量/未知子节点/inf/溢出指数重复各共
二，单 xy 重复只计重复一（首单 xy 必备性
另计共二对照），负零重复只计重复一，三重
复二；首 pts 空/单 xy 时重复合法不救必备
性共二。非 Edge.Cuts dimension 重复 pts
不计条数不计数。gr_text_box 直挂 pts 逐个
计一入板框账、重复共二；fp_text_box 直挂
pts 在其基线一上逐个加一，footprint 账不
计。无代码改动，pin 防仲裁判定漂移。既有
期望无更新。

## 3. check3 anchor rect 与 gr_rect NW 偏移舌

几何精确 pin（ZW SW 偏移面横轴镜像）：矩锚
30x10 + NW 偏移矩 (-26.5,6.5)..(-16.5,
16.5) 描边宽 2 fill solid，实心外廓
-27.5..-15.5/5.5..17.5。北/西舌与矩锚底/
东舌精确 0.5，块心与锚角 (-15,5) 精确
-2；fill none 腔心舌 2.0 对照，宽描边 4
北舌外移、原舌精确 -0.5，零宽 solid 仍成
块、原北舌 1.5，旋转 90° 块随转至 SW
（外廓 x-17.5..-5.5/y-27.5..-15.5）、矩锚
转 10x30。元素 type 有序/包围盒逐项断言；
文件解析同 mm 几何（anchor rect
0.762x0.254 + NW 偏移 gr_rect start
(-0.6731,0.1651) end (-0.4191,0.4191) 描
边宽 0.0508 fill solid）零 unknown、精确
二元素，包围盒与北/西/块心探针精确断言。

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
check2 69 / check3 228→229 / check4 132 /
kicad 310→312，总函数 1002→1005。结案门：
提交版树 `git archive 037a906` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. 残留处置

ZY 交叉验证残留（三席同指、已实测窄真）：
README 测试计数行原写 999（check3 227/
kicad 308），本轮按 ZY 终值 check3 228/
kicad 310/总 1002 起算、叠加 ZZ 新计数后
更新为 check3 229/kicad 312/总 1005，分项
与合计同步。旋转顶端帽探针为可选补、本轮
未补（ZZ 面 3 旋转分支已断言包围盒与西舌/
块心/锚顶舌）。

## 6. AAA 提案

KiCad footprint model 路径段首老挝文形态
（老挝文标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复 height
节点内部完整性披露 + check3 anchor rect 与
gr_rect SE 偏移舌形 gap 精确 pin
（rect×gr_rect 四向闭合），三面实质复核。
