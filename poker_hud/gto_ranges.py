"""
gto_ranges.py - GTO 開牌範圍資料庫
基於真實數據來源：
  - Pluribus AI (Facebook/CMU 2019, 6-max NLHE)
  - PokerCoaching.com Exploitative Charts (100BB deep)
  - Beasts of Poker 6-Max Strategy Guide 2026
  - Hand2Note 專業玩家統計分析

6-max NL Hold'em 標準 100BB 深度
"""

from typing import Dict, List, Tuple, Optional

# ─────────────────────────────────────────────────────────────────
# 手牌正規化工具
# ─────────────────────────────────────────────────────────────────

RANKS = "AKQJT98765432"
RANK_VAL = {r: i for i, r in enumerate(RANKS)}

def normalize_hand(c1: str, c2: str) -> str:
    """
    將兩張牌正規化為標準手牌字串
    例如: "Ah","Ks" -> "AKs"  "3d","3c" -> "33"  "Th","7s" -> "T7o"
    """
    c1, c2 = c1.upper().strip(), c2.upper().strip()
    if len(c1) < 2 or len(c2) < 2:
        return ""
    r1, s1 = c1[:-1], c1[-1]
    r2, s2 = c2[:-1], c2[-1]
    # 大的牌在前
    if RANK_VAL.get(r1, 99) > RANK_VAL.get(r2, 99):
        r1, r2 = r2, r1
        s1, s2 = s2, s1
    if r1 == r2:
        return f"{r1}{r2}"          # 對子
    suited = s1 == s2
    return f"{r1}{r2}{'s' if suited else 'o'}"


def hand_in_range(hand: str, range_list: List[str]) -> bool:
    """檢查手牌是否在範圍內"""
    return hand in range_list


# ─────────────────────────────────────────────────────────────────
# 6-Max GTO 開牌範圍 (RFI - Raise First In)
# 來源: Pluribus AI + PokerCoaching Exploitative 100BB
# ─────────────────────────────────────────────────────────────────

# LJ (最前位，相當於 Full Ring 的 UTG+2)  ~16.7%
LJ_RFI = [
    # 對子
    "AA","KK","QQ","JJ","TT","99","88","77","66","55","44","33","22",
    # AX suited
    "AKs","AQs","AJs","ATs","A9s","A8s","A7s","A6s","A5s","A4s","A3s","A2s",
    # AX offsuit
    "AKo","AQo","AJo","ATo",
    # KX suited
    "KQs","KJs","KTs","K9s",
    # KX offsuit
    "KQo","KJo",
    # QX suited
    "QJs","QTs","Q9s",
    # JX suited
    "JTs","J9s",
    # connector suited
    "T9s","98s","87s","76s",
]

# HJ  ~21.1%
HJ_RFI = LJ_RFI + [
    "K8s","K7s",
    "Q8s",
    "J8s",
    "T8s",
    "97s","96s",
    "86s","85s",
    "75s","74s",
    "65s","64s",
    "54s",
    "ATo",  # ATo 從 LJ 起已有，確認
    "KTo",
]
HJ_RFI = list(set(HJ_RFI))

# CO  ~29.7%
CO_RFI = HJ_RFI + [
    "K6s","K5s","K4s","K3s","K2s",
    "Q7s","Q6s","Q5s",
    "J7s","J6s",
    "T7s","T6s",
    "95s","94s","93s",
    "84s","83s",
    "73s","72s",
    "63s","62s",
    "53s","52s",
    "43s","42s",
    "A9o","A8o","A7o","A6o","A5o",
    "KJo","KTo","K9o",
    "QJo","QTo","Q9o",
    "JTo","J9o",
    "T9o",
]
CO_RFI = list(set(CO_RFI))

# BTN  ~44.5%
BTN_RFI = CO_RFI + [
    "K2s",
    "Q4s","Q3s","Q2s",
    "J5s","J4s","J3s","J2s",
    "T5s","T4s","T3s","T2s",
    "92s","82s",
    "32s",
    "A4o","A3o","A2o",
    "K8o","K7o","K6o","K5o",
    "Q8o","Q7o",
    "J8o",
    "T8o",
    "98o","97o",
    "87o","86o",
    "76o",
]
BTN_RFI = list(set(BTN_RFI))

# SB  ~44% (raise策略，不包含limp)
SB_RFI = BTN_RFI + [
    "J2s",
    "T2s",
    "92s","91s",
    "82s",
    "K4o","K3o","K2o",
    "Q6o","Q5o","Q4o",
    "J7o","J6o","J5o",
    "T7o","T6o",
    "96o","95o",
    "85o","84o",
    "75o","74o",
    "65o","64o",
    "54o","53o",
]
SB_RFI = list(set(SB_RFI))

