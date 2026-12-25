"""Three ways to turn log messages into templates.

mask      replace variable-looking tokens (numbers, IPs, hex, paths, ids) with <*>; identical results form a group
drain     the Drain fixed-depth parse tree (He, Zhu, Zheng and Lyu, ICWS 2017), after the same masking
drain-raw Drain without masking (ablation: how much the masks contribute)
spell     Spell (Du and Li, ICDM 2016): longest-common-subsequence matching, after the same masking; unlike Drain it
          does not split by message length, so events with a variable number of tokens can share a template

All settings are fixed for every system (no per-dataset tuning).
"""
from __future__ import annotations

import re
from typing import Dict, List, Sequence, Tuple

WILD = "<*>"
MASKS = [
    re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b"),                     # IPv4 with optional port
    re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"),  # UUID
    re.compile(r"\b0[xX][0-9a-fA-F]+\b"),                                     # hex literal
    re.compile(r"\bblk_-?\d+\b"),                                             # HDFS block id
    re.compile(r"(?<![\w.])(?:/[\w.\-]+)+/?"),                                # absolute path
    re.compile(r"\b[0-9a-fA-F]{12,}\b"),                                      # long hex id
    re.compile(r"(?<![A-Za-z])[-+]?\d+(?:[.:,]\d+)*(?![A-Za-z])"),            # numbers, times, versions
]


def mask(text: str) -> str:
    for rx in MASKS:
        text = rx.sub(WILD, text)
    return re.sub(r"<\*>(?:[-_:.,/]?<\*>)+", WILD, text).strip()   # glued wildcards become one


def tokens(text: str) -> List[str]:
    return text.split()


def parse_mask(messages: Sequence[str]) -> List[str]:
    return [mask(m) for m in messages]


class Drain:
    def __init__(self, depth: int = 4, sim: float = 0.4, max_children: int = 100, premask: bool = True):
        self.depth, self.sim, self.max_children, self.premask = depth, sim, max_children, premask
        self.root: Dict = {}
        self.clusters: List[List[str]] = []

    @staticmethod
    def _has_digit(t: str) -> bool:
        return any(c.isdigit() for c in t)

    def _leaf(self, toks: List[str]) -> List[int]:
        node = self.root.setdefault(len(toks), {})
        for t in toks[: max(self.depth - 2, 0)]:
            key = WILD if (self._has_digit(t) or t == WILD) else t
            if key not in node:
                key = key if len(node) < self.max_children else WILD
            node = node.setdefault(key, {})
        return node.setdefault("__clusters__", [])

    @staticmethod
    def _similarity(template: List[str], toks: List[str]) -> Tuple[float, int]:
        same = sum(1 for a, b in zip(template, toks) if a == b and a != WILD)
        return same / len(toks), sum(1 for a in template if a == WILD)

    def add(self, message: str) -> int:
        toks = tokens(mask(message) if self.premask else message)
        if not toks:
            toks = [""]
        leaf = self._leaf(toks)
        best, best_key = None, (-1.0, -1)
        for cid in leaf:
            s, n_wild = self._similarity(self.clusters[cid], toks)
            if (s, n_wild) > best_key:
                best, best_key = cid, (s, n_wild)
        if best is not None and best_key[0] >= self.sim:
            tpl = self.clusters[best]
            self.clusters[best] = [a if a == b else WILD for a, b in zip(tpl, toks)]
            return best
        self.clusters.append(list(toks))
        leaf.append(len(self.clusters) - 1)
        return len(self.clusters) - 1

    def parse(self, messages: Sequence[str]) -> Tuple[List[str], List[str]]:
        """Group ids and final templates (after all updates) for each message."""
        ids = [self.add(m) for m in messages]
        return [f"c{i}" for i in ids], [" ".join(self.clusters[i]) for i in ids]


class Spell:
    """Streaming LCS parser. A message joins the existing template with the longest common subsequence, if that
    subsequence covers at least ``tau`` of the longer of the two token sequences (tau = 0.5 as in the Spell paper);
    the template becomes the LCS with ``<*>`` wherever tokens differ."""

    def __init__(self, tau: float = 0.5, premask: bool = True):
        self.tau, self.premask = tau, premask
        self.templates: List[List[str]] = []

    @staticmethod
    def lcs(a: List[str], b: List[str]) -> List[str]:
        n, m = len(a), len(b)
        dp = [[0] * (m + 1) for _ in range(n + 1)]
        for i in range(n - 1, -1, -1):
            for j in range(m - 1, -1, -1):
                dp[i][j] = dp[i + 1][j + 1] + 1 if a[i] == b[j] and a[i] != WILD else max(dp[i + 1][j], dp[i][j + 1])
        out, i, j = [], 0, 0
        while i < n and j < m:
            if a[i] == b[j] and a[i] != WILD:
                out.append(a[i])
                i += 1
                j += 1
            elif dp[i + 1][j] >= dp[i][j + 1]:
                i += 1
            else:
                j += 1
        return out

    @staticmethod
    def merge(template: List[str], toks: List[str], common: List[str]) -> List[str]:
        """Template that keeps the common tokens in order and puts one <*> wherever the two sequences differ."""
        out, i, j = [], 0, 0
        for c in common:
            gap = False
            while template[i] != c:
                i += 1
                gap = True
            while toks[j] != c:
                j += 1
                gap = True
            if gap and (not out or out[-1] != WILD):
                out.append(WILD)
            out.append(c)
            i += 1
            j += 1
        if (i < len(template) or j < len(toks)) and (not out or out[-1] != WILD):
            out.append(WILD)
        return out

    def add(self, message: str) -> int:
        toks = tokens(mask(message) if self.premask else message) or [""]
        best, best_common = None, []
        for cid, tpl in enumerate(self.templates):
            common = self.lcs(tpl, toks)
            if len(common) > len(best_common):
                best, best_common = cid, common
        # The common part must cover tau of the longer sequence, so a short template cannot absorb long messages.
        if best is not None and len(best_common) >= self.tau * max(len(toks), len(self.templates[best])):
            self.templates[best] = self.merge(self.templates[best], toks, best_common)
            return best
        self.templates.append(list(toks))
        return len(self.templates) - 1

    def parse(self, messages: Sequence[str]) -> Tuple[List[str], List[str]]:
        ids = [self.add(m) for m in messages]
        return [f"s{i}" for i in ids], [" ".join(self.templates[i]) for i in ids]


def _by_template(templates: List[str]) -> Tuple[List[str], List[str]]:
    return templates, templates


PARSERS = {
    "mask": lambda ms: _by_template(parse_mask(ms)),
    "drain": lambda ms: Drain().parse(ms),
    "drain-raw": lambda ms: Drain(premask=False).parse(ms),
    "spell": lambda ms: Spell().parse(ms),
}
