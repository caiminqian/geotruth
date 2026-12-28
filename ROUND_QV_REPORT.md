# Round QV 报告：check2 PCB PAD/COMPONENT 坐标畸形输入披露（队列 H step 67）

基线 `35ccc28`（Round QU 报告），代码提交 `301dcee`。
opencode 四次静默死亡后由协调方子代理手完，未重派。

## 1. 审计（合成证明，改前实测）

两站点均在 `src/geotruth/check2.py` `_load_pcb_components`：

1. PAD `centerX`/`centerY`（原 L1949-1950）：
   `float(body.get("centerX", 0.0))` 带
   `except (TypeError, ValueError): continue`。缺失默认
   0.0 构造焊盘；`None`/非数字串静默 skip 无计数；
   bool 静默接受为 1.0；`"nan"` 静默接受为 NaN 几何；
   溢出大整数 `10**400` 抛未捕获 `OverflowError` 崩溃；
   空 body 以默认 0,0 构造焊盘。
2. PCB COMPONENT `x`/`y`（原 L1988-1989）：
   `float(body.get("x", 0.0))` 无 try。缺失默认 0.0；
   `None`/容器/非数字串/溢出大整数直接崩溃；bool 与
   `"inf"` 静默接受为几何；空 body 以默认 0,0 构造组件。

数字字符串为既有合法接受行为，保持不计数（同 QS/QT/QU）。

## 2. 计数规则与 fallback

复用 QS helper `_line_endpoint_coordinate` 严格有限判定：
有限 int/float（排除 bool）与可 `float()` 为有限数的数字
字符串合法；其余形态整条跳过并计数一次，动态键非零才
经既有 stats/coverage 管线出现：

- PAD：`malformed_check2_pad_coordinate_inputs`，逐记录
  计数（同 id 后写畸形不覆盖先写合法定义，照旧 continue；
  `num`/`netName` 在坐标门后不取用）。空 body 为删除
  墓碑：删去先前同 id 定义、跳过不计数（QU 教训）。
- PCB COMPONENT：
  `malformed_check2_pcb_component_coordinate_inputs`，
  逐构造计数（同 id 在 components 字典后写覆盖，只判
  最终 body）；坐标判定先于 angle/mirror/designator/
  model 读取，畸形组件不消费这些字段。空 body 墓碑
  跳过不计数。

缺失坐标取 counted-skip 而非 counted-default：默认 0.0
会把畸形记录伪造成原点几何，与 QS/QT/QU 整条跳过
口径一致。

## 3. 旧门期望更新（三处）

1. QA 门：`centerX: "bad"` 由静默 skip `{}` 改计
   `malformed_check2_pad_coordinate_inputs: 1`。
2. QG 门：空 body COMPONENT 由构造 `[None]` 计
   designator 改墓碑跳过 `[]` 不计数。
3. QM 门：skipped 组 `centerX: "bad"` 计坐标键一次，
   `netName` 不取用。

## 4. 测试与零案例哈希

新增 pin 测试
`test_malformed_check2_pcb_pad_component_coordinate_counted`
（合法三形态、空 body 墓碑、两站点各十种畸形、coverage
透传），注册 plain runner，check2 48 → 49。

plain runner 全绿：check1 20 / check2 49 / check3 51 /
check4 43，coverage audit exit 0。

零畸形输出字节一致、无 malformed 键（json.dumps
sort_keys=True ensure_ascii=False）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## 5. Caveats

- PAD 空 body 墓碑删先前同 id 定义是按删除语义推断，
  无 fixture 实证（零案例哈希不变说明 fixture 无此
  形态被消费）；若导出语义不同，属可回退的口径选择。
- PAD id 读取仍在墓碑判定之前（既有 id 计数口径不变）。

## 6. QW 提案（step 68）

check1 `float(b["x"])`/`float(b["y"])` 两站点
（`src/geotruth/check1.py:420/453`，无守卫崩溃/静默
接受 bool/NaN/inf）严格有限披露，镜像 QT/QV；其后
extract.py:102 同类站点。窄读、合成证明、空 body
墓碑不计数、零案例四哈希对账、pin 测试、两提交。
