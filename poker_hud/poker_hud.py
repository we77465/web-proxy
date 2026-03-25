"""
Poker HUD - Nature8 Smart HUD 輔助工具 v2
基於真實大數據：業界公認的贏錢玩家數值範圍
Natural8 Smart HUD 數據欄位完全對應

數據來源:
- Upswing Poker / Hand2Note / Natural8 官方文件
- 6-max NL Hold'em 玩家分類標準
"""

import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Tuple, Optional

# ─────────────────────────────────────────────────────────────────
# 真實數據：業界公認的 6-max 贏錢玩家統計範圍
# 來源：Hand2Note、Upswing Poker、Natural8 Smart HUD 文件
# ─────────────────────────────────────────────────────────────────

# 6-max NL Holdem 贏錢 Regular 的標準範圍 (業界數據)
WINNING_RANGES = {
    # VPIP: 正常 reg 約 22-28%，太緊(<18)或太鬆(>35)都是弱點
    "vpip_reg_low": 18,
    "vpip_reg_high": 28,
    # PFR: 好玩家 PFR 接近 VPIP，差距<8%；差距>12%=被動魚
    "pfr_reg_low": 15,
    "pfr_reg_high": 25,
    # VPIP-PFR gap: <8=積極, 8-15=普通, >15=被動
    "gap_aggressive": 8,
    "gap_passive": 15,
    # 3-Bet: 好玩家約 6-10%，>12%=非常積極，<4%=幾乎不3bet
    "threebet_low": 6,
    "threebet_norm": 8,
    "threebet_high": 12,
    # Fold to 3-Bet: >65%=可以用3bet偷底池，<45%=不要輕易3bet詐唬
    "fold3b_exploitable": 65,
    "fold3b_sticky": 45,
    # CB (翻牌C-Bet): 好玩家 50-70%
    "cb_low": 50,
    "cb_high": 70,
    # FCB (面對C-Bet棄牌): >55%=可以用浮注/加注打，<35%=別輕易詐唬
    "fcb_exploitable": 55,
    "fcb_sticky": 35,
    # TAF (總積極頻率): >50%=積極，<30%=被動
    "taf_aggressive": 50,
    "taf_passive": 30,
    # WTSD (進入攤牌率): 好玩家 27-32%，>45%=calling station
    "wtsd_norm_low": 27,
    "wtsd_norm_high": 32,
    "wtsd_station": 45,
    # WSD (攤牌勝率): 49-54%=健康，<45%=太常帶弱牌攤牌，>60%=超緊
    "wsd_low": 45,
    "wsd_high": 60,
}


# ─────────────────────────────────────────────────────────────────
# 玩家資料結構（完全對應 Natural8 Smart HUD 欄位）
# ─────────────────────────────────────────────────────────────────

