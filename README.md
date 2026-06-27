# KiCad 伺服爬虫原理图生成

基于 Python 脚本自动化生成 KiCad 原理图工程，包含完整的 ESP32-C3 伺服爬虫机器人电路设计。项目通过代码生成 `.kicad_sch` 文件，实现原理图的参数化构建和可重复生成。

## 项目简介

这是一个以"代码生成原理图"为核心的 KiCad 电子设计项目。通过 Python 脚本 `generate_schematic.py` 程序化生成 KiCad 7/8 格式的原理图文件，包含 ESP32-C3 主控、4 路舵机驱动（PCA9685）、音频系统（ES8311 + NS4150B）、锂电池充电管理（TP4057）、升压供电模块等完整电路。

所有符号库均内嵌在原理图中，无需额外的库文件即可直接打开和编辑。

## 功能特性

### 电路设计模块

- **ESP32-C3 主控** — WiFi/BLE SoC，GPIO 驱动外设
- **4 路舵机驱动** — PCA9685 PWM 控制器，I2C 接口
- **舵机专用升压** — VBAT 经 F1 保险丝和升压模块 U8 生成 6V 独立电源
- **锂电池充电管理** — TP4057 充电 IC，USB-C 输入
- **LDO 稳压** — RT9013-33GB 提供 3.3V 系统电源
- **音频输入** — ES8311 编解码器 + ZTS6216 MEMS 麦克风
- **音频输出** — NS4150B 功放 + 扬声器接口
- **RGB LED** — WS2812B 可编程 LED
- **Flash 存储** — W25Q128 16MB SPI Flash
- **USB-C 接口** — 16Pin USB Type-C 连接器

### 脚本生成特性

- **纯 Python** — 无第三方依赖，标准库即可运行
- **确定性 UUID** — 使用 uuid5 生成稳定的元件 UUID，便于 diff 追踪
- **内嵌符号库** — 所有元件符号直接嵌入原理图文件
- **参数化设计** — 修改脚本参数即可调整电路配置

### 设计要点

- 舵机电源 `V_SERVO_6V` 独立于系统电源，由 `VBAT` 经升压模块生成
- 升压模块 EN 引脚由 `VSYS` 经 R21 上拉使能，R30 下拉保证关机/悬空时关闭
- 舵机电源与系统必须共地，但不从 `VDD_3V3` 给舵机供电
- 建议升压模块连续电流 ≥ 5A，峰值 ≥ 8A

## 技术栈

| 类别 | 技术 |
|------|------|
| 脚本语言 | Python 3.11 |
| EDA 工具 | KiCad 7/8 |
| 原理图格式 | KiCad S-expression (.kicad_sch) |
| UUID 生成 | uuid5（确定性，基于命名空间） |
| 第三方依赖 | 无（纯标准库） |

## 安装方法

无需安装额外依赖，Python 3 标准库即可运行。

```bash
cd ~/Desktop/kicad_servo_crawler
```

查看生成的原理图需要 [KiCad 7 或 8](https://www.kicad.org/)。

## 使用方法

### 生成原理图

```bash
python3 generate_schematic.py
```

脚本会在当前目录下生成/更新：
- `kicad_servo_crawler.kicad_sch` — 原理图文件
- `kicad_servo_crawler.kicad_pro` — 工程文件

### 查看原理图

用 KiCad 7/8 打开工程文件：

```bash
open kicad_servo_crawler.kicad_pro
# 或在 KiCad 中 File → Open Project
```

由于所有符号已内嵌，即使 KiCad 提示符号库路径问题，一般仍可正常打开和编辑。

### 修改电路参数

编辑 `generate_schematic.py` 中的参数，然后重新运行脚本即可生成更新后的原理图。

## 主要元件清单

| 编号 | 型号 | 功能 |
|------|------|------|
| U1 | ESP32-C3 | 主控 SoC（WiFi/BLE） |
| U2 | PCA9685PW | 16 路 PWM 舵机驱动 |
| U3 | ES8311 | 音频编解码器 |
| U4 | NS4150B | 音频功放 |
| U5 | W25Q128JVSIQ | 16MB SPI Flash |
| U6 | TP4057-MS | 锂电池充电管理 |
| U7 | RT9013-33GB | 3.3V LDO |
| U8 | BOOST MODULE | 6V 舵机专用升压 |
| MIC | ZTS6216 | MEMS 麦克风 |
| RGB | WS2812B | 可编程 RGB LED |
| J1 | USB-C 16P | USB Type-C 接口 |

## 项目结构

```
kicad_servo_crawler/
├── generate_schematic.py           # 原理图生成脚本（968行）
├── kicad_servo_crawler.kicad_pro   # KiCad 工程文件
├── kicad_servo_crawler.kicad_sch   # 生成的原理图
├── kicad_servo_crawler.kicad_prl   # KiCad 项目本地设置
└── README.md
```
