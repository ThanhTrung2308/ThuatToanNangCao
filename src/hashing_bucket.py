"""
hashing_bucket.py
=================
Kỹ thuật Universal Hashing / Signature Hashing để lọc ứng viên trước khi chạy DP.

Ý tưởng:
- Với 2 chuỗi có edit distance <= k thì:
    * Hiệu độ dài |len(a)-len(b)| <= k.
    * Đa tập chữ cái (bag-of-characters) chỉ khác nhau tối đa 2k phần tử
      (mỗi phép edit thay đổi tổng multiset tối đa 2 phần tử).
    * Do đó chúng chia sẻ nhiều "q-gram" (chuỗi con q ký tự); số q-gram chung
      phải >= max(|a|,|b|) - q + 1 - q*k  (đây là bổ đề q-gram cổ điển).

Cài đặt:
  1) LengthBucket: nhóm theo độ dài. Truy vấn -> chỉ xét các từ có độ dài
     trong [|q|-k, |q|+k].
  2) QGramIndex (mặc định q=2, tức bigram): với mỗi từ w trong từ điển,
     sinh q-gram (có padding '$') và thêm w vào posting list của mỗi q-gram.
     Khi truy vấn từ q, sinh q-gram của q, gom candidate = union các posting;
     đếm số q-gram chung với mỗi candidate, giữ candidate có count >=
     max(len(q), len(w)) + 1 - q*(k+1)   (chặn theo bổ đề q-gram).
     Sau đó mới gọi DP có ngưỡng.

Đây chính là "Universal Hashing để tăng tốc tìm kiếm trong từ điển lớn" nói
trong đề bài (Ch. 6). q-gram index dùng hash trên chuỗi q ký tự -> phân bố
đều -> đúng tinh thần universal hashing khi q >= 2.
"""

from collections import defaultdict, Counter
from typing import Dict, Iterable, List, Set, Tuple

from edit_distance import edit_distance_bounded, edit_distance


# ---------- 1) Nhóm theo độ dài ------------------------------------------------

class LengthBucket:
    def __init__(self, words: Iterable[str]):
        self.by_len: Dict[int, List[str]] = defaultdict(list)
        for w in words:
            self.by_len[len(w)].append(w)

    def candidates(self, q: str, k: int) -> List[str]:
        out: List[str] = []
        L = len(q)
        for delta in range(-k, k + 1):
            out.extend(self.by_len.get(L + delta, ()))
        return out


# ---------- 2) Q-gram Index ---------------------------------------------------

def qgrams(word: str, q: int = 2) -> List[str]:
    """Sinh q-gram có padding để bắt đầu/kết thúc chuỗi cũng được đại diện."""
    pad = "$" * (q - 1)
    s = pad + word + pad
    return [s[i:i + q] for i in range(len(s) - q + 1)]


class QGramIndex:
    def __init__(self, words: Iterable[str], q: int = 2):
        self.q = q
        self.posting: Dict[str, List[str]] = defaultdict(list)
        self.by_len: Dict[int, List[str]] = defaultdict(list)
        self.words: List[str] = []
        for w in words:
            self.words.append(w)
            self.by_len[len(w)].append(w)
            for g in set(qgrams(w, q)):     # set để tránh đếm trùng ở posting
                self.posting[g].append(w)

    def candidates(self, query: str, k: int) -> List[str]:
        """Trả về danh sách từ điển có khả năng edit dist <= k với query."""
        q = self.q
        query_grams = qgrams(query, q)
        n_q = len(query_grams)

        # 1) Ứng viên thô: mọi từ chia sẻ ít nhất 1 q-gram với query
        counter: Counter = Counter()
        seen_in_gram: Set[Tuple[str, str]] = set()   # tránh cùng gram lặp
        # Vì posting đã đại diện tập unique per word, ta có thể đếm trực tiếp
        # số q-gram khác nhau của query xuất hiện trong mỗi word.
        query_unique_grams = set(query_grams)
        for g in query_unique_grams:
            for w in self.posting.get(g, ()):
                counter[w] += 1

        # 2) Bổ đề q-gram: số q-gram chung >= max(len_q, len_w) - q + 1 - q*k
        # (ở đây đếm theo set để đơn giản; ngưỡng chặt hơn 1 chút vẫn OK)
        cands: List[str] = []
        len_q = len(query)
        for w, cnt in counter.items():
            if abs(len(w) - len_q) > k:
                continue
            n_w = len(qgrams(w, q))  # = len(w) + q - 1  (không cần lưu)
            threshold = max(n_q, n_w) - q + 1 - q * k
            if cnt >= threshold:
                cands.append(w)
        return cands


# ---------- 3) Suggestion engine (baseline vs. hashed) -------------------------

def suggest_baseline(query: str, dictionary: List[str], top_k: int = 5) -> List[Tuple[str, int]]:
    """Duyệt toàn bộ từ điển, tính edit distance đầy đủ."""
    scored = [(w, edit_distance(query, w)) for w in dictionary]
    scored.sort(key=lambda x: (x[1], x[0]))
    return scored[:top_k]


def suggest_bounded(query: str, dictionary: List[str], k: int, top_k: int = 5) -> List[Tuple[str, int]]:
    """Duyệt toàn bộ từ điển nhưng dùng DP-bounded (cắt sớm khi > k)."""
    kept: List[Tuple[str, int]] = []
    for w in dictionary:
        d = edit_distance_bounded(query, w, k)
        if d <= k:
            kept.append((w, d))
    kept.sort(key=lambda x: (x[1], x[0]))
    return kept[:top_k]


def suggest_hashed(query: str, index: QGramIndex, k: int, top_k: int = 5) -> List[Tuple[str, int]]:
    """Lọc ứng viên bằng q-gram index, sau đó DP-bounded."""
    cands = index.candidates(query, k)
    kept: List[Tuple[str, int]] = []
    for w in cands:
        d = edit_distance_bounded(query, w, k)
        if d <= k:
            kept.append((w, d))
    kept.sort(key=lambda x: (x[1], x[0]))
    return kept[:top_k]


if __name__ == "__main__":
    words = ["receive", "believe", "occurred", "separate", "definitely",
             "accommodate", "environment", "government", "independent",
             "misspell", "necessary", "occasion", "privilege", "questionnaire",
             "recommend", "rhythm", "surprise", "tomorrow", "until", "weird"]
    idx = QGramIndex(words, q=2)
    for q in ["recieve", "seperete", "occured", "rythm", "priviledge"]:
        base = suggest_baseline(q, words, top_k=3)
        hashed = suggest_hashed(q, idx, k=2, top_k=3)
        print(f"{q:15} baseline={base}  hashed={hashed}")
