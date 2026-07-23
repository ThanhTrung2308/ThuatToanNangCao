"""
demo.py — Bản demo tương tác cho Đề tài 9.
============================================

Gõ một từ (có thể sai chính tả), chương trình:
  1) Tra từ điển xem đúng chính tả chưa; nếu đúng -> báo OK.
  2) Nếu sai, gợi ý top-5 từ gần nhất bằng 2 phương án:
       - Baseline: quét toàn bộ từ điển, tính edit distance đầy đủ.
       - Hashed  : lọc ứng viên qua QGramIndex rồi bounded DP.
     In ra thời gian chạy của mỗi phương án để thấy chênh lệch tốc độ.

Cách chạy:
    cd src
    python3 demo.py                     # dùng từ điển mặc định
    python3 demo.py --dict my_dict.txt  # dùng từ điển riêng
    python3 demo.py --k 3               # tăng ngưỡng edit distance
    echo "recieve" | python3 demo.py    # chạy 1 lần rồi thoát
"""

import argparse
import sys
import time
from pathlib import Path

from edit_distance import edit_distance
from hashing_bucket import QGramIndex, suggest_baseline, suggest_hashed


DEFAULT_DICT_CANDIDATES = [
    Path(__file__).resolve().parent.parent / "data" / "large_dict.txt",
    Path("/usr/share/dict/american-english-large"),
    Path("/usr/share/dict/american-english"),
    Path("/usr/share/dict/words"),
    Path(__file__).resolve().parent.parent / "data" / "wordlist_1k.txt",
]


def load_dict(path: Path):
    words = []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            w = line.strip().lower()
            if w and w.isalpha():
                words.append(w)
    # loại trùng, giữ thứ tự
    seen = set()
    uniq = []
    for w in words:
        if w not in seen:
            seen.add(w)
            uniq.append(w)
    return uniq


def find_default_dict():
    for p in DEFAULT_DICT_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("Không tìm thấy file từ điển nào.")


def format_suggestions(sug):
    if not sug:
        return "  (không có gợi ý nào trong ngưỡng)"
    return "\n".join(f"  {i+1}. {w:<20s}  edit distance = {d}"
                     for i, (w, d) in enumerate(sug))


def process_one(query, dictionary, dict_set, index, k, top_k):
    query = query.strip().lower()
    if not query:
        return
    if query in dict_set:
        print(f"  ✔  '{query}' đã đúng chính tả (có trong từ điển).")
        return

    print(f"  ✗  '{query}' KHÔNG có trong từ điển. Đang tìm gợi ý...")

    # (A) Baseline — DP đầy đủ trên toàn bộ từ điển
    t0 = time.perf_counter()
    base = suggest_baseline(query, dictionary, top_k=top_k)
    t_base = (time.perf_counter() - t0) * 1000

    # (B) Hashed — QGramIndex + bounded DP
    t0 = time.perf_counter()
    hashed = suggest_hashed(query, index, k=k, top_k=top_k)
    t_hash = (time.perf_counter() - t0) * 1000

    speedup = t_base / t_hash if t_hash > 0 else float("inf")

    print()
    print(f"  ── (A) Baseline DP (quét toàn bộ {len(dictionary):,} từ) — {t_base:.2f} ms ──")
    print(format_suggestions(base))
    print()
    print(f"  ── (B) Hash + Bounded DP (chỉ chạy DP trên ứng viên) — {t_hash:.2f} ms ──")
    print(format_suggestions(hashed))
    print()
    print(f"  ⚡ Tăng tốc: (B) nhanh hơn (A) khoảng {speedup:.1f} lần")


def main():
    parser = argparse.ArgumentParser(
        description="Demo Edit Distance Spell-checker (Đề tài 9)"
    )
    parser.add_argument("--dict", type=Path, default=None,
                        help="Đường dẫn từ điển (mỗi dòng 1 từ).")
    parser.add_argument("--k", type=int, default=2,
                        help="Ngưỡng edit distance tối đa (mặc định 2).")
    parser.add_argument("--top", type=int, default=5,
                        help="Số gợi ý top-K (mặc định 5).")
    args = parser.parse_args()

    dict_path = args.dict or find_default_dict()
    print("=" * 62)
    print("  DEMO — SỬA LỖI CHÍNH TẢ BẰNG EDIT DISTANCE (Đề tài 9)")
    print("=" * 62)
    print(f"  Từ điển : {dict_path}")

    t0 = time.perf_counter()
    dictionary = load_dict(dict_path)
    t_load = time.perf_counter() - t0
    print(f"  Số từ   : {len(dictionary):,}   (nạp trong {t_load:.2f}s)")

    t0 = time.perf_counter()
    index = QGramIndex(dictionary, q=2)
    t_idx = time.perf_counter() - t0
    print(f"  Chỉ mục : QGramIndex q=2   (xây trong {t_idx:.2f}s)")

    print(f"  Ngưỡng  : k = {args.k},  top-{args.top}")
    print("-" * 62)

    dict_set = set(dictionary)

    # nếu stdin là pipe -> chạy 1 lần rồi thoát
    if not sys.stdin.isatty():
        for line in sys.stdin:
            process_one(line, dictionary, dict_set, index, args.k, args.top)
        return

    print("  Gõ một từ (hoặc 'quit' để thoát):")
    print()
    while True:
        try:
            q = input("  >>> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Tạm biệt!")
            break
        if q.lower() in ("quit", "exit", "q"):
            print("  Tạm biệt!")
            break
        process_one(q, dictionary, dict_set, index, args.k, args.top)
        print("-" * 62)


if __name__ == "__main__":
    main()
