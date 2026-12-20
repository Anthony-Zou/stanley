"""Build a standalone, file-only copy of the English teach-back exercise."""
import argparse
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "avatar" / "teachback.html"
APP = "!['http://localhost:7788','http://127.0.0.1:7788'].includes(location.origin)"
LOCAL = "location.protocol !== 'file:' || location.hostname !== ''"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New HTML file outside the app")
    args = parser.parse_args()
    html = SOURCE.read_text(encoding="utf-8")
    if html.count(f"if ({APP} || window.top!==window) {{") != 1:
        parser.error("Review the updated app origin check before exporting.")
    if args.output.suffix.lower() != ".html" or SOURCE.parent in args.output.resolve().parents:
        parser.error("Choose an HTML file outside the avatar directory.")
    html = html.replace(APP, LOCAL).replace(
        "Open this exercise in Stanley on your computer.",
        "Download this file and open it directly in your desktop browser.")
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        output.write(html)


if __name__ == "__main__":
    main()
