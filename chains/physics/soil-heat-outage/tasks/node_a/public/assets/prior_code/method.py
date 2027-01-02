"""Only one public station panel at a time. No station labels at inference."""

import random
from collections import Counter

import numpy as np


def panel(rows, labels, seed):
    sites = sorted({r["site"] for r in labels.values()})
    random.Random(seed).shuffle(sites)
    keep = set(sites[: max(1, 4 * len(sites) // 5)])
    selected = [r for r in rows if labels[r["sample_id"]]["site"] in keep]
    labs = [labels[r["sample_id"]] for r in selected]
    count = Counter(t["site"] for t in labs)
    weights = np.array([1.0 / (len(count) * count[t["site"]]) for t in labs])
    return selected, np.array([t["target"] for t in labs]), weights


def traces(rows):
    top = np.array([r["upper"] for r in rows], float)
    mid = np.array([r["history"] for r in rows], float)
    return top, mid


def loss(residual, weights):
    return float(np.sqrt(weights @ np.mean(residual**2, axis=1)))


def fit(rows, labels, seed):
    samples, y, weights = panel(rows, labels, seed)
    return calibrate(samples, y, weights)


def daily(rows, model):
    top, mid = traces(rows)
    omega = 2 * np.pi / 24
    phase = omega * np.arange(24)
    # For a sinusoid, propagation over 0.15 m gives attenuation exp(-q)
    # and q radians of phase lag. Alpha in mm^2/s, time in hours.
    q = 0.15 * np.sqrt(omega / (2 * 0.0036 * model["alpha"]))
    day = top[:, -24:]
    first = (day @ np.exp(-1j * phase)) / 12
    dc = day.mean(axis=1) + (mid - top[:, :168]).mean(axis=1)
    # Estimate the daily transfer from complete prior days.
    shallow = top[:, :168].reshape(-1, 7, 24)
    deep = mid.reshape(-1, 7, 24)
    u = (shallow @ np.exp(-1j * phase)) / 12
    z = (deep @ np.exp(-1j * phase)) / 12
    prior = np.exp(-q - 1j * q)
    local = ((np.conj(u) * z).mean(1) + prior) / ((np.abs(u) ** 2).mean(1) + 1)
    return dc[:, None] + np.real((local * first)[:, None] * np.exp(1j * phase))


def predict(rows, model):
    """Blend a daily wave with persistence and anchor it at the last reading."""
    _, mid = traces(rows)
    previous = mid[:, -24:]
    blend = (daily(rows, model) + previous) / 2
    mismatch = previous[:, -1:] - blend[:, :1]
    age = np.arange(1, 25)
    return blend + mismatch * np.exp(-age / 6)


def calibrate(rows, y, weights):
    trials = [{"alpha": float(k)} for k in np.geomspace(0.08, 2.0, 22)]
    return min(trials, key=lambda m: loss(predict(rows, m) - y, weights))
