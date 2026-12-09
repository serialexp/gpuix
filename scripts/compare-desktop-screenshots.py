"""Compare the named screenshot steps from the installed desktop app suite."""

import argparse
import json
import os
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

PLATFORMS = ("macos", "linux", "windows")
THUMBNAIL_WIDTH = 320
MAX_ASPECT_DRIFT = 0.06
MAX_MEAN_DELTA = 8
PIXEL_DELTA = 24
MAX_CHANGED_FRACTION = 0.10


def read_checkpoints(directory):
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    if report["status"] != "passed":
        raise ValueError(f"{directory}: the scenario suite did not pass")
    checkpoints = {}
    for case in report["tests"]:
        for step in case["steps"]:
            if step["step"]["action"] != "screenshot":
                continue
            key = (case["name"], step["step"]["name"])
            if key in checkpoints or step["status"] != "passed" or not step["screenshot"]:
                raise ValueError(f"{directory}: invalid screenshot checkpoint {key}")
            with Image.open(directory / case["directory"] / step["screenshot"]) as png:
                rgba = png.convert("RGBA")
                image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
                checkpoints[key] = image.convert("RGB")
    if not checkpoints:
        raise ValueError(f"{directory}: no screenshot checkpoints")
    return checkpoints


def compare(artifacts, output):
    captures = {
        platform: read_checkpoints(artifacts / f"desktop-ui-{platform}")
        for platform in PLATFORMS
    }
    reference = captures[PLATFORMS[0]]
    if any(shots.keys() != reference.keys() for shots in captures.values()):
        raise ValueError("platform reports have different screenshot checkpoints")

    lines = [
        "## Installed desktop app screenshots",
        "",
        "| Checkpoint | Platforms | Aspect drift | Mean RGB delta | Changed pixels | Result |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]
    passed = True
    for index, key in enumerate(reference, start=1):
        shots = {platform: captures[platform][key] for platform in PLATFORMS}
        aspects = {platform: shot.width / shot.height for platform, shot in shots.items()}
        size = (THUMBNAIL_WIDTH, round(THUMBNAIL_WIDTH / aspects[PLATFORMS[0]]))
        thumbnails = {
            platform: shot.resize(size, Image.Resampling.LANCZOS)
            for platform, shot in shots.items()
        }
        sheet = Image.new("RGB", (size[0] * len(PLATFORMS), size[1] + 22), "white")
        labels = ImageDraw.Draw(sheet)
        for column, (platform, thumb) in enumerate(thumbnails.items()):
            left = column * size[0]
            shot = shots[platform]
            labels.text((left + 5, 4), f"{platform}  {shot.width} x {shot.height}", fill="black")
            sheet.paste(thumb, (left, 22))
        sheet.save(output / f"checkpoint-{index:02}.png")

        # Suppress pixel-density and antialiasing differences before measuring.
        normalized = {
            platform: thumb.filter(ImageFilter.GaussianBlur(1))
            for platform, thumb in thumbnails.items()
        }
        blank = {
            platform for platform, image in normalized.items()
            if max(ImageStat.Stat(image).stddev) < 3
        }
        for left, right in combinations(PLATFORMS, 2):
            first, second = normalized[left], normalized[right]
            drift = max(aspects[left], aspects[right]) / min(aspects[left], aspects[right]) - 1
            diff = ImageChops.difference(first, second)
            mean_delta = sum(ImageStat.Stat(diff).mean) / 3
            red, green, blue = diff.split()
            max_delta = ImageChops.lighter(ImageChops.lighter(red, green), blue)
            changed = sum(max_delta.histogram()[PIXEL_DELTA + 1:]) / (size[0] * size[1])
            if left in blank or right in blank:
                result = "blank frame"
            elif (drift > MAX_ASPECT_DRIFT or mean_delta > MAX_MEAN_DELTA
                  or changed > MAX_CHANGED_FRACTION):
                result = "outside tolerance"
            else:
                result = "pass"
            passed &= result == "pass"
            lines.append(
                f"| {key[1]} | {left} / {right} | {drift:.1%} | {mean_delta:.2f} | "
                f"{changed:.1%} | {result} |"
            )
    return passed, "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        passed, report = compare(args.artifacts, args.output)
    except (KeyError, OSError, ValueError) as error:
        passed, report = False, f"Screenshot comparison failed: {error}\n"
    (args.output / "comparison.md").write_text(report, encoding="utf-8")
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as file:
            file.write(report)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
