"""Grouping accuracy (Zhu et al. 2019), pairwise grouping F1, and template (parsing) accuracy."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Dict, List, Sequence


def _groups(labels: Sequence[str]) -> Dict[str, frozenset]:
    g = defaultdict(set)
    for i, l in enumerate(labels):
        g[l].add(i)
    return {k: frozenset(v) for k, v in g.items()}


def grouping_accuracy(pred: Sequence[str], truth: Sequence[str]) -> float:
    """Share of messages whose predicted group is exactly one true group."""
    true_sets = set(_groups(truth).values())
    ok = sum(len(s) for s in _groups(pred).values() if s in true_sets)
    return ok / len(truth)


def pairwise_f1(pred: Sequence[str], truth: Sequence[str]) -> float:
    pairs = lambda labels: sum(c * (c - 1) // 2 for c in Counter(labels).values())
    both = sum(c * (c - 1) // 2 for c in Counter(zip(pred, truth)).values())
    p, t = pairs(pred), pairs(truth)
    if both == 0:
        return float(p == t == 0)
    prec, rec = both / p, both / t
    return 2 * prec * rec / (prec + rec)


def _norm(t: str) -> str:
    t = re.sub(r"(?:<\*>\s*)+", "<*> ", t)
    return " ".join(t.split())


def template_accuracy(pred: Sequence[str], truth_templates: Sequence[str]) -> float:
    """Share of messages whose predicted template equals the labelled template (whitespace and repeated <*> merged)."""
    return sum(_norm(a) == _norm(b) for a, b in zip(pred, truth_templates)) / len(pred)


def scores(groups: List[str], templates: List[str], rows: List[Dict[str, str]]) -> Dict[str, float]:
    truth = [r["event"] for r in rows]
    return {"ga": grouping_accuracy(groups, truth), "f1": pairwise_f1(groups, truth),
            "pa": template_accuracy(templates, [r["template"] for r in rows]),
            "groups_pred": len(set(groups)), "groups_true": len(set(truth))}
