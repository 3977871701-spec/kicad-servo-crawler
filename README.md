# kicad_servo_crawler

这是根据 `/Users/xylei/Desktop/原理图.PNG` 重绘的 KiCad 原理图工程，并新增了 4 路舵机与舵机专用升压供电模块。

## 文件

- `kicad_servo_crawler.kicad_pro`：KiCad 工程文件
- `kicad_servo_crawler.kicad_sch`：单页原理图，内嵌本地符号，便于直接打开
- `generate_schematic.py`：生成脚本，后续可改参数后重新生成

## 新增设计要点

- PCA9685 的 LED0-LED3 分别接 `SERVO1_PWM` 到 `SERVO4_PWM`。
- 舵机电源为独立 `V_SERVO_6V`，由 `VBAT` 经过 `F1` 和升压模块 `U8` 生成。
- `U8` 的 EN 通过 `BOOST_EN` 控制：`VSYS` 经 `R21` 上拉使能，`R30` 下拉保证关机/悬空时关闭升压。
- 舵机电源与系统必须共地，但不要从 `VDD_3V3` 给舵机供电。
- 建议升压模块连续电流不低于 5A，峰值不低于 8A；如果实际舵机堵转电流更高，需要继续增大裕量。

## 打开方式

用 KiCad 7/8 打开 `kicad_servo_crawler.kicad_pro` 即可。若 KiCad 提示符号库路径问题，本图已内嵌符号，一般可以继续打开和编辑。
