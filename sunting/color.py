"""Sony S-Log2, S-Log3 and HLG footage to a normal Rec.709 picture, from the published formulas.

Each transform is written once as a 3D LUT (.cube) and applied by ffmpeg:
camera code values -> scene-linear light -> camera colour space to Rec.709 -> a soft shoulder
for the highlights -> the Rec.709 camera curve. 18 % grey lands on Rec.709 18 % grey.

Sources: Sony "Technical Summary for S-Gamut3.Cine/S-Log3 and S-Gamut3/S-Log3", Sony's S-Log2
white paper, ITU-R BT.2100 (HLG) and BT.2408 (HLG reference white at 75 % signal).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import core

VERSION = 1
SIZE = 33
D65 = (0.3127, 0.3290)
PRIMARIES = {
    "rec709": [(0.640, 0.330), (0.300, 0.600), (0.150, 0.060)],
    "bt2020": [(0.708, 0.292), (0.170, 0.797), (0.131, 0.046)],
    "s-gamut": [(0.730, 0.280), (0.140, 0.855), (0.100, -0.050)],  # S-Gamut and S-Gamut3 share primaries
    "s-gamut3.cine": [(0.766, 0.275), (0.225, 0.800), (0.089, -0.087)],
}
DEFAULT_GAMUT = {"slog2": "s-gamut", "slog3": "s-gamut3.cine", "hlg": "bt2020", "applelog": "bt2020"}
HLG_REFERENCE_WHITE = 0.2649626  # scene light at 75 % HLG signal: a 100 % white card (BT.2408)
KNEE = 0.5  # display-linear level where the highlight shoulder starts


def rgb_to_xyz(primaries: list[tuple[float, float]], white: tuple[float, float] = D65) -> np.ndarray:
    columns = np.array([[x / y, 1.0, (1 - x - y) / y] for x, y in primaries]).T
    white_xyz = np.array([white[0] / white[1], 1.0, (1 - white[0] - white[1]) / white[1]])
    return columns * np.linalg.solve(columns, white_xyz)


def to_rec709(gamut: str) -> np.ndarray:
    """3x3 matrix from a camera colour space to Rec.709, both in linear light."""
    return np.linalg.inv(rgb_to_xyz(PRIMARIES["rec709"])) @ rgb_to_xyz(PRIMARIES[gamut])


def slog3_to_linear(code: np.ndarray) -> np.ndarray:
    """code = 10-bit code value / 1023. Returns reflectance (0.18 = grey card)."""
    code = np.asarray(code, dtype=float) * 1023.0
    high = 10.0 ** ((code - 420.0) / 261.5) * 0.19 - 0.01
    low = (code - 95.0) * 0.01125 / (171.2102946929 - 95.0)
    return np.where(code >= 171.2102946929, high, low)


def slog2_to_linear(code: np.ndarray) -> np.ndarray:
    legal = (np.asarray(code, dtype=float) * 1023.0 - 64.0) / 876.0
    high = 10.0 ** ((legal - 0.646596) / 0.432699) - 0.037584
    low = (legal - 0.030001222851889303) / 5.0
    return 219.0 / 155.0 * 0.9 * np.where(legal >= 0.030001222851889303, high, low)


def hlg_to_linear(code: np.ndarray) -> np.ndarray:
    """HLG signal on video levels (code 64 = 0, 940 = 1) to reflectance (1.0 = white card)."""
    signal = np.clip((np.asarray(code, dtype=float) * 1023.0 - 64.0) / 876.0, 0.0, None)
    a, b, c = 0.17883277, 0.28466892, 0.55991073
    scene = np.where(signal <= 0.5, signal**2 / 3.0, (np.exp((signal - c) / a) + b) / 12.0)
    return scene / HLG_REFERENCE_WHITE


def applelog_to_linear(code: np.ndarray) -> np.ndarray:
    """Apple Log (iPhone 15 Pro, ProRes) on video levels to reflectance (0.18 = middle grey).

    The curve and its constants are from Apple's "Apple Log Profile White Paper" (September 2023).
    """
    signal = np.clip((np.asarray(code, dtype=float) * 1023.0 - 64.0) / 876.0, 0.0, None)
    r0, rt, c, beta, gamma, delta = -0.05641088, 0.01, 47.28711236, 0.00964052, 0.08550479, 0.69336945
    knee = c * (rt - r0) ** 2
    light = np.where(signal >= knee, 2.0 ** ((signal - delta) / gamma) - beta, np.sqrt(signal / c) + r0)
    return np.clip(light, 0.0, None)


DECODE = {"slog2": slog2_to_linear, "slog3": slog3_to_linear, "hlg": hlg_to_linear, "applelog": applelog_to_linear}


def shoulder(light: np.ndarray) -> np.ndarray:
    """Leave everything up to the knee alone, then bend the highlights so they end at 1 without clipping."""
    light = np.clip(light, 0.0, None)
    return np.where(light <= KNEE, light, KNEE + (1 - KNEE) * (1 - np.exp(-(light - KNEE) / (1 - KNEE))))


def rec709_encode(light: np.ndarray) -> np.ndarray:
    light = np.clip(light, 0.0, 1.0)
    return np.where(light < 0.018, 4.5 * light, 1.099 * light**0.45 - 0.099)


def gamut_for(transform: str, primaries: str = "") -> str:
    """The camera colour space: what the clip's metadata says, else the picture profile's usual one."""
    text = (primaries or "").lower().replace(" ", "")
    if "cine" in text:
        return "s-gamut3.cine"
    if "s-gamut" in text or "sgamut" in text:
        return "s-gamut"
    if "2020" in text:
        return "bt2020"
    if "709" in text:
        return "rec709"
    return DEFAULT_GAMUT[transform]


def convert(pixels: np.ndarray, transform: str, gamut: str) -> np.ndarray:
    """pixels: R'G'B' as ffmpeg hands them over when the file's levels are read as full range (code / 255).

    Reading as full range keeps the levels above 100 % that S-Log2 and HLG use. The camera wrote
    chroma for video range, which that reading makes 224/219 too strong; it is undone here first.
    """
    luma = pixels @ np.array([0.2126, 0.7152, 0.0722])
    code = luma[..., None] + (pixels - luma[..., None]) * (219.0 / 224.0)
    light = DECODE[transform](code) @ to_rec709(gamut).T
    video = rec709_encode(shoulder(light))
    luma = video @ np.array([0.2126, 0.7152, 0.0722])
    video = luma[..., None] + (video - luma[..., None]) * (224.0 / 219.0)  # chroma back on video range
    return (video * 219.0 + 16.0) / 255.0  # video levels, written out as if full range


def cube(transform: str, gamut: str, size: int = SIZE) -> str:
    axis = np.linspace(0.0, 1.0, size)
    blue, green, red = np.meshgrid(axis, axis, axis, indexing="ij")  # .cube: red changes fastest
    table = convert(np.stack([red, green, blue], axis=-1).reshape(-1, 3), transform, gamut)
    rows = [f'TITLE "Sunting {transform} {gamut} to Rec.709 v{VERSION}"', f"LUT_3D_SIZE {size}"]
    rows += [f"{r:.6f} {g:.6f} {b:.6f}" for r, g, b in np.clip(table, 0.0, 1.0)]
    return "\n".join(rows) + "\n"


def lut_file(transform: str, primaries: str = "") -> Path | None:
    """The .cube for this transform, written on first use. None for footage that needs no transform."""
    if transform not in DECODE:
        return None
    gamut = gamut_for(transform, primaries)
    target = core.data_root() / "luts" / f"{transform}-{gamut}-v{VERSION}.cube"
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(cube(transform, gamut), encoding="ascii")
    return target


def grey_table(transform: str) -> np.ndarray | None:
    """256 brightness levels of a decoded log frame mapped to normal levels, for scoring exposure."""
    if transform not in DECODE:
        return None
    code = (np.arange(256) / 255.0 * 219.0 + 16.0) / 255.0
    return np.round(rec709_encode(shoulder(DECODE[transform](code))) * 255.0).astype(np.uint8)


def filters(transform: str, primaries: str = "") -> list[str]:
    """ffmpeg filters that turn a log or HLG clip into Rec.709. Empty for normal footage."""
    lut = lut_file(transform, primaries)
    if lut is None:
        return []
    path = "'" + str(lut).replace("\\", "/").replace(":", "\\:") + "'"
    return [
        "setparams=range=pc",
        "format=gbrp",
        f"lut3d=file={path}:interp=tetrahedral",
        "scale=out_color_matrix=bt709:out_range=pc",
        "format=yuv420p",
        "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709",
    ]
