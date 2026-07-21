"""
edit_distance.py
================
Cài đặt các phương án tính Edit Distance (Levenshtein) cho Đề tài 9.

- edit_distance_full(s, t):       DP đầy đủ O(m*n) thời gian, O(m*n) bộ nhớ (dùng khi cần truy vết).
- edit_distance(s, t):            DP O(m*n) thời gian, O(min(m,n)) bộ nhớ (chỉ 2 hàng).
- edit_distance_bounded(s, t, k): DP có ngưỡng cắt (early-exit) — trả về min(dist, k+1).
                                  Nhanh hơn nhiều khi ta chỉ cần biết "dist <= k?".
"""

from typing import List


def edit_distance_full(s: str, t: str) -> int:
    """DP cổ điển với bảng đầy đủ. O(m*n) thời gian & bộ nhớ."""
    m, n = len(s), len(t)
    if m == 0:
        return n
    if n == 0:
        return m
    dp: List[List[int]] = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        si = s[i - 1]
        row_i = dp[i]
        row_im1 = dp[i - 1]
        for j in range(1, n + 1):
            if si == t[j - 1]:
                row_i[j] = row_im1[j - 1]
            else:
                row_i[j] = 1 + min(row_im1[j], row_i[j - 1], row_im1[j - 1])
    return dp[m][n]


def edit_distance(s: str, t: str) -> int:
    """DP tối ưu bộ nhớ: chỉ giữ 2 hàng, O(min(m,n)) bộ nhớ."""
    if len(s) < len(t):
        s, t = t, s  # đảm bảo |t| <= |s|
    m, n = len(s), len(t)
    if n == 0:
        return m
    prev = list(range(n + 1))
    curr = [0] * (n + 1)
    for i in range(1, m + 1):
        curr[0] = i
        si = s[i - 1]
        for j in range(1, n + 1):
            if si == t[j - 1]:
                curr[j] = prev[j - 1]
            else:
                curr[j] = 1 + min(prev[j], curr[j - 1], prev[j - 1])
        prev, curr = curr, prev
    return prev[n]


def edit_distance_bounded(s: str, t: str, k: int) -> int:
    """DP có ngưỡng cắt k. Nếu dist(s,t) > k, trả về k+1 (không tính tiếp).

    Nguyên lý:
      1. Cắt sớm theo hiệu độ dài: nếu ||s|-|t|| > k thì dist > k luôn.
      2. Chỉ tính các ô (i,j) với |i-j| <= k (dải chéo width = 2k+1).
      3. Sau mỗi hàng, nếu min(row) > k => trả về k+1.
    Độ phức tạp: O((k+1) * min(m,n)) — rất nhanh khi k nhỏ.
    """
    if abs(len(s) - len(t)) > k:
        return k + 1
    if len(s) < len(t):
        s, t = t, s
    m, n = len(s), len(t)
    INF = k + 1
    prev = [j if j <= k else INF for j in range(n + 1)]
    curr = [0] * (n + 1)
    for i in range(1, m + 1):
        curr[0] = i if i <= k else INF
        # chỉ duyệt cột trong dải chéo [i-k, i+k]
        lo = max(1, i - k)
        hi = min(n, i + k)
        # phần ngoài dải đặt = INF
        for j in range(1, lo):
            curr[j] = INF
        for j in range(hi + 1, n + 1):
            curr[j] = INF
        si = s[i - 1]
        row_min = curr[0]
        for j in range(lo, hi + 1):
            if si == t[j - 1]:
                val = prev[j - 1]
            else:
                a = prev[j] if j <= n else INF
                b = curr[j - 1]
                c = prev[j - 1]
                val = 1 + min(a, b, c)
            if val > INF:
                val = INF
            curr[j] = val
            if val < row_min:
                row_min = val
        if row_min > k:
            return k + 1
        prev, curr = curr, prev
    return prev[n] if prev[n] <= k else k + 1


if __name__ == "__main__":
    # kiểm thử nhanh
    tests = [
        ("kitten", "sitting", 3),
        ("flaw", "lawn", 2),
        ("intention", "execution", 5),
        ("", "abc", 3),
        ("abc", "abc", 0),
        ("recieve", "receive", 2),      # transpose (ie->ei) = 2 edit
        ("seperete", "separate", 2),
    ]
    for s, t, expected in tests:
        d1 = edit_distance_full(s, t)
        d2 = edit_distance(s, t)
        d3 = edit_distance_bounded(s, t, 5)
        ok = d1 == d2 == expected and d3 == min(expected, 6)
        print(f"{s!r:15} vs {t!r:15}  full={d1} opt={d2} bounded(k=5)={d3}  expected={expected}  {'OK' if ok else 'FAIL'}")
