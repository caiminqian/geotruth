# Round UQ 报告（queue H step 166，实质面）

基线 `c8d2f60`，代码提交 `f03c4a3`。合成证明先行，三面复核 + UP 交叉验证窄残留追加。

## 1. Gerber %SR 展开上限与 %AB 模板内混合对象计数边界复核

- 真洞：模板内 flash/draw 操作此前每操作只计 1 个展开对象，模板 bounds 每 flash 实例物化 4 角点、每 draw 实例物化路径点 x4 角点（弧含采样点）——32 flash x 256 实例物化 32768 角点、32 弧 draw 物化逾百万角点绕过 8192 上限，与主层已定义宏 flash 逐角点计数分裂。现模板操作按物化角点计（flash 4、直 draw 8、弧 draw 4x(2+采样点)），超限整块降级披露、模板 bounds 降级 unknown 不猜几何。
- 边界 pin：flash 8 x 256 恰界展开、16 超限；draw 4 恰界、8 超限；单弧 draw 152 角点 X32 展开、X64 超限；混合 4 flash(16 角点) + 16 环点 region = 32 x 256 恰界、5 flash 超限；region 单独环点边界不变（32 恰界、33 超限）。

## 2. KiCad zone priority 降级与 filled_areas_thickness/attr 声明组合仲裁复核

- 真洞在披露：filled_areas_thickness 与 attr teardrop type 此前只验形态计数、不入 Zone，priority 降级 detail 披露 connect/thermal/min_thickness/hatch/island 却漏此二声明，裁决后填充厚度呈现与泪滴适用对象无从归因。现合法首声明入 Zone（filled_areas_thickness/teardrop_type），priority 降级逐侧披露，重复声明首胜、畸形只计数不入表、未声明侧不虚构键；判定不变（filled 按实际铜）。

## 3. check3 环形圆与圆角矩形采样元素舌形 gap 取样边界复核

- 真洞：KiCad roundrect 角弧此前每角固定 5 点（22.5° 步），弦切内缩 radius*(1-cos11.25°)——半径 25mil 时约 0.48mil，环形圆舌形 gap 对密集采样偏大同量级（合成坐实 17.44 对真 16.96），间距阈值附近可假绿。现角弧步数按弦高 ≤0.02mil 自适应（同椭圆/ARC 口径，每角封顶 2048 步），半径 25mil 元素 84 点、gap 与密集真值差 <0.03mil；舌形旋转 0-165° gap 恒负半环宽，小半径维持每角 4 步 20 点。

## 4. UP 交叉验证窄残留

- hatch 整声明入表口径：任一字段畸形或多余项时整声明不入表（此前合法半边单独披露，如 `(hatch full -1)` 只披露 style、`(hatch bogus 0.5)` 只披露 pitch），计数逐项不变；`(hatch style)` 无 pitch 合法整声明照常入表。
- radius 披露口径：仅 smoothing 合法非 none（chamfer/fillet）时入表披露；smoothing none/未声明/畸形时 radius 不入表（此前独立披露误导归因），畸形 radius 计数不变。
- 部分畸形组合 pin：hatch 五组合（style 合法 pitch 畸形、style 畸形 pitch 合法、多余项、无 pitch、完整合法）与 smoothing/radius 五组合（none、未声明、畸形 smoothing、fillet 合法、chamfer + 畸形 radius）逐项断言入表与 detail 键在场性。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0：check1 36、check2 60、check3 88→89、check4 127→128、kicad 45→46，含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 7526B `5462fb5fe220`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive f03c4a3` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. UR 提案（实质面）

1. Gerber %AB 模板内嵌套 %AB flash/draw bounds 物化计数与 %SR 展开上限组合复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 name/locked/meta 声明组合仲裁复核。
3. check3 环形圆与 oval 采样元素舌形 gap 取样边界复核。
