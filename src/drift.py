"""Giám sát drift."""
import numpy as np


def psi(ref, cur, bins=10, eps=1e-6):
    q = np.linspace(0, 1, bins + 1)[1:-1]
    edges = np.unique(np.quantile(ref, q))

    def ratio(x):
        idx = np.searchsorted(edges, x, side="left")
        counts = np.bincount(idx, minlength=len(edges) + 1)
        return np.clip(counts / len(x), eps, None)

    r, c = ratio(ref), ratio(cur)
    return float(np.sum((c - r) * np.log(c / r)))
