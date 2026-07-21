"""
experiment.py
=============
Thực nghiệm so sánh 3 phương án cho Đề tài 9:

  (A) Baseline DP thuần        : duyệt toàn bộ từ điển, edit_distance() đầy đủ.
  (B) DP có ngưỡng cắt (bounded): duyệt toàn bộ từ điển, edit_distance_bounded(k).
  (C) Q-gram Hash + bounded DP  : lọc ứng viên qua QGramIndex, chỉ DP với các ứng viên.

Kịch bản thực nghiệm:
  - Nạp từ điển kích thước khác nhau: 1k, 10k, 50k, 100k (từ /usr/share/dict).
  - Với mỗi từ sai chính tả trong misspellings.csv, chạy top-1 suggest.
  - Đo:  (1) Thời gian trung bình / query,
         (2) Tỉ lệ gợi ý đúng (correct trong top-1 / top-3),
         (3) Số cặp DP thực sự chạy (chi phí gọi DP).

Kết quả xuất ra CSV + biểu đồ PNG trong /home/user/dt09/results/.
"""

import csv
import os
import random
import time
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from edit_distance import edit_distance, edit_distance_bounded
from hashing_bucket import QGramIndex, suggest_baseline, suggest_bounded, suggest_hashed

DATA = Path(__file__).resolve().parent.parent / "data"
OUT  = Path(__file__).resolve().parent.parent / "results"
OUT.mkdir(exist_ok=True)

RANDOM_SEED = 42
K_EDIT = 2                    # ngưỡng edit distance cho suggest


# ----------------------------------------------------------------------------- 
# 1. Data loaders
# -----------------------------------------------------------------------------

def load_misspellings(path: Path) -> List[Tuple[str, str]]:
    pairs = []
    with open(path, encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for row in reader:
            if len(row) >= 2 and row[0] and row[1]:
                pairs.append((row[0].strip().lower(), row[1].strip().lower()))
    return pairs


def load_dictionary(path: Path, limit: int = None) -> List[str]:
    words = []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            w = line.strip().lower()
            # bỏ dạng "abbe's" (chứa ký tự đặc biệt) để công bằng
            if w and w.isalpha():
                words.append(w)
    # loại trùng, giữ thứ tự
    seen = set()
    uniq = []
    for w in words:
        if w not in seen:
            seen.add(w)
            uniq.append(w)
    if limit and len(uniq) > limit:
        random.Random(RANDOM_SEED).shuffle(uniq)
        uniq = uniq[:limit]
    return uniq


def ensure_correct_in_dict(dictionary: List[str], pairs: List[Tuple[str, str]]) -> List[str]:
    """Đảm bảo mọi từ đúng nằm trong từ điển (để đánh giá độ chính xác)."""
    d = set(dictionary)
    extra = [c for _, c in pairs if c not in d]
    return dictionary + extra


# ----------------------------------------------------------------------------- 
# 2. Runners
# -----------------------------------------------------------------------------

def run_baseline(pairs, dictionary):
    """DP thuần trên toàn bộ từ điển."""
    t0 = time.perf_counter()
    dp_calls = 0
    top1_ok = 0
    top3_ok = 0
    for wrong, correct in pairs:
        # đếm số lần DP: chính là |dictionary|
        dp_calls += len(dictionary)
        res = suggest_baseline(wrong, dictionary, top_k=3)
        if res and res[0][0] == correct:
            top1_ok += 1
        if any(w == correct for w, _ in res):
            top3_ok += 1
    dt = time.perf_counter() - t0
    return {"time_s": dt, "avg_ms": dt * 1000 / len(pairs),
            "dp_calls": dp_calls, "top1": top1_ok, "top3": top3_ok,
            "n": len(pairs)}


def run_bounded(pairs, dictionary, k):
    """DP-bounded trên toàn bộ từ điển (không hashing)."""
    t0 = time.perf_counter()
    dp_calls = 0
    top1_ok = 0
    top3_ok = 0
    for wrong, correct in pairs:
        dp_calls += len(dictionary)   # vẫn phải "chạm" mỗi từ 1 lần (dù cắt sớm)
        res = suggest_bounded(wrong, dictionary, k=k, top_k=3)
        if res and res[0][0] == correct:
            top1_ok += 1
        if any(w == correct for w, _ in res):
            top3_ok += 1
    dt = time.perf_counter() - t0
    return {"time_s": dt, "avg_ms": dt * 1000 / len(pairs),
            "dp_calls": dp_calls, "top1": top1_ok, "top3": top3_ok,
            "n": len(pairs)}


def run_hashed(pairs, dictionary, k, q=2):
    """Xây QGramIndex 1 lần, sau đó lọc + bounded-DP."""
    build_t0 = time.perf_counter()
    index = QGramIndex(dictionary, q=q)
    build_time = time.perf_counter() - build_t0

    t0 = time.perf_counter()
    dp_calls = 0
    top1_ok = 0
    top3_ok = 0
    cand_total = 0
    for wrong, correct in pairs:
        cands = index.candidates(wrong, k)
        cand_total += len(cands)
        dp_calls += len(cands)
        # gọi trực tiếp bounded để dp_calls khớp
        kept = []
        for w in cands:
            d = edit_distance_bounded(wrong, w, k)
            if d <= k:
                kept.append((w, d))
        kept.sort(key=lambda x: (x[1], x[0]))
        res = kept[:3]
        if res and res[0][0] == correct:
            top1_ok += 1
        if any(w == correct for w, _ in res):
            top3_ok += 1
    dt = time.perf_counter() - t0
    return {"time_s": dt, "avg_ms": dt * 1000 / len(pairs),
            "dp_calls": dp_calls, "avg_candidates": cand_total / len(pairs),
            "top1": top1_ok, "top3": top3_ok, "n": len(pairs),
            "build_time_s": build_time}


# ----------------------------------------------------------------------------- 
# 3. Main experiment
# -----------------------------------------------------------------------------

def main():
    pairs = load_misspellings(DATA / "misspellings.csv")
    print(f"Loaded {len(pairs)} misspelling pairs.")

    full_dict = load_dictionary(DATA / "large_dict.txt")
    print(f"Full dictionary size after cleaning: {len(full_dict)} words.")

    sizes = [1_000, 5_000, 10_000, 50_000, 100_000, len(full_dict)]
    sizes = [s for s in sizes if s <= len(full_dict)]

    rows = []
    for N in sizes:
        random.Random(RANDOM_SEED).shuffle(full_dict)  # xáo trộn xác định
        subset = full_dict[:N]
        subset = ensure_correct_in_dict(subset, pairs)
        actual_N = len(subset)
        print(f"\n=== Dictionary size ~{N} (actual after inserting truth: {actual_N}) ===")

        r_base   = run_baseline(pairs, subset)
        r_bnd    = run_bounded(pairs, subset, k=K_EDIT)
        r_hash   = run_hashed(pairs, subset,  k=K_EDIT, q=2)

        print(f"  Baseline DP  : avg={r_base['avg_ms']:.3f} ms/query  top1={r_base['top1']}/{r_base['n']}")
        print(f"  Bounded DP   : avg={r_bnd['avg_ms']:.3f} ms/query  top1={r_bnd['top1']}/{r_bnd['n']}")
        print(f"  Hash+Bounded : avg={r_hash['avg_ms']:.3f} ms/query  top1={r_hash['top1']}/{r_hash['n']}"
              f"  (avg cands={r_hash['avg_candidates']:.1f}, build={r_hash['build_time_s']:.2f}s)")

        for method, r in [("baseline", r_base), ("bounded", r_bnd), ("hashed", r_hash)]:
            rows.append({
                "dict_size": actual_N,
                "method": method,
                "avg_ms": round(r["avg_ms"], 4),
                "total_time_s": round(r["time_s"], 4),
                "dp_calls_total": r["dp_calls"],
                "top1": r["top1"],
                "top3": r["top3"],
                "n_queries": r["n"],
                "avg_candidates": round(r.get("avg_candidates", r["dp_calls"] / r["n"]), 2),
                "build_time_s": round(r.get("build_time_s", 0.0), 4),
            })

    # ---- write CSV
    csv_path = OUT / "benchmark.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved: {csv_path}")

    # ---- plots ----
    plot_time(rows, OUT / "time_vs_dictsize.png")
    plot_dp_calls(rows, OUT / "dpcalls_vs_dictsize.png")
    plot_accuracy(rows, OUT / "accuracy.png")

    # ---- ví dụ minh hoạ ----
    demo_examples(pairs[:10], full_dict[:20_000] + [c for _, c in pairs], OUT / "demo_suggestions.txt")


