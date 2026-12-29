# Round UP 报告（queue H step 165，实质面）

基线 `da11889`，代码提交 `235abaf`。合成证明先行，三面复核 + UO 交叉验证 LOW 残留追加。

## 1. Gerber %SR 展开上限与 draw/flash/region 混合对象计数边界复核

- 真洞：前向宏待回填 flash 此前每 flash 只计 1 个对象，16 flash x 256 实例首定义后回填 16384 个 bbox 角点绕过 8192 上限，与已定义宏 flash 逐角点计数分裂（同形态已定义者降级）。现待回填按每实例 4 角点计入展开上限，两时序同边界：8 flash x 256 恰界展开（8192 角点）、16 flash 超限整块降级披露。
- 混合计数 pin：4 pending（16 角点）+ 16 环点 region = 32 x 256 恰界展开，5 pending 超限降级、基础 region 保留；draw 段/via 点对象计数边界不变（32 x 256 恰界、33 超限）。

## 2. KiCad zone priority 降级与 hatch/island_removal 声明组合仲裁复核

- 真洞在披露：hatch/island_removal/smoothing 此前只验形态计数、不入 Zone，priority 降级 detail 披露 connect/thermal/min_thickness 却漏 fill 侧声明，裁决后孤岛铜去留、轮廓平滑、hatch 显示无从归因。现合法首声明入 Zone（hatch_style/hatch_pitch_mm/island_removal_mode/island_area_min_mm2/smoothing/smoothing_radius_mm），priority 降级逐侧披露，畸形声明只计数不入表、未声明侧不虚构键；判定不变（filled 按实际铜、hatch 只影响显示）。

## 3. check3 环形圆与椭圆外框元素舌形 gap 取样边界复核

- 椭圆外框舌形旋转 0-165° gap 恒负半环宽、无旋转跳变 pin 锁定；边穿环带近半形态维持 72 点取样 + 近半加密口径（椭圆外框 POUR 舌形多数在铜内返负 margin、大部在外返 None）。
- 精确单点判定：边净距为正时全部铜边段或全在钻孔内或全在外半径外，环带中圆不与铜边相交、整圈同侧，单点与 72 点取样同决策。POUR margin 与元素 gap 两处正净距路径改单点，免椭圆采样环（可达 8192 点）逐点全边扫描；以禁用取样函数的用例证明正净距路径不走取样，决策不变。

## 4. UO 交叉验证 LOW 残留

- 删 UO 用例 `region.replace("D11", "D11")` 无操作占位。
- 多环 region 累计恰界 pin：两环 16+16 点累计 32 x 256 = 8192 恰界展开，16+17 超限降级、基础 region 保留。
- `_zone_from_primitive` 段数限定：现行两段与旧三段形态同认，四段以上不猜。
- test_kicad UP 用例 check 辅助清理改 try/finally，解析抛错亦删本文件并摘登记。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0：check1 36、check2 60、check3 87→88、check4 126→127、kicad 44→45，含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 53B `4fd4646145d1`、check2 1158B `0e0b2e859096`、check3 304B `ed022bd6c443`、check4 7130B `410d2b199b91`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 235abaf` 解包等长路径复跑全套 20 脚本全 rc=0。

## 6. UQ 提案（实质面）

1. Gerber %SR 展开上限与 %AB 模板内混合对象（flash/draw/region）计数边界复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 filled_areas_thickness/attr 声明组合仲裁复核。
3. check3 环形圆与圆角矩形采样元素舌形 gap 取样边界复核。
