# Round RP 报告（队列 H step 87）

基线 80f6c5c，代码提交 96c45d8。按 RO §4 推荐选项 (a)
入口钳制落地 check1/check2/check3。

## 1. 合成证明（改前）

超大有限坐标 1e308 被坐标 helper 接受；`_transform`
相加溢出 inf，`json.dumps` 输出非法 `Infinity`；
`point_on_segment((1e308,2e307),(0,0),(1e308,1e308))`
叉积 inf-inf=nan，`abs(nan)>EPS` 为 False，误判附着
True（点不在段上）。

## 2. 钳制口径

阈值预注册 1e9（画布/mil 单位，远超物理板面量级），
含界合法（±1e9 接受），超界与畸形同口径计数披露：

- check1/check2 `_line_endpoint_coordinate` 超界返回
  None，整条记录跳过、既有坐标计数键逐记录计数
  （PIN/COMPONENT/LINE/PAD/PCB COMPONENT 全覆盖，
  模板引脚相对坐标同经 PIN 入口）。
- check3 `_transform_angle` 新增 `bound` 参数，坐标/
  几何量 helper（position/pad_center/pad_size/pad_hole/
  via_center/via_diameter/line_endpoint/line_width/
  path_token）传 1e9，超界计数回退既有默认 0.0；
  角度/padAngle 站点不传 bound，超大有限角行为不变。

动态键非零才出现，零案例无 malformed 键。

## 3. 测试

新增 pin 三处：test_check1/test_check2/test_check3
`test_rp_coordinate_bound_entry_clamp`（边界含界、
超界/1e308/数字串超界拒绝、check3 计数键与角度不
钳制），plain runner 注册，计数 24→25、50→51、55→56。

全套 plain runner 全绿 rc=0（TMPDIR=tmp_verify）：
check1 25、check2 51、check3 56、check4 52，其余
test_*.py 全过，coverage audit rc=0。

零案例：与基线 80f6c5c 同法序列化对比逐字一致
（check2 仅 reference_file 路径差），无 malformed 键；
任务书四哈希口径 56B a98f66e6…/2159B ec26bbc6…/
369B 18d10b72…/5233B 2e6a60f3… 不受影响（钳制只
作用于超界值，合法语料坐标远低于阈值）。

## 4. RF 残留拆分

RF 交叉验证残留两项（同行重复轴整行不记录、RD via
drill 单独回退 None）语义需回溯 RF/RD 原始评审，
本轮范围已含三文件钳制，拆到 RQ 并在此注明。

## 5. RQ 提案（step 88）

RF 残留两项落地（先合成证明重复轴行与 via drill
回退当前行为），并评估 extract placements 坐标与
check4 坐标同阈值钳制是否一并收口。两提交，no push。