def plot_time(rows, out_path):
    xs = sorted({r["dict_size"] for r in rows})
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for method, marker in [("baseline", "o"), ("bounded", "s"), ("hashed", "^")]:
        ys = [next(r["avg_ms"] for r in rows if r["dict_size"] == x and r["method"] == method)
              for x in xs]
        ax.plot(xs, ys, marker=marker, label=method)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Kích thước từ điển (log)")
    ax.set_ylabel("Thời gian trung bình / truy vấn (ms, log)")
    ax.set_title("Thời gian gợi ý sửa chính tả theo kích thước từ điển")
    ax.grid(True, which="both", ls=":", alpha=0.5)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    print(f"Saved: {out_path}")


def plot_dp_calls(rows, out_path):
    xs = sorted({r["dict_size"] for r in rows})
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for method, marker in [("baseline", "o"), ("bounded", "s"), ("hashed", "^")]:
        ys = [next(r["avg_candidates"] for r in rows if r["dict_size"] == x and r["method"] == method)
              for x in xs]
        ax.plot(xs, ys, marker=marker, label=method)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Kích thước từ điển (log)")
    ax.set_ylabel("Số lần gọi DP trung bình / truy vấn (log)")
    ax.set_title("Số ứng viên cần chạy DP theo kích thước từ điển")
    ax.grid(True, which="both", ls=":", alpha=0.5)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    print(f"Saved: {out_path}")


def plot_accuracy(rows, out_path):
    xs = sorted({r["dict_size"] for r in rows})
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for method, marker in [("baseline", "o"), ("bounded", "s"), ("hashed", "^")]:
        ys = [next(r["top1"] / r["n_queries"] * 100 for r in rows
                   if r["dict_size"] == x and r["method"] == method)
              for x in xs]
        ax.plot(xs, ys, marker=marker, label=method)
    ax.set_xscale("log")
    ax.set_xlabel("Kích thước từ điển (log)")
    ax.set_ylabel("Độ chính xác top-1 (%)")
    ax.set_ylim(0, 105)
    ax.set_title("Độ chính xác top-1 theo kích thước từ điển")
    ax.grid(True, which="both", ls=":", alpha=0.5)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    print(f"Saved: {out_path}")


def demo_examples(pairs, dictionary, out_path):
    idx = QGramIndex(dictionary, q=2)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("Demo: baseline vs. hash+bounded (k=2)\n")
        f.write("=" * 60 + "\n")
        for wrong, correct in pairs:
            base = suggest_baseline(wrong, dictionary, top_k=3)
            hashed = suggest_hashed(wrong, idx, k=2, top_k=3)
            f.write(f"\nInput:   {wrong}\nCorrect: {correct}\n")
            f.write(f"  baseline top-3     : {base}\n")
            f.write(f"  hash+bounded top-3 : {hashed}\n")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
