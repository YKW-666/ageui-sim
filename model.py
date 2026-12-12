import math
from dataclasses import dataclass, asdict

import numpy as np


@dataclass(frozen=True)
class Profile:
    seed: int = 20261212
    trials: int = 200
    hz_min: float = 4
    hz_max: float = 8
    amplitude: float = 5
    noise: float = 5
    contrast_weight: float = 0.55
    size_weight: float = 0.4
    offset_x: float = 1
    offset_y: float = 1

    def __post_init__(self):
        if type(self.seed) is not int or type(self.trials) is not int or self.trials < 1:
            raise ValueError("Expected an integer seed and positive trial count")
        for k, v in asdict(self).items():
            if not math.isfinite(v) or (v < 0 and not k.startswith("offset")):
                raise ValueError(k)
        if self.hz_min <= 0 or self.hz_max < self.hz_min:
            raise ValueError("Invalid frequency range")


def luminance(rgb):
    def linear(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return sum(linear(c) * w for c, w in zip(rgb, (0.2126, 0.7152, 0.0722)))


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


def endpoints(p, index, box, deficit):
    x, y, w, h = box
    center = np.array([x + w / 2, y + h / 2])
    # Start at the upper left of the viewport. Short side approximates target width.
    width = min(w, h)
    difficulty = math.log2(1 + np.linalg.norm(center) / width)
    rng = np.random.default_rng([p.seed, index])
    duration = np.maximum(0.05, 0.10 + 0.09 * difficulty + rng.normal(0, 0.04, (p.trials, 1)))
    hz = rng.uniform(p.hz_min, p.hz_max, (p.trials, 1))
    phase = rng.uniform(0, 2 * np.pi, (p.trials, 2))
    tremor = p.amplitude * np.sin(2 * np.pi * hz * duration + phase)
    sigma = p.noise * math.sqrt(1 + difficulty / 8) * (
        1 + p.size_weight * max(0, 1 - width / 44) + p.contrast_weight * deficit)
    return center + [p.offset_x, p.offset_y] + tremor + rng.normal(0, sigma, phase.shape)


def gap(a, b):
    x, y, w, h = a
    u, v, r, s = b
    return math.hypot(max(0, x-u-r, u-x-w), max(0, y-v-s, v-y-h))


def diagnose(controls, p):
    points = []
    for i, c in enumerate(controls):
        distances = [(gap(c["box"], o["box"]), j) for j, o in enumerate(controls) if j != i]
        d, neighbor = min(distances, default=(None, None))
        ratio = contrast(c["fg"], c["bg"]) if c["fg"] is not None else None
        deficit = max(0, 1 - ratio / c["threshold"]) if ratio is not None else 0
        c.update(gap=d, nearest=neighbor, crowded=d is not None and d < 8,
                 small=min(c["box"][2:]) < 44, contrast=ratio, low=deficit > 0)
        points.append(endpoints(p, i, c["box"], deficit).tolist())
    return points


def summarize(controls, hits, p):
    for i, (c, row) in enumerate(zip(controls, hits, strict=True)):
        if len(row) != p.trials:
            raise ValueError("Incomplete hit test")
        wrong = sum(j >= 0 and j != i for j in row)
        miss = p.trials - row.count(i)
        penalty = p.size_weight * c["small"] + p.contrast_weight * c["low"]
        score = 100 * ((miss + wrong) / p.trials + penalty) / (
            2 + p.size_weight + p.contrast_weight)
        c.update(misses=miss, wrong=wrong, miss_rate=miss/p.trials,
                 wrong_neighbor_rate=wrong/p.trials, friction=score)
    n = p.trials * len(controls)
    m, w = (sum(c[k] for c in controls) for k in ("misses", "wrong"))
    return dict(trials=n, misses=m, wrong=w, miss_rate=m/n, wrong_neighbor_rate=w/n,
                friction=sum(c["friction"] for c in controls)/len(controls))


def patch(controls):
    groups = {}
    for c in controls:
        rules = []
        if c["small"]:
            if c["inline"]:
                rules.append("display:inline-block")
            for side, size in zip(("width", "height"), c["box"][2:]):
                if size < 44:
                    rules.append(f"min-{side}:44px")
        if c["crowded"]:
            rules.append("margin:5px")
        if c["low"]:
            color = max(("#000", "#fff"), key=lambda s: contrast(
                [0 if s == "#000" else 255]*3, c["bg"]))
            rules.append("color:" + color)
        if rules:
            groups.setdefault("; ".join(r + " !important" for r in rules), []).append(c["selector"])
    return "".join(", ".join(keys) + " { " + rules + "; }\n" for rules, keys in groups.items())
