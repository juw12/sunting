"""Put the Sunting icon into a Capacitor Android project. Run: python scripts/android_icons.py <android folder>"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
GROUND = (15, 14, 13, 255)
SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def main(android: Path) -> None:
    res = android / "app" / "src" / "main" / "res"
    source = Image.open(ROOT / "phone" / "icon-512.png").convert("RGBA")
    for density, size in SIZES.items():
        folder = res / f"mipmap-{density}"
        folder.mkdir(parents=True, exist_ok=True)
        plain = source.resize((size, size), Image.LANCZOS)
        plain.save(folder / "ic_launcher.png")
        plain.save(folder / "ic_launcher_round.png")
        # adaptive icon: the picture sits in the middle 60 %, the rest is ground the launcher may crop
        layer = round(size * 108 / 48)
        canvas = Image.new("RGBA", (layer, layer), GROUND)
        inner = round(layer * 0.6)
        canvas.paste(source.resize((inner, inner), Image.LANCZOS), ((layer - inner) // 2, (layer - inner) // 2))
        canvas.save(folder / "ic_launcher_foreground.png")
    colour = res / "values" / "ic_launcher_background.xml"
    colour.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#0F0E0D</color>\n</resources>\n',
        encoding="utf-8",
    )
    print(f"icons written under {res}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
