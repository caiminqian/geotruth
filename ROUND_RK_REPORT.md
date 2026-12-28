# Round RK 报告（队列 H step 82）

基线 HEAD fb5fc77（Round RJ 报告）。代码提交 e327cb8
（本报告单独提交，no push）。范围：RH §4 候选 (c)——
CLI `_parse_tolerance` 放行 inf/nan 后 `check_production`
ValueError 裸抛 traceback，应归 rc=2 用法错误；并审计
CLI 全部数值参数解析站点；(d) 留后续轮。

## 1. CLI 数值站点清单与逐个判定（修复前，子进程实测）

数值参数共三组、七个 float() 站点（cli.py 修复前行号）：
- L202/L207 `_parse_tolerance`（`--tolerance N`/`-t N`/
  `--tolerance=N`）：**真洞**。inf/nan/-1/1e999/5000 位
  数字串（float 溢出 inf）全放行，下游 check_production
  抛 ValueError 裸 traceback、rc=1。
- L225/L238/L248 `_parse_check3_options`
  （`--min-spacing`/`-s`、`--pour-clearance`/
  `--pour-clear`/`-p` 及 `=` 形，check3 与 report 共用）：
  负值已有 `value < 0` 守卫 rc=2（pin）；但 **真洞**：
  min-spacing inf/1e999 在网格分桶 `math.floor` 裸抛
  ValueError traceback rc=1，nan 静默放行（阈值经
  `max(0.0, nan)` 变 0、JSON 输出非法 NaN）；pour-clearance
  nan 静默变 0 keepout（POUR 的 HARD 可误降 WARN）、
  inf/超长串静默放行（永不降级）。
- L266/L271 `_parse_min_spacing`：无调用方（死代码），
  同款无守卫，一并修并 pin，防日后启用带洞。
- scan/check1/check2 无数值参数；report `-o` 为路径，
  阈值经 `_parse_check3_options` 同口径（rc=2 时不写
  输出文件，pin）。

超大有限值（如 1e308）判定为用户显式阈值、照常放行：
min-spacing/pour-clearance 1e308 子进程 rc=0、语义
确定；tolerance 1e308 在真实生产包 rc=0，但审计发现
相邻真洞——check4 六处面积门 `tolerance_mm ** 2` 对
1e200 以上抛 OverflowError（弧边/多环 region 路径），
与「有限即合法」口径冲突。`float()` 语法（`1_000`、
`.5`、首尾空白等）保留不变；-0.0 按 0 放行。

## 2. 改动（窄修，正常值不变）

`src/geotruth/cli.py`：新增 `_parse_nonnegative_finite`
（float 解析失败、非有限、负值一律 None），七个站点
全部改走它；调用方既有 None → usage 文案 + rc=2 口径
不变，不新增文案。check_production 自身的 ValueError
守卫保留（API 直调口径不变）。

`src/geotruth/check4.py`：六处 `tolerance_mm ** 2` 改
乘法 `tolerance_mm * tolerance_mm`，超大有限值溢出得
inf、面积比较恒真，不再 OverflowError 裸抛；正常值
平方结果不变。check_production 校验处加注释说明。

`tests/test_check4.py`：新增
`test_cli_numeric_options_reject_nonfinite_and_negative`
（CLI 用例集中在本文件，既有 check4 用法用例同处）：
三组参数 × inf/-inf/nan/-1/1e999/超长串/abc × 空格与
`=` 两形全 rc=2，短形 `-t`/`-s`/`-p` pin，report
rc=2 不写文件，0/-0.0/1e308 放行与死代码守卫 pin，
多环弧边 region 1e308 tolerance 不抛 pin。plain
runner 计数自动汇总，50→51。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 22、check2 49、check3 54、
check4 51、kicad 13、report_html 21 PASS、inject 15 PASS、
attribute 17 PASS、check4 coverage audit 72 全过 rc=0
（该文件无 plain runner 入口，逐个调用 test_* 核验）。
与基线计数对账：仅 check4 +1（本轮新增 pin 测试），余不变。
修复后子进程复验：tolerance/min-spacing/pour-clearance/
report 的 inf/nan/负值/超长串均 rc=2、stderr 为既有
usage 一行、无 traceback；tolerance 1e308 rc=0。

## 4. 下轮提案（step 83 候选方向）

CLI 数值参数站点审计至此收官；转 RH §4 余项 (d)：
check1/2/3 与源 PCB token float 站点（check4
L1671/L1781 等）同款审计——inf/nan/超长数字串进
几何判定是否裸抛或静默放行。两提交，no push。
