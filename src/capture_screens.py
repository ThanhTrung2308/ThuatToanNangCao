"""Auto-capture screenshots của GUI demo."""
import os
import subprocess
import time
from pathlib import Path

os.environ.setdefault("DISPLAY", ":99")

import tkinter as tk
from tkinter import ttk

from demo_app import SpellCheckerApp, AlgorithmVisualizer, load_dict
from hashing_bucket import QGramIndex

OUT = Path(__file__).resolve().parent.parent / "results"
DICT_PATH = Path(__file__).resolve().parent.parent / "data" / "large_dict.txt"

# Tải một lần, dùng chung cho mọi capture
print("Preloading dictionary + index (sync)...")
_DICT = load_dict(DICT_PATH)
_INDEX = QGramIndex(_DICT, q=2)
print(f"  {len(_DICT):,} words indexed")


def make_app():
    """Tạo app và inject dict/index trực tiếp — không dispatch async."""
    app = SpellCheckerApp(dict_path=DICT_PATH, k=2, top_k=5)
    # hủy task async đã schedule
    app.dictionary = _DICT
    app.dict_set = set(_DICT)
    app.index = _INDEX
    app.status_var.set(
        f"Từ điển: {DICT_PATH.name}  |  {len(_DICT):,} từ  |  k = 2, top-5")
    app.btn_check.state(["!disabled"])
    app.btn_visualize.state(["!disabled"])
    app.entry.state(["!disabled"])
    app.entry.focus_set()
    app.update()
    return app


def shot(widget, out_file, delay=0.7):
    widget.update_idletasks()
    widget.update()
    time.sleep(delay)
    widget.update()
    wid = widget.winfo_id()
    subprocess.run(["import", "-window", str(wid), str(out_file)], check=True)
    print(f"  saved: {out_file}")


def cap_main_ok():
    app = make_app()
    app.entry_var.set("hello")
    app.on_check()
    shot(app, OUT / "gui_01_ok.png")
    app.destroy()


def cap_main_wrong():
    app = make_app()
    app.entry_var.set("recieve")
    app.on_check()
    shot(app, OUT / "gui_02_wrong.png")
    app.destroy()


def cap_viz_dp():
    app = make_app()
    app.entry_var.set("recieve")
    app.on_check()
    app.update()
    viz = AlgorithmVisualizer(app, "recieve", app.dictionary, app.dict_set,
                              app.index, k=2, top_k=5)
    viz.update()
    time.sleep(0.4)
    viz.cand_var.set("receive")
    viz._render_dp()
    viz._dp_run_all()
    shot(viz, OUT / "gui_03_dp.png")
    # triệu hồi truy vết → chụp tiếp
    viz._dp_traceback()
    viz.update()
    time.sleep(0.4)
    shot(viz, OUT / "gui_05_trace.png")
    # chuyển sang tab hash rồi chụp
    for ch in viz.winfo_children():
        if isinstance(ch, ttk.Notebook):
            ch.select(1)
            break
    viz.update()
    time.sleep(0.4)
    shot(viz, OUT / "gui_04_hash.png")
    viz.destroy()
    app.destroy()


def main():
    print("Capturing screenshots...")
    cap_main_ok()
    cap_main_wrong()
    cap_viz_dp()
    print("Done.")


if __name__ == "__main__":
    main()