@dataclass
class PlayerStats:
    name: str
    # Natural8 Smart HUD 欄位
    hands: int = 0      # 手數
    vpip: float = 0.0   # % 入池率
    pfr: float = 0.0    # % 翻前加注率
    ats: float = 0.0    # % 偷盲率
    threebet: float = 0.0   # % 3-Bet率
    cb: float = 0.0     # % C-Bet率
    fcb: float = 0.0    # % 面對C-Bet棄牌率
    ccb: float = 0.0    # % 面對C-Bet跟注率
    rcb: float = 0.0    # % 面對C-Bet加注率
    wt: float = 0.0     # % 進入攤牌率(WTSD)
    wsd: float = 0.0    # % 攤牌勝率
    taf: float = 0.0    # % 總積極頻率

    @property
    def gap(self) -> float:
        return self.vpip - self.pfr

    def player_type(self) -> Tuple[str, str]:
        """
        返回 (類型標籤, 顏色)
        根據真實業界分類標準
        """
        v = self.vpip
        p = self.pfr
        g = self.gap
        taf = self.taf

        if self.hands < 15:
            return ("❓ 樣本不足", "#888888")

        # Nit: VPIP < 15%
        if v < 15:
            return ("🪨 Nit 超緊", "#aaaaff")

        # 被動魚: VPIP高 + gap大 + TAF低
        if v >= 40 and g > 20 and taf < 30:
            return ("🐟 被動魚 (Calling Station)", "#ff6b6b")

        # 鬆被動: VPIP高但PFR低
        if v >= 35 and p < 18 and g > 18:
            return ("🦆 鬆被動 (Loose Passive)", "#ff9966")

        # Maniac: VPIP高 + PFR高
        if v >= 35 and p >= 25:
            return ("🤪 Maniac 瘋狂加注", "#ff4444")

        # TAG: 緊積極 (最強對手)
        if 18 <= v <= 28 and 14 <= p <= 25 and g <= 10:
            return ("🎯 TAG 緊積極 (強手)", "#44ff88")

        # LAG: 鬆積極
        if 28 < v <= 38 and p >= 20 and g <= 12:
            return ("🔥 LAG 鬆積極", "#ffaa00")

        # 緊被動
        if v < 22 and p < 12:
            return ("😴 緊被動 (Weak-Tight)", "#bbbbbb")

        # 普通 Reg
        if 18 <= v <= 32 and 12 <= p <= 22:
            return ("📊 普通 Reg", "#88ccff")

        return ("🔍 待觀察", "#cccccc")


# ─────────────────────────────────────────────────────────────────
# 手牌強度評估（標準開牌範圍）
# ─────────────────────────────────────────────────────────────────

HAND_RANKS = {
    'A': 14, 'K': 13, 'Q': 12, 'J': 11, 'T': 10,
    '9': 9, '8': 8, '7': 7, '6': 6, '5': 5, '4': 4, '3': 3, '2': 2
}

def parse_card(card: str):
    c = card.upper().strip()
    if len(c) < 2:
        return None, None
    return c[:-1], c[-1]

def hand_category(c1: str, c2: str) -> str:
    """業界標準手牌分類"""
    r1, s1 = parse_card(c1)
    r2, s2 = parse_card(c2)
    if not r1 or not r2:
        return "unknown"

    suited = s1 == s2
    pair = r1 == r2
    v1 = HAND_RANKS.get(r1, 0)
    v2 = HAND_RANKS.get(r2, 0)
    hi, lo = max(v1, v2), min(v1, v2)
    gap = hi - lo

    # Premium: AA KK QQ JJ AKs AKo AQs
    if pair and hi >= 11:
        return "premium"
    if hi == 14 and lo == 13:   # AK
        return "premium"
    if hi == 14 and lo == 12 and suited:  # AQs
        return "premium"

    # Strong: TT 99 AQo AJs ATs KQs
    if pair and hi in (9, 10):
        return "strong"
    if hi == 14 and lo == 12:   # AQo
        return "strong"
    if hi == 14 and lo == 11 and suited:  # AJs
        return "strong"
    if hi == 14 and lo == 10 and suited:  # ATs
        return "strong"
    if hi == 13 and lo == 12 and suited:  # KQs
        return "strong"

    # Medium: 88 77 AJo ATo KQo KJs QJs JTs A9s
    if pair and hi in (7, 8):
        return "medium"
    if hi == 14 and lo >= 9 and gap <= 5:
        return "medium"
    if hi == 13 and lo >= 11:
        return "medium"
    if suited and hi >= 11 and gap <= 2:
        return "medium"

    # Speculative: 66-22 suited connectors suited Aces
    if pair:
        return "speculative"
    if suited and gap <= 3 and lo >= 4:
        return "speculative"
    if hi == 14 and suited:     # Axs
        return "speculative"

    return "weak"


# ─────────────────────────────────────────────────────────────────
# 核心建議引擎（基於真實大數據）
# ─────────────────────────────────────────────────────────────────