# BB defend range vs 開注 (LJ open)  ~各位置不同
BB_DEFEND_VS_LJ = [
    "AA","KK","QQ","JJ","TT","99","88","77","66","55","44","33","22",
    "AKs","AQs","AJs","ATs","A9s","A8s","A7s","A6s","A5s","A4s","A3s","A2s",
    "AKo","AQo","AJo","ATo","A9o","A8o",
    "KQs","KJs","KTs","K9s","K8s","K7s","K6s","K5s",
    "KQo","KJo","KTo",
    "QJs","QTs","Q9s","Q8s","Q7s",
    "QJo","QTo","Q9o",
    "JTs","J9s","J8s","J7s",
    "JTo","J9o",
    "T9s","T8s","T7s","T6s",
    "T9o","T8o",
    "98s","97s","96s","95s",
    "98o","97o",
    "87s","86s","85s","84s",
    "87o","86o",
    "76s","75s","74s","73s",
    "76o",
    "65s","64s","63s","62s",
    "54s","53s","52s",
    "43s","42s",
    "32s",
]


# ─────────────────────────────────────────────────────────────────
# 3-Bet 範圍（面對各位置開注）
# ─────────────────────────────────────────────────────────────────

# IP 3-Bet (在位置) - 偏向 value + bluff
_3BET_VALUE = ["AA","KK","QQ","JJ","AKs","AKo","AQs"]
_3BET_BLUFF_SUITED = ["A5s","A4s","A3s","A2s","KJs","QJs","JTs","T9s","98s"]
_3BET_BLUFF_BTN = _3BET_BLUFF_SUITED + ["K5s","K4s","K3s","Q8s","J8s","T7s","87s","76s"]

THREE_BET_RANGES = {
    "vs_LJ_open": {
        "CO": _3BET_VALUE + ["AQo","AJs","A5s","A4s"],
        "BTN": _3BET_VALUE + ["AQo","AJs","ATs","A5s","A4s","A3s","KQs","QJs"],
        "SB": _3BET_VALUE + ["AQo","AJs","ATs","A5s","A4s","A3s","KQs"],
        "BB": _3BET_VALUE + ["AQo","AJs","ATs","A9s","A5s","A4s","A3s","KQs","QJs","JTs"],
    },
    "vs_HJ_open": {
        "CO": _3BET_VALUE + ["AQo","AJs","A5s","A4s","A3s"],
        "BTN": _3BET_VALUE + ["AQo","AJs","ATs","A5s","A4s","A3s","A2s","KQs"],
        "SB": _3BET_VALUE + ["AQo","AJs","ATs","A5s","A4s","A3s"],
        "BB": _3BET_VALUE + ["AQo","AJs","ATs","A9s","A5s","A4s","A3s","A2s","KQs","QJs"],
    },
    "vs_CO_open": {
        "BTN": _3BET_VALUE + ["AQo","AJo","ATs","A5s","A4s","A3s","A2s","KQs","KJs","QJs","JTs"],
        "SB": _3BET_VALUE + ["AQo","AJs","A5s","A4s","A3s"],
        "BB": _3BET_VALUE + ["AQo","AJo","ATs","A5s","A4s","A3s","A2s","KQs","KJs","QJs"],
    },
    "vs_BTN_open": {
        "SB": _3BET_VALUE + ["AQo","AJo","ATo","A5s","A4s","A3s","A2s","KQs","KJs","QJs","JTs"],
        "BB": _3BET_VALUE + ["AQo","AJo","ATo","A9o","A5s","A4s","A3s","A2s","KQs","KJs","KTs","QJs","JTs","T9s"],
    },
}

# ─────────────────────────────────────────────────────────────────
# 4-Bet 範圍（面對 3-Bet）
# ─────────────────────────────────────────────────────────────────

FOUR_BET_RANGES = {
    "default_value": ["AA","KK","QQ","AKs","AKo"],
    "default_bluff": ["A5s","A4s","A3s","A2s"],  # 帶 A blocker 的 bluff
    "vs_aggressive_3bettor": ["AA","KK","QQ","JJ","AKs","AKo","AQs","A5s","A4s"],
}

# ─────────────────────────────────────────────────────────────────
# 下注大小標準（業界標準）
# ─────────────────────────────────────────────────────────────────

OPEN_SIZES = {
    # 各位置開注大小（BB 倍數），100BB deep 標準
    "LJ":  2.5,
    "HJ":  2.5,
    "CO":  2.5,
    "BTN": 2.5,
    "SB":  3.0,   # SB 加大因為 BB 有位置
    "BB":  None,  # BB 不開注
}

# 3-Bet 大小
THREE_BET_SIZE = {
    "IP":  3.0,   # 在位置：3x 開注金額 (約底池的35%)
    "OOP": 3.5,   # 不在位置：3.5x 開注金額
}

