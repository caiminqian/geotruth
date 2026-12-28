# Round RD 报告（队列 H step 75）

基线 ef0ac75（Round RC 报告，已同步）。代码提交 57611d3
（opencode 包3 落地后进程在写报告前静默死亡，报告由协调方
独立核验后补写，QT/RA/RB/RC 先例）。

## 1. 改动

`src/geotruth/kicad.py` 数值解析严格有限化（2 文件，+84/−9）：
`_coord`/`_layer_id` 及 via/footprint/pad 尺寸与角度站点，
`float()` 补 `OverflowError` 捕获，非有限值（inf/nan 字符串）
回退既有默认（None/0.0），不再进几何。`tests/test_kicad.py`
新增 pin 测试，13 项通过。

## 2. 测试（协调方独立实测）

plain runner 全绿（`PYTHONPATH=src`，无 pytest）：
check1 22、check2 49、check3 54、check4 44、kicad 13、
report_html PASS、inject PASS、check4 coverage audit rc=0。
与 RC 报告计数一致（kicad 为本轮新增覆盖）。

## 3. 下轮提案（RE）

`src/geotruth/check4.py` Gerber 数值站点（L806/1661/1770-1792
等 `float(token)` 直转）与 `attribute.py:287` timeout：
审计非有限/溢出 token 是否静默进几何或抛错，窄改严格有限
+ pin 测试 + 零案例对账，两提交（代码、报告），no push。