def analyze_player(p: PlayerStats) -> List[str]:
    """深度分析玩家弱點，給出可利用策略"""
    tips = []
    r = WINNING_RANGES

    if p.hands < 15:
        return ["樣本不足，暫用標準打法", "觀察他的下注習慣"]

    # 分析 VPIP-PFR gap (最重要的被動指標)
    if p.gap > r["gap_passive"]:
        tips.append(f"⚠️ Gap={p.gap:.0f}% 非常被動：他的加注=強牌，跟注範圍廣")
        tips.append("➜ 避免對他詐唬，有牌大注 Value")
    elif p.gap > r["gap_aggressive"]:
        tips.append(f"📊 Gap={p.gap:.0f}% 略被動：下注通常有方向")

    # FCB 分析（翻牌棄牌率）
    if p.fcb > r["fcb_exploitable"]:
        tips.append(f"🎯 FCB={p.fcb:.0f}% 超高：可以頻繁 C-Bet 拿底池")
    elif p.fcb < r["fcb_sticky"]:
        tips.append(f"⚠️ FCB={p.fcb:.0f}% 很低：別輕易 C-Bet，要有真貨")

    # 3-Bet 傾向
    if p.threebet > r["threebet_high"]:
        tips.append(f"🔥 3Bet={p.threebet:.0f}% 超積極：縮窄開牌範圍，準備 4-Bet bluff")
    elif p.threebet < 4:
        tips.append(f"😴 3Bet={p.threebet:.0f}% 極低：他的 3-Bet 基本=強牌，直接跑")

    # Fold to 3-Bet
    if p.fcb > 0:  # 用 fcb 作為代理（Natural8 沒直接顯示 F3B）
        pass

    # WTSD 分析（calling station 檢測）
    if p.wt > r["wtsd_station"]:
        tips.append(f"📞 WTSD={p.wt:.0f}% Calling Station！詐唬無效，堅持 Value")
    elif p.wt < r["wtsd_norm_low"]:
        tips.append(f"✂️ WTSD={p.wt:.0f}% 很低：翻後可以加壓，他會棄牌")

    # WSD 分析
    if p.wsd < r["wsd_low"]:
        tips.append(f"📉 WSD={p.wsd:.0f}% 低：他的攤牌手牌差，遇到他的 call 要謹慎")
    elif p.wsd > r["wsd_high"]:
        tips.append(f"💪 WSD={p.wsd:.0f}% 高：他攤牌只帶強牌，他的加注要尊重")

    # ATS 偷盲
    if p.ats > 50:
        tips.append(f"🦅 ATS={p.ats:.0f}% 愛偷盲：BB 遇到他可以寬範圍 3-Bet 反偷")

    # CB 頻率
    if p.cb > r["cb_high"]:
        tips.append(f"🔨 CB={p.cb:.0f}% 超高頻 C-Bet：可以用浮注/加注打他的弱 C-Bet")
    elif p.cb < r["cb_low"]:
        tips.append(f"🧊 CB={p.cb:.0f}% C-Bet 少：check 給他不一定有牌，小心他的 bet")

    return tips if tips else ["統計正常，使用標準打法"]


