# Round RT 报告（队列 H step 91）

基线 HEAD 845ce59（Round RS 报告）。代码提交 766978a
（本报告单独提交，no push）。任务两项：PAD 中心一族
整 pad 跳过对齐 + 钻孔/aperture 英制判界换算后统一。

## 1. PAD 中心合成量化（改前实测，pcb_wired fixture）

- 全 pad centerX/centerY 畸形（junk/1e308）：几何与合法
  零中心逐元素相同（焊盘被搬器件原点），造 2 条假
  FOREIGN_NET_SHORT HARD，干净输入 0 条。
- 仅 centerX 畸形：同样 2 条；单 pad 定义 x/y 畸形：1 条。
- 封装模板共享合成（1 模板 fp1 两 pad 中心 ∓30、40×40，
  c1/c2 共用）：一处 centerX 畸形计数仅 1，波及 2 器件
  造 2 条假 FOREIGN_NET_SHORT（clearance 0.0），几何同
  合法零中心。fixture 本身 2 封装各 1 器件、无共享，
  共享波及面由合成证明：计数按定义读一次、假几何按
  实例数放大。
结论：与 RS 器件位置同形态，模板共享时误报按实例数
放大，整 pad 跳过后各实例同失该 pad、不造假几何。

## 2. 改动一：check3 整 pad 跳过（计数披露不变）

- `_pad_center` 与 `_component_position` 共用
  `_strict_coordinate` 核：已计数畸形/超界（字符串、bool、
  NaN/inf、超大 int、|值|>1e9）返回 None，计数键
  `malformed_pad_center_inputs` 仍逐坐标计；`None` 未设
  仍回退 0.0 不计数，含界 1e9 合法。
- loader PAD 分支先全部求值（size/hole/layer/center/
  angle/num/plated/shape 计数口径逐字不变），任一中心为
  None 则整 pad 定义不入表，PAD_NET 链接不可解析、不进
  几何；同 id 畸形行不覆盖既有合法定义。
- 既有 pin 语义更新三处并注明：OH 畸形中心几何（零中心
  →无 PAD）、RN 超大 int centerX（零中心→无 PAD）、RP
  helper 直调（0.0→None）。新增 RT pin：假 SHORT 消除、
  模板共享波及、None 未设不变、同 id 不覆盖。

## 3. 改动二：check4 英制判界换算后统一（RR 残留）

- 钻孔坐标：先 /25.4 换算后判界。改前英制 X2e9（换算
  7.87e7mm、界内）被原始单位判界误拒（严 25.4 倍）；
  现 X2.54e10 换算 1e9mm 含界合法，超界整点跳过。
- 钻孔直径：与坐标同换算后判界并入表。改前直径原样
  入表却标 `diameter_mm`（英制 T1C25.4 得 25.4，现得
  1.0），语义变更明示；公制不变。
- aperture：删原始参数判界，只判缩放后 mm 尺寸（缩放
  因子 ≥1 时双判等价，行为不变）；英制边界 pin：
  39370078.74 inch 缩放 ≈1e9mm 含界合法，4e7 inch
  缩放 1.016e9mm 超界降级。
- 未动：Gerber 坐标 `_decode_axis` 原始单位判界（英制
  坐标几何本身未缩放、units 仅记录）与 SR 步距缩放后
  无界判，留 RU 评估。

## 4. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify，
先 rm -rf /tmp/gtverify）20 脚本全 rc=0：check1 26、
check2 51、check3 59（+1）、check4 55（+1）、kicad 14、
report_html/inject/attribute PASS、coverage audit rc=0。

零案例改前抓基线、改后 cmp 四文件逐字一致，无
malformed 键：check1 56B a98f66e6aee5…、check2 1236B
09f9fc9c7f52…、check3 369B 18d10b724994…、check4
6563B 0adaddcc52f8…（sort_keys 序列化）。

## 5. 下轮提案（RU，队列 H step 92）

下一 loader 分片：VIA 中心一族（check3 centerX/centerY
畸形回退 0.0 把过孔搬原点）合成量化 + 整 via 跳过
对齐，计数键 malformed_via_center_inputs 不变；顺带
评估 check4 PAD/VIA 中心同族与 Gerber 英制坐标/SR
步距判界口径，合成证明后窄修 + pin + 计数对账，
两提交，no push。
