#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import uuid
from pathlib import Path


OUT = Path(__file__).resolve().parent
PROJECT = "kicad_servo_crawler"
NS = uuid.UUID("7a5df0a4-00de-45a8-9f5a-8e6b64cb7f55")


def uid(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def n(value: float | int) -> str:
    if isinstance(value, int):
        return str(value)
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return text if text else "0"


def q(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def stroke(width: float = 0.152, typ: str = "default") -> str:
    return f"(stroke (width {n(width)}) (type {typ}))"


def font(size: float = 1.27, hide: bool = False) -> str:
    suffix = " hide" if hide else ""
    return f"(effects (font (size {n(size)} {n(size)})){suffix})"


def prop(name: str, value: str, x: float, y: float, size: float = 1.27, hide: bool = False) -> str:
    return f'(property {q(name)} {q(value)} (at {n(x)} {n(y)} 0) {font(size, hide)})'


def pin_def(ptype: str, number: str, name: str, x: float, y: float, angle: int, length: float = 2.54) -> str:
    return (
        f"(pin {ptype} line (at {n(x)} {n(y)} {angle}) (length {n(length)})\n"
        f"  (name {q(name)} {font(0.9)})\n"
        f"  (number {q(number)} {font(0.9)}))"
    )


class Sch:
    def __init__(self) -> None:
        self.items: list[str] = []
        self.lib_symbols: dict[str, str] = {}
        self.lib_pins: dict[str, list[str]] = {}
        self.instances: list[dict[str, str]] = []

    def add_lib(self, lib_id: str, text: str, pins: list[str]) -> None:
        self.lib_symbols[lib_id] = text
        self.lib_pins[lib_id] = pins

    def add(self, item: str) -> None:
        self.items.append(item)

    def text(self, text: str, x: float, y: float, size: float = 2.5, rot: int = 0, name: str | None = None) -> None:
        key = name or f"text:{text}:{x}:{y}"
        self.add(
            f'(text {q(text)} (at {n(x)} {n(y)} {rot})\n'
            f'  {font(size)}\n'
            f'  (uuid {q(uid(key))}))'
        )

    def note(self, text: str, x: float, y: float, w: float = 55, size: float = 1.25, name: str | None = None) -> None:
        lines = []
        words = text.split(" ")
        line = ""
        limit = max(16, int(w / (size * 0.55)))
        for word in words:
            if len(line) + len(word) + 1 > limit:
                lines.append(line.rstrip())
                line = word + " "
            else:
                line += word + " "
        if line.strip():
            lines.append(line.rstrip())
        for i, line in enumerate(lines):
            self.text(line, x, y + i * size * 1.45, size=size, name=f"{name or text}:{i}:{x}:{y}")

    def rect(self, x1: float, y1: float, x2: float, y2: float, width: float = 0.35, name: str | None = None) -> None:
        key = name or f"rect:{x1}:{y1}:{x2}:{y2}"
        self.add(
            f"(rectangle (start {n(x1)} {n(y1)}) (end {n(x2)} {n(y2)})\n"
            f"  {stroke(width)}\n"
            f"  (fill (type none))\n"
            f"  (uuid {q(uid(key))}))"
        )

    def wire(self, x1: float, y1: float, x2: float, y2: float, name: str | None = None, width: float = 0) -> None:
        key = name or f"wire:{x1}:{y1}:{x2}:{y2}:{len(self.items)}"
        self.add(
            f"(wire (pts (xy {n(x1)} {n(y1)}) (xy {n(x2)} {n(y2)}))\n"
            f"  {stroke(width)}\n"
            f"  (uuid {q(uid(key))}))"
        )

    def label(self, text: str, x: float, y: float, rot: int = 0, size: float = 1.0, name: str | None = None) -> None:
        key = name or f"label:{text}:{x}:{y}:{rot}"
        self.add(
            f'(label {q(text)} (at {n(x)} {n(y)} {rot})\n'
            f'  {font(size)}\n'
            f'  (uuid {q(uid(key))}))'
        )

    def junction(self, x: float, y: float, name: str | None = None) -> None:
        key = name or f"junction:{x}:{y}"
        self.add(f"(junction (at {n(x)} {n(y)}) (diameter 0) (color 0 0 0 0) (uuid {q(uid(key))}))")

    def symbol(
        self,
        lib_id: str,
        ref: str,
        value: str,
        x: float,
        y: float,
        rot: int = 0,
        footprint: str = "",
        datasheet: str = "",
        name: str | None = None,
    ) -> str:
        sym_uuid = uid(name or f"sym:{ref}:{value}:{x}:{y}")
        pin_lines = []
        for p in self.lib_pins[lib_id]:
            pin_lines.append(f'  (pin {q(p)} (uuid {q(uid(f"{sym_uuid}:pin:{p}"))}))')
        self.add(
            f'(symbol (lib_id {q(lib_id)}) (at {n(x)} {n(y)} {rot}) (unit 1)\n'
            f'  (in_bom yes) (on_board yes) (dnp no)\n'
            f'  (uuid {q(sym_uuid)})\n'
            f'  {prop("Reference", ref, x, y - 4.6, 1.15)}\n'
            f'  {prop("Value", value, x, y + 4.6, 1.0)}\n'
            f'  {prop("Footprint", footprint, x, y + 6.7, 1.0, True)}\n'
            f'  {prop("Datasheet", datasheet, x, y + 8.6, 1.0, True)}\n'
            + "\n".join(pin_lines)
            + "\n)"
        )
        self.instances.append({"uuid": sym_uuid, "ref": ref, "value": value, "footprint": footprint})
        return sym_uuid


sch = Sch()


def add_passive_libs() -> None:
    def common_props(prefix: str, value: str) -> str:
        return "\n".join(
            [
                prop("Reference", prefix, 0, -2.8, 1.0),
                prop("Value", value, 0, 2.8, 1.0),
                prop("Footprint", "", 0, 4.4, 1.0, True),
                prop("Datasheet", "", 0, 6.1, 1.0, True),
            ]
        )

    sch.add_lib(
        "Local:R",
        f'''(symbol "Local:R" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("R", "R")}
  (symbol "R_0_1"
    (rectangle (start -1.25 -0.75) (end 1.25 0.75) {stroke(0.18)} (fill (type none))))
  (symbol "R_1_1"
    {pin_def("passive", "1", "1", -3.8, 0, 0)}
    {pin_def("passive", "2", "2", 3.8, 0, 180)}))''',
        ["1", "2"],
    )
    sch.add_lib(
        "Local:C",
        f'''(symbol "Local:C" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("C", "C")}
  (symbol "C_0_1"
    (polyline (pts (xy -0.7 -1.3) (xy -0.7 1.3)) {stroke(0.2)} (fill (type none)))
    (polyline (pts (xy 0.7 -1.3) (xy 0.7 1.3)) {stroke(0.2)} (fill (type none))))
  (symbol "C_1_1"
    {pin_def("passive", "1", "1", -3.8, 0, 0)}
    {pin_def("passive", "2", "2", 3.8, 0, 180)}))''',
        ["1", "2"],
    )
    sch.add_lib(
        "Local:CP",
        f'''(symbol "Local:CP" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("C", "CP")}
  (symbol "CP_0_1"
    (polyline (pts (xy -0.9 -1.3) (xy -0.9 1.3)) {stroke(0.2)} (fill (type none)))
    (polyline (pts (xy 0.8 -1.3) (xy 0.8 1.3)) {stroke(0.2)} (fill (type none)))
    (text "+" (at -1.8 -1.5 0) {font(0.9)}))
  (symbol "CP_1_1"
    {pin_def("passive", "1", "+", -3.8, 0, 0)}
    {pin_def("passive", "2", "-", 3.8, 0, 180)}))''',
        ["1", "2"],
    )
    sch.add_lib(
        "Local:D",
        f'''(symbol "Local:D" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("D", "D")}
  (symbol "D_0_1"
    (polyline (pts (xy -1.1 -1.2) (xy -1.1 1.2) (xy 1.0 0) (xy -1.1 -1.2)) {stroke(0.18)} (fill (type none)))
    (polyline (pts (xy 1.1 -1.2) (xy 1.1 1.2)) {stroke(0.18)} (fill (type none))))
  (symbol "D_1_1"
    {pin_def("passive", "1", "A", -3.8, 0, 0)}
    {pin_def("passive", "2", "K", 3.8, 0, 180)}))''',
        ["1", "2"],
    )
    sch.add_lib(
        "Local:LED",
        f'''(symbol "Local:LED" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("D", "LED")}
  (symbol "LED_0_1"
    (polyline (pts (xy -1.1 -1.2) (xy -1.1 1.2) (xy 1.0 0) (xy -1.1 -1.2)) {stroke(0.18)} (fill (type none)))
    (polyline (pts (xy 1.1 -1.2) (xy 1.1 1.2)) {stroke(0.18)} (fill (type none)))
    (polyline (pts (xy 0.9 -1.8) (xy 2.1 -3.0)) {stroke(0.15)} (fill (type none)))
    (polyline (pts (xy 1.8 -1.4) (xy 3.0 -2.6)) {stroke(0.15)} (fill (type none))))
  (symbol "LED_1_1"
    {pin_def("passive", "1", "A", -3.8, 0, 0)}
    {pin_def("passive", "2", "K", 3.8, 0, 180)}))''',
        ["1", "2"],
    )
    sch.add_lib(
        "Local:TVS",
        f'''(symbol "Local:TVS" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("D", "TVS")}
  (symbol "TVS_0_1"
    (rectangle (start -1.3 -1.0) (end 1.3 1.0) {stroke(0.18)} (fill (type none)))
    (text "TVS" (at 0 0 0) {font(0.8)}))
  (symbol "TVS_1_1"
    {pin_def("passive", "1", "IO", -3.8, 0, 0)}
    {pin_def("passive", "2", "GND", 3.8, 0, 180)}))''',
        ["1", "2"],
    )
    sch.add_lib(
        "Local:SW",
        f'''(symbol "Local:SW" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("SW", "SW")}
  (symbol "SW_0_1"
    (polyline (pts (xy -1.4 0) (xy -0.2 0)) {stroke(0.18)} (fill (type none)))
    (polyline (pts (xy 0.2 -0.7) (xy 1.4 0)) {stroke(0.18)} (fill (type none))))
  (symbol "SW_1_1"
    {pin_def("passive", "1", "1", -3.8, 0, 0)}
    {pin_def("passive", "2", "2", 3.8, 0, 180)}))''',
        ["1", "2"],
    )
    sch.add_lib(
        "Local:Fuse",
        f'''(symbol "Local:Fuse" (pin_names (offset 0)) (in_bom yes) (on_board yes)
  {common_props("F", "Fuse")}
  (symbol "Fuse_0_1"
    (rectangle (start -1.5 -0.7) (end 1.5 0.7) {stroke(0.18)} (fill (type none)))
    (text "F" (at 0 0 0) {font(0.8)}))
  (symbol "Fuse_1_1"
    {pin_def("passive", "1", "1", -3.8, 0, 0)}
    {pin_def("passive", "2", "2", 3.8, 0, 180)}))''',
        ["1", "2"],
    )


def box_lib(lib_id: str, ref_prefix: str, value: str, left: list[tuple[str, str]], right: list[tuple[str, str]], width: float = 20.0, row: float = 2.54) -> None:
    count = max(len(left), len(right), 1)
    height = max(10.0, (count + 1) * row)
    top = -(count - 1) * row / 2
    pins = []
    body = [f"(rectangle (start {n(-width/2)} {n(-height/2)}) (end {n(width/2)} {n(height/2)}) {stroke(0.18)} (fill (type background)))"]
    pdefs = []
    for i, (num, name) in enumerate(left):
        y = top + i * row
        pdefs.append(pin_def("bidirectional", num, name, -width / 2 - 2.54, y, 0))
        pins.append(num)
    for i, (num, name) in enumerate(right):
        y = top + i * row
        pdefs.append(pin_def("bidirectional", num, name, width / 2 + 2.54, y, 180))
        pins.append(num)
    symname = lib_id.split(":")[-1].replace("/", "_")
    sch.add_lib(
        lib_id,
        f'''(symbol {q(lib_id)} (in_bom yes) (on_board yes)
  {prop("Reference", ref_prefix, 0, -height/2 - 2.0, 1.0)}
  {prop("Value", value, 0, height/2 + 2.0, 1.0)}
  {prop("Footprint", "", 0, height/2 + 4.0, 1.0, True)}
  {prop("Datasheet", "", 0, height/2 + 6.0, 1.0, True)}
  (symbol {q(symname + "_0_1")}
    {" ".join(body)}
    (text {q(value)} (at 0 0 0) {font(1.0)}))
  (symbol {q(symname + "_1_1")}
    {" ".join(pdefs)}))''',
        pins,
    )


def connector_lib(lib_id: str, pins: list[tuple[str, str]], width: float = 12.0, row: float = 2.54) -> None:
    height = max(7.0, (len(pins) + 1) * row)
    top = -(len(pins) - 1) * row / 2
    body = f"(rectangle (start {n(-width/2)} {n(-height/2)}) (end {n(width/2)} {n(height/2)}) {stroke(0.18)} (fill (type none)))"
    pdefs = []
    nums = []
    for i, (num, name) in enumerate(pins):
        y = top + i * row
        pdefs.append(pin_def("passive", num, name, -width / 2 - 2.54, y, 0))
        nums.append(num)
    symname = lib_id.split(":")[-1]
    sch.add_lib(
        lib_id,
        f'''(symbol {q(lib_id)} (in_bom yes) (on_board yes)
  {prop("Reference", "J", 0, -height/2 - 2.0, 1.0)}
  {prop("Value", symname, 0, height/2 + 2.0, 1.0)}
  {prop("Footprint", "", 0, height/2 + 4.0, 1.0, True)}
  {prop("Datasheet", "", 0, height/2 + 6.0, 1.0, True)}
  (symbol {q(symname + "_0_1")}
    {body}
    (text {q(symname)} (at 0 0 90) {font(0.9)}))
  (symbol {q(symname + "_1_1")}
    {" ".join(pdefs)}))''',
        nums,
    )


add_passive_libs()

connector_lib(
    "Local:USB_C_16P",
    [
        ("13", "SHELL_GND"),
        ("12", "VBUS"),
        ("11", "CC2"),
        ("10", "SBU2"),
        ("9", "DP2"),
        ("8", "DN2"),
        ("7", "DP1"),
        ("6", "DN1"),
        ("5", "CC1"),
        ("4", "SBU1"),
        ("3", "VBUS"),
        ("2", "GND"),
        ("14", "SHELL_GND"),
    ],
    width=17,
    row=2.25,
)
connector_lib("Local:CONN_2", [("1", "1"), ("2", "2")], width=9)
connector_lib("Local:CONN_3", [("1", "GND"), ("2", "+V"), ("3", "PWM")], width=10)
connector_lib("Local:CONN_4", [("1", "GND"), ("2", "3V3"), ("3", "SCL"), ("4", "SDA")], width=10)
connector_lib("Local:CONN_5", [("1", "GND"), ("2", "SCL"), ("3", "SDA"), ("4", "VSYS"), ("5", "INT")], width=11)

box_lib(
    "Local:TP4057",
    "U",
    "TP4057-MS",
    [("1", "CHRG"), ("2", "PROG"), ("3", "GND")],
    [("6", "VCC"), ("5", "STDBY"), ("4", "BAT")],
    width=18,
)
box_lib("Local:MOS_P", "Q", "AO3401A PMOS", [("1", "G"), ("2", "S")], [("3", "D")], width=13)
box_lib("Local:MOS_N", "Q", "SI1304BDL NMOS", [("1", "G"), ("2", "S")], [("3", "D")], width=13)
box_lib("Local:LDO", "U", "RT9013-33GB", [("1", "VIN"), ("2", "GND"), ("3", "EN")], [("5", "VOUT"), ("4", "NC")], width=18)
box_lib(
    "Local:ES8311",
    "U",
    "ES8311",
    [
        ("1", "CCLK"),
        ("2", "MCLK"),
        ("3", "PVDD"),
        ("4", "DVDD"),
        ("5", "DGND"),
        ("6", "SCLK"),
        ("7", "LRCK"),
        ("8", "SDIN"),
        ("9", "SDOUT"),
        ("10", "AGND"),
    ],
    [
        ("20", "SDA"),
        ("19", "SCL"),
        ("18", "MIC1P/DMIC_CLK"),
        ("17", "MIC1N/DMIC_DATA"),
        ("16", "VMID"),
        ("15", "AVDD"),
        ("14", "ADC_VREF"),
        ("13", "DAC_VREF"),
        ("12", "OUTN"),
        ("11", "OUTP"),
    ],
    width=30,
)
box_lib("Local:MIC", "MIC", "ZTS6216", [("1", "GND"), ("2", "OUT")], [("4", "VDD"), ("3", "GND")], width=15)
box_lib(
    "Local:NS4150B",
    "U",
    "NS4150B",
    [("1", "CTRL"), ("2", "BYPASS"), ("3", "INP"), ("4", "INN")],
    [("8", "VoP"), ("7", "GND"), ("6", "VCC"), ("5", "VoN")],
    width=20,
)
box_lib(
    "Local:ESP32C3",
    "U",
    "ESP32-C3",
    [
        ("1", "LNA_IN"),
        ("2", "VDD3P3"),
        ("3", "VDD3P3"),
        ("4", "XTAL_32K_P"),
        ("5", "XTAL_32K_N"),
        ("6", "GPIO2"),
        ("7", "CHIP_EN"),
        ("8", "GPIO3"),
        ("9", "MTMS"),
        ("10", "MTDI"),
        ("11", "VDD3P3_RTC"),
        ("12", "MTCK"),
        ("13", "MTDO"),
        ("14", "GPIO8"),
        ("15", "GPIO9"),
        ("16", "GPIO10"),
    ],
    [
        ("32", "VDDA"),
        ("31", "XTAL_N"),
        ("30", "XTAL_P"),
        ("29", "U0RXD"),
        ("28", "U0TXD"),
        ("27", "GPIO5"),
        ("26", "GPIO4"),
        ("25", "GPIO18"),
        ("24", "GPIO19"),
        ("23", "SPID"),
        ("22", "SPICLK"),
        ("21", "SPICS0"),
        ("20", "SPIHD"),
        ("19", "SPIWP"),
        ("18", "VDD_SPI"),
        ("17", "GND"),
    ],
    width=32,
    row=2.35,
)
box_lib(
    "Local:WS2812B",
    "RGB",
    "XL-8087RGBC-WS2812B",
    [("4", "DIN"), ("3", "GND")],
    [("2", "DOUT"), ("1", "VDD")],
    width=18,
)
box_lib(
    "Local:W25Q128",
    "U",
    "W25Q128JVSIQ",
    [("1", "CS#"), ("2", "DO"), ("3", "WP#"), ("4", "GND")],
    [("8", "VCC"), ("7", "HOLD#"), ("6", "CLK"), ("5", "DI")],
    width=20,
)
box_lib(
    "Local:PCA9685",
    "U",
    "PCA9685PW,118",
    [
        ("1", "A0"),
        ("2", "A1"),
        ("3", "A2"),
        ("4", "A3"),
        ("5", "A4"),
        ("6", "A5"),
        ("7", "LED0"),
        ("8", "LED1"),
        ("9", "LED2"),
        ("10", "LED3"),
        ("11", "LED4"),
        ("12", "LED5"),
        ("13", "LED6"),
        ("14", "LED7"),
        ("15", "VSS"),
    ],
    [
        ("28", "VDD"),
        ("27", "SDA"),
        ("26", "SCL"),
        ("25", "EXTCLK"),
        ("24", "A6"),
        ("23", "OE#"),
        ("22", "LED15"),
        ("21", "LED14"),
        ("20", "LED13"),
        ("19", "LED12"),
        ("18", "LED11"),
        ("17", "LED10"),
        ("16", "V+"),
    ],
    width=34,
    row=2.35,
)
box_lib(
    "Local:BOOST",
    "U",
    "6V SERVO BOOST MODULE",
    [("1", "VIN+"), ("2", "VIN-"), ("3", "EN")],
    [("6", "VOUT+"), ("5", "VOUT-"), ("4", "PG/NC")],
    width=28,
)


def block(title: str, x1: float, y1: float, x2: float, y2: float, size: float = 3.4) -> None:
    sch.rect(x1, y1, x2, y2, name=f"block:{title}")
    sch.text(title, x1 + 2, y1 + 5, size=size, name=f"title:{title}")


def h_label(net: str, x: float, y: float, left: bool = False, size: float = 1.0) -> None:
    sch.label(net, x, y, 180 if left else 0, size=size, name=f"{net}:{x}:{y}")


def pass2(lib: str, ref: str, value: str, x: float, y: float, net1: str, net2: str, rot: int = 0, gap: float = 5.0, fp: str = "") -> None:
    sch.symbol(lib, ref, value, x, y, rot=rot, footprint=fp, name=f"{ref}:{value}")
    if rot in (0, 180):
        sch.wire(x - 3.8, y, x - gap, y, name=f"{ref}:w1")
        sch.wire(x + 3.8, y, x + gap, y, name=f"{ref}:w2")
        h_label(net1, x - gap, y, left=True)
        h_label(net2, x + gap, y)
    else:
        # Rotated symbols are drawn as vertical two-terminal parts.
        sch.wire(x, y - 3.8, x, y - gap, name=f"{ref}:w1")
        sch.wire(x, y + 3.8, x, y + gap, name=f"{ref}:w2")
        sch.label(net1, x, y - gap, 90, name=f"{net1}:{ref}:top")
        sch.label(net2, x, y + gap, 270, name=f"{net2}:{ref}:bot")


def place_box_pins(
    ref: str,
    lib: str,
    value: str,
    x: float,
    y: float,
    left_nets: list[str | None],
    right_nets: list[str | None],
    row: float,
    width: float,
    name: str | None = None,
) -> None:
    sch.symbol(lib, ref, value, x, y, name=name or ref)
    count = max(len(left_nets), len(right_nets), 1)
    top = -(count - 1) * row / 2
    for i, net in enumerate(left_nets):
        if not net:
            continue
        py = y + top + i * row
        px = x - width / 2 - 2.54
        sch.wire(px, py, px - 5.0, py, name=f"{ref}:L{i}:{net}")
        h_label(net, px - 5.0, py, left=True)
    for i, net in enumerate(right_nets):
        if not net:
            continue
        py = y + top + i * row
        px = x + width / 2 + 2.54
        sch.wire(px, py, px + 5.0, py, name=f"{ref}:R{i}:{net}")
        h_label(net, px + 5.0, py)


# Sheet frame and title.
sch.text("ESP32-C3 玩偶爬行控制板 - PNG 重绘 + 4 路舵机升压供电", 12, 10, size=4.2, name="main-title")
sch.text("所有同名网络标签在本页相连；舵机电源独立升压，逻辑仍由 PCA9685/I2C 控制。", 12, 16, size=1.7, name="main-note")


# Top-left: USB-C charge input.
block("充电 / USB-C 输入", 10, 22, 113, 108)
place_box_pins(
    "USB1",
    "Local:USB_C_16P",
    "TYPE-C 16PIN 2MD(073)",
    37,
    66,
    [
        "GND",
        "USB_VBUS",
        "CC2",
        None,
        "USB_DP",
        "USB_DN",
        "USB_DP",
        "USB_DN",
        "CC1",
        None,
        "USB_VBUS",
        "GND",
        "GND",
    ],
    [],
    row=2.25,
    width=17,
)
pass2("Local:R", "R1", "5.1k", 79, 48, "CC2", "GND", fp="Resistor_SMD:R_0603_1608Metric")
pass2("Local:R", "R3", "5.1k", 79, 77, "CC1", "GND", fp="Resistor_SMD:R_0603_1608Metric")
pass2("Local:TVS", "D1", "H5VL10B", 36, 96, "USB_VBUS", "GND")
pass2("Local:TVS", "D2", "H5VL10B", 61, 96, "USB_DP", "GND")
pass2("Local:TVS", "D3", "H5VL10B", 86, 96, "USB_DN", "GND")
sch.note("ESD/TVS 靠近 Type-C 口放置，CC 下拉 5.1k 表示 UFP 取电设备。", 17, 101, w=86, size=1.2, name="usb-note")


# Charger and battery management.
block("Type-C 充电 / 电池检测", 118, 22, 270, 108)
place_box_pins(
    "U1",
    "Local:TP4057",
    "TP4057-MS",
    177,
    54,
    ["CHRG_N", "CHG_PROG", "GND"],
    ["USB_VBUS", "CHG_STDBY", "VBAT"],
    row=2.54,
    width=18,
)
pass2("Local:R", "R5", "5.1k", 218, 60, "CHG_PROG", "GND")
sch.text("充电电流约 1000 / 5.1k = 196mA", 211, 47, size=1.25, name="charge-current")
pass2("Local:LED", "LED1", "KT-0603R", 143, 48, "VOUT", "CHRG_LED")
pass2("Local:R", "R4", "10k", 160, 48, "CHRG_LED", "CHRG_N")
place_box_pins("Q4", "Local:MOS_N", "SI1304BDL", 197, 36, ["CHRG_N", "GND"], ["ESP_BAT_CHRG"], row=2.54, width=13)
pass2("Local:R", "R2", "1M", 223, 36, "ESP_BAT_CHRG", "VDD_3V3")
place_box_pins("J1", "Local:CONN_2", "HC-1.25-2PWT BAT", 147, 79, ["VBAT", "GND"], [], row=2.54, width=9)
pass2("Local:D", "D6", "1N5819WS", 183, 86, "VBAT", "VSYS")
sch.text("禁止电池反接", 173, 96, size=1.2, name="battery-rev")
pass2("Local:R", "R7", "100k", 222, 82, "VSYS", "ESP_BAT_ADC")
pass2("Local:R", "R8", "100k", 246, 82, "ESP_BAT_ADC", "GND")
pass2("Local:C", "C10", "100nF", 246, 94, "ESP_BAT_ADC", "GND")


# Audio codec and microphone.
block("音频 / 麦克风", 275, 22, 514, 108)
place_box_pins(
    "U3",
    "Local:ES8311",
    "ES8311",
    357,
    62,
    ["I2S_MCK", "I2S_MCLK", "VDD_3V3", "VDD_3V3", "GND", "I2S_BCK", "I2S_WS", "I2S_DI", "I2S_DO", "GND"],
    [
        "SYS_I2C_SDA",
        "SYS_I2C_SCL",
        "MIC_BIAS_P",
        "MIC_BIAS_N",
        "VMIC",
        "VDD_3V3",
        "ADC_VREF",
        "DAC_VREF",
        "PA_IN-",
        "PA_IN+",
    ],
    row=2.54,
    width=30,
)
pass2("Local:C", "C9", "100nF", 303, 60, "VDD_3V3", "GND")
for ref, val, x, y, n1, n2 in [
    ("C1", "1uF", 432, 44, "VMIC", "GND"),
    ("C2", "100nF", 454, 44, "VMIC", "GND"),
    ("C3", "1uF", 432, 54, "MIC_BIAS_P", "GND"),
    ("C4", "1uF", 432, 64, "MIC_BIAS_N", "GND"),
    ("C5", "1uF", 432, 75, "ADC_VREF", "GND"),
    ("C6", "1uF", 454, 75, "DAC_VREF", "GND"),
    ("C7", "1uF", 432, 87, "PA_IN-", "GND"),
    ("C8", "1uF", 454, 87, "PA_IN+", "GND"),
    ("C11", "1uF", 391, 89, "VDD_3V3", "GND"),
]:
    pass2("Local:C", ref, val, x, y, n1, n2)
place_box_pins("MIC1", "Local:MIC", "ZTS6216", 482, 45, ["GND", "MIC_SIG"], ["VMIC", "GND"], row=2.54, width=15)
pass2("Local:C", "C_MIC", "1uF", 464, 55, "MIC_SIG", "MIC_BIAS_P")
sch.note("ES8311 I2C 地址 0x18；I2S 与 ESP32-C3 同名网络直连。", 286, 100, w=90, size=1.15, name="audio-note")


# Power path and LDO.
block("电源切换 / LDO", 10, 113, 250, 175)
pass2("Local:R", "R20", "100k", 54, 133, "USB_VBUS", "Q6_GATE")
place_box_pins("Q6", "Local:MOS_P", "AO3401A", 86, 137, ["Q6_GATE", "VBAT"], ["VOUT"], row=2.54, width=13)
pass2("Local:D", "D5", "1N5819WS", 86, 151, "USB_VBUS", "VOUT")
place_box_pins("U2", "Local:LDO", "RT9013-33GB", 191, 143, ["VSYS", "GND", "VSYS"], ["VDD_3V3", None], row=2.54, width=18)
pass2("Local:C", "C15", "1uF", 160, 153, "VSYS", "GND")
pass2("Local:C", "C14", "1uF", 222, 143, "VDD_3V3", "GND")
sch.note("USB 插入时由 USB_VBUS 经 D5 供 VOUT；电池经 PMOS 防倒灌。3.3V 只供逻辑/音频，不给舵机。", 19, 164, w=216, size=1.15, name="power-note")


# Audio amplifier and speaker.
block("音频功放 / 喇叭接口", 255, 113, 514, 175)
place_box_pins("U4", "Local:NS4150B", "NS4150B", 343, 143, ["PA_EN", "AMP_BYPASS", "PA_IN+", "PA_IN-"], ["SPK_P", "GND", "VSYS", "SPK_N"], row=2.54, width=20)
pass2("Local:R", "R9", "10k", 307, 129, "PA_EN", "GND")
pass2("Local:R", "R10", "100k", 300, 146, "PA_IN+", "AMP_INP")
pass2("Local:R", "R11", "100k", 300, 154, "PA_IN-", "AMP_INN")
pass2("Local:C", "C16", "100nF", 276, 146, "PA_IN+", "AMP_INP")
pass2("Local:C", "C17", "100nF", 276, 154, "PA_IN-", "AMP_INN")
pass2("Local:C", "C19", "1uF", 319, 160, "AMP_BYPASS", "GND")
pass2("Local:C", "C18", "1uF", 390, 158, "VSYS", "GND")
pass2("Local:C", "C20", "10uF", 414, 158, "VSYS", "GND")
pass2("Local:C", "C12", "1nF", 389, 128, "SPK_P", "SPK_N")
pass2("Local:C", "C13", "1nF", 413, 128, "SPK_P", "SPK_N")
place_box_pins("SPK1", "Local:CONN_2", "HC-1.25-2PWT SPK", 466, 142, ["SPK_P", "SPK_N"], [], row=2.54, width=9)


# Main controller.
block("ESP32-C3 主控", 10, 182, 210, 316)
place_box_pins(
    "U5",
    "Local:ESP32C3",
    "ESP32-C3",
    107,
    249,
    [
        "RF_IN",
        "VDD_3V3",
        "VDD_3V3",
        "XTAL32K_P",
        "XTAL32K_N",
        "ESP_RGBLED",
        "CHIP_EN",
        "ESP_BAT_ADC",
        "I2S_DO",
        "I2S_WS",
        "VDD_3V3",
        "I2S_BCK",
        "I2S_MCK",
        "SYS_I2C_SDA",
        "SYS_I2C_SCL",
        "ESP_BOOT",
    ],
    [
        "VDD_3V3",
        "XTAL_N",
        "XTAL_P",
        "USB_DN",
        "USB_DP",
        "ESP_BAT_CHRG",
        "PA_EN",
        "I2S_DI",
        "ESP_SPICS0",
        "ESP_SPID",
        "ESP_SPICLK",
        "ESP_SPIQ",
        "ESP_SPIHD",
        "ESP_SPIWP",
        "ESP_VDD_SPI",
        "GND",
    ],
    row=2.35,
    width=32,
)
pass2("Local:R", "R12", "10k", 38, 198, "VDD_3V3", "CHIP_EN")
pass2("Local:C", "C22", "100nF", 38, 209, "CHIP_EN", "GND")
pass2("Local:C", "C25", "1uF", 55, 218, "VDD_3V3", "GND")
pass2("Local:C", "C26", "100nF", 72, 218, "VDD_3V3", "GND")
pass2("Local:C", "C27", "10uF", 35, 244, "VDD_3V3", "GND")
pass2("Local:C", "C28", "100nF", 55, 244, "VDD_3V3", "GND")
pass2("Local:C", "C29", "100nF", 75, 244, "VDD_3V3", "GND")
pass2("Local:R", "R16", "0R", 57, 281, "RF_IN", "ANT1")
place_box_pins("ANT1", "Local:CONN_2", "RFANT3216120A5T", 27, 281, ["ANT1", "GND"], [], row=2.54, width=9)
pass2("Local:C", "C31", "NC", 57, 292, "ANT1", "GND")
pass2("Local:C", "C32", "NC", 78, 292, "RF_IN", "GND")
place_box_pins("X1", "Local:CONN_4", "40MHz", 97, 205, ["GND", "XTAL_N", "XTAL_P", "GND"], [], row=2.54, width=10)
pass2("Local:C", "C21", "10pF", 77, 201, "XTAL_N", "GND")
pass2("Local:C", "C23", "10pF", 77, 214, "XTAL_P", "GND")
pass2("Local:C", "C33", "100nF", 163, 289, "VDD_3V3", "GND")
pass2("Local:C", "C34", "100nF", 127, 304, "I2S_DO", "VDD_3V3")
pass2("Local:R", "R19", "10k", 110, 304, "I2S_BCK", "VDD_3V3")


# WS2812.
block("WS2812", 215, 182, 320, 232)
place_box_pins("RGB1", "Local:WS2812B", "XL-8087RGBC-WS2812B", 264, 207, ["ESP_RGBLED", "GND"], ["RGB_DOUT", "VSYS"], row=2.54, width=18)
pass2("Local:R", "R15", "510R", 238, 207, "ESP_RGBLED", "RGB1_DIN")
pass2("Local:C", "C24", "100nF", 291, 219, "VSYS", "GND")


# Flash.
block("NOR FLASH 16MB", 215, 237, 320, 316)
place_box_pins("U6", "Local:W25Q128", "W25Q128JVSIQ", 269, 282, ["ESP_SPICS0", "ESP_SPIQ", "ESP_SPIWP", "GND"], ["ESP_VDD_SPI", "ESP_SPIHD", "ESP_SPICLK", "ESP_SPID"], row=2.54, width=20)
pass2("Local:R", "R17", "100k", 238, 267, "ESP_SPICS0", "ESP_VDD_SPI")
pass2("Local:R", "R18", "100k", 302, 267, "ESP_VDD_SPI", "ESP_SPIHD")
pass2("Local:C", "C30", "1uF", 270, 258, "ESP_VDD_SPI", "GND")


# Switches and I2C.
block("电源开关", 325, 182, 382, 232)
pass2("Local:SW", "SW2", "MINI MSK12C02", 352, 207, "VOUT", "VSYS")

block("BOOT 按键", 387, 182, 462, 232)
pass2("Local:SW", "BOOT1", "TS24CA", 421, 207, "ESP_BOOT", "GND")
pass2("Local:TVS", "D4", "H5VL10B", 443, 194, "ESP_BOOT", "GND")

block("I2C 接口", 467, 182, 514, 232)
pass2("Local:R", "R13", "2.2k", 487, 197, "VDD_3V3", "SYS_I2C_SDA")
pass2("Local:R", "R14", "2.2k", 487, 207, "VDD_3V3", "SYS_I2C_SCL")
place_box_pins("J_I2C", "Local:CONN_4", "PZ254V-11-04P", 494, 219, ["GND", "VDD_3V3", "SYS_I2C_SCL", "SYS_I2C_SDA"], [], row=2.54, width=10)


# PCA9685 existing servo control.
block("舵机控制 / PWM 扩展", 325, 237, 514, 316)
place_box_pins(
    "U7",
    "Local:PCA9685",
    "PCA9685PW,118",
    405,
    276,
    [
        "GND",
        "GND",
        "GND",
        "GND",
        "GND",
        "GND",
        "SERVO1_PWM",
        "SERVO2_PWM",
        "SERVO3_PWM",
        "SERVO4_PWM",
        "PCA_LED4",
        "PCA_LED5",
        "PCA_LED6",
        "PCA_LED7",
        "GND",
    ],
    [
        "VDD_3V3",
        "SYS_I2C_SDA",
        "SYS_I2C_SCL",
        "PCA_EXTCLK",
        "GND",
        "PCA_OE",
        "PCA_LED15",
        "PCA_LED14",
        "PCA_LED13",
        "PCA_LED12",
        "PCA_LED11",
        "PCA_LED10",
        "V_SERVO_6V",
    ],
    row=2.35,
    width=34,
)
pass2("Local:C", "C35", "0.1uF", 466, 260, "VDD_3V3", "GND")
pass2("Local:CP", "E1", "10uF/10V", 486, 260, "VDD_3V3", "GND")
sch.note("A0-A5 接地，PCA9685 默认地址 0x40。VDD=3.3V 逻辑；V+ 接舵机 6V 供电母线。", 335, 306, w=160, size=1.15, name="pca-note")


# New boost and servo section.
block("新增：舵机升压供电", 10, 322, 255, 407)
pass2("Local:Fuse", "F1", "PTC 5A", 42, 348, "VBAT", "BOOST_VIN")
pass2("Local:C", "C36", "10uF/10V", 74, 361, "BOOST_VIN", "GND")
pass2("Local:CP", "E2", "470uF/10V", 98, 361, "BOOST_VIN", "GND")
place_box_pins("U8", "Local:BOOST", "3.0-4.2V -> 6V / >=5A", 141, 361, ["BOOST_VIN", "GND", "BOOST_EN"], ["V_SERVO_6V", "GND", "NC"], row=2.54, width=28)
pass2("Local:R", "R21", "100k", 113, 342, "VSYS", "BOOST_EN")
pass2("Local:R", "R30", "100k", 113, 374, "BOOST_EN", "GND")
pass2("Local:CP", "E3", "2200uF/10V", 188, 361, "V_SERVO_6V", "GND")
pass2("Local:C", "C37", "100nF", 212, 361, "V_SERVO_6V", "GND")
pass2("Local:TVS", "D7", "SMBJ6.8A", 236, 361, "V_SERVO_6V", "GND")
sch.note("舵机负载电流很大：升压模块建议连续 >=5A、峰值 >=8A，并按实际舵机堵转电流复核。输入从 VBAT/电池侧取电，EN 由 VSYS 控制，避免大电流经过 3.3V LDO 或小信号电源。", 20, 386, w=220, size=1.25, name="boost-note")

block("新增：4 路舵机接口", 260, 322, 514, 407)
servo_y = [341, 360, 379, 398]
for i, yv in enumerate(servo_y, start=1):
    sig = f"SERVO{i}_PWM"
    filt = f"SERVO{i}_SIG"
    pass2("Local:R", f"R{21+i}", "220R", 292, yv, sig, filt)
    pass2("Local:R", f"R{25+i}", "10k", 322, yv + 6, filt, "GND")
    place_box_pins(f"J_SERVO{i}", "Local:CONN_3", f"SERVO{i} 3P", 382, yv, ["GND", "V_SERVO_6V", filt], [], row=2.54, width=10)
    sch.text(f"S{i}", 403, yv + 1, size=1.2, name=f"servo{i}-tag")
pass2("Local:CP", "E4", "1000uF/10V", 457, 351, "V_SERVO_6V", "GND")
pass2("Local:C", "C38", "100nF", 480, 351, "V_SERVO_6V", "GND")
sch.note("每个舵机接口：1=GND, 2=+6V, 3=PWM。PCA9685 输出经 220R 串阻到舵机信号，10k 下拉防止上电抖动。", 275, 390, w=220, size=1.2, name="servo-note")


# Cross-reference labels for important nets.
sch.text("关键网络", 522, 24, size=2.7, name="nets-title")
sch.rect(520, 28, 584, 107, width=0.25, name="nets-box")
for idx, net in enumerate(["USB_VBUS", "VBAT", "VOUT", "VSYS", "VDD_3V3", "V_SERVO_6V", "GND", "SYS_I2C_SDA", "SYS_I2C_SCL", "SERVO1_PWM..4_PWM"]):
    sch.text(net, 525, 36 + idx * 6.5, size=1.35, name=f"net-list:{net}")


def write_project() -> None:
    pro = {
        "meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "schematic": {
            "annotate_start_num": 0,
            "drawing": {
                "default_line_thickness": 6.0,
                "default_text_size": 50.0,
                "field_names": [],
                "intersheets_ref_own_page": False,
                "intersheets_ref_prefix": "",
                "intersheets_ref_short": False,
                "intersheets_ref_show": False,
                "intersheets_ref_suffix": "",
                "junction_size_choice": 3,
                "label_size_ratio": 0.375,
            },
            "legacy_lib_dir": "",
            "legacy_lib_list": [],
        },
        "sheets": [["00000000-0000-0000-0000-000000000000", "Root"]],
        "text_variables": {},
    }
    (OUT / f"{PROJECT}.kicad_pro").write_text(json.dumps(pro, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_schematic() -> None:
    lines = []
    lines.append(f'(kicad_sch (version 20230121) (generator {q("codex")})')
    lines.append(f'  (uuid {q(uid("root-schematic"))})')
    lines.append('  (paper "A2")')
    lines.append("  (title_block")
    lines.append(f"    (title {q('ESP32-C3 Toy Crawler Controller - Redrawn From PNG')})")
    lines.append(f"    (date {q('2026-06-12')})")
    lines.append(f"    (rev {q('A')})")
    lines.append(f"    (company {q('xylei / Codex')})")
    lines.append(f"    (comment 1 {q('Adds four servo connectors and a high-current 6V boost rail')})")
    lines.append("  )")
    lines.append("  (lib_symbols")
    for lib in sch.lib_symbols.values():
        lines.append("    " + lib.replace("\n", "\n    "))
    lines.append("  )")
    for item in sch.items:
        lines.append("  " + item.replace("\n", "\n  "))
    lines.append('  (sheet_instances')
    lines.append(f'    (path "/" (page {q("1")}))')
    lines.append("  )")
    lines.append("  (symbol_instances")
    for inst in sch.instances:
        lines.append(
            f'    (path "/{inst["uuid"]}" (reference {q(inst["ref"])}) '
            f'(unit 1) (value {q(inst["value"])}) (footprint {q(inst["footprint"])}))'
        )
    lines.append("  )")
    lines.append(")")
    text = "\n".join(lines) + "\n"
    (OUT / f"{PROJECT}.kicad_sch").write_text(text, encoding="utf-8")


def write_readme() -> None:
    readme = f"""# {PROJECT}

这是根据 `/Users/xylei/Desktop/原理图.PNG` 重绘的 KiCad 原理图工程，并新增了 4 路舵机与舵机专用升压供电模块。

## 文件

- `{PROJECT}.kicad_pro`：KiCad 工程文件
- `{PROJECT}.kicad_sch`：单页原理图，内嵌本地符号，便于直接打开
- `generate_schematic.py`：生成脚本，后续可改参数后重新生成

## 新增设计要点

- PCA9685 的 LED0-LED3 分别接 `SERVO1_PWM` 到 `SERVO4_PWM`。
- 舵机电源为独立 `V_SERVO_6V`，由 `VBAT` 经过 `F1` 和升压模块 `U8` 生成。
- `U8` 的 EN 由 `VSYS` 控制，逻辑电源开启后才使能舵机升压。
- 舵机电源与系统必须共地，但不要从 `VDD_3V3` 给舵机供电。
- 建议升压模块连续电流不低于 5A，峰值不低于 8A；如果实际舵机堵转电流更高，需要继续增大裕量。

## 打开方式

用 KiCad 7/8 打开 `{PROJECT}.kicad_pro` 即可。若 KiCad 提示符号库路径问题，本图已内嵌符号，一般可以继续打开和编辑。
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")


def main() -> None:
    write_project()
    write_schematic()
    write_readme()


if __name__ == "__main__":
    main()
