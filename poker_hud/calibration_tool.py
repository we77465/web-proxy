"""
calibration_tool.py - Natural8 桌面校準工具
使用 tkinter + PIL 讓用戶標定各區域座標並截取手牌模板
"""

import json
import os
import sys
import threading
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, simpledialog
    HAS_TK = True
except ImportError:
    HAS_TK = False
    print("錯誤：tkinter 未安裝")

try:
    from PIL import Image, ImageTk, ImageGrab
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("錯誤：Pillow 未安裝，請執行 pip install Pillow")

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# ============================================================
# 路徑設定
# ============================================================

BASE_DIR = Path(__file__).parent
CALIBRATION_FILE = BASE_DIR / "calibration.json"
TEMPLATES_DIR = BASE_DIR / "card_templates"
TEMPLATES_DIR.mkdir(exist_ok=True)

# 預設區域定義（按順序引導用戶標定）
REGION_DEFINITIONS = [
    {"key": "pot_size",    "label": "底池大小文字區域",      "type": "box"},
    {"key": "hole_cards",  "label": "自己的手牌區域",        "type": "box"},
    {"key": "community",   "label": "公共牌區域",            "type": "box"},
    {"key": "action_btns", "label": "行動按鈕區域 (Fold/Call/Raise)", "type": "box"},
    {"key": "dealer_search", "label": "Dealer 按鈕搜索範圍（整個桌面）", "type": "box"},
]

CARD_RANKS = ["A", "K", "Q", "J", "T", "9", "8", "7", "6", "5", "4", "3", "2"]
CARD_SUITS = ["s", "h", "d", "c"]

# ============================================================
# 主校準工具類別
# ============================================================

