"""INI configuration."""

from __future__ import annotations

import configparser
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Preset:
    name: str
    extruder: float
    heater_bed: float


@dataclass
class Config:
    # [display]
    port: str = "/dev/dwin"
    baud: int = 115200
    backend: str = "bridge"            # bridge | serial | pi | wifi
    display_id: str = ""               # [display] id, for Wi-Fi discovery
    brightness: int = 255
    dim_brightness: int = 24
    dim_timeout: float = 120.0         # seconds, 0 disables
    long_press_ms: int = 600
    invert_encoder: bool = False
    beep_on_click: bool = False
    beep_ms: int = 20
    custom_assets: bool = True         # False if the asset pack isn't flashed
    # backend = pi
    encoder_device: str = "auto"       # input device path/glob, or auto-detect
    button_device: str = "auto"
    beeper_pwm: str = ""               # e.g. /sys/class/pwm/pwmchip0 (empty = no beeper)
    beeper_hz: int = 2700
    # [moonraker]
    url: str = "ws://localhost:7125/websocket"
    api_key: str | None = None
    # [ui]
    max_extruder_temp: float = 300.0
    max_bed_temp: float = 120.0
    min_extrude_temp: float = 170.0
    xy_feedrate: float = 3000.0        # mm/min
    z_feedrate: float = 600.0
    extrude_feedrate: float = 300.0
    babystep: float = 0.01
    dashboard_rows: int = 8            # sensor rows on the home screen; more scroll
    recent_prints: int = 10            # files under Print > Recent prints; 0 hides it
    message_seconds: float = 5.0       # M117 pop-ups; 0 turns them off
    load_macro: str = "LOAD_FILAMENT"  # Extrude > Load, when the macro exists
    unload_macro: str = "UNLOAD_FILAMENT"
    confirm_estop: bool = True
    confirm_macros: bool = True
    show_hidden_macros: bool = False
    presets: list[Preset] = field(default_factory=lambda: [
        Preset("PLA", 200, 60), Preset("PETG", 235, 80), Preset("ABS", 250, 100),
    ])


def load(path: str | Path | None) -> Config:
    cfg = Config()
    if path is None:
        return cfg
    parser = configparser.ConfigParser(inline_comment_prefixes=("#", ";"))
    if not parser.read(path):
        raise FileNotFoundError(path)

    def section(name: str, fields: dict[str, type]) -> None:
        if not parser.has_section(name):
            return
        sec = parser[name]
        for key, typ in fields.items():
            if key not in sec:
                continue
            if typ is bool:
                value = sec.getboolean(key)
            elif typ is int:
                value = sec.getint(key)
            elif typ is float:
                value = sec.getfloat(key)
            else:
                value = sec.get(key)
            setattr(cfg, key, value)

    section("display", {
        "port": str, "baud": int, "backend": str, "brightness": int,
        "dim_brightness": int, "dim_timeout": float, "long_press_ms": int,
        "invert_encoder": bool, "beep_on_click": bool, "beep_ms": int,
        "custom_assets": bool, "encoder_device": str, "button_device": str,
        "beeper_pwm": str, "beeper_hz": int,
    })
    section("moonraker", {"url": str, "api_key": str})
    section("ui", {
        "max_extruder_temp": float, "max_bed_temp": float, "min_extrude_temp": float,
        "xy_feedrate": float, "z_feedrate": float, "extrude_feedrate": float,
        "babystep": float, "confirm_estop": bool, "confirm_macros": bool,
        "show_hidden_macros": bool, "dashboard_rows": int, "recent_prints": int,
        "message_seconds": float, "load_macro": str, "unload_macro": str,
    })

    presets = [
        Preset(name.split(None, 1)[1],
               parser[name].getfloat("extruder", 0.0),
               parser[name].getfloat("heater_bed", 0.0))
        for name in parser.sections() if name.startswith("preset ")
    ]
    if presets:
        cfg.presets = presets
    cfg.display_id = parser.get("display", "id", fallback="")
    if cfg.backend not in ("bridge", "serial", "pi", "wifi"):
        raise ValueError(f"unknown display backend {cfg.backend!r}")
    if cfg.backend == "wifi" and not cfg.display_id:
        raise ValueError("[display] id is required for the wifi backend")
    if cfg.backend == "pi" and not parser.has_option("display", "port"):
        cfg.port = "/dev/serial0"
    return cfg