def get_preflop_advice(p: PlayerStats, hand_cat: str, position: str, situation: str) -> List[str]:
    """
    基於真實贏錢玩家數據的翻前建議
    situation: 'oop_open' | 'vs_open' | 'vs_limp' | 'vs_3bet' | 'ip_open'
    """
    lines = []
    ptype, _ = p.player_type()
    v = p.vpip
    pr = p.pfr
    g = p.gap
    taf = p.taf
    wt = p.wt

    def add(text): lines.append(text)

    if p.hands < 15:
        add("⚠️ 手數不足，謹慎行事")
        add("建議：根據即時行為判斷")
        return lines

    # ── 面對開注 ──
    if situation == "vs_open":
        add("▶ 面對他的開注：")
        if hand_cat == "premium":
            add("✅ 3-Bet！溢價手牌 Value 加注")
            if g > 15:  # 被動玩家
                add("   他的開注不一定強，3-Bet 搶底池")
        elif hand_cat == "strong":
            if v > 35 and g > 15:  # 魚
                add("✅ 跟注，翻後用位置打他")
                add("   被動魚開注範圍廣，跟注 OK")
            elif pr > 20:  # 積極玩家
                add("⚡ 視位置：BTN/CO 可 3-Bet，前位跟注")
            else:
                add("✅ 跟注或輕 3-Bet")
        elif hand_cat == "medium":
            if position in ("BTN", "CO") and v > 30:
                add("✅ 跟注，翻後有位置優勢")
            elif v < 15:  # Nit
                add("❌ 棄牌！Nit 開注範圍很強")
            else:
                add("⚠️ 中等手牌謹慎，後位考慮跟注")
        elif hand_cat == "speculative":
            if position == "BTN" and v > 35:
                add("🔄 BTN 跟注，打被動魚可以")
            elif position in ("BTN", "CO") and p.fcb > 55:
                add("🔄 跟注，他 FCB 高可以浮注")
            else:
                add("❌ 棄牌為主")
        else:
            add("❌ 棄牌")

    # ── 面對跛入 ──
    elif situation == "vs_limp":
        add("▶ 面對他的跛入：")
        if hand_cat in ("premium", "strong"):
            add("✅ ISO 加注 3-4BB")
            if v > 40:
                add("   魚型玩家，加大到 4-5BB 排擠")
        elif hand_cat == "medium":
            if position in ("BTN", "CO") and v > 35:
                add("✅ ISO 加注，後位打被動魚")
            else:
                add("🔄 跟入，翻後看情況")
        elif hand_cat == "speculative":
            if position == "BTN":
                add("🔄 跟入，可以投機看翻牌")
            else:
                add("❌ 棄牌")
        else:
            add("❌ 棄牌")

    # ── 面對 3-Bet ──
    elif situation == "vs_3bet":
        add("▶ 面對他的 3-Bet：")
        if p.threebet < 5:
            add(f"⚠️ 他 3Bet={p.threebet:.0f}% 超緊！基本只有 QQ+/AK")
        if hand_cat == "premium":
            add("✅ 4-Bet！強牌不怕")
            if p.threebet < 5:
                add("   考慮 flat，他牌很強可能是 KK+")
        elif hand_cat == "strong":
            if p.threebet > 12:
                add("✅ 跟注或小 4-Bet（他 3-Bet 範圍廣）")
            elif p.threebet < 6:
                add("❌ 棄牌！他 3-Bet 範圍很窄")
            else:
                add("⚡ 跟注，保留位置優勢")
        elif hand_cat == "medium":
            if p.threebet > 12:
                add("⚡ 位置好可以跟注，位置差棄牌")
            else:
                add("❌ 棄牌")
        else:
            add("❌ 棄牌")

    # ── 主動行動（你先開注）──
    elif situation == "ip_open":
        add("▶ 你主動開注：")
        if hand_cat in ("premium", "strong"):
            add("✅ 標準開注 2.5BB")
            if p.threebet > 12:
                add("   ⚠️ 他 3-Bet 積極，準備 4-Bet 或跟注")
        elif hand_cat == "medium":
            if position in ("BTN", "CO", "HJ"):
                add("✅ 後位開注 2.5BB")
                if p.taf > 50 and position != "BTN":
                    add("   ⚠️ 他翻後積極，準備有計劃的 C-Bet")
            else:
                add("⚠️ 前位謹慎，UTG/UTG+1 考慮棄牌")
        elif hand_cat == "speculative":
            if position == "BTN":
                add("✅ BTN 偷盲，尤其他 ATS 折疊高")
            elif position in ("CO",) and v < 20:
                add("✅ 可以 CO 偷盲（對手 Nit 型）")
            else:
                add("❌ 棄牌")
        else:
            add("❌ 棄牌")

    return lines


