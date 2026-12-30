# Round ABP 报告（step 347）

提交：`b7a55cf`（代码+测试+README）+ `29839dc`（ABL–ABO 网页席 DeepSeek 残差）+ `9fe41dd`（Qwen/Kimi 残差；玻尔 PASS 无残差）+ 本报告。基线 `787914a`。no push，stage 按文件名。无既有断言删除（Qwen F8；弱断言收紧与容差化均保留判别力）。

## 三面裁决

1. **model 路径段首沙拉达文形态：sound pin，无判断变更。** unicodedata 15.0.0 核实：字母 Lo U+11183..U+111B2、U+111C1..U+111C4、U+111DA、U+111DC；组合记号 Mc/Mn；标点 Po；数字 Nd U+111D0..U+111D9；**块内无未分配码点**，相邻 U+111E0 为 Cn 入未分配账。沙拉达文词（U+11191 U+111A0 U+111A9 U+11191）段首合法标识符零计；段首组合记号入孤立账、段首数字/标点合法、未分配段首计数，防双计口径同前。新增 `test_abp_footprint_model_path_segment_leading_sharada_arbitration`。
2. **dimension 内 gr_text effects 重复 justify：sound pin。** 7 节点=6、空/好双序各 5、6 裸原子各 6、6 bogus=11、5 双畸形=9、数值+引号+双 bogus=6、justify×5+hide 双畸形=7、缺 hide 5/6、缺 font 6；leader/center/radial 单 effects 基线 1/2/2、aligned 0 显式 pin。新增 `test_abp_board_edge_dimension_gr_text_effects_repeat_justify_arbitration`。
3. **anchor circle×gr_rect SE 偏移舌形 gap 精确 pin（ABL 另一对角+旋转 180° 至 NW 强化面）。** 包围盒 -27.5..-15.5/5.5..17.5，舌 0.5，NW 角 3√2−3。新增 check3 测试 1 个。

## ABL–ABO 网页席残差裁决（DeepSeek 七项 + Qwen F1–F8 + Kimi 四项，重复只做一次）

1. **Unicode 版本口径（DeepSeek 1）**：分类器为运行时 `unicodedata.category`（Cn 账），README 口径正确；ABM/ABO 未分配行（U+1104E/U+11076/U+11304/U+1134E）期望改版本分档（`1 if category=="Cn" else 0`）+ 条件 scan 键断言。
2. **ABM arc 舌弱断言（DeepSeek 2 = Qwen F5）**：`6.9<gap<7.0` 两处（ABI/ABM）+ ABM 首处改解析值精确 pin `10*cos(pi/64)-3`（实测 6.987954562051712；内弦中点 10cos(π/64) − 半宽 1 − 舌半径 2）。
3. **font 重复零案例（DeepSeek 3）**：ABL/ABO 补 `board_edge_unknown_count not in scan`。
4. **非 Edge.Cuts effects 畸形（DeepSeek 4）**：口径外明示——板框账只审计 Edge.Cuts 标注，注释+pin（F.SilkS 畸形=0 无 scan 键，Edge.Cuts 同形态=3）；fp_text/property effects 不受影响。
5. **bare root 洞类（DeepSeek 5 + Qwen F2 + Kimi 1）**：真洞类级修——裸 `(gr_curve)` 入裸根元组；根级 `fp_*`（fp_line/fp_rect/fp_arc/fp_circle/fp_poly/fp_curve/fp_text/fp_text_box，裸或带载荷）此前零信号，现各计 1 入 `board_edge_unknown_count` 不猜几何；未知根名（裸 `(bogus_root)`、带载荷、`(gr_future ...)`）新增 `root_unknown_count` 披露账（已知根名白名单，fp_* 不双计）；裸 `(footprint)` 照计 footprint 账；Kimi 新五名（gr_arc/gr_rect/gr_circle/gr_poly/gr_text_box 裸）逐个 pin 入 board_edge 账且 root 账零。带载荷无 Edge.Cuts 层 gr_rect 仍非板框口径零、完整 Edge.Cuts gr_rect 零（对照 pin）。
6. **model 值保留（DeepSeek 6）**：新增 `FootprintPlacement.model: str|None`，首个 `(model "path"...)` 字符串绑定，scan placements 仅在存在时动态披露 `model`；ABM/ABO/ABP 零案例行断言 `board.footprints[0].model == raw`。
7. **单 effects 基线（DeepSeek 7）**：leader/center/radial 1/2/2、aligned 0 显式 pin（见三面 2）。
8. **_run_all 自动收集（Qwen F1 = Kimi 4）**：`tests/test_kicad.py` `_run_all()` 以 `sorted(name for name,value in globals() if name.startswith("test_") and callable)` 定义集收集，无调用表；残差测试内加 defined 集证据断言（check3 另有 called==defined AST 守卫）。
9. **ABO 轮换逐项（Qwen F3）**：旋转 180° 后每元素点列与原点列逐项取负断言，非仅 bbox。
10. **ABM caps/radius 容差（Qwen F4）**：精确浮点等值改 1e-9 容差。
11. **终端 scan 断言（Qwen F6）**：ABO font/ABP justify 路由终端分支补 scan 字典断言（正负键）。
12. **空节点口径（Qwen F7）**：空 font/空 justify 计一、空 hide 不计而缺 hide 计一，README 明示+pin。
13. **check3 文件分支防错账（Kimi 2）**：ABM/ABO/ABP 文件解析案例补 board_edge/trace/via/root unknown 零断言+scan 键不虚构。
14. **ABJ hole_radius/第二圆（Kimi 3）**：补 hole_radius 零、第二圆 center/radius 与包围盒逐项断言。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 271 / check4 132 / kicad 421，函数合计 1156，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（ABP 代码后、DeepSeek 残差后、Qwen/Kimi 残差后各一轮）。
- 零案例改前/改后同法 CLI demo fixture 序列化（`json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":"))`）逐字一致：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 9fe41dd` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。ABP 代码提交 `b7a55cf` 亦过同门。

## ABQ 提案（step 348，实质面）

model 路径段首塔克里文（Takri）形态完整性披露复核（合成证明先行，真洞修+pin，防双计口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变。
