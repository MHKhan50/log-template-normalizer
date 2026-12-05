from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, Optional

from .data import SYSTEMS, load
from .metrics import scores
from .parsers import PARSERS, Drain

SWEEP = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)

COLORS = {"mask": "#E3A800", "drain-raw": "#5FA65A", "drain": "#1F4E9C"}


def run(out: str, folder: Optional[str] = None) -> Dict:
    o = Path(out); o.mkdir(parents=True, exist_ok=True)
    res = {}
    for s in SYSTEMS:
        rows = load(s, folder)
        msgs = [r["content"] for r in rows]
        res[s] = {}
        for name, fn in PARSERS.items():
            t0 = time.perf_counter()
            groups, templates = fn(msgs)
            sc = scores(groups, templates, rows)
            sc["ms_per_1000"] = round((time.perf_counter() - t0) * 1000 / len(msgs) * 1000, 1)
            res[s][name] = sc
    mean = {p: {k: sum(res[s][p][k] for s in SYSTEMS) / len(SYSTEMS) for k in ("ga", "f1", "pa")} for p in PARSERS}
    sweep = {}
    for premask in (True, False):
        name = "drain" if premask else "drain-raw"
        sweep[name] = {}
        for s in SYSTEMS:
            rows = load(s, folder)
            msgs = [r["content"] for r in rows]
            sweep[name][s] = {str(t): scores(*Drain(sim=t, premask=premask).parse(msgs), rows)["ga"] for t in SWEEP}
    tuning = {n: {"fixed_0.4": sum(v[s]["0.4"] for s in SYSTEMS) / len(SYSTEMS),
                  "best_single_threshold": max(sum(v[s][str(t)] for s in SYSTEMS) / len(SYSTEMS) for t in SWEEP),
                  "best_per_system": sum(max(v[s].values()) for s in SYSTEMS) / len(SYSTEMS)} for n, v in sweep.items()}
    out_json = {"systems": res, "mean": mean, "threshold_sweep": sweep, "tuning": tuning}
    (o / "summary.json").write_text(json.dumps(out_json, indent=1))
    (o / "summary.md").write_text(markdown(res, mean) + tuning_md(tuning))
    chart(res, str(o / "grouping_accuracy.svg"))
    return out_json


def markdown(res: Dict, mean: Dict) -> str:
    P = list(PARSERS)
    L = ["| System | true events | " + " | ".join(f"GA {p}" for p in P) + " | " + " | ".join(f"PA {p}" for p in P) + " |",
         "|---|---|" + "---|" * (2 * len(P))]
    for s, r in res.items():
        L.append(f"| {s} | {r['drain']['groups_true']} | " + " | ".join(f"{r[p]['ga']:.3f}" for p in P) + " | "
                 + " | ".join(f"{r[p]['pa']:.3f}" for p in P) + " |")
    L.append("| **mean** | | " + " | ".join(f"**{mean[p]['ga']:.3f}**" for p in P) + " | "
             + " | ".join(f"**{mean[p]['pa']:.3f}**" for p in P) + " |")
    L += ["", "Pairwise grouping F1 (mean): " + ", ".join(f"{p} {mean[p]['f1']:.3f}" for p in P)]
    return "\n".join(L) + "\n"


def tuning_md(tuning: Dict) -> str:
    L = ["", "Drain similarity threshold: mean grouping accuracy over the 16 systems", "",
         "| Variant | fixed 0.4 | best single threshold | best threshold per system (tuned on the test logs) |",
         "|---|---|---|---|"]
    for n, t in tuning.items():
        L.append(f"| {n} | {t['fixed_0.4']:.3f} | {t['best_single_threshold']:.3f} | {t['best_per_system']:.3f} |")
    return "\n".join(L) + "\n"


def chart(res: Dict, path: str) -> None:
    systems = sorted(res, key=lambda s: res[s]["drain"]["ga"])
    W, row, L, T = 820, 26, 120, 70
    H = T + row * len(systems) + 40
    X = lambda v: L + v * (W - L - 40)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif" font-size="12">',
         f'<rect width="{W}" height="{H}" fill="white"/>',
         f'<text x="{L}" y="24" font-size="15" font-weight="bold" fill="#1a1a1a">Grouping accuracy on LogHub-2k (2,000 messages per system)</text>']
    lx = L
    for p, c in COLORS.items():
        o.append(f'<circle cx="{lx+6}" cy="44" r="5" fill="{c}"/><text x="{lx+16}" y="48" fill="#333">{p}</text>'); lx += 110
    for v in (0, .25, .5, .75, 1):
        o.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{T-8}" y2="{T+row*len(systems)}" stroke="#e5e5e5"/>'
                 f'<text x="{X(v):.1f}" y="{T+row*len(systems)+16}" text-anchor="middle" fill="#666">{v:.2f}</text>')
    for i, s in enumerate(systems):
        y = T + i * row + row / 2
        vals = [res[s][p]["ga"] for p in COLORS]
        o.append(f'<text x="{L-10}" y="{y+4}" text-anchor="end" fill="#1a1a1a">{s}</text>'
                 f'<line x1="{X(min(vals)):.1f}" x2="{X(max(vals)):.1f}" y1="{y}" y2="{y}" stroke="#bbb" stroke-width="2"/>')
        for p, c in COLORS.items():
            o.append(f'<circle cx="{X(res[s][p]["ga"]):.1f}" cy="{y}" r="5.5" fill="{c}" stroke="white" stroke-width="1.5"><title>{s} {p}: {res[s][p]["ga"]:.3f}</title></circle>')
    o.append("</svg>")
    Path(path).write_text("\n".join(o))