class CalibrationTool:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Poker HUD 校準工具 - Natural8/GGPoker")
        self.root.configure(bg="#1a1a2e")
        self.root.resizable(True, True)

        # 資料
        self.screenshot = None      # PIL Image
        self.tk_image = None        # ImageTk
        self.calibration = {
            "regions": {},
            "stacks": []
        }
        self.current_region_idx = 0
        self.drawing = False
        self.start_x = self.start_y = 0
        self.rect_id = None
        self.scale_x = self.scale_y = 1.0

        self._load_existing_calibration()
        self._build_ui()

    def _load_existing_calibration(self):
        """載入已存在的校準資料"""
        if CALIBRATION_FILE.exists():
            try:
                with open(CALIBRATION_FILE, "r", encoding="utf-8") as f:
                    self.calibration = json.load(f)
                print(f"已載入校準資料: {CALIBRATION_FILE}")
            except Exception as e:
                print(f"載入校準資料失敗: {e}")

    def _build_ui(self):
        """建立 UI"""
        # ── 頂部工具列 ──────────────────────────────────────
        toolbar = tk.Frame(self.root, bg="#16213e", pady=5)
        toolbar.pack(fill=tk.X)

        btn_style = {"bg": "#0f3460", "fg": "white", "font": ("Arial", 11, "bold"),
                     "relief": tk.FLAT, "padx": 12, "pady": 6, "cursor": "hand2"}

        tk.Button(toolbar, text="📷 截圖", command=self.take_screenshot, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="📂 載入圖片", command=self.load_image, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="💾 儲存校準", command=self.save_calibration, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="🃏 截取牌面模板", command=self.extract_card_templates, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="⚠️ 重置", command=self.reset_calibration,
                  bg="#8b0000", fg="white", font=("Arial", 11), relief=tk.FLAT,
                  padx=12, pady=6, cursor="hand2").pack(side=tk.RIGHT, padx=4)

        # ── 狀態列 ──────────────────────────────────────────
        self.status_var = tk.StringVar(value="請先點擊「截圖」或「載入圖片」")
        status_bar = tk.Label(self.root, textvariable=self.status_var,
                              bg="#0f3460", fg="#e0e0e0", font=("Arial", 10),
                              anchor=tk.W, padx=10, pady=4)
        status_bar.pack(fill=tk.X)

        # ── 主要區域 ────────────────────────────────────────
        main_frame = tk.Frame(self.root, bg="#1a1a2e")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 左側：標定面板
        left_panel = tk.Frame(main_frame, bg="#16213e", width=260)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=5, pady=5)
        left_panel.pack_propagate(False)

        tk.Label(left_panel, text="📍 標定區域", bg="#16213e", fg="#a78bfa",
                 font=("Arial", 13, "bold")).pack(pady=(10, 5))

        self.region_listbox = tk.Listbox(left_panel, bg="#0f3460", fg="white",
                                          font=("Arial", 10), selectbackground="#7c3aed",
                                          height=8, borderwidth=0)
        self.region_listbox.pack(fill=tk.X, padx=8)

        for rd in REGION_DEFINITIONS:
            status = "✅" if rd["key"] in self.calibration.get("regions", {}) else "⬜"
            self.region_listbox.insert(tk.END, f"{status} {rd['label']}")

        tk.Label(left_panel, text="操作說明", bg="#16213e", fg="#9ca3af",
                 font=("Arial", 10, "bold")).pack(pady=(15, 3))
        help_text = (
            "1. 點擊截圖或載入圖片\n"
            "2. 在列表選擇要標定的區域\n"
            "3. 在圖片上拖曳框選區域\n"
            "4. 重複直到所有區域完成\n"
            "5. 點擊儲存校準\n"
            "6. 截取牌面模板（可選）"
        )
        tk.Label(left_panel, text=help_text, bg="#16213e", fg="#d1d5db",
                 font=("Arial", 9), justify=tk.LEFT, wraplength=240).pack(padx=10)

        # 區域標定按鈕
        tk.Button(left_panel, text="▶ 開始標定選中區域",
                  command=self.start_labeling_selected,
                  bg="#7c3aed", fg="white", font=("Arial", 11, "bold"),
                  relief=tk.FLAT, padx=8, pady=6).pack(fill=tk.X, padx=8, pady=(10, 5))

        # 座位籌碼標定
        tk.Label(left_panel, text="🪑 座位籌碼區域", bg="#16213e", fg="#a78bfa",
                 font=("Arial", 11, "bold")).pack(pady=(10, 3))
        self.seat_var = tk.IntVar(value=0)
        seat_frame = tk.Frame(left_panel, bg="#16213e")
        seat_frame.pack()
        for i in range(6):
            tk.Radiobutton(seat_frame, text=f"座{i}", variable=self.seat_var,
                           value=i, bg="#16213e", fg="white",
                           selectcolor="#7c3aed", font=("Arial", 9)).grid(row=i//3, column=i%3, padx=3)

        tk.Button(left_panel, text="標定座位籌碼", command=self.label_seat_stack,
                  bg="#0f3460", fg="white", font=("Arial", 10),
                  relief=tk.FLAT, padx=8, pady=4).pack(fill=tk.X, padx=8, pady=3)

        # 右側：畫布
        canvas_frame = tk.Frame(main_frame, bg="#111827")
        canvas_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.canvas = tk.Canvas(canvas_frame, bg="#111827", cursor="crosshair",
                                highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # 滑鼠事件
        self.canvas.bind("<ButtonPress-1>", self._on_mouse_press)
        self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_release)

        # 當前標定的區域
        self.current_region_key = None
        self.current_region_label = None

    def _update_listbox(self):
        """更新列表顯示狀態"""
        self.region_listbox.delete(0, tk.END)
        for rd in REGION_DEFINITIONS:
            status = "✅" if rd["key"] in self.calibration.get("regions", {}) else "⬜"
            self.region_listbox.insert(tk.END, f"{status} {rd['label']}")

    def take_screenshot(self):
        """截取當前螢幕"""
        self.root.iconify()  # 最小化窗口
        self.root.after(500, self._do_screenshot)

    def _do_screenshot(self):
        try:
            if HAS_PIL:
                screenshot = ImageGrab.grab()
            else:
                messagebox.showerror("錯誤", "需要 Pillow 才能截圖")
                return
            self.screenshot = screenshot
            self.root.deiconify()
            self._display_image(screenshot)
            self.status_var.set("截圖完成，請選擇區域並框選")
        except Exception as e:
            self.root.deiconify()
            messagebox.showerror("截圖失敗", str(e))

    def load_image(self):
        """載入圖片檔案"""
        from tkinter.filedialog import askopenfilename
        path = askopenfilename(filetypes=[("圖片檔案", "*.png *.jpg *.jpeg *.bmp")])
        if path:
            try:
                self.screenshot = Image.open(path)
                self._display_image(self.screenshot)
                self.status_var.set(f"已載入: {path}")
            except Exception as e:
                messagebox.showerror("載入失敗", str(e))

    def _display_image(self, img: Image.Image):
        """在畫布上顯示圖片"""
        canvas_w = self.canvas.winfo_width() or 1000
        canvas_h = self.canvas.winfo_height() or 600
        img_w, img_h = img.size

        # 計算縮放比例
        self.scale_x = canvas_w / img_w
        self.scale_y = canvas_h / img_h
        scale = min(self.scale_x, self.scale_y)
        self.scale_x = self.scale_y = scale

        new_w = int(img_w * scale)
        new_h = int(img_h * scale)
        display_img = img.resize((new_w, new_h), Image.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(display_img)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)

        # 重繪已標定的區域
        self._redraw_regions()

    def _redraw_regions(self):
        """重繪已標定的區域"""
        for key, region in self.calibration.get("regions", {}).items():
            x1 = int(region["x1"] * self.scale_x)
            y1 = int(region["y1"] * self.scale_y)
            x2 = int(region["x2"] * self.scale_x)
            y2 = int(region["y2"] * self.scale_y)
            self.canvas.create_rectangle(x1, y1, x2, y2,
                                         outline="#10b981", width=2, tags="region")
            self.canvas.create_text(x1 + 3, y1 + 3, text=key,
                                    fill="#10b981", anchor=tk.NW, font=("Arial", 8))

    def start_labeling_selected(self):
        """開始標定選中的區域"""
        sel = self.region_listbox.curselection()
        if not sel:
            messagebox.showwarning("提示", "請先在列表中選擇要標定的區域")
            return
        if self.screenshot is None:
            messagebox.showwarning("提示", "請先截圖或載入圖片")
            return
        idx = sel[0]
        rd = REGION_DEFINITIONS[idx]
        self.current_region_key = rd["key"]
        self.current_region_label = rd["label"]
        self.status_var.set(f"請在圖片上拖曳框選：{rd['label']}")

    def label_seat_stack(self):
        """標定座位籌碼區域"""
        if self.screenshot is None:
            messagebox.showwarning("提示", "請先截圖或載入圖片")
            return
        seat = self.seat_var.get()
        self.current_region_key = f"stack_seat_{seat}"
        self.current_region_label = f"座位 {seat} 籌碼"
        self.status_var.set(f"請框選座位 {seat} 的籌碼文字區域")

    def _on_mouse_press(self, event):
        if self.current_region_key is None:
            return
        self.drawing = True
        self.start_x = event.x
        self.start_y = event.y
        if self.rect_id:
            self.canvas.delete(self.rect_id)

    def _on_mouse_drag(self, event):
        if not self.drawing:
            return
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, event.x, event.y,
            outline="#f59e0b", width=2, dash=(4, 4)
        )

    def _on_mouse_release(self, event):
        if not self.drawing or self.current_region_key is None:
            return
        self.drawing = False

        # 轉換回原始座標
        x1 = int(min(self.start_x, event.x) / self.scale_x)
        y1 = int(min(self.start_y, event.y) / self.scale_y)
        x2 = int(max(self.start_x, event.x) / self.scale_x)
        y2 = int(max(self.start_y, event.y) / self.scale_y)

        region = {"x1": x1, "y1": y1, "x2": x2, "y2": y2}

        # 儲存區域
        if self.current_region_key.startswith("stack_seat_"):
            seat = int(self.current_region_key.split("_")[-1])
            while len(self.calibration.setdefault("stacks", [])) <= seat:
                self.calibration["stacks"].append({})
            self.calibration["stacks"][seat] = region
            self.status_var.set(f"✅ 座位 {seat} 籌碼區域已標定: {region}")
        else:
            self.calibration.setdefault("regions", {})[self.current_region_key] = region
            self.status_var.set(f"✅ {self.current_region_label} 已標定: {region}")

        self._update_listbox()
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        # 畫永久框
        sx1 = int(x1 * self.scale_x)
        sy1 = int(y1 * self.scale_y)
        sx2 = int(x2 * self.scale_x)
        sy2 = int(y2 * self.scale_y)
        self.canvas.create_rectangle(sx1, sy1, sx2, sy2,
                                     outline="#10b981", width=2, tags="region")
        self.canvas.create_text(sx1 + 3, sy1 + 3,
                                text=self.current_region_key,
                                fill="#10b981", anchor=tk.NW, font=("Arial", 8))
        self.current_region_key = None

    def save_calibration(self):
        """儲存校準資料到 JSON"""
        try:
            with open(CALIBRATION_FILE, "w", encoding="utf-8") as f:
                json.dump(self.calibration, f, ensure_ascii=False, indent=2)
            messagebox.showinfo("儲存成功", f"校準資料已儲存至:\n{CALIBRATION_FILE}")
        except Exception as e:
            messagebox.showerror("儲存失敗", str(e))

    def reset_calibration(self):
        """重置所有校準資料"""
        if messagebox.askyesno("確認重置", "確定要清除所有校準資料嗎？"):
            self.calibration = {"regions": {}, "stacks": []}
            self._update_listbox()
            if self.screenshot:
                self._display_image(self.screenshot)
            self.status_var.set("已重置校準資料")

    def extract_card_templates(self):
        """截取手牌模板介面"""
        if self.screenshot is None:
            messagebox.showwarning("提示", "請先截圖或載入圖片")
            return

        # 彈出對話框選擇牌面
        dialog = CardTemplateDialog(self.root, self.screenshot,
                                    self.calibration.get("regions", {}).get("hole_cards"))
        self.root.wait_window(dialog.window)
        if dialog.extracted:
            messagebox.showinfo("完成", f"模板已儲存至:\n{TEMPLATES_DIR}")