def get_postflop_tips(p: PlayerStats) -> List[str]:
    """翻後策略提示"""
    tips = []
    ptype, _ = p.player_type()

    # 根據 FCB 決定 C-Bet 頻率
    if p.fcb > 55:
        tips.append(f"🎯 翻後：可以高頻 C-Bet（FCB {p.fcb:.0f}%，他容易棄）")
    elif p.fcb < 35:
        tips.append(f"⚠️ 翻後：C-Bet 要謹慎（FCB {p.fcb:.0f}%，他不輕易棄）")
    else:
        tips.append(f"翻後：選擇性 C-Bet，避免在不利牌面下注")

    # 根據 RCB 決定面對加注策略
    if p.rcb > 15:
        tips.append(f"⚠️ RCB={p.rcb:.0f}% 愛加注 C-Bet：下注要有計劃，或用 check 誘騙")
    elif p.rcb < 5:
        tips.append(f"✅ RCB={p.rcb:.0f}% 低：C-Bet 后他幾乎不加注，可以多 C-Bet")

    # Calling station
    if p.wt > 45:
        tips.append(f"📞 WTSD={p.wt:.0f}% Calling Station：別詐唬！只用強牌 Value")
    elif p.wt < 25:
        tips.append(f"✂️ WTSD={p.wt:.0f}% 翻後容易棄：多加壓，第二桶/第三桶壓力")

    # 根據 WSD
    if p.wsd > 58:
        tips.append(f"💪 WSD={p.wsd:.0f}%：攤牌只帶強牌，尊重他的跟注")

    return tips


# ─────────────────────────────────────────────────────────────────
# 主介面
# ─────────────────────────────────────────────────────────────────

POSITIONS = ["UTG", "UTG+1", "HJ", "CO", "BTN", "SB", "BB"]
SITUATIONS = [
    ("vs_open", "面對他的開注"),
    ("vs_limp", "面對他的跛入"),
    ("vs_3bet", "面對他的 3-Bet"),
    ("ip_open", "我主動開注"),
]

SAVE_FILE = os.path.join(os.path.dirname(__file__), "players.json")

# 顏色主題
BG = "#0d1117"
BG2 = "#161b22"
BG3 = "#21262d"
ACCENT = "#58a6ff"
GREEN = "#3fb950"
YELLOW = "#d29922"
RED = "#f85149"
TEXT = "#c9d1d9"
TEXT_DIM = "#8b949e"


