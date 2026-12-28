# Round RS 报告（队列 H step 90）

基线 HEAD 43ee45a（Round RR 报告）。代码提交 219d0bb
（本报告单独提交，no push）。任务：check3 回退 0.0 原点
假阳性合成量化 + 器件位置一族整条跳过对齐分片落地。

## 1. 合成量化（改前实测，pcb_wired fixture）

- 双器件 x/y 畸形（x="junk"、y=1e308）：几何与合法零位
  逐元素相同（器件被搬原点），造 1 条假
  FOREIGN_NET_SHORT HARD（clearance 0.0），干净输入 0 条。
- 仅 x 畸形（双器件）：3 条假 FOREIGN_NET_SHORT HARD
  （clearance -5.0、-5.0、0.0）。
- 单器件畸形、另一器件合法：0 条（原点附近无异网铜时
  不误报，与 RR §3「假阳性面窄」一致；面窄不等于无）。
结论：回退 0.0 的误报形态是整器件焊盘群平移到原点后
与原点/同批回退器件的异网铜相交，量级可达 clearance
-5.0 的 HARD SHORT，非边际 WARN。

## 2. 改动（器件位置一族，计数披露不变）

- `check3._component_position`：已计数畸形/超界（字符串、
  bool、NaN/inf、超大 int、|值|>1e9）返回 None（此前回退
  0.0）；`None` 未设仍回退 0.0 不计数，含界 1e9 合法，
  计数键 `malformed_position_inputs` 仍逐坐标计。
- loader：x/y/angle/mirror 先全部求值（计数口径与改前
  逐字不变），任一坐标为 None 则整器件不入 components
  表，其 PAD_NET 链接不可解析、PAD 不进几何（与
  check1/2/extract 坐标整条跳过对齐）。同 id 畸形行不
  覆盖既有合法记录（此前以原点位置覆盖）。
- 既有 pin 语义更新三处并注明：OF 畸形位置几何（零位→
  无 PAD）、RC 超大 int（保留→整器件跳过）、RP helper
  直调（0.0→None）。新增 RS pin：假 SHORT 消除、计数
  不变、None 未设不变、同 id 畸形行不覆盖。

## 3. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify，
先 rm -rf /tmp/gtverify）20 脚本全 rc=0：check1 26、
check2 51、check3 58（+1）、check4 54、kicad 14、
report_html/inject/attribute PASS、coverage audit rc=0。

零案例改前抓基线、改后 cmp 四文件逐字一致，无
malformed 键：check1 56B a98f66e6aee5…、check2 1236B
09f9fc9c7f52…、check3 369B 18d10b724994…、check4
6563B 0adaddcc52f8…（sort_keys 序列化）。

## 4. 下轮提案（RT，队列 H step 91）

下一 loader 分片：PAD 中心一族（centerX/centerY 畸形
回退 0.0 把焊盘搬到器件原点）合成量化 + 整 pad 跳过
对齐，计数键 malformed_pad_center_inputs 不变；评估
封装模板 PAD 被多器件共享时跳过的波及面，合成证明后
窄修 + pin + 计数对账，两提交，no push。
