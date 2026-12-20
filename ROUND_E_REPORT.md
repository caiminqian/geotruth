# Round E Report — 变换矩阵审计与测试

基线：`f35e648`（Round D 完成并同步 17/17）。代码+测试提交先于本报告：`ff51b4a`。未 push，未触碰阈值/corpus/pin_refs。

## 1. 三处变换实现差异（Step 1）

| 模块 / 函数 | 调用点 | 镜像分支 | 旋转/平移 | 审计前状态 |
|---|---|---|---|---|
| `check1._transform` | L213 符号引脚坐标 | `tx = -tx`（只翻 x） | 标准 2D 旋转 + 平移 | 基准约定 |
| `check2._transform` | L322 引脚、L647 输出 | `tx = -tx`（只翻 x） | 同 check1 | 与 check1 一致 |
| `check4._absolute_for_pad` | L471 PAD 绝对坐标 | **`local_x=-local_x; local_y=-local_y`（同时翻 x,y）** | 同式 | **发散** |
| `check2` PCB PAD 内联（L423-424） | PCB 焊盘中心 | **同时翻 x,y** | 同式 | 与自身 `_transform` 也不一致 |
| `check3` PAD 内联（L1140-1141） | PAD 几何中心 | **同时翻 x,y** | 同式 | 同发散 |

发散性质：同时翻 x 与 y 等价于"只翻 x 之后再旋转 180°"，即把镜像变成了 180° 旋转，翻转手性方向与 `check1/check2._transform` 相反。符号、轴、顺序其余均一致（先镜像、再旋转、最后平移；角度用 `math.radians` 逆时针）。

## 2. 修复选择与改动

采用**只翻 x**（沿 Y 轴镜像）为统一约定：三个具名 `_transform` 中 2 个（check1/check2）已是此约定，且它是真正的镜像（单轴反射）；原 check4 同时翻两轴等价于镜像后再转 180°，不是镜像。已统一修改：
- `check4._absolute_for_pad`：删除 `local_y` 翻转；
- `check2` PCB PAD 内联、`check3` PAD 内联：同步删除 `y` 翻转，避免与各自模块的 `_transform` 再次分歧。
无镜像 fixture 受影响（仓内 `isMirror` 全为 false），全部既有 17 个测试仍 exit 0。

## 3. 新增测试矩阵（Step 2）

`tests/test_transform_matrix.py`（5 个测试函数）：
- `test_modules_agree_exactly_on_matrix`：rotation {0,90,180,270,45} × mirror {False,True} × 3 个非对称点 × 中心 (100,-40)，`check1._transform` / `check2._transform` / `check4._absolute_for_pad` 输出逐值相等（`==`，30 组）；
- `test_expected_values_for_asymmetric_point`：(3,7) 在 0/90/180 ± mirror 的显式期望（容差 1e-9）；
- `test_mirror_twice_is_identity`：连续两次镜像回到原点（三模块各验证）；
- `test_rotation_360_is_identity`：旋转 360° 与 0° 等价（三模块、两镜像、三点）；
- `test_distance_preservation`：所有旋转×镜像组合下两点距离不变。

## 4. 证据等级：fixture 已证 vs 仅约定

- **fixture 已证**：rotation 0（Demo 中多数器件）与 rotation 180（Demo `P1.esch2` 的 R1/KT-0603R），且均为非镜像实例；本仓 Demo/PCB/KiCad/生产夹具中 `isMirror` 全为 false。
- **convention-only（不是 fixture 已验证事实）**：mirror 分支（含只翻 x 的约定本身）、rotation 90/270/45、以及所有 mirror×rotation 组合。新增测试只证明三模块实现彼此一致并满足代数不变量，不证明 EasyEDA 实际导出采用该镜像/旋转方向；文档与报告均按约定标注。

## 5. 测试计数（Step 3）

- 新测试脚本 `tests/test_transform_matrix.py`：5/5 通过。
- 全量逐脚本执行 `PYTHONPATH=src python3 tests/test_<X>.py`：**18/18 退出码 0**（原 17 个 + 新增 1 个）。
- 提交：`ff51b4a`（check2/check3/check4 + 新测试），本报告随后单独提交；未 push。
