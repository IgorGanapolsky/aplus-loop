"""Render the public launch infographic cards. Optional artwork dependency: Pillow.

Usage: python render.py [--font-dir /path/to/DejaVu/fonts]
This script is only for generating artwork; A+ Loop itself does not need Pillow.
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT = 1080, 1920
LEFT, RIGHT = 88, 930
BG, INK, MUTED, MINT, RULE = "#0b131b", "#f4f7f8", "#c6d4d7", "#9af2c4", "#29413e"


def render(font_dir, output_dir):
    def font(size, style="regular"):
        name = {"regular": "DejaVuSans.ttf", "bold": "DejaVuSans-Bold.ttf", "mono": "DejaVuSansMono.ttf"}[style]
        return ImageFont.truetype(str(font_dir / name), size)

    def text(draw, xy, value, size, fill=INK, style="regular"):
        selected_font = font(size, style)
        width = draw.textlength(value, font=selected_font)
        if xy[0] + width > RIGHT + 1:
            raise ValueError(f"Text exceeds safe width: {value!r}")
        draw.text(xy, value, font=selected_font, fill=fill, anchor="lt")

    def lines(draw, x, y, values, size, step, fill=INK, style="regular"):
        for offset, value in enumerate(values):
            text(draw, (x, y + offset * step), value, size, fill, style)

    def base(index):
        image = Image.new("RGB", (WIDTH, HEIGHT), BG)
        draw = ImageDraw.Draw(image)
        for y in range(HEIGHT):
            strength = max(0, 1 - y / 1150)
            color = (11 + round(7 * strength), 19 + round(20 * strength), 27 + round(15 * strength))
            draw.line((0, y, WIDTH, y), fill=color)
        draw.rounded_rectangle((LEFT, 126, LEFT + 76, 202), radius=20, fill=MINT)
        draw.text((LEFT + 11, 146), "A+", font=font(36, "bold"), fill="#091914", anchor="lt")
        text(draw, (LEFT + 100, 151), "A+ LOOP", 29, style="bold")
        text(draw, (RIGHT - 97, 154), "v0.3.0", 25, "#a4b8bd")
        draw.line((LEFT, 1480, RIGHT, 1480), fill=RULE, width=2)
        text(draw, (LEFT, 1517), "github.com/IgorGanapolsky/aplus-loop", 28, style="mono")
        footer = "ONE TASK · ONE CHECK" if index == 2 else "FREE · OPEN SOURCE · MIT"
        text(draw, (LEFT, 1582), footer, 23, "#91a8ad")
        text(draw, (RIGHT - 111, 1582), f"0{index} / 03", 24, "#91a8ad")
        return image, draw

    image, draw = base(1)
    text(draw, (LEFT, 306), "FROM CLAIM TO EVIDENCE", 27, MINT, "bold")
    lines(draw, LEFT, 389, ["AI said", "“done.”"], 102, 118, style="bold")
    text(draw, (LEFT, 625), "What ran?", 102, MINT, "bold")
    lines(draw, LEFT, 799, ["Keep the baseline, check", "and result together."], 43, 62, MUTED)
    draw.rounded_rectangle((LEFT, 1002, RIGHT, 1362), radius=32, fill="#12231f", outline=RULE, width=2)
    text(draw, (LEFT + 38, 1046), "ONE CYCLE · ONE RECORD", 26, MINT, "bold")
    for y, label, value in [(1120, "Baseline", "Before the change"), (1192, "Check", "Your real command"), (1264, "Result", "What you observed")]:
        text(draw, (LEFT + 38, y), label, 33, style="bold")
        text(draw, (LEFT + 245, y), value, 33, "#b4c7c8")
    image.save(output_dir / "01-what-ran.jpg", quality=92, subsampling=0, optimize=True)

    image, draw = base(2)
    text(draw, (LEFT, 306), "USE IT ON YOUR OWN TASK", 27, MINT, "bold")
    text(draw, (LEFT, 389), "A useful cycle", 88, style="bold")
    text(draw, (LEFT, 494), "starts small.", 88, MINT, "bold")
    steps = [
        (650, "01", "Capture the baseline.", ["Run your project’s check", "before changing anything."]),
        (865, "02", "Fix one bottleneck.", ["Make one change aimed", "at the outcome you chose."]),
        (1080, "03", "Run the check again.", ["Keep both receipts.", "Record what changed."]),
    ]
    for y, number, title, details in steps:
        draw.line((LEFT, y, RIGHT, y), fill=RULE, width=2)
        text(draw, (LEFT, y + 32), number, 33, MINT, "bold")
        text(draw, (LEFT + 88, y + 29), title, 43, style="bold")
        lines(draw, LEFT + 88, y + 96, details, 35, 50, MUTED)
    lines(draw, LEFT, 1347, ["Keep failed, blocked and", "unknown results too."], 33, 48, MUTED)
    image.save(output_dir / "02-one-cycle.jpg", quality=92, subsampling=0, optimize=True)

    image, draw = base(3)
    text(draw, (LEFT, 306), "START WITH THE FIRST-CYCLE GUIDE", 25, MINT, "bold")
    text(draw, (LEFT, 389), "Try one task.", 88, style="bold")
    lines(draw, LEFT, 494, ["Keep the", "evidence."], 88, 105, MINT, "bold")
    draw.rounded_rectangle((LEFT, 818, RIGHT, 1138), radius=32, fill="#12231f", outline=RULE, width=2)
    for offset, value in enumerate(["Markdown + Python", "Local check receipts", "Optional CI starter"]):
        y = 861 + offset * 90
        text(draw, (LEFT + 38, y), value, 40)
        if offset < 2:
            draw.line((LEFT + 38, y + 65, RIGHT - 38, y + 65), fill=RULE, width=2)
    draw.line((LEFT, 1220, LEFT, 1390), fill=MINT, width=5)
    lines(draw, LEFT + 33, 1220, ["The recorder captures a command’s", "run. You still judge whether the", "check supports the outcome."], 34, 53, MUTED)
    image.save(output_dir / "03-try-one-task.jpg", quality=92, subsampling=0, optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=Path("/usr/share/fonts/truetype/dejavu"))
    args = parser.parse_args()
    render(args.font_dir, Path(__file__).resolve().parent)