# C-Bet 大小（基於牌面質地）
CBET_SIZES = {
    "dry":    0.33,   # 乾燥牌面 (例: A72 rainbow) - 小注
    "medium": 0.50,   # 中等牌面 - 半底池
    "wet":    0.67,   # 濕潤牌面 (例: 987 兩色) - 大注
    "paired": 0.40,   # 對子牌面 - 中小注
}

# ─────────────────────────────────────────────────────────────────
# RFI 範圍字典
# ─────────────────────────────────────────────────────────────────

RFI_RANGES = {
    "LJ": LJ_RFI,
    "HJ": HJ_RFI,
    "CO": CO_RFI,
    "BTN": BTN_RFI,
    "SB": SB_RFI,
    "BB": [],  # BB 不開注
}


# ─────────────────────────────────────────────────────────────────
# 主要查詢函數
# ─────────────────────────────────────────────────────────────────

def lookup_hand(hand: str, position: str, situation: str,
                villain_pos: str = "") -> Dict:
    """
    查詢手牌的 GTO 行動建議

    Args:
        hand: 標準手牌字串，如 "AKs", "AKo", "AA"
        position: 我的位置 "LJ","HJ","CO","BTN","SB","BB"
        situation: 情境
            "rfi"         - Raise First In (翻前無人入池)
            "vs_open"     - 面對別人的開注
            "vs_3bet"     - 面對 3-Bet
            "vs_4bet"     - 面對 4-Bet
            "bb_vs_open"  - 我在 BB 面對開注
        villain_pos: 對手位置（用於 vs_open, vs_3bet）

    Returns:
        dict with keys: action, freq, size_note, note
            action: "raise" | "call" | "fold" | "raise_or_call"
            freq: 0.0-1.0 (GTO 混合策略頻率)
            size_note: 建議大小說明
            note: 中文說明
    """
    pos = position.upper()
    sit = situation.lower()
    vpos = villain_pos.upper()

    result = {
        "action": "fold",
        "freq": 1.0,
        "size_note": "",
        "note": "不在範圍內，棄牌",
        "gto": True,
    }

    # ── RFI ──
    if sit == "rfi":
        rfi = RFI_RANGES.get(pos, [])
        if hand in rfi:
            size = OPEN_SIZES.get(pos, 2.5)
            result.update({
                "action": "raise",
                "freq": 1.0,
                "size_note": f"{size}BB",
                "note": f"GTO 開牌範圍內，標準開注 {size}BB",
            })
        else:
            result.update({
                "action": "fold",
                "freq": 1.0,
                "size_note": "",
                "note": f"不在 {pos} GTO 開牌範圍內，棄牌",
            })

    # ── vs_open ──
    elif sit == "vs_open":
        # 找對應的 3-Bet 範圍鍵
        range_key = f"vs_{vpos}_open" if vpos else None
        three_bet_range = []
        if range_key and pos in THREE_BET_RANGES.get(range_key, {}):
            three_bet_range = THREE_BET_RANGES[range_key][pos]

        if hand in three_bet_range:
            ip = pos in ("CO", "BTN") or (pos == "SB" and vpos in ("LJ", "HJ", "CO"))
            size_mult = THREE_BET_SIZE["IP"] if ip else THREE_BET_SIZE["OOP"]
            result.update({
                "action": "raise",
                "freq": 1.0,
                "size_note": f"{size_mult}x 開注金額",
                "note": f"在 3-Bet 範圍內，{'有位置' if ip else '無位置'} 3-Bet {size_mult}x",
            })
        else:
            # 是否在跟注範圍（大概判斷）
            call_range = _get_call_range(pos, vpos)
            if hand in call_range:
                result.update({
                    "action": "call",
                    "freq": 1.0,
                    "size_note": "跟注",
                    "note": "跟注範圍內，保留位置優勢",
                })
            else:
                result.update({
                    "action": "fold",
                    "note": "不在 3-Bet 或跟注範圍，棄牌",
                })

    # ── vs_3bet ──
    elif sit == "vs_3bet":
        four_bet = FOUR_BET_RANGES["default_value"] + FOUR_BET_RANGES["default_bluff"]
        call_3bet = ["TT", "99", "88", "AQo", "AJs", "ATs", "KQs", "KQo", "QJs", "JTs", "T9s"]

        if hand in FOUR_BET_RANGES["default_value"]:
            result.update({
                "action": "raise",
                "freq": 1.0,
                "size_note": "2.5x 3-Bet 金額",
                "note": "4-Bet Value！強牌不怕再加注",
            })
        elif hand in FOUR_BET_RANGES["default_bluff"]:
            result.update({
                "action": "raise",
                "freq": 0.5,  # GTO 混合策略，50% 4-Bet
                "size_note": "2.5x 3-Bet 金額",
                "note": "4-Bet Bluff（帶 A blocker），混合策略 50%",
            })
        elif hand in call_3bet:
            result.update({
                "action": "call",
                "freq": 1.0,
                "size_note": "跟注",
                "note": "跟注面對 3-Bet，有翻後價值",
            })
        else:
            result.update({
                "action": "fold",
                "note": "棄牌，不在 4-Bet 或跟注範圍",
            })

    # ── vs_4bet ──
    elif sit == "vs_4bet":
        shove_range = ["AA", "KK", "QQ", "AKs", "AKo"]
        if hand in shove_range:
            result.update({
                "action": "raise",
                "freq": 1.0,
                "size_note": "All-In",
                "note": "All-In！溢價手牌面對 4-Bet",
            })
        elif hand in ["JJ", "AQs"]:
            result.update({
                "action": "call",
                "freq": 1.0,
                "size_note": "跟注",
                "note": "跟注或 shove 視 SPR，JJ/AQs 勉強跟注",
            })
        else:
            result.update({
                "action": "fold",
                "note": "面對 4-Bet 棄牌，保留籌碼",
            })

    # ── bb_vs_open ──
    elif sit == "bb_vs_open":
        # BB 有超值跟注，防守範圍更寬
        defend = BB_DEFEND_VS_LJ  # 用最緊的做基礎
        three_bet_bb = []
        range_key = f"vs_{vpos}_open" if vpos else "vs_LJ_open"
        if "BB" in THREE_BET_RANGES.get(range_key, {}):
            three_bet_bb = THREE_BET_RANGES[range_key]["BB"]

        if hand in three_bet_bb:
            result.update({
                "action": "raise",
                "freq": 1.0,
                "size_note": "3.5x 開注（無位置）",
                "note": "BB 3-Bet，無位置用大注壓制",
            })
        elif hand in defend:
            result.update({
                "action": "call",
                "freq": 1.0,
                "size_note": "跟注",
                "note": "BB 防守跟注（有超值跟注優勢）",
            })
        else:
            result.update({
                "action": "fold",
                "note": "不在 BB 防守範圍，棄牌",
            })

    return result


