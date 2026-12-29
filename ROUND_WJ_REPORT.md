# Round WJ 报告（queue H step 211）

基线 `1328416`。三面实质复核：KiCad
segment/arc net 声明仲裁（重复节点/畸形
net id/网名披露）+ 板框 Edge.Cuts 图形
图元 hide 值槽畸形完整性披露 + check3
anchor oval 与 gr_circle fill solid 偏移
舌形 gap。追加 WI 交叉验证窄残留四项
（§4）。

## 1. segment/arc net 声明仲裁

合成证明改前真洞：只取首个 `(net ...)`
节点——重复节点静默丢弃，畸形首节点
`(net bogus) (net 1 "GND")` 阻断后续合
法整条走线消失（铜判定假绿），小数 id
1.9 经 float 截断静默绑 net 1、负 id -1
照绑声明名（网归属被改写零信号），未知
id 99 绑幻影网名或无名整条消失全零信
号，缺 net 节点整条消失零信号（arc 同）。

现按文档序首合法 id 胜，逐项计新键
`trace_net_unknown_count` 入披露白名单动
态入 summary/scan（同 WH/WI pad/via net
口径）：id 只认非负整数值，畸形 id 计一
不绑定不阻断后续合法（多余 token 逐个同
计），重复节点计一且内部照核（未知 id
另计一，多余/内联名冲突/空白形态经
`_net_name` 计 netclass unknown 同账不
叠加），未知 id 计一、内联名照绑保守入
判定；缺节点计一（走线须连网），net 0
空名合法绑定后按空名口径丢弃不计数，无
名 `(net 2)` 回退网表声明名照常。仲裁先
于几何/宽度/层畸形跳过，整条丢弃时 net
声明偏差仍有信号（同 WA/WB/WI）。

## 2. 板框图形图元 hide 值槽披露

合成证明改前真洞：gr_*/fp_* 板框图元直
挂 `(hide ...)` 不在合法集——合法
`(hide yes)` 反被当未知子节点误计一，
`(hide bogus extra)` 只计一、畸形值与多
余 token 不逐项计（WI 只扩标注 kind）。

现图形图元直挂 hide 同 WI 标注口径逐项
计 `board_edge_unknown_count` 同账：只认
裸声明或单 yes/no，畸形值计一、多余
token 逐个计，重复 hide 计一且内部照
核；段表判定不变（hide 不猜可见性），非
Edge.Cuts 图元不计数。

## 3. check3 anchor oval × gr_circle fill solid 偏移舌形 gap

几何 sound pin 锁定（VV 只 pin 横长胶囊
+同心/轴向偏心盘）：竖长胶囊 10x30（段
y-10..10 半径 5）+ 斜偏移实心盘
center(20,10) r10，盘右/盘顶/对角舌尖
与胶囊顶/底端帽/侧边舌尖精确 0.5（对
角采样口径 0.48-0.52），盘心与胶囊盘间
舌负 gap（无幻影间隙）；宽描边 4 外扩
r12 后盘右舌尖 0.5，零宽 solid 仍成盘
两元素、fill none 零宽只剩胶囊一元素对
照；旋转 90° 胶囊长轴转横、盘随转，顶
舌/侧舌精确 0.5；文件解析 anchor oval
+ 偏移 gr_circle fill solid 零 unknown、
锚点+盘两元素。

## 4. WI 交叉验证窄残留四项

1. `_strict_net_id` 形态收紧：正号
   `+1`、首尾空白 `" 1"`、全角数字此前
   经 int()/float() 宽容解析静默照绑；现
   只认 ASCII 规范形态（可选负号+ASCII
   数字，或 1.0/1e2 整数值浮点形态），
   非规范形态畸形计一不绑定 pin
   （pad/via/segment/arc 同账）。
2. hide 校验抽共用函数
   `_edge_hide_value_unknown`：effects 内
   （WB）、标注直挂（WI）、图形直挂
   （WJ）三处同口径防漂移，三处
   `(hide bogus extra)` 均计二 pin。
3. 畸形重复节点计数 pin：绑定后畸形节
   点只计畸形本身（多余 token 逐个），
   不另计重复；连续畸形逐个计、后续合
   法照绑（via/segment 同）。
4. via 总账 13 拆分断言：WI 合并板十案
   逐案独立复算增量逐项 pin（1x8+2+3），
   合计与 WI 总账 13 一致。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，
四文件 sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先清
`/tmp/gtverify`，TMPDIR 指定）：check1 51
/ check2 69 / check3 134→135 / check4 132
/ kicad 113→116，总函数 711→715，
coverage audit rc=0。结案门：提交版树
`git archive 9e003ae` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WK 提案

KiCad segment/arc width/layer 声明仲裁
（重复节点/畸形宽度/层名披露）+ 板框
Edge.Cuts dimension hide 值槽畸形完整性
披露 + check3 anchor oval 与 gr_arc fill
solid 偏移舌形 gap，三面实质复核。
