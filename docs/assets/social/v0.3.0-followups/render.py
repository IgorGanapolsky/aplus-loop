"""Render two evidence-based A+ Loop carousel lessons.

Optional artwork dependency: Pillow. A+ Loop itself does not require it.
Usage: python render.py [--font-dir /path/to/DejaVu/fonts]
"""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


LEFT, RIGHT = 88, 930
INK, MUTED, MINT, RULE, AMBER = "#f4f7f8", "#c6d4d7", "#9af2c4", "#29413e", "#ffb4a2"


def render(font_dir, output_dir):
    observations = json.loads((output_dir / "observations.json").read_text())
    before, after = observations["strict_regression"]
    failure = observations["intentional_failure"]["receipt_excerpt"]
    if before["checker_exits"] != {"summary": 1, "strict_diff": 0}:
        raise ValueError("Unexpected pre-fix result; revise the artwork before publishing")
    if after["checker_exits"] != {"summary": 1, "strict_diff": 1}:
        raise ValueError("Unexpected fixed result; revise the artwork before publishing")
    if failure != {"state": "completed", "command_returncode": 1, "recorder_exit_code": 1}:
        raise ValueError("Unexpected deliberate-failure receipt")

    def font(size, style="regular"):
        name = {"regular": "DejaVuSans.ttf", "bold": "DejaVuSans-Bold.ttf", "mono": "DejaVuSansMono.ttf"}[style]
        return ImageFont.truetype(str(font_dir / name), size)

    def text(draw, x, y, value, size, fill=INK, style="regular"):
        selected = font(size, style)
        if x + draw.textlength(value, font=selected) > RIGHT + 1:
            raise ValueError("Text exceeds safe width: " + value)
        draw.text((x, y), value, font=selected, fill=fill, anchor="lt")

    def lines(draw, x, y, values, size, step, fill=INK, style="regular"):
        for offset, value in enumerate(values):
            text(draw, x, y + offset * step, value, size, fill, style)

    def base(index, footer):
        image = Image.new("RGB", (1080, 1920), "#0b131b")
        draw = ImageDraw.Draw(image)
        for y in range(1920):
            strength = max(0, 1 - y / 1150)
            draw.line((0, y, 1080, y), fill=(11 + round(7 * strength), 19 + round(20 * strength), 27 + round(15 * strength)))
        draw.rounded_rectangle((LEFT, 126, LEFT + 76, 202), radius=20, fill=MINT)
        draw.text((LEFT + 11, 146), "A+", font=font(36, "bold"), fill="#091914", anchor="lt")
        text(draw, LEFT + 100, 151, "A+ LOOP", 29, style="bold")
        text(draw, RIGHT - 97, 154, "v0.3.0", 25, "#a4b8bd")
        draw.line((LEFT, 1480, RIGHT, 1480), fill=RULE, width=2)
        text(draw, LEFT, 1517, "github.com/IgorGanapolsky/aplus-loop", 28, style="mono")
        text(draw, LEFT, 1582, footer, 22, "#91a8ad")
        text(draw, RIGHT - 111, 1582, f"0{index} / 03", 24, "#91a8ad")
        return image, draw

    def panel(draw, top, bottom):
        draw.rounded_rectangle((LEFT, top, RIGHT, bottom), radius=32, fill="#12231f", outline=RULE, width=2)

    def save(image, name):
        image.save(output_dir / name, quality=92, subsampling=0, optimize=True)

    image, draw = base(1, "LOCAL DEMO · SYNTHETIC INPUT")
    text(draw, LEFT, 306, "REPRODUCE BEFORE YOU CLAIM", 27, MINT, "bold")
    lines(draw, LEFT, 389, ["One fixture.", "Two modes."], 92, 110, style="bold")
    text(draw, LEFT, 609, "A hidden bug.", 92, MINT, "bold")
    lines(draw, LEFT, 798, ["The old checker accepted", "invalid input in one mode."], 41, 61, MUTED)
    panel(draw, 1010, 1370)
    text(draw, LEFT + 38, 1054, "PUBLIC ENGINEERING CASE", 27, MINT, "bold")
    lines(draw, LEFT + 38, 1130, ["A real checker bug.", "A synthetic invalid fixture.", "A runnable local reproduction."], 35, 66, MUTED)
    save(image, "strict-01-hidden-bug.jpg")

    image, draw = base(2, "LOCAL DEMO · SYNTHETIC INPUT")
    text(draw, LEFT, 306, "OBSERVED ON THE SAME FIXTURE", 26, MINT, "bold")
    text(draw, LEFT, 389, "Compare the", 92, style="bold")
    text(draw, LEFT, 499, "actual exits.", 92, MINT, "bold")
    panel(draw, 730, 1170)
    text(draw, LEFT + 38, 777, "MODE", 25, MUTED, "bold")
    text(draw, 485, 777, "PRE-FIX", 25, MUTED, "bold")
    text(draw, 735, 777, "v0.3.0", 25, MUTED, "bold")
    draw.line((LEFT + 38, 832, RIGHT - 38, 832), fill=RULE, width=2)
    for y, label, key in [(880, "Summary", "summary"), (1030, "Strict diff", "strict_diff")]:
        text(draw, LEFT + 38, y + 15, label, 36)
        old = before["checker_exits"][key]
        text(draw, 530, y, str(old), 78, AMBER if old == 0 else MINT, "bold")
        text(draw, 775, y, str(after["checker_exits"][key]), 78, MINT, "bold")
    text(draw, LEFT, 1225, "1 = rejected · 0 = accepted", 36, MINT)
    lines(draw, LEFT, 1310, ["The fixture is invalid.", "Both modes should reject it."], 34, 51, MUTED)
    save(image, "strict-02-observed-exits.jpg")

    image, draw = base(3, "LOCAL DEMO · SYNTHETIC INPUT")
    text(draw, LEFT, 306, "THE RELEASE INCLUDES BOTH VERSIONS", 25, MINT, "bold")
    text(draw, LEFT, 389, "Run the", 92, style="bold")
    text(draw, LEFT, 499, "regression.", 92, MINT, "bold")
    text(draw, LEFT, 680, "From a v0.3.0 checkout:", 39, MUTED)
    panel(draw, 786, 1050)
    lines(draw, LEFT + 38, 850, ["python3 \\", "example/strict-fix/reproduce.py"], 37, 75, INK, "mono")
    lines(draw, LEFT, 1138, ["The reproduction passes when it", "observes the expected behavior."], 35, 54, MUTED)
    lines(draw, LEFT, 1300, ["This checks local CLI behavior.", "It does not establish adoption."], 33, 51, MUTED)
    save(image, "strict-03-reproduce.jpg")

    image, draw = base(1, "DELIBERATE FAILURE DEMO")
    text(draw, LEFT, 306, "A RECEIPT CAN PRESERVE A FAILURE", 25, MINT, "bold")
    text(draw, LEFT, 389, "Keep the", 92, style="bold")
    text(draw, LEFT, 499, "failed check.", 92, MINT, "bold")
    lines(draw, LEFT, 718, ["An unsuccessful command can", "still leave a useful receipt."], 40, 60, MUTED)
    panel(draw, 962, 1328)
    text(draw, LEFT + 38, 1006, "OBSERVED IN A LOCAL DEMO", 26, MINT, "bold")
    text(draw, LEFT + 38, 1095, "Command exit: 1", 47, AMBER, "bold")
    text(draw, LEFT + 38, 1200, "Receipt saved", 47, MINT, "bold")
    save(image, "receipt-01-keep-failure.jpg")

    image, draw = base(2, "DELIBERATE FAILURE DEMO")
    text(draw, LEFT, 306, "SELECTED FIELDS FROM THE ACTUAL RUN", 24, MINT, "bold")
    text(draw, LEFT, 389, "Read the", 92, style="bold")
    text(draw, LEFT, 499, "actual result.", 92, MINT, "bold")
    panel(draw, 754, 1160)
    payload = json.dumps(failure, indent=2).splitlines()
    lines(draw, LEFT + 38, 808, payload, 34, 62, INK, "mono")
    lines(draw, LEFT, 1235, ["“completed” describes recording.", "The command itself exited 1."], 35, 56, MUTED)
    save(image, "receipt-02-read-result.jpg")

    image, draw = base(3, "DELIBERATE FAILURE DEMO")
    text(draw, LEFT, 306, "USE THE OBSERVATION TO DECIDE", 26, MINT, "bold")
    text(draw, LEFT, 389, "Record what", 92, style="bold")
    text(draw, LEFT, 499, "happened.", 92, MINT, "bold")
    for y, number, title, detail in [
        (720, "01", "Keep the receipt.", "Preserve the command and output."),
        (910, "02", "Choose a verdict.", "failed · blocked · unknown"),
        (1100, "03", "Name the next step.", "Use a meaningful acceptance check."),
    ]:
        draw.line((LEFT, y, RIGHT, y), fill=RULE, width=2)
        text(draw, LEFT, y + 32, number, 33, MINT, "bold")
        text(draw, LEFT + 88, y + 29, title, 42, style="bold")
        text(draw, LEFT + 88, y + 101, detail, 33, MUTED)
    lines(draw, LEFT, 1332, ["An exit code does not prove", "a business outcome."], 33, 49, MUTED)
    save(image, "receipt-03-record-truth.jpg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=Path("/usr/share/fonts/truetype/dejavu"))
    args = parser.parse_args()
    render(args.font_dir, Path(__file__).resolve().parent)
