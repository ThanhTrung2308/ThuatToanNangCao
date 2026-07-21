# Đề tài 9 — Sửa lỗi chính tả / Edit Distance

Mã nguồn cho tiểu luận cuối kỳ môn **Thuật toán Nâng cao (CSE586) — Lớp CHK33**.

## Cấu trúc

```
dt09/
├── src/
│   ├── edit_distance.py     # DP đầy đủ, DP tối ưu bộ nhớ, DP có ngưỡng cắt
│   ├── hashing_bucket.py    # QGramIndex (universal hashing), 3 hàm suggest
│   ├── experiment.py        # Chạy benchmark & sinh biểu đồ
│   └── README.md
├── data/
│   ├── misspellings.csv     # 30 cặp (wrong,correct) – Birkbeck-style
│   ├── wordlist_1k.txt      # từ điển nhỏ 100 từ (kiểm thử nhanh)
│   ├── large_dict.txt       # từ điển ~170k từ (american-english-large)
│   └── note.json            # meta
└── results/                 # sinh ra sau khi chạy experiment.py
    ├── benchmark.csv
    ├── time_vs_dictsize.png
    ├── dpcalls_vs_dictsize.png
    ├── accuracy.png
    └── demo_suggestions.txt
```

## Yêu cầu

- Python ≥ 3.9
- `matplotlib` (chỉ dùng khi chạy `experiment.py` để sinh biểu đồ)

Cài đặt:
```bash
pip install matplotlib
```

## Cách chạy

**Kiểm thử nhanh các hàm edit distance:**
```bash
cd src
python3 edit_distance.py       # in ra 7 test case đã pass
python3 hashing_bucket.py      # in top-3 gợi ý của 5 từ sai
```

**Chạy toàn bộ thực nghiệm (benchmark + biểu đồ):**
```bash
cd src
python3 experiment.py
```
Kết quả sẽ ghi vào `../results/`.

Kịch bản mặc định:
- Dictionary lấy từ `/usr/share/dict/american-english-large` (~170k từ, đã copy sẵn thành `data/large_dict.txt`).
- Chạy trên các kích thước 1k / 5k / 10k / 50k / 100k / full.
- Query = 30 cặp trong `misspellings.csv`.
- Ngưỡng edit `k = 2`.

## Ba phương án so sánh

| # | Tên | Kỹ thuật | Chương liên quan |
|---|-----|----------|-------------------|
| A | `baseline` | DP đầy đủ, duyệt toàn bộ từ điển | Ch. 3 – Quy hoạch động |
| B | `bounded`  | DP có ngưỡng cắt sớm khi dist > k, duyệt toàn bộ | Ch. 3 (nâng cấp) |
| C | `hashed`   | q-gram index (universal hashing) lọc ứng viên, rồi bounded-DP | Ch. 6 – Hàm băm |

## Kết quả tóm tắt

Trên từ điển ~130 000 từ, đo trung bình / truy vấn:

| Phương án | Thời gian (ms) | Số lần gọi DP | Top-1 acc |
|-----------|----------------|---------------|-----------|
| Baseline  | 1 465.8        | 130 792       | 63%       |
| Bounded   | 342.4          | 130 792       | 63%       |
| **Hashed**| **74.2** (~20× nhanh hơn) | **362** (giảm 360×) | 63% |

Độ chính xác giữ nguyên — cùng đưa ra top-1/top-3 đúng.

## Ghi chú thực nghiệm

- Từ điển càng lớn thì top-1 accuracy giảm vì có nhiều từ hợp lệ khác cùng edit distance nhỏ (ví dụ `until` → có cả `untill` không có trong dict và một số từ dài 5 chữ khác có dist=1). Đây là hiện tượng "collision" thực tế của bài toán suggest, không phải lỗi thuật toán — cả 3 phương án đều bị y hệt.
- Với những từ dài (`accommodate`, `questionnaire`, `perseverance`, `pronunciation`, `misspell`, `harass`) độ chính xác top-3 vẫn duy trì cao vì ít từ có cùng multiset chữ cái.
- Có thể mở rộng: thêm bộ nhớ đệm bigram cho mỗi từ (đã dùng `set` trong posting để tránh trùng), hoặc dùng Rabin-Karp / MinHash cho từ điển hàng triệu từ.
