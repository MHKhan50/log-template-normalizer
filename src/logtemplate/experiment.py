from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, Optional

from .data import SYSTEMS, load
from .metrics import scores
import random

from .parsers import PARSERS, Drain, Spell

SWEEP = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
TUNABLE = {
    "drain": lambda t: Drain(sim=t),
    "drain-raw": lambda t: Drain(sim=t, premask=False),
    "spell": lambda t: Spell(tau=t),
}
DEFAULT = {"drain": 0.4, "drain-raw": 0.4, "spell": 0.5}


def loso(sweep: Dict[str, Dict[str, float]]) -> Dict[str, Dict]:
    """Leave one system out: pick the threshold that maximises mean GA on the other systems, score the held-out one.
    This is how a tuned parser would do on a new system it was not tuned on."""
    out = {}
    for s in sweep:
        others = [o for o in sweep if o != s]
        best = max(SWEEP, key=lambda t: (sum(sweep[o][str(t)] for o in others), -abs(t - 0.5)))
        out[s] = {"threshold": best, "ga": sweep[s][str(best)]}
    return out


def order_robustness(folder: Optional[str], seeds: int = 5) -> Dict[str, Dict[str, Dict[str, float]]]:
    """Online parsers depend on message order. GA over random orders of the same 2,000 messages."""
    out = {}
    for name in ("drain", "spell"):
        out[name] = {}
        for s in SYSTEMS:
            rows = load(s, folder)
            gas = []
            for seed in range(seeds):
                order = list(range(len(rows)))
                random.Random(seed).shuffle(order)
                shuffled = [rows[i] for i in order]
                g, t = TUNABLE[name](DEFAULT[name]).parse([r["content"] for r in shuffled])
                gas.append(scores(g, t, shuffled)["ga"])
            m = sum(gas) / len(gas)
            out[name][s] = {"mean": m, "min": min(gas), "max": max(gas)}
    return out


def boot_mean_diff(a: Dict[str, float], b: Dict[str, float], n: int = 4000, seed: int = 0):
    """95% interval for mean(b - a) over systems, resampling systems."""
    rng = random.Random(seed)
    keys = list(a)
    d = [b[k] - a[k] for k in keys]
    means = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(n))
    return [sum(d) / len(d), means[int(0.025 * n)], means[int(0.975 * n) - 1]]

BLUE, YELLOW, RED, GREEN = "#1f4e9c", "#e8b100", "#c8102e", "#7bc96f"
COLORS = {"mask": YELLOW, "drain-raw": GREEN, "drain": BLUE, "spell": RED}


def run(out: str, folder: Optional[str] = None, figures_dir: str = "figures") -> Dict:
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
    for name, make in TUNABLE.items():
        sweep[name] = {}
        for s in SYSTEMS:
            rows = load(s, folder)
            msgs = [r["content"] for r in rows]
            sweep[name][s] = {str(t): scores(*make(t).parse(msgs), rows)["ga"] for t in SWEEP}
    held_out = {n: loso(v) for n, v in sweep.items()}
    tuning = {n: {"default": sum(v[s][str(DEFAULT[n])] for s in SYSTEMS) / len(SYSTEMS),
                  "best_single_threshold": max(sum(v[s][str(t)] for s in SYSTEMS) / len(SYSTEMS) for t in SWEEP),
                  "leave_one_system_out": sum(held_out[n][s]["ga"] for s in SYSTEMS) / len(SYSTEMS),
                  "best_per_system": sum(max(v[s].values()) for s in SYSTEMS) / len(SYSTEMS)} for n, v in sweep.items()}
    per_sys = lambda n, key: {s: (max(sweep[n][s].values()) if key == "oracle" else held_out[n][s]["ga"]) for s in SYSTEMS}  # noqa: E731
    gaps = {n: boot_mean_diff(per_sys(n, "loso"), per_sys(n, "oracle")) for n in sweep}
    parsers_ga = {p: {s: res[s][p]["ga"] for s in SYSTEMS} for p in PARSERS}
    comparisons = {"drain_minus_mask": boot_mean_diff(parsers_ga["mask"], parsers_ga["drain"]),
                   "drain_raw_minus_drain": boot_mean_diff(parsers_ga["drain"], parsers_ga["drain-raw"]),
                   "spell_minus_drain": boot_mean_diff(parsers_ga["drain"], parsers_ga["spell"])}
    order = order_robustness(folder)
    out_json = {"systems": res, "mean": mean, "threshold_sweep": sweep, "tuning": tuning,
                "leave_one_system_out": held_out, "oracle_minus_loso": gaps, "comparisons": comparisons,
                "order_robustness": order}
    (o / "summary.json").write_text(json.dumps(out_json, indent=1))
    (o / "summary.md").write_text(markdown(res, mean) + tuning_md(tuning, gaps) + extra_md(out_json))
    figures(out_json, Path(figures_dir))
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


