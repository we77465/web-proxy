"""
poker_advisor.py - Poker Advisor 主程式 v3
整合：
  - GTO 範圍查詢 (gto_ranges.py)
  - 下注計算 (bet_calculator.py)
  - 螢幕讀取 (screen_reader.py)
  - 對手統計 (players.json from poker_hud.py)

功能：
  - 自動模式：每 2 秒截圖，自動讀底池/位置/手牌
  - 手動模式：手動輸入（OCR 失敗的後備）
  - 具體建議：告訴你加注到多少錢
  - 永遠置頂浮動視窗
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import json
import os
import sys
from typing import Optional, List, Dict

# 載入自訂模組
_dir = os.path.dirname(__file__)
sys.path.insert(0, _dir)

from gto_ranges import lookup_hand, normalize_hand, is_in_rfi
from bet_calculator import (calc_open_size, calc_3bet_size, calc_4bet_size,
                             calc_cbet_size, pot_odds, spr, ev_simple, recommend_bet_size)

try:
    from screen_reader import get_table_state, DEPS_OK as OCR_OK
except ImportError:
    OCR_OK = False
    def get_table_state(my_seat=0):
        return {"error": "screen_reader 載入失敗"}

# ─────────────────────────────────────────────────────────────────
# 對手資料載入
# ─────────────────────────────────────────────────────────────────

PLAYERS_FILE = os.path.join(_dir, "players.json")

def load_players() -> Dict:
    if os.path.exists(PLAYERS_FILE):
        try:
            with open(PLAYERS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

# ─────────────────────────────────────────────────────────────────
# 顏色常數
# ─────────────────────────────────────────────────────────────────

BG   = "#0d1117"
BG2  = "#161b22"
BG3  = "#21262d"
ACCENT = "#58a6ff"
GREEN  = "#3fb950"
YELLOW = "#d29922"
RED    = "#f85149"
WHITE  = "#c9d1d9"
DIM    = "#8b949e"

# ─────────────────────────────────────────────────────────────────
# 建議生成引擎
# ─────────────────────────────────────────────────────────────────

def generate_advice(hand: str, position: str, situation: str,
                    pot: float, my_stack: float, call_amount: float,
                    bb_size: float, villain_name: str,
                    board_texture: str = "medium") -> Dict:
    """
    生成完整的操作建議，含具體金額

    Returns:
        dict: action_text, amount, detail_lines, color
    """
    result = {
        "action_text": "等待中...",
        "amount": None,
        "detail_lines": [],
        "color": WHITE,
    }

    if not hand or not position:
        result["action_text"] = "等待手牌與位置"
        return result

    detail = []

    # ── GTO 查詢 ──
    gto = lookup_hand(hand, position, situation)
    action = gto.get("action", "fold")
    gto_note = gto.get("note", "")
    size_note = gto.get("size_note", "")

    # ── 根據情境計算具體金額 ──

    if situation == "rfi" and action == "raise":
        calc = calc_open_size(position, bb_size)
        result["action_text"] = f"✅ 開注加到 ${calc['amount']:.2f}"
        result["amount"] = calc["amount"]
        result["color"] = GREEN
        detail.append(f"GTO：{position} 開牌範圍內")
        detail.append(f"標準開注 {calc['bb_count']}BB = ${calc['amount']:.2f}")

    elif situation == "rfi" and action == "fold":
        result["action_text"] = "❌ 棄牌"
        result["color"] = RED
        detail.append(f"不在 {position} GTO 開牌範圍")

    elif situation == "vs_open":
        if action == "raise":
            # 3-Bet
            ip = position in ("CO", "BTN")
            calc = calc_3bet_size(call_amount, pot, ip=ip)
            result["action_text"] = f"✅ 3-Bet 加到 ${calc['amount']:.2f}"
            result["amount"] = calc["amount"]
            result["color"] = GREEN
            detail.append(f"3-Bet {'(有位置)' if ip else '(無位置)'} {calc['multiplier']}x")
            detail.append(f"= ${calc['amount']:.2f}  ({calc['pot_pct']}% of pot)")
        elif action == "call":
            odds = pot_odds(call_amount, pot) if call_amount > 0 else None
            result["action_text"] = f"🔄 跟注 ${call_amount:.2f}"
            result["amount"] = call_amount
            result["color"] = YELLOW
            detail.append(gto_note)
            if odds:
                detail.append(f"底池賠率：需要 {odds['required_equity']}% 勝率")
        else:
            result["action_text"] = "❌ 棄牌"
            result["color"] = RED
            detail.append(gto_note)

    elif situation == "vs_3bet":
        if action == "raise":
            calc = calc_4bet_size(call_amount, pot)
            result["action_text"] = f"✅ 4-Bet 到 ${calc['amount']:.2f}"
            result["amount"] = calc["amount"]
            result["color"] = GREEN
            detail.append(gto_note)
        elif action == "call":
            result["action_text"] = f"🔄 跟注 ${call_amount:.2f}"
            result["amount"] = call_amount
            result["color"] = YELLOW
            detail.append(gto_note)
        else:
            result["action_text"] = "❌ 棄牌"
            result["color"] = RED
            detail.append(gto_note)

    elif situation == "cbet":
        calc = calc_cbet_size(pot, board_texture)
        result["action_text"] = f"✅ C-Bet ${calc['amount']:.2f}"
        result["amount"] = calc["amount"]
        result["color"] = GREEN
        detail.append(f"C-Bet {calc['texture']}牌面 {calc['pct']}% = ${calc['amount']:.2f}")

    elif situation == "vs_4bet":
        if action == "raise":
            result["action_text"] = f"✅ All-In ${my_stack:.2f}"
            result["amount"] = my_stack
            result["color"] = GREEN
        elif action == "call":
            result["action_text"] = f"🔄 跟注 ${call_amount:.2f}"
            result["amount"] = call_amount
            result["color"] = YELLOW
        else:
            result["action_text"] = "❌ 棄牌"
            result["color"] = RED
        detail.append(gto_note)

    else:
        result["action_text"] = f"{'✅' if action == 'raise' else '🔄' if action == 'call' else '❌'} {gto_note}"
        result["color"] = GREEN if action == "raise" else YELLOW if action == "call" else RED

    # ── SPR 提示 ──
    if pot > 0 and my_stack > 0:
        spr_info = spr(my_stack, pot)
        detail.append(f"SPR: {spr_info['spr']} | {spr_info['note'][:25]}...")

    # ── 對手分析 ──
    players = load_players()
    if villain_name and villain_name in players:
        p = players[villain_name]
        vpip = p.get("vpip", 0)
        pfr = p.get("pfr", 0)
        taf = p.get("taf", 0)
        fcb = p.get("fcb", 0)
        detail.append(f"─── 對手 {villain_name} ───")
        detail.append(f"VPIP {vpip:.0f}% PFR {pfr:.0f}% TAF {taf:.0f}%")
        # 對手特徵提示
        if vpip > 40 and pfr < 15:
            detail.append("⚠️ 被動魚：不要詐唬，等強牌 Value")
        elif fcb > 60:
            detail.append("🎯 FCB高：可以多 C-Bet 拿底池")
        elif pfr > 20 and taf > 50:
            detail.append("⚡ 積極對手：需要更強牌才跟注")

    result["detail_lines"] = detail
    return result


# ─────────────────────────────────────────────────────────────────
# 主介面
# ─────────────────────────────────────────────────────────────────

POSITIONS = ["LJ", "HJ", "CO", "BTN", "SB", "BB"]
SITUATIONS = [
    ("rfi",      "主動開注 (RFI)"),
    ("vs_open",  "面對開注"),
    ("vs_3bet",  "面對 3-Bet"),
    ("vs_4bet",  "面對 4-Bet"),
    ("cbet",     "翻後 C-Bet"),
    ("bb_vs_open","BB 防守"),
]
TEXTURES = [
    ("dry",    "乾燥 (A72 rainbow)"),
    ("medium", "中等"),
    ("wet",    "濕潤 (987 兩色)"),
    ("paired", "對子牌面"),
]


class PokerAdvisor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("♠ Poker Advisor v3 - Nature8")
        self.geometry("480x860+1350+30")
        self.attributes("-topmost", True)
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(440, 600)

        self.auto_mode = tk.BooleanVar(value=False)
        self._auto_thread = None
        self._running = False

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        self._running = False
        self.destroy()

    # ─────────── UI 建構 ───────────

    def _build_ui(self):
        # 標題列
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(header, text="♠ POKER ADVISOR v3",
                 font=("Consolas", 12, "bold"), bg=BG, fg=ACCENT).pack(side="left")

        # 模式切換
        mode_f = tk.Frame(header, bg=BG)
        mode_f.pack(side="right")
        tk.Label(mode_f, text="自動", bg=BG, fg=DIM,
                 font=("Consolas", 9)).pack(side="left")
        tk.Checkbutton(mode_f, variable=self.auto_mode,
                       command=self._toggle_auto,
                       bg=BG, fg=ACCENT, selectcolor=BG3,
                       relief="flat", cursor="hand2").pack(side="left")

        # ── 手牌區 ──
        hf = self._section("我的手牌", GREEN)
        hf.pack(fill="x", padx=10, pady=3)
        hf_row = tk.Frame(hf, bg=BG2)
        hf_row.pack(pady=4, padx=6)

        self.card1_var = tk.StringVar()
        self.card2_var = tk.StringVar()
        tk.Label(hf_row, text="牌1:", bg=BG2, fg=DIM,
                 font=("Consolas", 9)).grid(row=0, column=0, padx=3)
        self._card_entry(hf_row, self.card1_var).grid(row=0, column=1, padx=3)
        tk.Label(hf_row, text="牌2:", bg=BG2, fg=DIM,
                 font=("Consolas", 9)).grid(row=0, column=2, padx=3)
        self._card_entry(hf_row, self.card2_var).grid(row=0, column=3, padx=3)

        self.hand_label = tk.Label(hf, text="格式: As Kh Td 2c",
                                   bg=BG2, fg=DIM, font=("Consolas", 8))
        self.hand_label.pack(pady=2)

        # ── 情境區 ──
        sf = tk.Frame(self, bg=BG)
        sf.pack(fill="x", padx=10, pady=3)

        tk.Label(sf, text="位置:", bg=BG, fg=DIM,
                 font=("Consolas", 9)).grid(row=0, column=0, padx=3, sticky="e")
        self.pos_var = tk.StringVar(value="BTN")
        ttk.Combobox(sf, textvariable=self.pos_var,
                     values=POSITIONS, width=6, state="readonly").grid(row=0, column=1, padx=3)

        tk.Label(sf, text="情境:", bg=BG, fg=DIM,
                 font=("Consolas", 9)).grid(row=0, column=2, padx=3, sticky="e")
        self.sit_var = tk.StringVar(value="rfi")
        sit_cb = ttk.Combobox(sf, textvariable=self.sit_var,
                              values=[f"{k}|{v}" for k, v in SITUATIONS],
                              width=17, state="readonly")
        sit_cb.grid(row=0, column=3, padx=3)
        sit_cb.set("rfi|主動開注 (RFI)")

        # ── 底池/籌碼/Call ──
        numf = self._section("底池資訊", YELLOW)
        numf.pack(fill="x", padx=10, pady=3)
        nr = tk.Frame(numf, bg=BG2)
        nr.pack(pady=4, padx=6)

        self.pot_var  = tk.StringVar(value="0")
        self.stk_var  = tk.StringVar(value="200")
        self.call_var = tk.StringVar(value="0")
        self.bb_var   = tk.StringVar(value="2")

        fields = [("底池 $", self.pot_var, 0, 0),
                  ("籌碼 $", self.stk_var, 0, 2),
                  ("Call $ ", self.call_var, 1, 0),
                  ("1BB $",  self.bb_var,  1, 2)]
        for lbl, var, row, col in fields:
            tk.Label(nr, text=lbl, bg=BG2, fg=DIM,
                     font=("Consolas", 9)).grid(row=row, column=col, padx=3, sticky="e")
            tk.Entry(nr, textvariable=var, width=7,
                     bg=BG3, fg=WHITE, insertbackground=WHITE,
                     font=("Consolas", 10), relief="flat").grid(row=row, column=col+1, padx=3, pady=2)

        # 牌面質地
        tf = tk.Frame(self, bg=BG)
        tf.pack(fill="x", padx=10, pady=2)
        tk.Label(tf, text="牌面:", bg=BG, fg=DIM,
                 font=("Consolas", 9)).grid(row=0, column=0, padx=3)
        self.tex_var = tk.StringVar(value="medium")
        tex_cb = ttk.Combobox(tf, textvariable=self.tex_var,
                              values=[f"{k}|{v}" for k, v in TEXTURES],
                              width=18, state="readonly")
        tex_cb.grid(row=0, column=1, padx=3)
        tex_cb.set("medium|中等")

        # 對手（選填）
        vf = tk.Frame(self, bg=BG)
        vf.pack(fill="x", padx=10, pady=2)
        tk.Label(vf, text="對手ID:", bg=BG, fg=DIM,
                 font=("Consolas", 9)).grid(row=0, column=0, padx=3)
        self.villain_var = tk.StringVar()
        players = load_players()
        vcombo = ttk.Combobox(vf, textvariable=self.villain_var,
                              values=list(players.keys()), width=14)
        vcombo.grid(row=0, column=1, padx=3)
        tk.Label(vf, text="(可選，載入 HUD 資料)",
                 bg=BG, fg=DIM, font=("Consolas", 7)).grid(row=0, column=2, padx=3)

        # ── 主建議區 ──
        af = self._section("建議", GREEN)
        af.pack(fill="x", padx=10, pady=3)
        af_inner = tk.Frame(af, bg=BG2)
        af_inner.pack(fill="x", pady=4, padx=8)

        # 主行動（大字）
        self.action_lbl = tk.Label(af_inner, text="── 等待輸入 ──",
                                    font=("Consolas", 16, "bold"),
                                    bg=BG2, fg=ACCENT, wraplength=400)
        self.action_lbl.pack(pady=4)

        # 金額（超大）
        self.amount_lbl = tk.Label(af_inner, text="",
                                    font=("Consolas", 22, "bold"),
                                    bg=BG2, fg=GREEN)
        self.amount_lbl.pack()

        # ── 詳細分析 ──
        df = self._section("詳細分析", ACCENT)
        df.pack(fill="both", expand=True, padx=10, pady=3)
        self.detail_text = tk.Text(df, bg="#0a0e14", fg=ACCENT,
                                   font=("Consolas", 9), wrap="word",
                                   relief="flat", state="disabled",
                                   height=10, padx=6, pady=6)
        sb = tk.Scrollbar(df, command=self.detail_text.yview, bg=BG2)
        self.detail_text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.detail_text.pack(fill="both", expand=True)

        # ── 按鈕 ──
        btn_f = tk.Frame(self, bg=BG)
        btn_f.pack(fill="x", padx=10, pady=(2, 8))

        def btn(text, cmd, fg):
            return tk.Button(btn_f, text=text, command=cmd,
                             bg=BG2, fg=fg, relief="flat",
                             font=("Consolas", 9, "bold"),
                             cursor="hand2", padx=6, pady=4)

        btn("🔍 取得建議", self._get_advice, ACCENT).pack(side="left", padx=3)
        btn("📸 掃描桌面", self._scan_table, YELLOW).pack(side="left", padx=3)
        btn("📋 對手資料", self._show_hud, DIM).pack(side="left", padx=3)
        btn("🎯 校準工具", self._open_calibration, DIM).pack(side="right", padx=3)

        # 狀態列
        self.status_var = tk.StringVar(value="就緒 | OCR: " + ("✅" if OCR_OK else "❌ 需安裝套件"))
        tk.Label(self, textvariable=self.status_var,
                 bg=BG, fg=DIM, font=("Consolas", 7)).pack(pady=(0, 4))

    def _section(self, title, fg=ACCENT):
        return tk.LabelFrame(self, text=f" {title} ",
                             bg=BG2, fg=fg,
                             font=("Consolas", 9, "bold"),
                             bd=1, relief="solid", labelanchor="nw")

    def _card_entry(self, parent, var):
        return tk.Entry(parent, textvariable=var, width=5,
                        bg=BG3, fg="#ffffff",
                        insertbackground="white",
                        font=("Consolas", 13, "bold"), relief="flat")

    # ─────────── 邏輯 ───────────

    def _get_advice(self):
        c1 = self.card1_var.get().strip().upper()
        c2 = self.card2_var.get().strip().upper()

        if not c1 or not c2 or len(c1) < 2 or len(c2) < 2:
            self._show_action("⚠️ 請輸入手牌", "", DIM, ["格式：As Kh Td 2c"])
            return

        hand = normalize_hand(c1, c2)
        position = self.pos_var.get()
        situation = self.sit_var.get().split("|")[0].strip()
        board_texture = self.tex_var.get().split("|")[0].strip()
        villain = self.villain_var.get().strip()

        try:
            pot       = float(self.pot_var.get() or 0)
            my_stack  = float(self.stk_var.get() or 200)
            call_amt  = float(self.call_var.get() or 0)
            bb_size   = float(self.bb_var.get() or 2)
        except ValueError:
            pot, my_stack, call_amt, bb_size = 0, 200, 0, 2

        # 更新手牌顯示
        self.hand_label.configure(text=f"手牌：{c1} {c2} = {hand} | 位置：{position}")

        adv = generate_advice(hand, position, situation, pot, my_stack,
                              call_amt, bb_size, villain, board_texture)

        amount_text = f"${adv['amount']:.2f}" if adv.get("amount") else ""
        self._show_action(adv["action_text"], amount_text,
                          adv["color"], adv["detail_lines"])

        self.status_var.set(f"更新: {time.strftime('%H:%M:%S')} | 手牌: {hand} @ {position}")

    def _show_action(self, action_text: str, amount_text: str,
                     color: str, detail_lines: List[str]):
        self.action_lbl.configure(text=action_text, fg=color)
        self.amount_lbl.configure(text=amount_text, fg=color)
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")
        for line in detail_lines:
            self.detail_text.insert("end", line + "\n")
        self.detail_text.configure(state="disabled")

    def _scan_table(self):
        """掃描桌面（OCR 讀取）"""
        if not OCR_OK:
            messagebox.showwarning("提示",
                "OCR 套件未安裝\n請執行 install.bat 後重啟\n\n目前可使用手動輸入模式")
            return
        self.status_var.set("掃描中...")
        self.update()

        def _scan():
            state = get_table_state()
            if "error" in state:
                self.after(0, lambda: self.status_var.set(f"❌ {state['error']}"))
                return

            # 更新 UI
            if state.get("pot") is not None:
                self.pot_var.set(f"{state['pot']:.2f}")
            if state.get("my_stack") is not None:
                self.stk_var.set(f"{state['my_stack']:.2f}")
            if state.get("call_amount") is not None:
                self.call_var.set(f"{state['call_amount']:.2f}")
            if state.get("my_position") and state["my_position"] != "unknown":
                self.pos_var.set(state["my_position"])
            if state.get("hole_cards"):
                cards = state["hole_cards"]
                self.card1_var.set(cards[0])
                self.card2_var.set(cards[1] if len(cards) > 1 else "")

            self.after(0, self._get_advice)
            self.after(0, lambda: self.status_var.set(
                f"掃描完成 {time.strftime('%H:%M:%S')} | "
                f"手牌: {'識別' if state.get('hole_cards') else '未識別（手動輸入）'}"))

        threading.Thread(target=_scan, daemon=True).start()

    def _toggle_auto(self):
        if self.auto_mode.get():
            self._running = True
            self._auto_thread = threading.Thread(target=self._auto_loop, daemon=True)
            self._auto_thread.start()
            self.status_var.set("🔄 自動掃描模式 ON（每2秒）")
        else:
            self._running = False
            self.status_var.set("⏸ 自動掃描已停止")

    def _auto_loop(self):
        while self._running and self.auto_mode.get():
            self.after(0, self._scan_table)
            time.sleep(2)

    def _show_hud(self):
        """顯示對手 HUD 資料"""
        players = load_players()
        if not players:
            messagebox.showinfo("對手資料", "目前無對手資料\n請先用 poker_hud.py 記錄對手統計")
            return
        # 開新視窗
        win = tk.Toplevel(self)
        win.title("對手 HUD 資料")
        win.configure(bg=BG)
        win.geometry("400x500")
        win.attributes("-topmost", True)

        text = tk.Text(win, bg="#0a0e14", fg=GREEN,
                       font=("Consolas", 9), wrap="word",
                       relief="flat", padx=8, pady=8)
        text.pack(fill="both", expand=True)

        lines = ["📋 對手統計列表", "═" * 35]
        for name, p in sorted(players.items(), key=lambda x: x[1].get("hands",0), reverse=True):
            v = p.get("vpip", 0)
            pf = p.get("pfr", 0)
            fcb = p.get("fcb", 0)
            taf = p.get("taf", 0)
            hands = p.get("hands", 0)
            lines.append(f"► {name}  ({hands}手)")
            lines.append(f"  VPIP:{v:.0f}% PFR:{pf:.0f}% FCB:{fcb:.0f}% TAF:{taf:.0f}%")
            lines.append("─" * 35)

        text.insert("end", "\n".join(lines))
        text.configure(state="disabled")

    def _open_calibration(self):
        """開啟校準工具"""
        import subprocess
        calib_path = os.path.join(_dir, "calibration_tool.py")
        subprocess.Popen([sys.executable, calib_path])


# ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = PokerAdvisor()
    app.mainloop()
