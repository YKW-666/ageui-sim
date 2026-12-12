import argparse
import json
import re
import subprocess
from dataclasses import asdict
from pathlib import Path

from model import Profile, diagnose, patch, summarize
from report import render

ROOT = Path(__file__).resolve().parent


def source(path):
    # Only inline sibling stylesheets. Never navigate Edge to a file or website.
    def inline(match):
        css = path.with_name(match[1]).resolve()
        if css.parent != path.parent or not css.is_file():
            raise ValueError("Missing or non-local CSS")
        return "<style>" + css.read_text(encoding="utf-8") + "</style>"

    path = Path(path).resolve()
    if path.suffix.lower() not in (".html", ".htm") or not path.is_relative_to(ROOT):
        raise ValueError("Use a local HTML sample inside the project")
    html = path.read_text(encoding="utf-8-sig")
    if re.search(r"<meta\b[^>]*refresh", html, re.I):
        raise ValueError("Redirects disabled")
    return re.sub(r"""<link\s+rel=["']stylesheet["']\s+href=["']([\w.-]+\.css)["']\s*/?>""",
                  inline, html, flags=re.I)


def audit(path, out, p=Profile()):
    out = Path(out).resolve()
    if not out.is_relative_to(ROOT):
        raise ValueError("Choose a new output directory inside the project")
    if out.exists():
        raise FileExistsError(out)
    html = source(path)
    with subprocess.Popen(["node", str(ROOT/"browser.cjs")], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, encoding="utf-8") as proc:
        def exchange(value):
            print(json.dumps(value, allow_nan=False), file=proc.stdin, flush=True)
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("Edge did not return a result")
            return json.loads(line)

        data = exchange(html)
        controls = data["controls"]
        points = diagnose(controls, p)
        hits = exchange(points)
        proc.stdin.close()
        if proc.wait(timeout=30) or not controls:
            raise ValueError("Browser failed or no visible controls")
    image = data.pop("image")
    data.update(page=Path(path).name, profile=asdict(p), width=1000,
                summary=summarize(controls, hits, p))
    files = {"metrics.json": json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False),
             "accessibility_patch.css": patch(controls),
             "report.html": render(data, image, points, hits)}
    out.mkdir(parents=True, exist_ok=False)
    for name, body in files.items():
        with (out/name).open("x", encoding="utf-8", newline="\n") as f:
            f.write(body)
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("page", type=Path)
    cli.add_argument("out", type=Path)
    for key, val in asdict(Profile()).items():
        cli.add_argument("--"+key.replace("_", "-"), default=val,
                         type=int if key in ("seed", "trials") else float)
    args = vars(cli.parse_args())
    page, out = args.pop("page"), args.pop("out")
    print(audit(page, out, Profile(**args))["summary"])
