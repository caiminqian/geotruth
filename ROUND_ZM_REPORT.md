# Round ZM 报告（queue H step 292）

基线 `5d6d762`，代码+测试+README 提交
`0a8c4b0`（4 文件 +514/−4），本报告为
第二提交。提交版树为 `git archive 0a8c4b0`。

## 1. footprint model 路径段首斜杠形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。斜杠本身即分隔符：纯斜
杠相对路径 `dir/a.step`、
`dir/sub/a.step`、`${FOO}/a.step`、
`./a.step` 合法零计，全角斜杠字面合法；
段首斜杠只在首部（单分隔绝对一、双分隔
绝对与 UNC 共二、三/四分隔同共二不逐个
叠加、设备前缀逐项叠加）或内部空段
（`dir//a.step` 空段一、`dir///a.step`
空段二）时入账，与反斜杠相邻混合一与空
段一共二。段首字符账不因分隔符换形漂移
（`-/a.step` 段首连字符一、`|/a.step`
非法字符一、`/|a.step` 绝对与非法字符共
二、`$/a.step` 裸 $ 一、`/$a.step` 绝对
与裸 $ 共二），不设段首字符账、不与段首
合并账双计（口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL）。
scheme 权威后纯斜杠只计协议一
（`http://h/a.step` 一，权威分隔已剥离不
入空段判），与盘符/%VAR%/glob/波浪号/保
留名/尾随点/内部点段/上跳/扩展名逐项叠
加，重复 model 逐个判。只入披露账、非
finding。无代码改动（仅混合分隔账处口径
注释），既有期望无更新。README 账目枚举
补段首斜杠口径。

## 2. 板框标注 dimension 重复 gr_text 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 gr_text 重
复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复同文一、重
复异文一、三重复二、重复空节点共六（重
复一与文本/at/uuid/effects/render_cache
缺失五）、重复裸节点共五（重复一与
at/uuid/effects/render_cache 缺失四，嵌套
layer 非必备）、重复畸形 at 共三、重复未
知子节点/缺 uuid/空文本共二；单缺
gr_text 必备性一、单裸节点缺失四对照，非
Edge.Cuts dimension 重复不计数不计条数。
顶层两 gr_text 为合法多标注零计对照，
footprint 直挂与 property 内 gr_text 逐个
计一入 footprint 账。无代码改动，pin 防
重复判定漂移。既有期望无更新。

## 3. anchor circle × gr_circle SW 偏移

几何精确 pin（ZL NW 横轴镜像；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL 精确口径，
circle×gr_circle 四向闭合）：锚圆短边半
径 5 + SW 偏移圆盘 center (-21.5,-11.5)
r5 描边宽 2 fill solid，实心外缘 r6。内
存元素精确二（锚圆 Circle + 盘 Circle，
type 序逐项断言），南/西舌心、锚圆顶/东
舌心精确 0.5，锚圆对角舌心
(-7.5/√2,-7.5/√2) 与盘对角舌心精确
0.5 为 circle 判别探针（rect/oval 锚则负
gap），盘心与锚心实心精确 -2；fill none
环心舌 2.0 对照；宽描边 4 南舌外移精确
0.5、原舌心精确 -0.5，零宽 solid 盘 r5
南舌 1.5、盘心 -2，旋转 90° 盘随转至
SE（东舌 0.5、盘心 -2，旋转后元素数/
type 序/盘包围盒 5.5..17.5/-27.5..-15.5
逐项断言）。包围盒锚圆 -5..5/-5..5、盘
-27.5..-15.5/-17.5..-5.5 逐项断言，文件
解析同 mm 几何（size 0.762x0.254、圆心
-0.5461/-0.2921、终点 -0.6731/-0.2921、
描边宽 0.0508）零 unknown、精确二元素并
补南/西舌与文件分支包围盒精确断言。

## 4. 追加残留

ZL 交叉验证窄残留：surrogatepass 段长
254 界内零计 pin（240+9+5=254，与注释
口径逐项一致）；ZL 文件解析注释坐标补负
号（圆心 -0.5461/0.2921、终点
-0.6731/0.2921）。

## 5. 零案例对账与测试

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
check2 69 / check3 215→216 / check4 132 /
kicad 284→286，总函数 963→966。结案门：
提交版树 `git archive 0a8c4b0` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZN 提案

KiCad footprint model 路径段首点形态（隐
藏段式段首，内部点段账口径）完整性披露
+ 板框标注 dimension 重复 effects 节点内
部完整性披露 + check3 anchor oval 与
gr_circle SW 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM 精确口径），三面实质
复核。
