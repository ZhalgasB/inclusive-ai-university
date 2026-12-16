"""Additional analyses of the 20 archived materials, not the synthetic load test."""

from math import comb
from statistics import stdev

import numpy as np
from whisper_normalizer.english import EnglishTextNormalizer

SEED = 42
RESAMPLES = 100_000
normalize = EnglishTextNormalizer()


def english_words(text):
    return normalize(text).split()


def mean_ci(values):
    """Resample whole materials, not individual facts within a material."""
    rng = np.random.default_rng(SEED)
    samples = rng.choice(values, size=(RESAMPLES, len(values)), replace=True)
    low, high = np.percentile(samples.mean(axis=1), [2.5, 97.5])
    return float(low), float(high)


def group_stats(group, audio):
    scores = [r["quality_pct"] for r in group]
    low, high = mean_ci(scores) if len(scores) > 1 else (None, None)
    edits = sum(r["normalized_word_errors"] for r in audio)
    words = sum(r["normalized_reference_words"] for r in audio)
    return {
        "sd_quality_pct": stdev(scores) if len(scores) > 1 else None,
        "q_ci95_low": low, "q_ci95_high": high,
        "total_facts": sum(r["total_facts"] for r in group),
        "fact_points": sum(r["correct_facts"] for r in group),
        "critical_errors": sum(r["critical_error"] for r in group),
        "failures": sum(r["status"] == "failed" for r in group),
        "normalized_wer_pct": 100 * edits / words if words else None,
    }


def image_sign_test(pairs):
    """Exact two-sided sign test. Audio has no independent comparator."""
    changes = [p["delta_ai_minus_published_pp"] for p in pairs if p["track"] == "image"]
    published = sum(d < 0 for d in changes)
    model = sum(d > 0 for d in changes)
    n = published + model
    tail = sum(comb(n, k) for k in range(min(published, model) + 1))
    return {"published_higher": published, "model_higher": model, "ties": len(changes) - n,
            "p_two_sided": min(1.0, 2 * tail / 2**n) if n else None}


def leave_one_out(items):
    """How much would mean model Q change if one material were left out?"""
    results = []
    for track in ("audio", "image"):
        group = [r for r in items if r["track"] == track and r["condition"] == "ai"]
        for omitted in group:
            kept = [r["quality_pct"] for r in group if r != omitted]
            results.append({"omitted": omitted["item_id"], "n": len(kept),
                            "mean_quality_pct": sum(kept) / len(kept) if kept else None})
    return results
