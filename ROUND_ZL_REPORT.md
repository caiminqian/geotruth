# Round ZL 报告（queue H step 291）

基线 `4b87547`，代码+测试+README 提交
`3957aad`（4 文件 +534/−2），残留提交
`b8db395`（3 文件 +84/−2），本报告为
第三提交。提交版树为 `git archive b8db395`。

## 1. footprint model 路径段首反斜杠形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。反斜杠本身即分隔符：纯
反斜杠相对路径 `dir\a.step`、
`dir\sub\a.step`、`${FOO}\a.step`、
`.\a.step` 合法零计，全角反斜杠字面合法；
段首反斜杠只在首部（单分隔绝对一、双分隔
绝对与 UNC 共二、设备前缀逐项叠加）或与斜
杠相邻（`dir/\a.step`/`dir\/a.step` 混合
一与内部空段一共二）时入账，双反斜杠内部
空段一，混合切换形态一不叠加。段首字符账
不因分隔符换形漂移（`-\a.step` 段首连字
符一、`|\a.step` 非法字符一、`\|a.step`
绝对与非法字符共二、`$\a.step` 裸 $ 一、
`\$a.step` 绝对与裸 $ 共二），不设段首字
符账、不与段首合并账双计（口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK）。
scheme 权威后纯反斜杠只计协议一
（`http://h\a.step` 一，权威分隔已剥离不
入混合判），与盘符/%VAR%/glob/波浪号/保
留名/尾随点/内部点段/上跳/扩展名逐项叠
加，重复 model 逐个判。只入披露账、非
finding。无代码改动（仅混合分隔账处口径注
释），既有期望无更新。README 账目枚举补段
首反斜杠口径。

## 2. 板框标注 dimension 重复 layer 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 layer 重复
第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复同值一、重复
异值一（任一 Edge.Cuts 即计条数、首尾序
不影响）、三重复二、重复空 layer/畸形值/
多余 token/嵌套 token/空串共二；单空/单
空串/缺 layer 必备性一且不计条数对照，非
Edge.Cuts dimension 重复不计数不计条数。
layer 为各标注合法槽位，gr_text/fp_text/
dimension 嵌套 gr_text 重复 layer 各计一
入同账，footprint property 重复 layer 计
一入 footprint 账。无代码改动，pin 防重复
判定漂移。既有期望无更新。

## 3. anchor circle × gr_circle NW 偏移

几何精确 pin（ZK NE 纵轴镜像；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK 精确口径）：锚圆短边半径 5 +
NW 偏移圆盘 center (-21.5,11.5) r5 描边
宽 2 fill solid，实心外缘 r6。内存元素精
确二（锚圆 Circle + 盘 Circle，type 序逐
项断言），北/西舌心、锚圆底/东舌心精确
0.5，锚圆对角舌心 (-7.5/√2,7.5/√2) 与
盘对角舌心精确 0.5 为 circle 判别探针
（rect/oval 锚则负 gap），盘心与锚心实心
精确 -2；fill none 环心舌 2.0 对照；宽描
边 4 北舌外移精确 0.5、原舌心精确 -0.5，
零宽 solid 盘 r5 北舌 1.5、盘心 -2，旋转
90° 盘随转至 SW（西舌 0.5、盘心 -2，旋
转后元素数/type 序/盘包围盒
-17.5..-5.5/-27.5..-15.5 逐项断言）。包
围盒锚圆 -5..5/-5..5、盘
-27.5..-15.5/5.5..17.5 逐项断言，文件解
析同 mm 几何（size 0.762x0.254、圆心
-0.5461/0.2921、终点 -0.6731/0.2921、
描边宽 0.0508）零 unknown、精确二元素并
补北/西舌与文件分支包围盒精确断言。

## 4. 追加残留

ZJ 交叉验证窄残留：新增 check3 测试前空行
分隔收敛两空行。Discovery Qwen 席 XT-XU
批窄残留：surrogatepass 分支孤立代理
fixture pin（CESU-8 孤立代理字节经 UTF-8
解码每字节各替换为一 U+FFFD 不崩溃，短路
径零计、段长按替换后字节计临界
240+9+5=254 零计/247+9+5=261 段长一/
253+9+5=267 段长与总长共二，编码防御直
构断言按一码元计）与零宽 gr_line 文件级
披露 pin（零宽发丝合法 unknown 零计、段
表照入、非零描边键不虚构；非零宽入非零
描边账一、负宽计 unknown 一）。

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
check2 69 / check3 214→215 / check4 132 /
kicad 281→284，总函数 959→963。结案门：
提交版树 `git archive b8db395` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（代码树 `3957aad` 亦先行同门全绿）。

## 6. ZM 提案

KiCad footprint model 路径段首斜杠形态
（POSIX 分隔式段首，绝对/UNC 账口径）完
整性披露 + 板框标注 dimension 重复
gr_text 节点内部完整性披露 + check3
anchor circle 与 gr_circle SW 偏移舌形
gap 精确 pin（同 YV/YW/YX/YY/YZ/ZA/ZB/
ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL 精确口
径，circle×gr_circle 四向闭合），三面实
质复核。