class PokerHUD(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("♠ Poker HUD v2 - Nature8")
        self.geometry("500x820+1300+50")
        self.attributes("-topmost", True)
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(460, 600)

        self.players: Dict[str, PlayerStats] = {}
        self.load_players()
        self._build_ui()

    # ───────── UI 建構 ─────────

    def _lbl(self, parent, text, fg=TEXT, font=("Consolas", 9), **kw):
        return tk.Label(parent, text=text, fg=fg, bg=kw.pop("bg", BG), font=font, **kw)

    def _section(self, parent, title, fg=ACCENT):
        f = tk.LabelFrame(parent, text=f" {title} ",
                          bg=BG2, fg=fg,
                          font=("Consolas", 9, "bold"),
                          bd=1, relief="solid",
                          labelanchor="nw")
        return f

    def _build_ui(self):
        # ── 標題 ──
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=10, pady=(8, 4))
        tk.Label(header, text="♠ POKER HUD", font=("Consolas", 13, "bold"),
                 bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(header, text="Nature8 Smart HUD 對應版",
                 font=("Consolas", 8), bg=BG, fg=TEXT_DIM).pack(side="left", padx=8)

        # ── 手牌區 ──
        hf = self._section(self, "我的手牌", GREEN)
        hf.pack(fill="x", padx=10, pady=3)
        hf_inner = tk.Frame(hf, bg=BG2)
        hf_inner.pack(pady=4, padx=6)

        self._lbl(hf_inner, "牌1:", bg=BG2, fg=TEXT_DIM).grid(row=0, column=0, padx=3)
        self.card1_var = tk.StringVar()
        self._card_entry(hf_inner, self.card1_var).grid(row=0, column=1, padx=3)

        self._lbl(hf_inner, "牌2:", bg=BG2, fg=TEXT_DIM).grid(row=0, column=2, padx=3)
        self.card2_var = tk.StringVar()
        self._card_entry(hf_inner, self.card2_var).grid(row=0, column=3, padx=3)

        self._lbl(hf_inner, "格式: As Kh Td 2c  (s♠ h♥ d♦ c♣)",
                  bg=BG2, fg=TEXT_DIM, font=("Consolas", 8)).grid(row=1, column=0, columnspan=5, pady=2)

        # ── 位置 & 情境 ──
        sf = tk.Frame(self, bg=BG)
        sf.pack(fill="x", padx=10, pady=2)

        self._lbl(sf, "位置:", fg=TEXT_DIM).grid(row=0, column=0, padx=4)
        self.pos_var = tk.StringVar(value="BTN")
        pos_cb = ttk.Combobox(sf, textvariable=self.pos_var, values=POSITIONS, width=7, state="readonly")
        pos_cb.grid(row=0, column=1, padx=3)

        self._lbl(sf, "情境:", fg=TEXT_DIM).grid(row=0, column=2, padx=4)
        self.sit_var = tk.StringVar(value="vs_open")
        sit_cb = ttk.Combobox(sf, textvariable=self.sit_var,
                              values=[f"{k} | {v}" for k, v in SITUATIONS],
                              width=18, state="readonly")
        sit_cb.grid(row=0, column=3, padx=3)
        # 初始值
        sit_cb.set(f"vs_open | 面對他的開注")

        # ── 對手區 ──
        pf = self._section(self, "對手", ACCENT)
        pf.pack(fill="x", padx=10, pady=3)
        pf_inner = tk.Frame(pf, bg=BG2)
        pf_inner.pack(pady=4, padx=6, fill="x")

        self._lbl(pf_inner, "ID:", bg=BG2, fg=TEXT_DIM).grid(row=0, column=0, padx=3)
        self.player_var = tk.StringVar()
        self.player_combo = ttk.Combobox(pf_inner, textvariable=self.player_var, width=12)
        self.player_combo.grid(row=0, column=1, padx=3)

        tk.Button(pf_inner, text="新增/選取", command=self._select_player,
                  bg=BG3, fg=ACCENT, relief="flat", font=("Consolas", 9),
                  cursor="hand2").grid(row=0, column=2, padx=3)
        tk.Button(pf_inner, text="刪除", command=self._delete_player,
                  bg=BG3, fg=RED, relief="flat", font=("Consolas", 9),
                  cursor="hand2").grid(row=0, column=3, padx=3)

        # ── Natural8 Smart HUD 欄位輸入 ──
        sf2 = self._section(self, "輸入 Natural8 Smart HUD 數值", YELLOW)
        sf2.pack(fill="x", padx=10, pady=3)
        sf_inner = tk.Frame(sf2, bg=BG2)
        sf_inner.pack(pady=4, padx=6, fill="x")

        self.stat_vars = {}
        stats_layout = [
            # (key, label, row, col)
            ("hands", "Hands", 0, 0),
            ("vpip",  "VPIP %", 0, 2),
            ("pfr",   "PFR %", 0, 4),
            ("ats",   "ATS %", 1, 0),
            ("threebet", "3BET %", 1, 2),
            ("cb",    "CB %", 1, 4),
            ("fcb",   "FCB %", 2, 0),
            ("ccb",   "CCB %", 2, 2),
            ("rcb",   "RCB %", 2, 4),
            ("wt",    "WT %", 3, 0),
            ("wsd",   "WSD %", 3, 2),
            ("taf",   "TAF %", 3, 4),
        ]
        for key, label, row, col in stats_layout:
            self._lbl(sf_inner, f"{label}:", bg=BG2, fg=TEXT_DIM,
                      font=("Consolas", 8)).grid(row=row, column=col, padx=3, sticky="e")
            var = tk.StringVar(value="0")
            self.stat_vars[key] = var
            tk.Entry(sf_inner, textvariable=var, width=5,
                     bg=BG3, fg=TEXT, insertbackground=TEXT,
                     font=("Consolas", 10), relief="flat").grid(row=row, column=col+1, padx=3, pady=2)

        self._lbl(sf_inner, "※ 直接從 Natural8 Smart HUD 複製數字填入",
                  bg=BG2, fg=TEXT_DIM, font=("Consolas", 7)).grid(
                  row=4, column=0, columnspan=6, pady=2)

        # ── 按鈕 ──
        btn_frame = tk.Frame(self, bg=BG)
        btn_frame.pack(fill="x", padx=10, pady=4)

        def btn(text, cmd, fg_color):
            return tk.Button(btn_frame, text=text, command=cmd,
                             bg=BG2, fg=fg_color, relief="flat",
                             font=("Consolas", 10, "bold"),
                             cursor="hand2", padx=8, pady=4)

        btn("💾 儲存對手", self._save_player, GREEN).pack(side="left", padx=3)
        btn("🔍 取得建議", self._get_advice, ACCENT).pack(side="left", padx=3)
        btn("📋 玩家列表", self._show_list, YELLOW).pack(side="left", padx=3)

        # ── 建議輸出 ──
        out_f = self._section(self, "建議", GREEN)
        out_f.pack(fill="both", expand=True, padx=10, pady=3)

        self.advice_text = tk.Text(
            out_f, bg="#0a0e14", fg=GREEN,
            font=("Consolas", 10), wrap="word",
            relief="flat", state="disabled",
            insertbackground=TEXT, padx=6, pady=6
        )
        sb = tk.Scrollbar(out_f, command=self.advice_text.yview, bg=BG2)
        self.advice_text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.advice_text.pack(fill="both", expand=True)

        # 底部
        footer = tk.Frame(self, bg=BG)
        footer.pack(fill="x", padx=10, pady=(0, 6))
        self._lbl(footer, "※ 視窗永遠置頂 | 數據每場重置", fg=TEXT_DIM,
                  font=("Consolas", 7)).pack(side="left")

        self._refresh_player_list()
        self._set_output("← 填入對手 Smart HUD 數值後點「取得建議」\n\nNatural8 Smart HUD 欄位說明：\n"
                         "VPIP=入池率  PFR=翻前加注率  ATS=偷盲率\n"
                         "3BET=3-Bet率  CB=翻牌C-Bet率\n"
                         "FCB=面對C-Bet棄牌率  CCB=面對C-Bet跟注率\n"
                         "RCB=面對C-Bet加注率  WT=WTSD攤牌率\n"
                         "WSD=攤牌勝率  TAF=總積極頻率")

    def _card_entry(self, parent, var):
        return tk.Entry(parent, textvariable=var, width=5,
                        bg=BG3, fg="#ffffff", insertbackground="white",
                        font=("Consolas", 13, "bold"), relief="flat")

    # ───────── 邏輯 ─────────

    def _select_player(self):
        name = self.player_var.get().strip()
        if not name:
            return
        if name not in self.players:
            self.players[name] = PlayerStats(name=name)
            self._refresh_player_list()
            self._set_output(f"✅ 新增玩家：{name}\n填入 Smart HUD 數值後儲存")
        else:
            self._load_stats_to_ui(self.players[name])
            p = self.players[name]
            ptype, _ = p.player_type()
            self._set_output(f"📂 載入：{name}\n手數：{p.hands} | 類型：{ptype}")

    def _delete_player(self):
        name = self.player_var.get().strip()
        if name in self.players:
            del self.players[name]
            self._refresh_player_list()
            self.player_var.set("")
            self._set_output(f"🗑 已刪除：{name}")
            self.save_players()

    def _save_player(self):
        name = self.player_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "請先輸入或選取對手 ID")
            return
        stats = self._read_stats_from_ui(name)
        self.players[name] = stats
        self._refresh_player_list()
        ptype, _ = stats.player_type()
        self._set_output(f"💾 已儲存：{name}\n類型：{ptype}\nVPIP {stats.vpip:.0f}% / PFR {stats.pfr:.0f}%")
        self.save_players()

    def _get_advice(self):
        name = self.player_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "請選取對手")
            return
        if name not in self.players:
            p = self._read_stats_from_ui(name)
        else:
            p = self._read_stats_from_ui(name)
            self.players[name] = p

        c1 = self.card1_var.get().strip()
        c2 = self.card2_var.get().strip()
        hcat = hand_category(c1, c2) if c1 and c2 else "unknown"
        position = self.pos_var.get()
        sit_raw = self.sit_var.get().split("|")[0].strip()

        ptype, pcolor = p.player_type()

        lines = []
        lines.append(f"═══ 對手：{name} ═══")
        lines.append(f"類型：{ptype}")
        lines.append(f"VPIP {p.vpip:.0f}% | PFR {p.pfr:.0f}% | Gap {p.gap:.0f}%")
        lines.append(f"3Bet {p.threebet:.0f}% | FCB {p.fcb:.0f}% | TAF {p.taf:.0f}%")
        if c1 and c2:
            hcat_map = {"premium": "溢價牌 🔴", "strong": "強牌 🟠",
                        "medium": "中等牌 🟡", "speculative": "投機牌 🔵",
                        "weak": "弱牌 ⚪", "unknown": "未知"}
            lines.append(f"手牌：{c1.upper()} {c2.upper()} → {hcat_map.get(hcat, hcat)}")
        lines.append(f"位置：{position}")
        lines.append("─" * 32)

        # 翻前建議
        pf_advice = get_preflop_advice(p, hcat, position, sit_raw)
        lines.extend(pf_advice)
        lines.append("")

        # 翻後提示
        lines.append("【翻後注意】")
        lines.extend(get_postflop_tips(p))
        lines.append("")

        # 深度分析弱點
        lines.append("【可利用弱點】")
        lines.extend(analyze_player(p))

        self._set_output("\n".join(lines))
        self.save_players()

    def _show_list(self):
        if not self.players:
            self._set_output("目前沒有儲存任何玩家")
            return
        lines = ["📋 玩家列表", "═" * 32]
        for name, p in sorted(self.players.items(),
                               key=lambda x: x[1].hands, reverse=True):
            ptype, _ = p.player_type()
            lines.append(f"► {name}")
            lines.append(f"  {ptype}")
            lines.append(f"  VPIP:{p.vpip:.0f}% PFR:{p.pfr:.0f}% 3B:{p.threebet:.0f}%")
            lines.append(f"  FCB:{p.fcb:.0f}% TAF:{p.taf:.0f}% WSD:{p.wsd:.0f}%")
            lines.append("─" * 32)
        self._set_output("\n".join(lines))

    # ───────── 輔助 ─────────

    def _read_stats_from_ui(self, name: str) -> PlayerStats:
        def fval(key):
            try:
                return float(self.stat_vars[key].get())
            except Exception:
                return 0.0
        return PlayerStats(
            name=name,
            hands=int(fval("hands")),
            vpip=fval("vpip"),
            pfr=fval("pfr"),
            ats=fval("ats"),
            threebet=fval("threebet"),
            cb=fval("cb"),
            fcb=fval("fcb"),
            ccb=fval("ccb"),
            rcb=fval("rcb"),
            wt=fval("wt"),
            wsd=fval("wsd"),
            taf=fval("taf"),
        )

    def _load_stats_to_ui(self, p: PlayerStats):
        for key in self.stat_vars:
            val = getattr(p, key, 0)
            self.stat_vars[key].set(f"{val:.0f}" if key != "hands" else str(int(val)))

    def _set_output(self, text: str):
        self.advice_text.configure(state="normal")
        self.advice_text.delete("1.0", "end")
        self.advice_text.insert("end", text)
        self.advice_text.configure(state="disabled")

    def _refresh_player_list(self):
        self.player_combo["values"] = list(self.players.keys())

    # ───────── 存讀檔 ─────────

    def save_players(self):
        data = {k: asdict(v) for k, v in self.players.items()}
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load_players(self):
        if not os.path.exists(SAVE_FILE):
            return
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in data.items():
                self.players[k] = PlayerStats(**v)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = PokerHUD()
    app.mainloop()
