# Round WL 报告（queue H step 213）

基线 `aecd195`。三面实质复核：KiCad
via at/size 声明仲裁（重复节点/畸形坐标/
直径披露）+ 板框 Edge.Cuts dimension
leader/center/radial 专属值槽随 type 必
备性完整性披露 + check3 anchor oval 与
gr_poly fill solid 偏移舌形 gap。追加 WK
交叉验证窄残留四项（§4）、Discovery
DeepSeek 4.1 席残留（§5）、Discovery
Kimi-K2.7-Code 席测试质量两项（§6）。

## 1. via at/size 声明仲裁

合成证明改前真洞：只取首个 `(at ...)`/
`(size ...)` 节点——重复节点静默首胜，畸
形首节点 `(at bogus 10) (at 5 5)`、
`(size bogus) (size 0.8)` 阻断后续合法整
via 消失（铜元素/孔判定假绿），多余
token/缺节点零信号，负直径首节点同样整
条消失。

现按文档序首合法胜，逐项计新键
`via_at_unknown_count` /
`via_size_unknown_count` 入披露白名单动
态入 summary/scan（同 WF/WG pad at/size
口径）：at 坐标分量缺失/畸形/超界逐槽计
且不阻断后续合法，多余 token（含角度
槽，via 无角度语义）逐个计，重复计一且
内部照核，缺节点计一；size 直径槽缺失/
畸形/负值/超界逐节点计一且不阻断后续
合法（零直径同 `_size_mm` 非负口径合
法），缺节点计一，重复节点/多余 token/
第二值钻孔偏差仍计 `via_drill` 账
（WA/WB）分账不叠加。仲裁先于 net 空名
丢弃，整 via 丢弃时 at/size 偏差仍有信
号；无合法坐标/直径仍整条丢弃不猜。

## 2. 板框 dimension 专属值槽随 type 必备性

合成证明改前真洞：WD 只核各值槽形态，
leader/center/radial 专属槽缺失或错挂整
段静默——radial 无 `leader_length`、
leader/center 挂 height/orientation/
leader_length、三类 pts 缺失或合法点不足
均零计数，标注几何声明偏差无从归因。

现按首合法 type 逐项计
`board_edge_unknown_count` 同账：radial
缺 `leader_length` 计一，非专属槽
（radial 的 height/orientation，leader/
center 的 height/orientation/
leader_length）逐个计一，pts 缺失计一、
合法点不足计一（center 须中心点，
leader/radial 须起终两点；空 pts 已计一
不叠加）；aligned/orthogonal 口径不变
（height/orientation 必备性不虚构，WD 明
示），无合法 type 不猜专属集，非
Edge.Cuts 不计数。条数/段表不变。WD 既
有 leader 空槽断言随新口径更新（非专属
槽三另计，6→9）。

## 3. check3 anchor oval × gr_poly fill solid 偏移舌形 gap

几何 sound pin 锁定（VU 只 pin 同心/居中
矩）：竖长胶囊 10x30（段 y-10..10 半径
5）+ 斜偏移实心矩 x10..20/y5..15，矩右/
顶/角对角与胶囊顶/侧舌尖及两铜间隙带
舌精确 0.5，矩内/胶囊内舌负 gap；宽描
边 4 外扩后矩右舌尖仍 0.5、间隙带舌被
吞没负 gap，零宽 solid 仍成面两元素
（fill none 零宽只剩胶囊对照）；旋转
90° 胶囊转横、矩随转，矩顶/左与胶囊端
帽/侧边舌精确 0.5；文件解析 anchor
oval + 偏移 gr_poly fill solid 零
unknown、锚点+多边形两元素。

## 4. WK 交叉验证窄残留四项

1. `_strict_net_id` 整数形态加位数上限
   32 位：逐位累乘对超长数字串是平方级
   大整数运算，超限计畸形不绑防 DoS；
   32 位精确照绑（未知 id 计一）、33 位
   超限不绑 pin，超 2^53 精确口径在上
   限内不变。
2. WK 全角测试改真全角形态：原用例写
   成转义序列字面量（运行时是反斜杠加
   uff11 六字符、非全角数字），现改真全
   角「１」入源文件，畸形不绑 pin 不变。
3. `-00` 补 pin：同 `-0` 合法绑 net 0 空
   名丢弃零计数。
4. 重复+多余/空白叠加口径注释明示 +
   pin：合法重复计 trace_net 重复一，其
   多余 token/内联名冲突/空白另经
   `_net_name` 计 netclass unknown，两账
   叠加不合并抵销（重复+多余 = trace 一
   + netclass 一，重复+冲突+多余 = trace
   一 + netclass 二；首空白+后续重复同
   跨账叠加，pad/via net 同口径）。

## 5. Discovery DeepSeek 4.1 席残留

其三条真 bug（format/style int_slots 串
槽、重复 format/style 内部不深核、
text_box layer 首 token）已在 WI 修复，
本轮复核确认已闭合（WI 报告 §5）。新残
留 fuzz pin：`_signed_mm`/`_size_mm` 列
表 token 安全性核查——helper 直测列表/
空表/嵌套表/字典/None/bool 全回 None
不崩，`(at (bogus) 0)`/`(size (bogus) 2)`
类畸形在 via/pad/segment width/dimension
四处逐项计数、后续合法照绑，深嵌套列表
坐标/直径同口径。

## 6. Discovery Kimi-K2.7-Code 席测试质量两项

该席 PASS 无真 bug。两项测试质量补强：
pad at 仲裁测试在坐标断言外逐编号断言存
活集合 {1,2,3,4} 与丢弃集合 {5,6,7,8}，
防存活集合错位而坐标巧合相同；宽描边
gap 容差口径注释明示——解析几何精确值
用 1e-9，含弧采样弦切误差的舌形测试用
1e-6（乃至 0.01）吸收采样误差上界，两
档不可混用。

## 7. 零案例对账与测试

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
/ check2 69 / check3 136→137 / check4 132
/ kicad 119→121，总函数 719→722，
coverage audit rc=0。结案门：提交版树
`git archive e00970d` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 8. WM 提案

KiCad segment/arc start/end/mid 声明仲裁
（重复节点/畸形坐标披露）+ 板框
Edge.Cuts dimension format/style 节点必
备性完整性披露 + check3 anchor oval 与
gr_rect fill none 偏移舌形 gap，三面实质
复核。
