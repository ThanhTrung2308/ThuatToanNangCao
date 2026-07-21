"""
demo.py — Ứng dụng GUI demo cho Đề tài 9 (Sửa lỗi chính tả / Edit Distance)
==========================================================================

Ứng dụng có giao diện đồ họa đơn giản, dùng thư viện chuẩn Tkinter
(không cần cài thêm gói ngoài).

Chức năng:
  • Nạp từ điển từ file (mặc định large_dict.txt hoặc wordlist_1k.txt).
  • Người dùng gõ 1 từ vào ô nhập -> bấm "Kiểm tra" (hoặc Enter).
  • Nếu từ có trong từ điển -> báo "đúng chính tả".
  • Nếu sai -> hiển thị SONG SONG 2 bảng gợi ý:
        (A) Baseline : quét toàn bộ từ điển, DP đầy đủ.
        (B) Hashed   : QGramIndex + bounded DP.
    Kèm thời gian chạy (ms) và tỉ số tăng tốc.

Cách chạy:
    cd src
    python3 demo.py                     # dùng từ điển mặc định
    python3 demo.py --dict my_dict.txt  # từ điển tự chọn
    python3 demo.py --k 3               # tăng ngưỡng edit distance
"""

import argparse
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from edit_distance import edit_distance, edit_distance_bounded
from hashing_bucket import (QGramIndex, suggest_baseline, suggest_hashed,
                            qgrams)


# ---------------------------------------------------------------------------
# Các tuỳ chọn từ điển mặc định (thử theo thứ tự, cái nào tồn tại thì dùng)
# ---------------------------------------------------------------------------
DEFAULT_DICT_CANDIDATES = [
    Path(__file__).resolve().parent.parent / "data" / "large_dict.txt",
    Path("/usr/share/dict/american-english-large"),
    Path("/usr/share/dict/american-english"),
    Path("/usr/share/dict/words"),
    Path(__file__).resolve().parent.parent / "data" / "wordlist_1k.txt",
]


def load_dict(path: Path):
    """Nạp từ điển: mỗi dòng 1 từ, chỉ giữ từ toàn chữ cái, loại trùng."""
    words = []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            w = line.strip().lower()
            if w and w.isalpha():
                words.append(w)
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
    return None


