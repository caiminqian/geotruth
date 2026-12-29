# Round TV 报告（queue H step 145，实质面）

基线 `7917cd5`，代码提交 `c3962a3`。合成证明先行，三面真洞 + TU 交叉验证窄残留三项，全部修 + pin。

## 1. Gerber %SR × G36/G37 region 交叉作用域

- 暗 region 跨 SR 边界（G36 在块内、G37 在块外，或反之）此前 region 本身按未展开计数，但块内环点经三条派生通道被幻影展开：track 段 4 段展开成副本、via 段 5 环点展开成幻影 via 点、pad 段展开端点。现 region 在 G36 赋序 id，stroke/via 点/drawn 段带 region 归属，SR 关闭时跨界 region（开块时已开和/或关块时仍开）的派生对象不展开；整块内 region 的环与派生段照常展开。嵌套 G36 放弃跨界旧 region 时只展开块内新 region，不误伤。
- region 内 D03 flash 此前记入 flash_operations 成幻影焊盘候选；现计 `malformed_region_commands`、不记 flash/bbox、不进 pad stroke（modal 当前点照常更新），与 TU 的 region 内 LP/Dnn 计数口径一致。
- SR+region 内 `%LPC`/D11 计数且不泄漏极性/光圈出块，pin 锁定既有正确行为。

## 2. KiCad filled_polygon 与 outline 不一致/陈旧填充披露

- 此前 filled 层未知（如 zone 声明 F.Cu、filled 在 In1.Cu）整区无铜元素且 outline 意图不回退，外框内异网焊盘零 finding 假绿；filled 落错层铜判到错层零披露；filled 点全落 outline 外零披露；`(fill no)` 残留 filled 被忽略零披露。现逐 zone 计 `stale_zone_fill_count`（每区至多一，`to_check3_elements()` 计算赋值、`check_board()` 后可读，一致时为 0）：filled 存在但 zone 为 keepout/fill no/无网、filled 层未知、filled 层不在 zone 展开声明层内、任一 filled 环不全含于有效 outline，任一成立计数。
- filled 仍按存储层/几何判实际铜皮（Gerber 按存储填充出图），披露不抑制判定；filled 全部不可用（层未知/退化/外环或洞环非有限）且 outline 有效时回退 POUR 意图口径，不整区消失。部分可用环只判可用环，口径不变。

## 3. check3 弧线 POLY path 多环奇偶与性能

- 语义复核：半圆弧外环+方洞环分类正确（洞内异网只报间距、弧帽铜区异网报接触）；重复弧外环反向表示去重正确；整弧与分段弧表示采样签名一致，全部 pin。
- 性能真洞：大弧采样环（外环 2485 点）旧 `_polygon_key` 枚举全部旋转 0.377s、8192 点上限约 6700 万 tuple；旧逐点包含判定大洞环约 1.88s。现 `_polygon_key` 用 Booth 线性最小旋转（正/反向，与枚举最小值等价，随机等价探针已验，大环约 0.005s）；新增 `_ring_contains_all`（bbox 预筛 + 边按 min-y 排序扫掠，语义与逐点 `_point_in_polygon` 等价含边界算内，300 组随机等价探针已验，大洞环约 0.006s）。check3 多环深度/洞环分配与 KiCad filled 环分类共用。

## 4. TU 交叉验证窄残留三项

- 洞环按最近偶深度祖先分配：check3 与 KiCad filled 分类此前按 depth+1 过滤，严格嵌套等价、环相交/多父时同一洞环可双挂外环与岛环（岛洞假 SHORT + 岛铜重复 HARD）；现逐洞环在包含它的偶深度环中取深度最大者（同深度取面积最小者）只挂一处。四层嵌套（外环/洞/岛/岛洞）pin：岛洞内异网只报间距（check3）/无 finding（KiCad）、岛铜异网只报一条 HARD。
- finding 去重键加层标识：同 primitive_id 的 POUR 记录复用在两铜层时，此前异网 via 两层 finding 被去重吞成一条；现层对入键，跨层各报一条、同层相交环仍去重，pin 锁定。
- 负 priority 回退 0 并披露：KiCad priority 为非负整数，负值此前原样保留参与裁决（与 0 不同而降 WARN，掩盖同优先级 HARD）；现负值/非整数回退 0 并逐 zone 计 `malformed_zone_priority_count`，合法 priority 不计，pin 锁定。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 67→68 / check4 106→107 / kicad 24→25，coverage audit rc=0。
- 零案例改前基线（`git archive 7917cd5`）vs 改后同法序列化：check1 63B `f1526b192434…`、check3 376B `c3f3eb1e7bba…`、check4 5275B `9802ead07670…` 三文件 `cmp` 逐字一致；check2 2127B 内容一致（基线侧 pin_refs 路径按包位置解析、路径替换留伪影前缀，归一化后逐字一致）。四文件均无 malformed/unclosed/discarded 键。

## 6. TW 提案（实质面）

Gerber %AB 块光圈 × %SR 嵌套实例的 modal 作用域横扫（块内 LP/Dnn/插补在多实例展开时是否串扰、%AB 内 %SR 与外层 %SR 交叉）+ KiCad zone filled 面积与 outline 意图面积比不一致披露（点包含之外的陈旧填充）+ check3 相交（非嵌套）多环奇偶分类复核，各补 pin；交叉验证窄残留追加。