class CardTemplateDialog:
    """截取單張牌模板的對話框"""

    def __init__(self, parent, screenshot: Image.Image, hole_region: dict = None):
        self.screenshot = screenshot
        self.hole_region = hole_region
        self.extracted = False
        self.scale_x = self.scale_y = 1.0
        self.drawing = False
        self.start_x = self.start_y = 0
        self.rect_id = None

        self.window = tk.Toplevel(parent)
        self.window.title("截取手牌模板")
        self.window.configure(bg="#1a1a2e")
        self.window.geometry("900x700")

        self._build_ui()

    def _build_ui(self):
        tk.Label(self.window, text="選擇牌面後，在圖片上框選該牌的圖示",
                 bg="#1a1a2e", fg="white", font=("Arial", 11)).pack(pady=5)

        # 牌面選擇
        sel_frame = tk.Frame(self.window, bg="#1a1a2e")
        sel_frame.pack()

        ranks = ["A","K","Q","J","T","9","8","7","6","5","4","3","2"]
        suits = [("♠ 黑桃", "s"), ("♥ 紅心", "h"), ("♦ 方塊", "d"), ("♣ 梅花", "c")]

        tk.Label(sel_frame, text="點數:", bg="#1a1a2e", fg="white").grid(row=0, column=0)
        self.rank_var = tk.StringVar(value="A")
        rank_combo = ttk.Combobox(sel_frame, textvariable=self.rank_var, values=ranks, width=5)
        rank_combo.grid(row=0, column=1, padx=5)

        tk.Label(sel_frame, text="花色:", bg="#1a1a2e", fg="white").grid(row=0, column=2)
        self.suit_var = tk.StringVar(value="s")
        suit_combo = ttk.Combobox(sel_frame, textvariable=self.suit_var,
                                  values=[s[0] for s in suits], width=10)
        suit_combo.grid(row=0, column=3, padx=5)
        self.suit_map = {s[0]: s[1] for s in suits}
        suit_combo.set("♠ 黑桃")

        # 畫布
        self.canvas = tk.Canvas(self.window, bg="#111827", cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)

        # 顯示截圖
        self._display()

        # 按鈕
        btn_frame = tk.Frame(self.window, bg="#1a1a2e")
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="❌ 關閉", command=self.window.destroy,
                  bg="#374151", fg="white", font=("Arial", 10),
                  relief=tk.FLAT, padx=10, pady=5).pack(side=tk.LEFT, padx=5)

    def _display(self):
        """顯示截圖（聚焦於手牌區域）"""
        img = self.screenshot
        if self.hole_region:
            r = self.hole_region
            # 擴大一點以方便框選
            margin = 50
            x1 = max(0, r["x1"] - margin)
            y1 = max(0, r["y1"] - margin)
            x2 = min(img.width, r["x2"] + margin)
            y2 = min(img.height, r["y2"] + margin)
            img = img.crop((x1, y1, x2, y2))
            self.crop_offset = (x1, y1)
        else:
            self.crop_offset = (0, 0)

        cw = self.canvas.winfo_width() or 860
        ch = self.canvas.winfo_height() or 500
        iw, ih = img.size
        scale = min(cw / iw, ch / ih)
        self.scale_x = self.scale_y = scale
        nw, nh = int(iw * scale), int(ih * scale)
        display = img.resize((nw, nh), Image.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(display)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)
        self.crop_img = img

    def _press(self, event):
        self.drawing = True
        self.start_x, self.start_y = event.x, event.y

    def _drag(self, event):
        if not self.drawing:
            return
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, event.x, event.y,
            outline="#f59e0b", width=2
        )

    def _release(self, event):
        if not self.drawing:
            return
        self.drawing = False
        x1 = int(min(self.start_x, event.x) / self.scale_x)
        y1 = int(min(self.start_y, event.y) / self.scale_y)
        x2 = int(max(self.start_x, event.x) / self.scale_x)
        y2 = int(max(self.start_y, event.y) / self.scale_y)

        card_img = self.crop_img.crop((x1, y1, x2, y2))
        rank = self.rank_var.get()
        suit_label = self.suit_var.get()
        suit = self.suit_map.get(suit_label, suit_label)
        if len(suit) > 1:
            suit = "s"  # fallback

        card_name = f"{rank}{suit}"
        out_path = TEMPLATES_DIR / f"{card_name}.png"
        card_img.save(str(out_path))
        self.extracted = True

        from tkinter import messagebox as mb
        mb.showinfo("已儲存", f"模板已儲存: {out_path}\n({x2-x1}x{y2-y1} px)")


def main():
    if not HAS_TK:
        print("需要 tkinter，通常隨 Python 一起安裝")
        sys.exit(1)
    if not HAS_PIL:
        print("需要 Pillow: pip install Pillow")
        sys.exit(1)

    root = tk.Tk()
    root.geometry("1280x800")
    app = CalibrationTool(root)
    root.mainloop()


if __name__ == "__main__":
    main()