# ===========================================================================
#                           ỨNG DỤNG GUI CHÍNH
# ===========================================================================
class SpellCheckerApp(tk.Tk):
    """Ứng dụng Tkinter đơn giản cho spell-checker."""

    # Bảng màu
    COLOR_BG        = "#f4f6fb"
    COLOR_CARD      = "#ffffff"
    COLOR_PRIMARY   = "#2563eb"
    COLOR_OK        = "#16a34a"
    COLOR_ERR       = "#dc2626"
    COLOR_MUTED     = "#64748b"
    COLOR_ACCENT    = "#f59e0b"

    def __init__(self, dict_path: Path, k: int = 2, top_k: int = 5):
        super().__init__()
        self.title("Spell-checker Demo — Đề tài 9 (Edit Distance)")
        self.geometry("880x600")
        self.minsize(760, 520)
        self.configure(bg=self.COLOR_BG)

        self.k = k
        self.top_k = top_k
        self.dict_path = dict_path

        # Các biến sẽ được khởi tạo sau khi load từ điển
        self.dictionary = []
        self.dict_set = set()
        self.index = None

        self._build_style()
        self._build_ui()

        # Nạp từ điển ở luồng phụ để không kẹt giao diện
        self.after(100, lambda: self._load_dictionary_async(dict_path))

    # --------------------------- STYLE / THEME -----------------------------
    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TFrame", background=self.COLOR_BG)
        style.configure("Card.TFrame", background=self.COLOR_CARD)
        style.configure("TLabel", background=self.COLOR_BG, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=self.COLOR_CARD, font=("Segoe UI", 10))
        style.configure("Title.TLabel",
                        background=self.COLOR_BG,
                        font=("Segoe UI", 16, "bold"),
                        foreground="#0f172a")
        style.configure("Sub.TLabel",
                        background=self.COLOR_BG,
                        font=("Segoe UI", 9),
                        foreground=self.COLOR_MUTED)
        style.configure("Section.TLabel",
                        background=self.COLOR_CARD,
                        font=("Segoe UI", 11, "bold"),
                        foreground=self.COLOR_PRIMARY)
        style.configure("Primary.TButton",
                        font=("Segoe UI", 10, "bold"),
                        padding=8)
        style.configure("TEntry", padding=6)

    # ------------------------------ UI -------------------------------------
    def _build_ui(self):
        # ----- HEADER -----
        header = ttk.Frame(self, style="TFrame")
        header.pack(fill="x", padx=18, pady=(16, 8))

        ttk.Label(header,
                  text="🔤 Spell-checker Demo",
                  style="Title.TLabel").pack(anchor="w")
        ttk.Label(header,
                  text="So sánh Baseline DP vs Q-gram Hash + Bounded DP  |  "
                       "Đề tài 9 — Thuật toán Nâng cao",
                  style="Sub.TLabel").pack(anchor="w")

        # ----- KHUNG NHẬP -----
        input_card = ttk.Frame(self, style="Card.TFrame", padding=14)
        input_card.pack(fill="x", padx=18, pady=8)

        row = ttk.Frame(input_card, style="Card.TFrame")
        row.pack(fill="x")

        ttk.Label(row, text="Nhập từ:",
                  style="Card.TLabel",
                  font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 8))

        self.entry_var = tk.StringVar()
        self.entry = ttk.Entry(row, textvariable=self.entry_var,
                               font=("Consolas", 13), width=28)
        self.entry.pack(side="left", ipady=4)
        self.entry.bind("<Return>", lambda e: self.on_check())

        self.btn_check = ttk.Button(row, text="Kiểm tra",
                                    style="Primary.TButton",
                                    command=self.on_check)
        self.btn_check.pack(side="left", padx=8)

        self.btn_clear = ttk.Button(row, text="Xoá",
                                    command=self.on_clear)
        self.btn_clear.pack(side="left")

        self.btn_visualize = ttk.Button(row, text="🔬 Xem từng bước thuật toán",
                                        command=self.on_visualize)
        self.btn_visualize.pack(side="left", padx=(8, 0))

        # Menu file để đổi từ điển
        menubar = tk.Menu(self)
        m_file = tk.Menu(menubar, tearoff=0)
        m_file.add_command(label="Mở từ điển khác...", command=self.on_open_dict)
        m_file.add_separator()
        m_file.add_command(label="Thoát", command=self.destroy)
        menubar.add_cascade(label="Tệp", menu=m_file)

        m_help = tk.Menu(menubar, tearoff=0)
        m_help.add_command(label="Giới thiệu", command=self._show_about)
        menubar.add_cascade(label="Trợ giúp", menu=m_help)
        self.config(menu=menubar)

        # ----- VERDICT (kết quả tổng quát) -----
        self.verdict_var = tk.StringVar(value="Chưa có truy vấn nào.")
        self.verdict_label = tk.Label(self,
                                      textvariable=self.verdict_var,
                                      bg=self.COLOR_BG,
                                      fg=self.COLOR_MUTED,
                                      font=("Segoe UI", 11, "bold"),
                                      anchor="w",
                                      padx=18)
        self.verdict_label.pack(fill="x", pady=(4, 4))

        # ----- KHUNG KẾT QUẢ SO SÁNH -----
        results = ttk.Frame(self, style="TFrame")
        results.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        results.columnconfigure(0, weight=1, uniform="col")
        results.columnconfigure(1, weight=1, uniform="col")
        results.rowconfigure(0, weight=1)

        self.card_base = self._build_result_card(
            results, title="(A) Baseline DP",
            subtitle="Quét toàn bộ từ điển, DP đầy đủ")
        self.card_base.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.card_hash = self._build_result_card(
            results, title="(B) Q-gram Hash + Bounded DP",
            subtitle="Lọc ứng viên rồi mới chạy DP")
        self.card_hash.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # ----- SPEEDUP -----
        self.speedup_var = tk.StringVar(value="")
        self.speedup_label = tk.Label(self, textvariable=self.speedup_var,
                                      bg=self.COLOR_BG,
                                      fg=self.COLOR_ACCENT,
                                      font=("Segoe UI", 11, "bold"))
        self.speedup_label.pack(pady=(0, 4))

        # ----- STATUS BAR -----
        self.status_var = tk.StringVar(value="Đang khởi tạo…")
        status = tk.Label(self, textvariable=self.status_var,
                          bg="#e2e8f0", fg="#0f172a",
                          anchor="w", padx=12, pady=4,
                          font=("Segoe UI", 9))
        status.pack(fill="x", side="bottom")

        # Ban đầu vô hiệu hoá nút check cho đến khi load xong từ điển
        self.btn_check.state(["disabled"])
        self.btn_visualize.state(["disabled"])
        self.entry.state(["disabled"])

    def _build_result_card(self, parent, title, subtitle):
        card = ttk.Frame(parent, style="Card.TFrame", padding=12)
        header = ttk.Frame(card, style="Card.TFrame")
        header.pack(fill="x")

        ttk.Label(header, text=title, style="Section.TLabel").pack(anchor="w")
        ttk.Label(header, text=subtitle,
                  style="Card.TLabel",
                  foreground=self.COLOR_MUTED,
                  font=("Segoe UI", 9)).pack(anchor="w")

        time_var = tk.StringVar(value="⏱  — ms")
        time_lbl = tk.Label(card, textvariable=time_var,
                            bg=self.COLOR_CARD,
                            fg=self.COLOR_PRIMARY,
                            font=("Consolas", 11, "bold"),
                            anchor="w")
        time_lbl.pack(fill="x", pady=(6, 4))

        # Treeview: bảng gợi ý
        cols = ("rank", "word", "dist")
        tree = ttk.Treeview(card, columns=cols, show="headings", height=8)
        tree.heading("rank", text="#")
        tree.heading("word", text="Từ gợi ý")
        tree.heading("dist", text="Edit dist")
        tree.column("rank", width=40, anchor="center")
        tree.column("word", width=200, anchor="w")
        tree.column("dist", width=80, anchor="center")
        tree.pack(fill="both", expand=True)

        # Lưu tham chiếu để cập nhật sau
        card.time_var = time_var
        card.tree = tree
        return card

    # ------------------------- Nạp từ điển bất đồng bộ ---------------------
    def _load_dictionary_async(self, path: Path):
        self.status_var.set(f"Đang nạp từ điển: {path} …")

        def worker():
            try:
                t0 = time.perf_counter()
                dictionary = load_dict(path)
                t_load = time.perf_counter() - t0

                t0 = time.perf_counter()
                index = QGramIndex(dictionary, q=2)
                t_idx = time.perf_counter() - t0
            except Exception as e:                       # noqa
                self.after(0, lambda: self._on_load_failed(e))
                return

            self.after(0, lambda: self._on_load_done(
                dictionary, index, t_load, t_idx, path))

        threading.Thread(target=worker, daemon=True).start()

    def _on_load_done(self, dictionary, index, t_load, t_idx, path):
        self.dictionary = dictionary
        self.dict_set = set(dictionary)
        self.index = index
        self.dict_path = path

        self.status_var.set(
            f"Từ điển: {path.name}  |  {len(dictionary):,} từ  |  "
            f"nạp {t_load:.2f}s, index {t_idx:.2f}s  |  k = {self.k}, top-{self.top_k}"
        )
        self.btn_check.state(["!disabled"])
        self.btn_visualize.state(["!disabled"])
        self.entry.state(["!disabled"])
        self.entry.focus_set()

    def _on_load_failed(self, e):
        self.status_var.set(f"LỖI nạp từ điển: {e}")
        messagebox.showerror("Không nạp được từ điển", str(e))

    # ----------------------------- Sự kiện ---------------------------------
    def on_open_dict(self):
        path = filedialog.askopenfilename(
            title="Chọn tệp từ điển",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        self.btn_check.state(["disabled"])
        self.entry.state(["disabled"])
        self._load_dictionary_async(Path(path))

    def on_clear(self):
        self.entry_var.set("")
        self.verdict_var.set("Chưa có truy vấn nào.")
        self.verdict_label.configure(fg=self.COLOR_MUTED)
        self.speedup_var.set("")
        for card in (self.card_base, self.card_hash):
            card.time_var.set("⏱  — ms")
            for i in card.tree.get_children():
                card.tree.delete(i)
        self.entry.focus_set()

    def on_check(self):
        if self.index is None:
            return
        query = self.entry_var.get().strip().lower()
        if not query:
            self.verdict_var.set("⚠  Hãy nhập một từ trước khi kiểm tra.")
            self.verdict_label.configure(fg=self.COLOR_ERR)
            return

        # Xoá kết quả cũ
        for card in (self.card_base, self.card_hash):
            for i in card.tree.get_children():
                card.tree.delete(i)
            card.time_var.set("⏱  — ms")
        self.speedup_var.set("")

        # Trường hợp: từ đã đúng chính tả
        if query in self.dict_set:
            self.verdict_var.set(f"✔  '{query}' đúng chính tả (có trong từ điển).")
            self.verdict_label.configure(fg=self.COLOR_OK)
            return

        self.verdict_var.set(
            f"✗  '{query}' KHÔNG có trong từ điển — đang tìm gợi ý…")
        self.verdict_label.configure(fg=self.COLOR_ERR)
        self.update_idletasks()

        # Chạy 2 phương án
        try:
            t0 = time.perf_counter()
            base = suggest_baseline(query, self.dictionary, top_k=self.top_k)
            t_base = (time.perf_counter() - t0) * 1000

            t0 = time.perf_counter()
            hashed = suggest_hashed(query, self.index, k=self.k, top_k=self.top_k)
            t_hash = (time.perf_counter() - t0) * 1000
        except Exception as e:                           # noqa
            messagebox.showerror("Lỗi khi tính toán", str(e))
            return

        self._fill_card(self.card_base, base, t_base)
        self._fill_card(self.card_hash, hashed, t_hash)

        if t_hash > 0:
            speedup = t_base / t_hash
            self.speedup_var.set(
                f"⚡ Q-gram Hash nhanh hơn Baseline khoảng {speedup:.1f}× "
                f"(tiết kiệm {max(0.0, t_base - t_hash):.1f} ms)"
            )
        else:
            self.speedup_var.set("⚡ Q-gram Hash chạy gần như tức thời.")

    def _fill_card(self, card, suggestions, elapsed_ms):
        card.time_var.set(f"⏱  {elapsed_ms:.2f} ms")
        if not suggestions:
            card.tree.insert("", "end",
                             values=("—", "(không có gợi ý trong ngưỡng)", "—"))
            return
        for i, (w, d) in enumerate(suggestions, 1):
            card.tree.insert("", "end", values=(i, w, d))

    # -------------------------- Visualize ----------------------------------
    def on_visualize(self):
        if self.index is None:
            return
        query = self.entry_var.get().strip().lower()
        if not query:
            messagebox.showwarning("Chưa có từ",
                                   "Hãy nhập một từ trước khi xem từng bước.")
            return
        AlgorithmVisualizer(self, query, self.dictionary, self.dict_set,
                            self.index, k=self.k, top_k=self.top_k)

    # ------------------------------ Khác -----------------------------------
    def _show_about(self):
        messagebox.showinfo(
            "Giới thiệu",
            "Spell-checker Demo — Đề tài 9\n"
            "Thuật toán Nâng cao (CSE586)\n\n"
            "So sánh 2 phương án gợi ý từ:\n"
            "  • Baseline DP (quét toàn bộ từ điển)\n"
            "  • Q-gram Hash + Bounded DP\n\n"
            f"Từ điển hiện tại: {self.dict_path.name}\n"
            f"Ngưỡng k = {self.k}, top-{self.top_k}"
        )


# ===========================================================================
#         CỬĐA SỔ VISUALIZE TẮNG BƯỚC CỦA THUẬT TOÁN
# ===========================================================================
class AlgorithmVisualizer(tk.Toplevel):
    """Cửa sổ hiển thị trực quan các bước của cả 2 thuật toán.

    Tab 1 — Baseline DP:
        + Cho phép chọn 1 từ candidate trong từ điển.
        + Vẽ bảng DP m x n, tô màu từng ô:
            - xanh lục   : ký tự khớp (khi s[i]==t[j])
            - vàng      : thay ký tự (tại phép min lấy từ dp[i-1][j-1])
            - hoa cà    : chèn / xóa (lấy từ dp[i][j-1] hoặc dp[i-1][j])
        + Buộc từng bước → highlight từng ô, giải thích chi tiết.

    Tab 2 — Q-gram Hash:
        Bước 1: Sinh bigram của query.
        Bước 2: Tra posting list từng bigram → từ nào được "nhắc" nhiều nhất.
        Bước 3: Lọc theo độ dài (||q|−|w|| ≤ k).
        Bước 4: Lọc theo bổ đề q-gram (đếm bigram chung ≥ ngưỡng).
        Bước 5: Chạy bounded DP trên các ứng viên sống sót.
    """

    # Màu cho DP matrix
    C_MATCH  = "#bbf7d0"   # xanh lục nhạt – ký tự khớp
    C_REPL   = "#fde68a"   # vàng – thay
    C_INS    = "#fbcfe8"   # hồng – chèn
    C_DEL    = "#bfdbfe"   # xanh dương – xóa
    C_CUR    = "#f97316"   # cam đậm – ô hiện tại
    C_BORDER = "#94a3b8"

    def __init__(self, master, query, dictionary, dict_set, index, k, top_k):
        super().__init__(master)
        self.title(f"🔬 Các bước thuật toán — truy vấn: '{query}'")
        self.geometry("1080x820")
        self.minsize(900, 600)
        self.configure(bg="#f4f6fb")

        self.query = query
        self.dictionary = dictionary
        self.dict_set = dict_set
        self.index = index
        self.k = k
        self.top_k = top_k

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_dp = ttk.Frame(nb)
        self.tab_hash = ttk.Frame(nb)
        nb.add(self.tab_dp, text="  1. Baseline DP (Wagner–Fischer)  ")
        nb.add(self.tab_hash, text="  2. Q-gram Hash + Bounded DP  ")

        self._build_dp_tab()
        self._build_hash_tab()

    # =====================================================================
    #                        TAB 1  –  BASELINE DP
    # =====================================================================
    def _build_dp_tab(self):
        top = ttk.Frame(self.tab_dp)
        top.pack(fill="x", padx=8, pady=8)

        tk.Label(top, text="So khớp", bg="#f4f6fb",
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Label(top, text=f" '{self.query}' ", bg="#f4f6fb",
                 fg="#dc2626", font=("Consolas", 12, "bold")).pack(side="left")
        tk.Label(top, text=" với từ candidate:", bg="#f4f6fb",
                 font=("Segoe UI", 10, "bold")).pack(side="left")

        # Gợi ý mặc định: từ gần nhất theo baseline
        self.cand_var = tk.StringVar()
        default_cand = self._auto_pick_candidate()
        self.cand_var.set(default_cand)

        entry = ttk.Entry(top, textvariable=self.cand_var,
                          font=("Consolas", 12), width=20)
        entry.pack(side="left", padx=6)

        ttk.Button(top, text="Vẽ bảng DP",
                   command=self._render_dp).pack(side="left", padx=4)
        self.btn_step_dp = ttk.Button(top, text="▶  Bước tiếp theo",
                                      command=self._dp_step)
        self.btn_step_dp.pack(side="left", padx=4)
        ttk.Button(top, text="⏩  Chạy hết",
                   command=self._dp_run_all).pack(side="left", padx=4)
        self.btn_trace = ttk.Button(top, text="🔙  Truy vết",
                                    command=self._dp_traceback)
        self.btn_trace.pack(side="left", padx=4)

        # Vùng chứa bảng DP + panel truy vết
        body = tk.Frame(self.tab_dp, bg="#f4f6fb")
        body.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        wrap = tk.Frame(body, bg="#ffffff", relief="solid", bd=1)
        wrap.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.dp_canvas = tk.Canvas(wrap, bg="#ffffff", highlightthickness=0)
        self.dp_canvas.pack(fill="both", expand=True, padx=6, pady=6)

        # Panel truy vết bên phải
        trace_wrap = tk.Frame(body, bg="#ffffff", relief="solid", bd=1)
        trace_wrap.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        tk.Label(trace_wrap, text="Truy vết — chuỗi thao tác tối ưu",
                 bg="#1a3a67", fg="#ffffff",
                 font=("Segoe UI", 10, "bold"),
                 padx=8, pady=4).pack(fill="x")

        trace_cols = ("step", "op", "src", "dst")
        self.trace_tree = ttk.Treeview(trace_wrap, columns=trace_cols,
                                       show="headings", height=14)
        self.trace_tree.heading("step", text="#")
        self.trace_tree.heading("op",   text="Thao tác")
        self.trace_tree.heading("src",  text="Sau bước")
        self.trace_tree.heading("dst",  text="Chi phí")
        self.trace_tree.column("step", width=30,  anchor="center")
        self.trace_tree.column("op",   width=110, anchor="w")
        self.trace_tree.column("src",  width=140, anchor="w")
        self.trace_tree.column("dst",  width=55,  anchor="center")
        # màu từng loại thao tác
        self.trace_tree.tag_configure("match", background=self.C_MATCH)
        self.trace_tree.tag_configure("repl",  background=self.C_REPL)
        self.trace_tree.tag_configure("ins",   background=self.C_INS)
        self.trace_tree.tag_configure("del",   background=self.C_DEL)
        self.trace_tree.pack(fill="both", expand=True, padx=6, pady=6)

        self.trace_summary = tk.Label(trace_wrap, text="",
                                      bg="#ffffff", fg="#0f172a",
                                      font=("Segoe UI", 9), anchor="w",
                                      justify="left", wraplength=350)
        self.trace_summary.pack(fill="x", padx=6, pady=(0, 6))

        # Legend + giải thích
        legend = tk.Frame(self.tab_dp, bg="#f4f6fb")
        legend.pack(fill="x", padx=8, pady=(0, 4))
        for c, txt in [(self.C_MATCH, "khớp (miễn phí)"),
                       (self.C_REPL,  "thay"),
                       (self.C_INS,   "chèn"),
                       (self.C_DEL,   "xóa"),
                       (self.C_CUR,   "ô đang tính")]:
            sw = tk.Frame(legend, bg=c, width=16, height=16,
                          highlightbackground=self.C_BORDER, highlightthickness=1)
            sw.pack(side="left", padx=(6, 3))
            sw.pack_propagate(False)
            tk.Label(legend, text=txt, bg="#f4f6fb",
                     font=("Segoe UI", 9)).pack(side="left")

        self.dp_expl = tk.Label(self.tab_dp, text="",
                                bg="#f4f6fb", fg="#0f172a",
                                font=("Segoe UI", 10), anchor="w",
                                justify="left", wraplength=980)
        self.dp_expl.pack(fill="x", padx=8, pady=(4, 8))

        # vẽ lần đầu
        self._render_dp()

    def _auto_pick_candidate(self):
        """Lấy từ candidate mặc định: từ gần nhất theo hashed suggest."""
        try:
            res = suggest_hashed(self.query, self.index, k=self.k, top_k=1)
            if res:
                return res[0][0]
        except Exception:                                # noqa
            pass
        # fallback: từ đầu tiên trong từ điển có cùng độ dài
        for w in self.dictionary:
            if len(w) == len(self.query):
                return w
        return self.dictionary[0] if self.dictionary else ""

    def _render_dp(self):
        """Khởi tạo bảng DP trống, m chỉ cột biên."""
        self.s = self.query                # hàng
        self.t = self.cand_var.get().strip().lower()   # cột
        if not self.t:
            self.dp_expl.configure(text="Hãy nhập từ candidate.")
            return
        m, n = len(self.s), len(self.t)
        self.dp = [[None]*(n+1) for _ in range(m+1)]
        for i in range(m+1):
            self.dp[i][0] = i
        for j in range(n+1):
            self.dp[0][j] = j
        self.dp_i = 1   # hàng đang chưa tính
        self.dp_j = 1
        self.trace_path = None   # chưa truy vết

        # xóa bảng truy vết cũ
        for row in self.trace_tree.get_children():
            self.trace_tree.delete(row)
        self.trace_summary.configure(text="Chạy xong DP rồi bấm '🔙 Truy vết' "
                                          "để xem chuỗi thao tác.")

        self.btn_step_dp.state(["!disabled"])
        self.btn_trace.state(["disabled"])
        self._draw_dp_grid()
        self.dp_expl.configure(
            text=f"Khởi tạo: hàng 0 = 0..{n}, cột 0 = 0..{m} "
                 f"(chi phí để biến chuỗi rỗng đến '{self.s}' / '{self.t}'). "
                 f"Nhấn ‘Bước tiếp theo’ để điền từng ô.")

    def _draw_dp_grid(self, highlight=None):
        c = self.dp_canvas
        c.delete("all")
        m, n = len(self.s), len(self.t)

        cw = min(48, max(28, 560 // max(n+2, 6)))
        ch = min(38, max(24, 380 // max(m+2, 6)))
        pad = 20

        # tiles top row (t)
        for j in range(n+1):
            x = pad + (j+1)*cw
            if j == 0:
                lbl = "ε"
            else:
                lbl = self.t[j-1]
            c.create_text(x + cw/2, pad + ch/2, text=lbl,
                          font=("Consolas", 12, "bold"), fill="#0f172a")

        for i in range(m+1):
            y = pad + ch + i*ch
            if i == 0:
                lbl = "ε"
            else:
                lbl = self.s[i-1]
            c.create_text(pad + cw/2, y + ch/2, text=lbl,
                          font=("Consolas", 12, "bold"), fill="#0f172a")

        # matrix cells
        for i in range(m+1):
            for j in range(n+1):
                x0 = pad + (j+1)*cw
                y0 = pad + ch + i*ch
                x1, y1 = x0 + cw, y0 + ch
                fill = "#ffffff"
                val = self.dp[i][j]
                if val is not None:
                    if i > 0 and j > 0:
                        # tô màu theo loại phép
                        if self.s[i-1] == self.t[j-1]:
                            fill = self.C_MATCH
                        else:
                            up   = self.dp[i-1][j]
                            left = self.dp[i][j-1]
                            diag = self.dp[i-1][j-1]
                            src_val = val - 1
                            if diag is not None and src_val == diag:
                                fill = self.C_REPL
                            elif left is not None and src_val == left:
                                fill = self.C_INS
                            elif up   is not None and src_val == up:
                                fill = self.C_DEL
                if highlight == (i, j):
                    fill = self.C_CUR
                c.create_rectangle(x0, y0, x1, y1,
                                   fill=fill, outline=self.C_BORDER)
                if val is not None:
                    fg = "#ffffff" if highlight == (i, j) else "#0f172a"
                    c.create_text(x0 + cw/2, y0 + ch/2, text=str(val),
                                  font=("Consolas", 12,
                                        "bold" if highlight == (i, j) else "normal"),
                                  fill=fg)

        # vẽ đường truy vết (nếu đã chạy)
        if getattr(self, "trace_path", None):
            def cell_center(i, j):
                x = pad + (j+1)*cw + cw/2
                y = pad + ch + i*ch + ch/2
                return x, y
            for (i0, j0), (i1, j1) in zip(self.trace_path, self.trace_path[1:]):
                x0, y0 = cell_center(i0, j0)
                x1, y1 = cell_center(i1, j1)
                c.create_line(x0, y0, x1, y1,
                              width=3, fill="#dc2626",
                              arrow="last", arrowshape=(10, 12, 4))
            # highlight điểm đầu/cuối
            for i, j in (self.trace_path[0], self.trace_path[-1]):
                x, y = cell_center(i, j)
                c.create_oval(x-cw/2+3, y-ch/2+3, x+cw/2-3, y+ch/2-3,
                              outline="#dc2626", width=2)

    def _dp_step(self):
        """Tính 1 ô dp[i][j] tiếp theo, giải thích."""
        m, n = len(self.s), len(self.t)
        if self.dp_i > m:
            self.dp_expl.configure(text=
                f"✅ Hoàn tất. Edit distance('{self.s}', '{self.t}') = "
                f"{self.dp[m][n]}. Ô (m,n) là kết quả.")
            self.btn_step_dp.state(["disabled"])
            return
        i, j = self.dp_i, self.dp_j
        if self.s[i-1] == self.t[j-1]:
            self.dp[i][j] = self.dp[i-1][j-1]
            expl = (f"Ô ({i},{j}): '{self.s[i-1]}' == '{self.t[j-1]}' → khớp, "
                    f"không tốn phép. dp[{i}][{j}] = dp[{i-1}][{j-1}] = "
                    f"{self.dp[i][j]}.")
        else:
            up   = self.dp[i-1][j]
            left = self.dp[i][j-1]
            diag = self.dp[i-1][j-1]
            best = min(up, left, diag)
            self.dp[i][j] = 1 + best
            if best == diag:
                op = f"thay '{self.s[i-1]}'→'{self.t[j-1]}'"
            elif best == left:
                op = f"chèn '{self.t[j-1]}'"
            else:
                op = f"xóa '{self.s[i-1]}'"
            expl = (f"Ô ({i},{j}): '{self.s[i-1]}' ≠ '{self.t[j-1]}' → tối ưu = {op}. "
                    f"dp[{i}][{j}] = 1 + min({up},{left},{diag}) = {self.dp[i][j]}.")

        self._draw_dp_grid(highlight=(i, j))
        self.dp_expl.configure(text=expl)

        # bước con trỏ
        self.dp_j += 1
        if self.dp_j > n:
            self.dp_j = 1
            self.dp_i += 1

    def _dp_run_all(self):
        m, n = len(self.s), len(self.t)
        while self.dp_i <= m:
            self._dp_step()
        self._draw_dp_grid()
        self.dp_expl.configure(text=
            f"✅ Hoàn tất. Edit distance('{self.s}', '{self.t}') = {self.dp[m][n]}. "
            f"Bấm '🔙 Truy vết' để xem dãy thao tác tối ưu.")
        self.btn_step_dp.state(["disabled"])
        self.btn_trace.state(["!disabled"])

    # ------------------------- TRUY VỪT (TRACEBACK) -----------------------
    def _dp_traceback(self):
        """Tái dựng chuỗi thao tác tối ưu bằng cách đi ngược từ (m, n) về (0, 0)."""
        m, n = len(self.s), len(self.t)
        if self.dp[m][n] is None:
            self.dp_expl.configure(text=
                "⚠ Bảng DP chưa được điền đầy đủ. Bấm 'Chạy hết' trước.")
            return

        path = [(m, n)]
        ops = []               # (op_type, description, cost)
        i, j = m, n
        while i > 0 or j > 0:
            if i > 0 and j > 0 and self.s[i-1] == self.t[j-1]:
                # bước khớp – không tốn phép
                ops.append(("match", f"giữ '{self.s[i-1]}'", 0))
                i, j = i-1, j-1
            else:
                cur = self.dp[i][j]
                diag = self.dp[i-1][j-1] if i > 0 and j > 0 else float("inf")
                up   = self.dp[i-1][j]   if i > 0 else float("inf")
                left = self.dp[i][j-1]   if j > 0 else float("inf")
                # phải có cur = 1 + best  (khi không khớp)
                # hoặc cur = 1 + up (khi j == 0), v.v.
                best = min(diag, up, left)
                if best == diag and i > 0 and j > 0:
                    ops.append(("repl", f"thay '{self.s[i-1]}' → '{self.t[j-1]}'", 1))
                    i, j = i-1, j-1
                elif best == up and i > 0:
                    ops.append(("del", f"xóa '{self.s[i-1]}'", 1))
                    i = i-1
                else:
                    ops.append(("ins", f"chèn '{self.t[j-1]}'", 1))
                    j = j-1
            path.append((i, j))

        path.reverse()
        ops.reverse()
        self.trace_path = path
        self._draw_dp_grid()

        # điền bảng bên phải
        for row in self.trace_tree.get_children():
            self.trace_tree.delete(row)

        # mô phỏng chuỗi từng bước: bắt đầu từ self.s, sau mỗi thao tác
        # ta tái dựng chuỗi "đã khớp đến đâu" bằng cách đọc từ bảng path.
        # path[k] = (i, j) sau k bước  →  tiền tố đã xử lý: s[:i]  ~  t[:j].
        # Snapshot sau bước k = t[:j] + s[i:]  (phần biến đổi xong gồm đầu,
        # phần còn lại của source chờ xử lý).
        step_idx = 0
        total_cost = 0
        for (op_type, desc, cost), (i_after, j_after) in zip(ops, path[1:]):
            step_idx += 1
            total_cost += cost
            snapshot = self.t[:j_after] + self.s[i_after:]
            self.trace_tree.insert("", "end", tags=(op_type,),
                                    values=(step_idx, desc, snapshot, total_cost))

        # dòng tóm tắt
        n_match = sum(1 for o in ops if o[0] == "match")
        n_repl  = sum(1 for o in ops if o[0] == "repl")
        n_ins   = sum(1 for o in ops if o[0] == "ins")
        n_del   = sum(1 for o in ops if o[0] == "del")
        self.trace_summary.configure(text=
            f"'{self.s}' → '{self.t}':  {n_match} khớp, "
            f"{n_repl} thay, {n_ins} chèn, {n_del} xóa  →  "
            f"tổng chi phí = {total_cost} = edit distance.")
        self.dp_expl.configure(text=
            f"🔙 Truy vết: đường đỏ từ (0,0) đến ({m},{n}) chính là chuỗi thao "
            f"tác tối ưu. Bảng bên phải liệt kê từng thao tác và chuỗi trung gian "
            f"sau mỗi bước.")
        self.btn_trace.state(["disabled"])



    # =====================================================================
    #                       TAB 2  –  Q-GRAM HASH
    # =====================================================================
    def _build_hash_tab(self):
        from collections import Counter

        # cuộn được vì có 5 bước
        outer = tk.Frame(self.tab_hash, bg="#f4f6fb")
        outer.pack(fill="both", expand=True, padx=8, pady=8)
        canvas = tk.Canvas(outer, bg="#f4f6fb", highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical",
                                  command=canvas.yview)
        wrap = tk.Frame(canvas, bg="#f4f6fb")
        wrap.bind("<Configure>",
                  lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=wrap, anchor="nw", width=1020)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # === B1: sinh bigram cho query ===
        q_grams = qgrams(self.query, self.index.q)
        uniq_grams = list(dict.fromkeys(q_grams))

        self._hash_step(wrap, 1,
            title=f"Sinh q-gram (q={self.index.q}) cho truy vấn ‘{self.query}’",
            body="  ".join(f"[{g}]" for g in q_grams) + f"\n\n"
                 f"Số bigram (tính lặp): {len(q_grams)} — duy nhất: {len(uniq_grams)}.")

        # === B2: tra posting ===
        counter = Counter()
        posting_summary = []
        for g in uniq_grams:
            bucket = self.index.posting.get(g, [])
            posting_summary.append((g, len(bucket)))
            for w in bucket:
                counter[w] += 1

        summary_txt = "\n".join(
            f"  [{g}]  →  {n} từ trong từ điển có chứa bigram này"
            for g, n in posting_summary)
        self._hash_step(wrap, 2,
            title="Tra posting list của từng bigram",
            body=summary_txt + f"\n\nTổng số từ được ‘nhắc’ ít nhất 1 lần: "
                                f"{len(counter):,} / {len(self.dictionary):,}.")

        # === B3: lọc theo độ dài ===
        len_ok = [w for w in counter
                  if abs(len(w) - len(self.query)) <= self.k]
        self._hash_step(wrap, 3,
            title=f"Lọc theo độ dài: giữ các từ w có |len(w)−len(q)| ≤ k = {self.k}",
            body=f"Còn lại: {len(len_ok):,} từ.")

        # === B4: lọc theo bổ đề q-gram ===
        n_q = len(q_grams)
        q = self.index.q
        candidates = []
        for w in len_ok:
            n_w = len(w) + q - 1
            thr = max(n_q, n_w) - q + 1 - q * self.k
            if counter[w] >= thr:
                candidates.append(w)
        # hiển thị vài ứng viên đầu tiên
        sample = ", ".join(candidates[:15])
        if len(candidates) > 15:
            sample += f", … ({len(candidates)-15} từ khác)"
        self._hash_step(wrap, 4,
            title="Bổ đề q-gram: nếu d(q,w) ≤ k thì số bigram chung ≥ "
                  "max(|q|,|w|) − q + 1 − q·k",
            body=f"Sau khi áp ngưỡng: còn {len(candidates):,} ứng viên.\n"
                 f"Tỉ lệ: {len(candidates)/max(1,len(self.dictionary))*100:.3f}% "
                 f"của từ điển — cần chạy DP trên tập này thay vì toàn bộ "
                 f"{len(self.dictionary):,} từ.\n\nVí dụ ứng viên: {sample}")

        # === B5: chạy bounded DP ===
        finals = []
        for w in candidates:
            d = edit_distance_bounded(self.query, w, self.k)
            if d <= self.k:
                finals.append((w, d))
        finals.sort(key=lambda x: (x[1], x[0]))

        final_txt = "\n".join(f"  {i+1}. {w:<20s}  edit dist = {d}"
                              for i, (w, d) in enumerate(finals[:self.top_k]))
        if not finals:
            final_txt = "  (không có từ nào có edit distance ≤ k)"

        self._hash_step(wrap, 5,
            title=f"Chạy Bounded DP trên {len(candidates):,} ứng viên, lấy d ≤ k",
            body=f"Kết quả cuối (top-{self.top_k}):\n{final_txt}")

    def _hash_step(self, parent, idx, title, body):
        card = tk.Frame(parent, bg="#ffffff", relief="solid", bd=1)
        card.pack(fill="x", pady=6)

        hdr = tk.Frame(card, bg="#2563eb")
        hdr.pack(fill="x")
        tk.Label(hdr, text=f" Bước {idx} ", bg="#f59e0b", fg="#ffffff",
                 font=("Segoe UI", 10, "bold"),
                 padx=8, pady=3).pack(side="left")
        tk.Label(hdr, text=title, bg="#2563eb", fg="#ffffff",
                 font=("Segoe UI", 10, "bold"),
                 padx=8, pady=4).pack(side="left", fill="x", expand=True,
                                       anchor="w")

        tk.Label(card, text=body, bg="#ffffff", fg="#0f172a",
                 font=("Consolas", 9), anchor="w", justify="left",
                 padx=10, pady=8, wraplength=980).pack(fill="x")


# ===========================================================================
#                                   MAIN
# ===========================================================================
def main():
    parser = argparse.ArgumentParser(
        description="GUI Demo Edit-Distance Spell-checker (Đề tài 9)")
    parser.add_argument("--dict", type=Path, default=None,
                        help="Đường dẫn tệp từ điển (mỗi dòng 1 từ).")
    parser.add_argument("--k", type=int, default=2,
                        help="Ngưỡng edit distance tối đa (mặc định 2).")
    parser.add_argument("--top", type=int, default=5,
                        help="Số gợi ý top-K (mặc định 5).")
    args = parser.parse_args()

    dict_path = args.dict or find_default_dict()
    if dict_path is None:
        # Vẫn mở GUI, nhưng yêu cầu user chọn file
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning(
            "Chưa có từ điển",
            "Không tìm thấy tệp từ điển mặc định.\n"
            "Vui lòng chọn một tệp từ điển (mỗi dòng 1 từ).")
        chosen = filedialog.askopenfilename(
            title="Chọn tệp từ điển",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        root.destroy()
        if not chosen:
            print("Không có từ điển, thoát.")
            return
        dict_path = Path(chosen)

    app = SpellCheckerApp(dict_path=dict_path, k=args.k, top_k=args.top)
    app.mainloop()


if __name__ == "__main__":
    main()