def tuning_md(tuning: Dict, gaps: Dict) -> str:
    L = ["", "Similarity threshold: mean grouping accuracy over the 16 systems", "",
         "| Parser | default | best single threshold (tuned on all test logs) | leave one system out | "
         "best per system (tuned on the test logs) | per-system tuning minus leave-one-out (95% CI) |",
         "|---|---|---|---|---|---|"]
    for n, t in tuning.items():
        d, lo, hi = gaps[n]
        L.append(f"| {n} | {t['default']:.3f} | {t['best_single_threshold']:.3f} | {t['leave_one_system_out']:.3f} | "
                 f"{t['best_per_system']:.3f} | {d:+.3f} [{lo:+.3f}, {hi:+.3f}] |")
    return "\n".join(L) + "\n"


def extra_md(r: Dict) -> str:
    L = ["", "Paired differences in mean GA over systems (95% CI, systems resampled):", ""]
    for k, (d, lo, hi) in r["comparisons"].items():
        L.append(f"- {k}: {d:+.3f} [{lo:+.3f}, {hi:+.3f}]")
    L += ["", "Message-order robustness (GA over 5 random orders):", "", "| System | drain mean (min-max) | spell mean (min-max) |",
          "|---|---|---|"]
    for s in SYSTEMS:
        a, b = r["order_robustness"]["drain"][s], r["order_robustness"]["spell"][s]
        L.append(f"| {s} | {a['mean']:.3f} ({a['min']:.3f}-{a['max']:.3f}) | {b['mean']:.3f} ({b['min']:.3f}-{b['max']:.3f}) |")
    return "\n".join(L) + "\n"


def figures(r: Dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    res = r["systems"]
    systems = sorted(res, key=lambda s: res[s]["drain"]["ga"])
    fig, ax = plt.subplots(figsize=(7, 5.4))
    for i, s in enumerate(systems):
        vals = [res[s][p]["ga"] for p in COLORS]
        ax.plot([min(vals), max(vals)], [i, i], color="#cccccc", lw=2, zorder=1)
    for p, c in COLORS.items():
        ax.scatter([res[s][p]["ga"] for s in systems], range(len(systems)), color=c, s=36, zorder=2, label=p)
    ax.set_yticks(range(len(systems)), systems, fontsize=8)
    ax.set_xlabel("grouping accuracy (2,000 messages per system)")
    ax.set_xlim(-0.02, 1.02)
    ax.legend(frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "grouping_accuracy.png", dpi=160)
    plt.close(fig)

    t = r["tuning"]
    names = list(t)
    kinds = [("default", "default setting", YELLOW), ("leave_one_system_out", "tuned on other systems", GREEN),
             ("best_single_threshold", "one threshold tuned on the test logs", BLUE),
             ("best_per_system", "tuned per system on the test logs", RED)]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    w = 0.2
    for j, (k, lab, c) in enumerate(kinds):
        ax.bar([i + (j - 1.5) * w for i in range(len(names))], [t[n][k] for n in names], width=w, color=c, label=lab)
    ax.set_xticks(range(len(names)), names)
    ax.set_ylabel("mean grouping accuracy")
    ax.set_ylim(0.5, 0.95)
    ax.legend(frameon=False, fontsize=7.5, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "tuning_optimism.png", dpi=160)
    plt.close(fig)
