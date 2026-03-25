"""
bet_calculator.py - 下注計算器
根據底池大小、籌碼計算具體下注金額
"""

from typing import Tuple, Dict


def calc_open_size(position: str, bb_size: float, ante: float = 0) -> Dict:
    """
    計算翻前開注金額
    Args:
        position: 位置
        bb_size: 一個大盲的金額，例如 2.0 = $2
        ante: 前注金額（若有）
    Returns:
        dict: amount, bb_count, note
    """
    sizes = {"LJ": 2.5, "HJ": 2.5, "CO": 2.5, "BTN": 2.5, "SB": 3.0}
    mult = sizes.get(position.upper(), 2.5)
    amount = round(mult * bb_size, 2)
    return {
        "amount": amount,
        "bb_count": mult,
        "note": f"開注 {mult}BB = ${amount:.2f}",
    }


def calc_3bet_size(open_raise: float, pot_before: float, ip: bool = True) -> Dict:
    """
    計算 3-Bet 大小
    Args:
        open_raise: 對手開注金額
        pot_before: 3-Bet 前底池（含開注）
        ip: 是否在位置
    Returns:
        dict: amount, note
    """
    # IP: 3x 開注；OOP: 3.5x 開注（業界標準）
    mult = 3.0 if ip else 3.5
    amount = round(open_raise * mult, 2)
    # 確認至少達到底池的 35%（IP）或 40%（OOP）
    pot_pct = round(amount / (pot_before + amount) * 100, 1)
    return {
        "amount": amount,
        "multiplier": mult,
        "pot_pct": pot_pct,
        "note": f"3-Bet {'IP' if ip else 'OOP'} {mult}x = ${amount:.2f} (底池 {pot_pct}%)",
    }


def calc_4bet_size(three_bet: float, pot: float) -> Dict:
    """
    計算 4-Bet 大小
    標準 4-Bet = 2.2-2.5x 3-Bet 金額
    """
    amount = round(three_bet * 2.3, 2)
    return {
        "amount": amount,
        "note": f"4-Bet 2.3x = ${amount:.2f}",
    }


def calc_cbet_size(pot: float, board_texture: str = "medium", ip: bool = True) -> Dict:
    """
    計算翻牌 C-Bet 大小
    Args:
        pot: 翻牌前底池大小
        board_texture: "dry"(乾燥A72) / "medium" / "wet"(987兩色) / "paired"(對子牌面)
        ip: 是否在位置
    Returns:
        dict: amount, pct, note
    """
    texture_pct = {
        "dry": 0.33,      # 乾燥牌面用小注，保護範圍
        "medium": 0.50,   # 中等牌面半底池
        "wet": 0.67,      # 濕潤牌面大注，保護牌力
        "paired": 0.40,   # 對子牌面中小注
    }
    # OOP 稍微調大
    pct = texture_pct.get(board_texture.lower(), 0.50)
    if not ip:
        pct = min(pct + 0.08, 0.75)

    amount = round(pot * pct, 2)
    texture_name = {"dry": "乾燥", "medium": "中等", "wet": "濕潤", "paired": "對子"}.get(board_texture, board_texture)

    return {
        "amount": amount,
        "pct": round(pct * 100),
        "texture": texture_name,
        "note": f"C-Bet {texture_name}牌面 {round(pct*100)}% = ${amount:.2f}",
    }


def calc_turn_bet(pot: float, is_barrel: bool = True, ip: bool = True) -> Dict:
    """
    計算轉牌下注大小
    轉牌通常比翻牌大注（66-75%底池）
    """
    pct = 0.67 if is_barrel else 0.50
    amount = round(pot * pct, 2)
    return {
        "amount": amount,
        "pct": round(pct * 100),
        "note": f"轉牌 {round(pct*100)}% = ${amount:.2f}{'（雙桶施壓）' if is_barrel else ''}",
    }


def calc_river_bet(pot: float, bet_type: str = "value") -> Dict:
    """
    計算河牌下注大小
    Args:
        bet_type: "value"(薄值) / "bluff"(詐唬) / "overbet"(超額)
    """
    sizes = {"value": 0.60, "bluff": 0.75, "overbet": 1.25}
    pct = sizes.get(bet_type, 0.60)
    amount = round(pot * pct, 2)
    type_name = {"value": "Value 下注", "bluff": "詐唬下注", "overbet": "超額下注"}.get(bet_type)
    return {
        "amount": amount,
        "pct": round(pct * 100),
        "note": f"河牌{type_name} {round(pct*100)}% = ${amount:.2f}",
    }


def calc_overbet(pot: float) -> Dict:
    """超額下注（1.2x-2x 底池）"""
    amount = round(pot * 1.33, 2)
    return {
        "amount": amount,
        "note": f"超額下注 133% = ${amount:.2f}（施壓 / 極化打法）",
    }


