# Round D Report — pin_refs 扩表（仓内证据审计）

基线：`498025f`（Round C 完成并同步）。本轮只改 `src/geotruth/pin_refs.json`、`tests/test_check2.py`、`tests/test_golden.py`，不触碰阈值、corpus、check4，不推送。

## 1. 仓内夹具器件清单（实测计数）

| 来源夹具 | 记录/计数 | 型号 / LCSC |
|---|---|---|
| `tests/fixtures/production/BOM_cli-demo.csv`（UTF-16LE+TAB） | 2 行器件 | D1 `KT-0603R` / `C2286`（qty 1）；R1 `0603WAF1002T5E` / `C25804`（qty 1） |
| `tests/fixtures/production/PickAndPlace_cli-demo.csv` | 2 行 | 同上两型号（D1、R1） |
| `tests/fixtures/demo/P1.esch2` | 5 个 SYMBOL 文档；4 个含 Pin ATTR（共 6 对 Pin Number/Name）；SCH_PAGE 5 个 COMPONENT | `KT-0603R`（2 脚 1=A/2=K）、`0603WAF1002T5E`（2 脚 1=1/2=2）、`Power-5V`（1 脚 1=Pin1）、`Ground-GND`（1 脚 1=Pin1）；`Drawing-Symbol_A4` 无引脚 |
| `tests/fixtures/pcb_wired/PCB2.epcb2` | 2 个 SYMBOL 文档、2 个 COMPONENT、4 个 PAD | 仅 `KT-0603R`、`0603WAF1002T5E` |
| `tests/fixtures/production/Gerber_cli-demo.zip` 内 `FlyingProbeTesting.json` | 2 器件、4 引脚 | D1/R1（引脚名仅为 `D1_1` 等，非功能名） |
| `tests/fixtures/sixlayer/fixed-node-6l.epru`（合成板） | 12 个 FOOTPRINT 文档、33 个器件（含 MH1–MH4 安装孔） | 无 SYMBOL 文档、无引脚名、无 LCSC；仅封装目录见 §3 |
| `tests/fixtures/kicad/*.kicad_pcb` | 2 文件，5 个 footprint 实例 | `SHT40-DFN-4`、`SHT40-MOD-4P-2.54`、`J1-4P-TH-2.54`、`C-0603`；无 LCSC、无 SYMBOL Pin ATTR |
| `corpus/manifest.csv` + `reports/corpus15-20261219.json` | 15 块真实板（manifest 15 行 + 报告 15 boards） | 报告只有板级计数，无器件型号/LCSC/引脚数据 |

## 2. 新增/复核的 pin_refs 条目（共 4 条）

- `KT-0603R`（已有，本轮补强 source 精确到记录）：DOCHEAD `ef5da9427a779398`，`KT-0603R.1` 的 ATTR Pin Name/Number：head e6/e7（parent e5）K/2，head e12/e13（parent e11）A/1 → `1=A, 2=K`；LCSC `C2286` 对 BOM D1。
- `0603WAF1002T5E`（已有，本轮补强 source 精确到记录）：DOCHEAD `d1f442d83d8bf3f1`，`0603WAF1002T5E.1` 的 head e4/e5（parent e3）2/2，head e8/e9（parent e7）1/1 → `1=1, 2=2`；LCSC `C25804` 对 BOM R1。
- `Power-5V`（新增）：DOCHEAD `789f56b30f4c9422`，`pid8a0e77bacb214e` 的 head e12（Pin Name）=Pin1、head e15（Pin Number）=1（parent e11）→ `1=Pin1`。库内电源网络符号，非 BOM 实体，`lcsc_number=null`。
- `Ground-GND`（新增）：DOCHEAD `d2318552ee630bfb`，`pid8a0e77bacb214e` 的 head e16（Pin Name）=Pin1、head e17（Pin Number）=1（parent e15）→ `1=Pin1`。库内地网络符号，非 BOM 实体，`lcsc_number=null`。

新增的两条是仓内 `P1.esch2` 库内 `SYMBOL` 文档明确带 `Pin Number`/`Pin Name` ATTR 的模型；未从记忆或在线 datasheet 编造任何引脚定义。物理 BOM 器件仍只有 2 个型号有证据，因此总条目为 4 条，未达 12+，未用无证据器件填充。

## 3. 缺少仓内引脚证据的型号/器件（明确 gap，未收录）

- `tests/fixtures/sixlayer/fixed-node-6l.epru`（FOOTPRINT 标题/描述，无 SYMBOL Pin ATTR、无 LCSC）：
  - `ESP32-2X22-2.54`（描述 `ESP32-S3-N16R8 dev board 2x22`，U_ESP；44 脚）；
  - `WS2812B-5050`（描述含“pinout per 2026-10-25 datasheet diagram”，D_LED1–3；夹具本身无引脚名）；
  - `GB01-5P-2.0`（描述 `GB01 CH2O 5-pin 2.0mm`，U_GB01）；
  - 连接器/端子类：`HDR-2P-2.54`（J_SPK）、`HDR-3P-2.54`（J_CJ5/J_PIR/J_SOUND）、`HDR-4P-2.54`（U_SHT40/J_C8D）、`HDR-5P-2.54`（U_QMC/U_BH1750）、`HDR-6P-2.54`（U_BMP280）、`HDR-8P-2.54`（U_AUDIO）、`TERMINAL-2P-5.08`（J_PWR）；
  - `C0603` 阻容占位（R330/R_SDA/R_SCL、C1–C10：仅封装与位号，无具体型号/数值/LCSC；不把designator前缀当型号）；
  - `MOUNT-3.2`（MH1–MH4 安装孔，非电学器件）。
- `tests/fixtures/kicad/`：`SHT40-DFN-4`、`SHT40-MOD-4P-2.54`/`SHT40-MOD`（U1）、`J1-4P-TH-2.54`、`C-0603`。只有焊盘网络与 `fp_text`，没有可用的 `Pin Number → Pin Name` SYMBOL ATTR，也无 LCSC；按证据规则未收录。
- `tests/fixtures/demo/P1.esch2` 的 `Drawing-Symbol_A4`：图框符号，无引脚，不是器件模型，未收录。
- `corpus/manifest.csv` 的 15 块板与 `reports/corpus15-20261219.json` 无器件级引脚/型号/LCSC 字段；仓内没有这些板的源工程或引脚证据，全部未收录。

## 4. 测试与校验

- 逐脚本执行 `PYTHONPATH=src python3 tests/test_<name>.py`：全部 17 个测试脚本 exit 0。
- `tests/test_check2.py`：新增 `test_pin_refs_every_entry_matches_fixture_symbol_attr`，逐条核对 4 个 `pin_refs` 条目与 `P1.esch2` 的 SYMBOL Pin ATTR 完全一致、source 指向 `tests/fixtures/`，并确认极性器件仍只有 `KT-0603R`；同时补充 `__main__` 顺序运行，11 个 check2 测试通过（含新条目匹配符号通过；新条目无极性器件，故无新增极性对调用例）。
- `tests/test_golden.py`：`reference_entries` 由 2 更新为 4 以反映扩表后的真实条目数；手工调用 4 个 golden 测试全部通过。其余 check1/check3/check4/demo_fixture/sixlayer_v2 函数逐一调用亦全部通过（4/4、15/15、7/7、2/2、8/8）。
- 提交顺序：代码+数据+测试先提交（`150bdfd`），本报告随后单独提交。未 push。
