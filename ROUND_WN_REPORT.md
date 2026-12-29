# Round WN 报告（queue H step 215）

基线 `e9ad2e4`。三面实质复核：KiCad
segment/arc 未知子节点完整性披露 + 板框
Edge.Cuts dimension gr_text 必备性披露 +
check3 anchor oval 与 gr_arc fill none 偏
移舌形 gap。追加 Discovery DeepSeek 4.1
席 WI–WL 评审残留五项（§4）、WM 交叉验
证窄残留六项（§5）。

## 1. segment/arc 未知子节点完整性披露

合成证明改前真洞：net/width/layer/端点
仲裁（WJ/WK/WM）只核已知节点，未知附属
子节点 `(bogus 1)` 与裸标量 `stray` 整段
静默，四账全零——走线声明与实际绑定偏
差无从归因。

现逐项计新键 `trace_unknown_count` 入披
露白名单动态入 summary/scan：合法附属
segment start/end、arc 另 mid，及 width/
layer/net/uuid/locked/tstamp；未知子节
点/裸标量/空节点逐个计，uuid 只认单非
空非数值字符串、locked 只认裸声明或
yes/no、tstamp 只认单 token，值槽畸形
计一、多余 token 逐个计，重复 uuid/
locked/tstamp 计一且内部照核。已知节点
重复/畸形已在各自仲裁账计，此处不叠
加；绑定口径不变。

## 2. dimension gr_text 必备性

合成证明改前真洞：嵌套标注文本只核在场
时内部偏差，节点整体缺失整段静默
unknown 为零——无文本的尺寸标注声明偏
差无从归因（KiCad 规范 dimension 恒写嵌
套 gr_text）。

现缺 gr_text 计一入 `board_edge_unknown_
count` 同账（同 WM format/style 口径）；
在场但显式非 Edge.Cuts 层整段不核、seen
在位不计缺失，重复计一且内部照核，非
Edge.Cuts dimension 不计数。既有
dimension fixture 补合法 gr_text 或断言随
新口径更新（WC/WD/WE/WF/WI/WK/WL/WM
各处注明）。

## 3. check3 anchor oval × gr_arc fill none 偏移舌形 gap

几何 sound pin 锁定（WK 只 pin fill solid
偏移扇区）：竖长胶囊 10x30（段 y-10..10
半径 5）+ 斜偏移四分之一弧带 center
(20,10) r10 描边宽 4（环带 r8..12，fill
none 不填扇区内腔），弧带右/顶外壁与胶
囊顶/侧舌尖精确 0.5，对角外壁采样弦面
gap 约 0.504、内壁弦面 gap 约 0.495，圆
心舌 gap 约 6 无幻影填腔、缺失象限舌对
平边 gap 约 3.07、弧带内舌负 gap；零宽
fill none 只剩胶囊（solid 成扇区对照）、
旋转 90° 随转、文件解析零 unknown。

## 4. Discovery DeepSeek 4.1 席残留五项

1. pts 首合法胜仲裁：此前合法点数只看首
   pts 节点，畸形首 pts 后合法 pts 的点
   不足不核。现取首个含合法点的 pts 节
   点判点不足，畸形首+合法一点计三（畸
   形一+重复一+不足一）、首合法一点不被
   后续救回 pin。
2. net id 尾随垃圾 token 拒绝 pin：
   `12abc`/`1e2x` 不绑整条丢弃计畸形
   （现行 `_strict_net_id` 显式正则已拒，
   补 pin 锁定）。
3. arc 集合断言改有序列表：arc 采样段标
   识 `arc:2:1..N` 有序列表逐名断言，严
   格递增无重复无乱序。
4. malformed hide 扩 pin：gr_text_box/
   fp_text_box 与 gr_line/gr_arc/gr_circle/
   gr_poly/gr_rect 各 `(hide bogus extra)`
   畸形值一+多余一（现行 WI/WJ 口径已
   覆盖，逐 kind pin 锁定），合法
   `(hide yes)` 零计。
5. 非专属槽双计披露已在 WM 注释则注明：
   WM §6 已明示空非专属槽值槽空一+非专
   属存在一叠加，本轮无新改动。

## 5. WM 交叉验证窄残留六项

1. 测试注释分项归因修正：footprint_at_
   unknown 五 = 缺 at 一 + 超界角度一 +
   重复 at 叠加三，原注释漏缺 at 一。
2. margins 缺失口径注释：可选节点、缺省
   边距可不写、缺失不虚构必备槽，在场
   四槽逐槽核、空节点计四。
3. 全畸形分账注释：pts 全节点合法点为零
   只计畸形点逐个（+重复计），点不足/
   缺失不叠加，首合法 pts 在场才判不足。
4. globals 计数加 called==defined 断言：
   check1/check2/check3 尾行派生计数前核
   `__main__` 调用表与定义集逐名一致，
   漏跑/重复/幻影调用即失败。
5. B10 补 check_board findings 断言：未连
   接焊盘与异网走线重叠全判定零 finding。
6. format/style 必备性版本口径明示：按现
   行 KiCad 写出形态恒写，旧版/第三方缺
   节点计披露 unknown 而非 finding，归因
   须带版本口径（gr_text 同口径）。

## 6. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无 malformed/
unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先清
`/tmp/gtverify`，TMPDIR 指定）：check1 51
/ check2 69 / check3 138→139 / check4 132
/ kicad 123→125，总函数 725→728，
coverage audit rc=0。结案门：提交版树
`git archive c4e0335` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 7. WO 提案

KiCad via 未知子节点完整性披露（裸标量/
未知附属逐项计数）+ 板框 Edge.Cuts
dimension layer/uuid 必备性完整性披露 +
check3 anchor oval 与 gr_circle fill solid
偏移舌形 gap，三面实质复核。