def _get_call_range(my_pos: str, villain_pos: str) -> List[str]:
    """
    根據位置關係返回跟注範圍（簡化版）
    有位置 (IP) 跟注範圍更寬，無位置 (OOP) 更窄
    """
    ip_positions = {"BTN": ["LJ","HJ","CO","SB"],
                    "CO":  ["LJ","HJ"],
                    "HJ":  ["LJ"],
                    "SB":  []}  # SB 永遠無位置

    is_ip = villain_pos in ip_positions.get(my_pos, [])

    if is_ip:
        # 有位置跟注範圍
        return [
            "TT","99","88","77","66","55","44","33","22",
            "AQo","AJo","ATo",
            "AJs","ATs","A9s","A8s",
            "KQs","KJs","KTs","K9s",
            "KQo","KJo",
            "QJs","QTs","Q9s",
            "JTs","J9s",
            "T9s","T8s",
            "98s","87s","76s","65s","54s",
        ]
    else:
        # 無位置跟注範圍（更緊）
        return [
            "QQ","JJ","TT","99","88",
            "AQo","AJo",
            "AJs","ATs",
            "KQs","KJs",
            "KQo",
            "QJs","JTs",
        ]


# ─────────────────────────────────────────────────────────────────
# 快速查詢：手牌是否在某位置的 RFI 範圍
# ─────────────────────────────────────────────────────────────────

def is_in_rfi(hand: str, position: str) -> bool:
    return hand in RFI_RANGES.get(position.upper(), [])

def get_rfi_size(position: str) -> float:
    return OPEN_SIZES.get(position.upper(), 2.5)

def get_cbet_size(texture: str) -> float:
    """返回 C-Bet 大小（底池比例）"""
    return CBET_SIZES.get(texture.lower(), 0.50)


# ─────────────────────────────────────────────────────────────────
# 測試
# ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        ("AKs", "BTN", "rfi", ""),
        ("72o", "BTN", "rfi", ""),
        ("AKs", "BTN", "vs_open", "CO"),
        ("JJ",  "BTN", "vs_3bet", ""),
        ("A5s", "BTN", "vs_3bet", ""),
        ("72o", "BB",  "bb_vs_open", "BTN"),
        ("AQs", "BB",  "bb_vs_open", "CO"),
    ]
    for h, p, s, v in tests:
        r = lookup_hand(h, p, s, v)
        print(f"{h:5} | {p:4} | {s:12} vs {v:4} → {r['action']:10} | {r['note']}")
