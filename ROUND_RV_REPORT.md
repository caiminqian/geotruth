# Round RV 报告（队列 H step 93）

基线 HEAD e696639（Round RU 报告）。代码提交 674ccac
（本报告单独提交，no push）。任务：Gerber 英制全几何
缩放评估+窄修（RU §4 提案）。

## 1. 评估与合成量化（改前实测）

评估结论：一片可落全，无 SR 基点残留。SR 基点即块内
坐标（pad/via/track/region 点），坐标在解码点缩放后
基点自动 mm；SR 步距 RU 已缩放，展开点 = mm 基点 +
mm 步距。aperture 既有缩放不变。

合成英制 Gerber（%MOIN*%、FS 2.5，pad 端点
(1,2)-(2,2) inch、via (3,1)、弧终点 (1,1) I=1 J=0、
SR X2 步距 1.0 inch 内 via (1,3)、aperture C 0.04）
改前实测：

- pad 端点 (1.0,2.0)/(2.0,2.0)、via (3.0,1.0)、弧
  center_offset (1.0,0.0)：坐标/IJ 原始值进 mm 几何，
  小 25.4 倍；aperture 正确 1.016mm、SR 步距正确
  25.4mm，混口径。
- SR 展开 via (26.4,3.0)：未缩放基点 (1,3) + 已缩放
  步距 25.4 的混合值，真值 (50.8,76.2)mm。
- 坐标判界原始单位：X=5e7 inch（真值 1.27e9mm）、
  4e7 inch（1.016e9mm）均放行进几何。

## 2. 改动

- `_decode_axis(raw, decimals, scale=1.0)`：解码后乘
  scale 再验有限与界，判界统一换算后 mm 口径（含界
  1e9mm 合法），与钻孔/aperture/SR 步距口径一致；
  英制缩放溢出 inf 同既有降级。
- `parse_gerber`：坐标与弧 I/J 按本行当前 units 缩放
  （inch ×25.4）；modal last_x/last_y 存 mm，单轴继承
  与单位中途切换自洽。region 弧边 I/J、drawn
  center_offset、arc bbox 采样、SR 基点随之 mm。
- `_parse_step_repeat_params` 改走带 scale 的
  `_decode_axis`，删自有乘法与 RU 后判界（等价收口，
  行为不变，RU pin 全过）。
- 新增 RV pin（check4 +1）：合成全几何对账（pad/via/
  SR 展开计数 expanded=1/track/center_offset/弧 bbox
  隆起/aperture 不变）、modal 继承、英制判界三点
  （5e7/4e7 拒、≈1e9mm 含界留）、IJ 超界退弦、公制
  不变、`_decode_axis` scale 直调。既有 pin 无语义
  更新。

## 3. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全 rc=0：
check1 26、check2 51、check3 60、check4 57（+1）、
kicad 14、report_html/inject/attribute PASS、coverage
audit rc=0。

零案例改前抓基线、改后同法序列化（剥路径字段、
sort_keys）cmp 四文件逐字一致，无 malformed 键：
check1 29B 9bff4b59ee83…、check2 2164B d36db08778a8…、
check3 29B 9bff4b59ee83…、check4 4875B 92006694bd0d…。
（序列化口径与 RU 报告不同，数不可跨轮比；同法
改前/改后逐字一致为准。）

## 4. 下轮提案（RW，队列 H step 94）

aperture 单位钉住评估+窄修：`_aperture_size_mm` 现按
layer 最终 units 缩放全部 aperture，%ADD 定义后中途
%MO 切换的包会把先定义光圈按后单位误缩放（坐标 RV
已按行单位）；合成 MO 切换 Gerber 量化，评估定义时
单位入表是否动 summary schema（apertures 字典直出
报告），pin + 计数对账，两提交，no push。若 schema
代价大，改缩放结果在 parse 期预算入表并注明。