def pot_odds(call_amount: float, pot: float) -> Dict:
    """
    計算跟注的底池賠率
    Args:
        call_amount: 需要跟的金額
        pot: 跟注前底池大小
    Returns:
        需要的最小勝率 %
    """
    total = pot + call_amount
    required_equity = round(call_amount / total * 100, 1)
    ratio = round(pot / call_amount, 1)
    return {
        "required_equity": required_equity,
        "ratio": f"{ratio}:1",
        "note": f"底池賠率 {ratio}:1，需要最少 {required_equity}% 勝率才值得跟",
    }


def spr(stack: float, pot: float) -> Dict:
    """
    計算 SPR（Stack-to-Pot Ratio）
    SPR 低 (<4): 適合用強牌 all-in
    SPR 中 (4-13): 正常打法
    SPR 高 (>13): 更保守，投機牌有價值
    """
    if pot <= 0:
        return {"spr": 999, "note": "底池為零"}
    ratio = round(stack / pot, 1)
    if ratio < 2:
        note = f"SPR={ratio} 超低，準備 All-In，只用強牌"
    elif ratio < 4:
        note = f"SPR={ratio} 低，適合 Top Pair+ 全押"
    elif ratio < 10:
        note = f"SPR={ratio} 中等，正常打法"
    elif ratio < 15:
        note = f"SPR={ratio} 高，套裝牌/順子聽牌更有價值"
    else:
        note = f"SPR={ratio} 超高，需要強听牌或堅果才全押"
    return {"spr": ratio, "note": note}


def ev_simple(equity: float, pot: float, call_amount: float) -> Dict:
    """
    簡單 EV 計算（翻牌前跟注）
    equity: 0.0-1.0 勝率
    pot: 跟注前底池
    call_amount: 需要跟的金額
    """
    ev = round(equity * (pot + call_amount) - (1 - equity) * call_amount, 2)
    is_positive = ev > 0
    return {
        "ev": ev,
        "is_positive": is_positive,
        "note": f"EV = ${ev:.2f} ({'✅ 正 EV，值得跟注' if is_positive else '❌ 負 EV，棄牌'})",
    }


def implied_odds(call_amount: float, pot: float, expected_win_on_later_streets: float) -> Dict:
    """
    隱含賠率計算（用於聽牌）
    expected_win_on_later_streets: 預期後街能贏的額外金額
    """
    effective_pot = pot + expected_win_on_later_streets
    required_equity = round(call_amount / (effective_pot + call_amount) * 100, 1)
    return {
        "required_equity": required_equity,
        "note": f"含隱含賠率需要 {required_equity}% 勝率（預期後街再贏 ${expected_win_on_later_streets:.2f}）",
    }


def recommend_bet_size(situation: str, pot: float, stack: float,
                       call_amount: float = 0, board: str = "medium") -> Dict:
    """
    綜合建議：根據情境給出最佳下注金額
    Args:
        situation: "open"/"3bet"/"cbet"/"turn"/"river_value"/"river_bluff"
        pot: 當前底池
        stack: 你的剩餘籌碼
        call_amount: 需要跟注的金額（若有）
        board: 牌面質地
    """
    if situation == "cbet":
        r = calc_cbet_size(pot, board)
    elif situation == "turn":
        r = calc_turn_bet(pot)
    elif situation == "river_value":
        r = calc_river_bet(pot, "value")
    elif situation == "river_bluff":
        r = calc_river_bet(pot, "bluff")
    elif situation == "overbet":
        r = calc_overbet(pot)
    else:
        r = {"amount": round(pot * 0.5, 2), "note": "半底池標準下注"}

    # 確保不超過籌碼
    if r["amount"] >= stack * 0.67:
        r["amount"] = stack
        r["note"] += f" → 超過 2/3 籌碼，建議 All-In ${stack:.2f}"

    r["spr"] = spr(stack - r["amount"], pot + r["amount"])["note"]
    return r


if __name__ == "__main__":
    # 測試
    print("=== 開注計算 ===")
    print(calc_open_size("BTN", 2.0))
    print(calc_open_size("SB", 2.0))

    print("\n=== 3-Bet 計算 ===")
    # BTN 開到 $5 (2.5BB @ $2), pot = $8 (含 blinds)
    print(calc_3bet_size(5.0, 8.0, ip=True))
    print(calc_3bet_size(5.0, 8.0, ip=False))

    print("\n=== C-Bet 計算 ===")
    print(calc_cbet_size(15.0, "dry"))
    print(calc_cbet_size(15.0, "wet"))

    print("\n=== 底池賠率 ===")
    print(pot_odds(4.0, 12.0))

    print("\n=== SPR ===")
    print(spr(180.0, 15.0))

    print("\n=== EV ===")
    print(ev_simple(0.35, 12.0, 4.0))
