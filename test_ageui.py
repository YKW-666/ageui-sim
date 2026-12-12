import ast
import json
import math
import re
from fractions import Fraction
from tempfile import TemporaryDirectory

import numpy as np
import pytest

from ageui import ROOT, audit, source
from model import Profile, contrast, endpoints, gap


def check(condition, message="Check failed"):
    if not condition:
        pytest.fail(message)


@pytest.fixture
def work():
    with TemporaryDirectory(dir=ROOT) as d:
        yield ROOT / d


def test_noise():
    def run(**kwargs):
        return endpoints(Profile(**kwargs), 3, [0, 0, 26, 24], 0.5)
    np.testing.assert_array_equal(run(), run())
    check(not np.array_equal(run(), run(seed=1)))
    check(not np.array_equal(run(), run(hz_max=10)))
    check(run().std() > run(contrast_weight=0, size_weight=0).std())
    np.testing.assert_allclose(run(noise=0, amplitude=0), np.tile([14, 13], (200, 1)))
    with pytest.raises(ValueError):
        Profile(hz_min=9)


def test_wcag():
    white = [255]*3
    check(contrast(white, [0]*3) == 21)
    check(contrast(white, white) == 1)
    check(contrast([119]*3, white) == pytest.approx(4.478089, abs=1e-6))
    check(contrast(white, [118]*3) > 4.5)


def test_geometry():
    check(gap([0, 0, 4, 4], [7, 8, 1, 1]) == 5)
    check(gap([0, 0, 4, 4], [2, 3, 4, 4]) == 0)


@pytest.mark.parametrize("names", [
    pytest.param((), id="empty"),
    pytest.param(("notes.txt",), id="unrelated-file"),
    pytest.param(("report.html",), id="report-only"),
    pytest.param(("report.html", "metrics.json", "accessibility_patch.css"), id="full-set"),
])
def test_protection(work, monkeypatch, names):
    original = {name: name.encode() for name in names}
    for name, body in original.items():
        (work/name).write_bytes(body)

    def unexpected_read(path):
        pytest.fail("Existing output must be rejected before reading the source")

    monkeypatch.setattr("ageui.source", unexpected_read)
    with pytest.raises(FileExistsError) as error:
        audit(ROOT/"fixtures/high.html", work)
    check(error.value.args == (work.resolve(),))
    check({f.name: f.read_bytes() for f in work.iterdir()} == original)


def test_input_extension():
    with pytest.raises(ValueError):
        source(ROOT/"invalid.txt")


def test_visibility_and_alpha(work):
    path = work/"example.html"
    path.write_text("""<button hidden>hidden</button><button disabled>off</button>
    <div style="opacity:0"><input></div><a>no href</a>
    <button style="background:rgba(0,0,0,.5);color:white">one</button>""")
    c, = audit(path, work/"out")["controls"]
    check(c["name"] == "one" and c["gap"] is None)
    np.testing.assert_allclose(c["bg"], [127.5]*3, atol=0.6)


def outcomes(path):
    html = (path/"report.html").read_text(encoding="utf-8")
    dots = json.loads(re.search(r"const dots=(.*?),canvas=", html)[1])
    return np.asarray(dots)[:, :, 2]


def test_benchmark(work):
    fixtures = ROOT/"fixtures"
    raw, fixed = work/"high", work/"fixed"
    a = audit(fixtures/"high.html", raw)
    check((raw/"accessibility_patch.css").read_bytes() ==
          (fixtures/"accessibility_patch.css").read_bytes())
    link = '<link rel="stylesheet" href="accessibility_patch.css">\n'
    check((fixtures/"fixed.html").read_text(encoding="utf-8").replace(link, "") ==
          (fixtures/"high.html").read_text(encoding="utf-8"))
    b = audit(fixtures/"fixed.html", fixed)
    check(len(a["controls"]) == len(b["controls"]) == 18)
    check(all(c["low"] and c["small"] and c["crowded"] for c in a["controls"]))
    check(not (fixed/"accessibility_patch.css").read_bytes())
    check(all(c["gap"] >= 8 and c["contrast"] >= 4.5 for c in b["controls"]))
    for record, path in ((a, raw), (b, fixed)):
        check(record == json.loads((path/"metrics.json").read_text(encoding="utf-8")))
        check(record["summary"]["trials"] == 3600)
    x, y = outcomes(raw), outcomes(fixed)
    for field, before, after in (("misses", x != 0, y != 0), ("wrong", x == 2, y == 2)):
        check(before.sum() == a["summary"][field] and after.sum() == b["summary"][field])
        check(0 < before.sum() and after.sum() < before.sum() * 0.5)
        # Two-sided exact McNemar test on matched simulated trials.
        better = int((before & ~after).sum())
        worse = int((after & ~before).sum())
        n = better + worse
        prob = Fraction(2 * sum(math.comb(n, k) for k in range(worse+1)), 2**n)
        print(field, better, worse, "p < 0.001" if prob < 0.001 else prob)
        check(prob < 0.001)


def test_no_bare_checks():
    for f in ROOT.glob("*.py"):
        check(not any(isinstance(n, ast.Assert) for n in ast.walk(
            ast.parse(f.read_text(encoding="utf-8")))), f.name)
