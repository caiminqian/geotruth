# Round UR 报告（queue H step 167，实质面）

基线 `cf7d726`，代码提交 `cbceded`。合成证明先行，三面复核 + UQ 交叉验证窄残留追加。

## 1. Gerber %AB 模板内嵌套 %AB flash/draw bounds 物化计数与 %SR 展开上限组合复核

- 真洞：嵌套 %AB flash/draw 每操作重解析内层模板并重物化其全部角点——外层 %SR 256 实例 flash 内层（内层 8 flash x SR256 恰界 8192 角点）物化逾 200 万角点、解析逾 6 秒，各层单独均未超 8192 上限、组合绕过，与 UQ 模板内混合对象逐角点计数分裂。现操作 bounds 按编号记忆（bounds 只依赖编号、seen 固定），同编号只算一次，解析降至约 0.015 秒，几何口径不变。
- pin：flash/draw 两形态尺寸不变（12759/12760 x 2.0），aperture-block 解析次数 flash 3 次（外层 1 + 内层子解析几何展开 1 + bounds 记忆 1）、draw 2 次，此前内层随 256 实例逐次重解析。

## 2. KiCad zone priority 降级与 name/locked/meta 声明组合仲裁复核

- 真洞在披露：name/locked/uuid 此前只验形态计数、不入 Zone，priority 降级 detail 披露 connect/thermal/hatch/island/filled/attr 却漏 meta 声明——裁决对象人读标识、锁定状态（fill 是否随优先级重裁）、跨版本追踪键无从归因。现合法首声明入 Zone（name/locked/uuid，裸 `(locked)` 与 `(locked yes)` 为 True、`(locked no)` 为 False），priority 降级逐侧披露 `zone_name_*`/`zone_locked_*`/`zone_uuid_*`，重复首胜、畸形只计数不入表、未声明侧不虚构键；判定不变（locked 不改变降级口径，锁定区 fill 是否随裁决由人工复核）。

## 3. check3 环形圆与 oval 采样元素舌形 gap 取样边界复核

- 真洞：KiCad oval 半圆弧此前每半圆固定 9 点（22.5° 步），弦切内缩 radius*(1-cos11.25°)——半径 25mil 时约 0.48mil，环形圆舌形 gap 对密集采样偏大同量级（合成坐实 17.44 对真 16.96），间距阈值附近可假绿。现半圆弧步数按弦高 ≤0.02mil 自适应（同 roundrect/椭圆口径，每半圆封顶 4096 步），半径 25mil 元素 82 点、gap 与密集真值差 <0.03mil；舌形旋转 0-165° gap 恒负半环宽，纵向 oval 同口径加密，小半径维持每半圆 8 步 18 点。

## 4. UQ 交叉验证窄残留

- 多余项整声明不入表（与 hatch 同口径）：`(filled_areas_thickness yes extra)`、attr/teardrop 层多余项、`(type pth extra)` 此前多余项计数后合法半边仍入表披露，现整声明不入表，计数逐项不变。
- 首胜含畸形口径明示：filled_areas_thickness/teardrop 首声明畸形时后续合法声明不补位（与 name/locked/uuid 同口径），六组合 pin 逐项断言入表与 detail 键在场性。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0：check1 36、check2 60、check3 89→90、check4 128→129、kicad 46→47，含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 56B `a98f66e6aee5`、check2 2159B `ec26bbc66d5d`、check3 369B `18d10b724994`、check4 5233B `2e6a60f3364a`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive cbceded` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. US 提案（实质面）

1. Gerber %AB 模板内嵌套 %AB 重定义与 bounds 记忆失效时序组合复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 net/net_name/layer 声明组合仲裁复核。
3. check3 环形圆与 trapezoid/custom 采样元素舌形 gap 取样边界复核。
