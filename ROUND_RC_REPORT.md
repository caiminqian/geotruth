# Round RC 报告（队列 H step 74）

基线 eba28af（Round RB 报告，已同步）。代码提交 008cf98
（opencode 包3 落地后进程在写报告前静默死亡，报告由协调方
独立核验后补写，QT/RA/RB 先例）。

## 1. 审计与改动

`src/geotruth/check3.py` `_load_elements` 的 COMPONENT 构造
（约 L2535）原 `except (TypeError, ValueError): pass`：
畸形 COMPONENT 行被整行静默丢弃、无计数披露，且超大整数
坐标触发的 `OverflowError` 未捕、会直接抛错，与队列 H
严格披露口径不一致。

改动（3 文件，+38/−3）：

1. `check3.py`：except 补 `OverflowError`；构造失败逐行计数
   `malformed_check3_component_inputs`（动态键，非零才出现）。
2. `cli.py`：新键登记进 `_add_malformed_transform_keys` 清单
   与 check3 stats 零值表，沿既有计数器模式。
3. `tests/test_check3.py`：新增 pin 测试，53→54。

## 2. 测试与零案例哈希

plain runner 全绿（协调方独立实测，
`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，
`PYTHONPATH=src`，无 pytest）：

- `tests/test_check1.py`：22 check1 tests passed
- `tests/test_check2.py`：49 check2 tests passed
- `tests/test_check3.py`：54 check3 tests passed
- `tests/test_check4.py`：44 check4 tests passed
- `tests/test_check4_coverage_audit.py`：rc=0
- `tests/test_report_html.py`：21 PASS，rc=0
- `tests/test_inject.py`：15 PASS，rc=0

零案例输出字节一致（`json.dumps(..., sort_keys=True,
ensure_ascii=False)`，协调方独立重算，与 ROUND_RB_REPORT.md
§2 逐字一致，无 malformed 键）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## 3. 下轮提案（RD）

`src/geotruth/kicad.py` 数值解析站点：`_coord`（L372-377）与
`_layer_id`（L380-384）是中心 helper，`float()` 只捕
TypeError/ValueError——字符串 "inf"/"nan" 能解析成非有限值
直接进几何，超大 int 抛 OverflowError；L524/552/570/577/597
的 via/footprint/pad 尺寸与角度站点同类。RD 窄改：先 pin
现行行为，再让 `_coord`/`_layer_id` 严格有限（非有限/溢出
回 None）并逐站点补 OverflowError，pin 测试 + 零案例哈希
对账，两提交。KiCad 文本格式正常值不受影响。
