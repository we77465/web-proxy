"""
screen_reader.py - 螢幕讀取模組
適用 Windows + Natural8 (GGPoker 網絡)

Natural8 桌面標準佈局 (1920x1080):
  - 玩家手牌: 下方中間 x:820-1100, y:850-950
  - 公共牌:   中間     x:620-1300, y:480-580
  - 底池大小: 中上方   x:850-1070, y:440-480
  - 籌碼金額: 各座位旁
  - 行動按鈕: 右下角   x:1400-1900, y:920-980
  - Dealer D: 各座位旁

套件需求: pip install mss pillow pytesseract opencv-python numpy
"""

import os
import json
import re
from typing import Optional, List, Tuple, Dict

# 延遲匯入（Windows 環境才能用）
try:
    import numpy as np
    import cv2
    from PIL import Image, ImageEnhance, ImageFilter
    import mss
    import pytesseract
    # Windows 上設定 tesseract 路徑
    if os.name == 'nt':
        pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
    DEPS_OK = True
except ImportError:
    DEPS_OK = False
    print("⚠️  缺少套件，請執行 install.bat 安裝")

# 校準檔案路徑
CALIB_FILE = os.path.join(os.path.dirname(__file__), "calibration.json")
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "card_templates")

# ─── 預設座標（1920x1080，Natural8 標準視窗）───
DEFAULT_REGIONS = {
    "pot":         {"x": 850,  "y": 435, "w": 220, "h": 45},
    "my_card1":    {"x": 830,  "y": 850, "w": 100, "h": 105},
    "my_card2":    {"x": 945,  "y": 850, "w": 100, "h": 105},
    "community":   {"x": 615,  "y": 475, "w": 695, "h": 110},
    "my_stack":    {"x": 855,  "y": 965, "w": 180, "h": 35},
    "call_amount": {"x": 1560, "y": 925, "w": 160, "h": 40},
    # 6個座位的籌碼位置（順時針從底部中間開始）
    "seat_stacks": [
        {"x": 855,  "y": 965, "w": 150, "h": 35},  # seat 0 (my seat, bottom center)
        {"x": 1470, "y": 820, "w": 150, "h": 35},  # seat 1 (bottom right)
        {"x": 1530, "y": 540, "w": 150, "h": 35},  # seat 2 (right)
        {"x": 890,  "y": 310, "w": 150, "h": 35},  # seat 3 (top center)
        {"x": 250,  "y": 540, "w": 150, "h": 35},  # seat 4 (left)
        {"x": 275,  "y": 820, "w": 150, "h": 35},  # seat 5 (bottom left)
    ],
    # Dealer 按鈕位置（各座位旁）
    "dealer_positions": [
        {"x": 970,  "y": 810, "w": 35, "h": 35},   # seat 0 dealer pos
        {"x": 1420, "y": 790, "w": 35, "h": 35},   # seat 1
        {"x": 1490, "y": 510, "w": 35, "h": 35},   # seat 2
        {"x": 840,  "y": 280, "w": 35, "h": 35},   # seat 3
        {"x": 290,  "y": 510, "w": 35, "h": 35},   # seat 4
        {"x": 320,  "y": 790, "w": 35, "h": 35},   # seat 5
    ],
    "window_title": "Natural8",
    "screen_w": 1920,
    "screen_h": 1080,
}

# 6-max 位置名稱（從 dealer 後一位開始算）
POSITION_NAMES_6 = {
    0: "BTN",   # dealer
    1: "SB",
    2: "BB",
    3: "LJ",
    4: "HJ",
    5: "CO",
}


def load_calibration() -> Dict:
    """載入校準設定，若無則使用預設值"""
    if os.path.exists(CALIB_FILE):
        try:
            with open(CALIB_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_REGIONS.copy()


def capture_screen(region: Optional[Dict] = None) -> Optional["np.ndarray"]:
    """
    截圖全螢幕或指定區域
    Args:
        region: {"x":, "y":, "w":, "h":} 或 None(全螢幕)
    Returns:
        numpy BGR array 或 None
    """
    if not DEPS_OK:
        return None
    try:
        with mss.mss() as sct:
            if region:
                mon = {"top": region["y"], "left": region["x"],
                       "width": region["w"], "height": region["h"]}
            else:
                mon = sct.monitors[1]  # 主螢幕
            shot = sct.grab(mon)
            img = np.array(shot)
            return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    except Exception as e:
        print(f"截圖失敗: {e}")
        return None


def capture_table(window_title: str = "Natural8") -> Optional["np.ndarray"]:
    """截取全螢幕（Natural8 通常全螢幕或最大化）"""
    return capture_screen()


def find_window_region() -> Optional[Dict]:
    """
    嘗試找到 Natural8 視窗位置
    Windows 用 pywin32，找不到就用全螢幕
    """
    try:
        import win32gui
        hwnd = win32gui.FindWindow(None, "Natural8")
        if hwnd:
            rect = win32gui.GetWindowRect(hwnd)
            return {
                "x": rect[0], "y": rect[1],
                "w": rect[2] - rect[0],
                "h": rect[3] - rect[1]
            }
    except Exception:
        pass
    # 找不到就回傳 None，用全螢幕
    return None


def preprocess_for_ocr(img: "np.ndarray", enhance: bool = True) -> "Image.Image":
    """
    預處理圖片以提高 OCR 準確度
    - 放大 3x
    - 轉灰階
    - 增強對比
    - 二值化
    """
    if not DEPS_OK:
        return None
    # 放大 3x
    h, w = img.shape[:2]
    img_big = cv2.resize(img, (w * 3, h * 3), interpolation=cv2.INTER_CUBIC)
    # 轉灰階
    gray = cv2.cvtColor(img_big, cv2.COLOR_BGR2GRAY)
    # CLAHE 增強對比
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)
    # 二值化
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(binary)


def _ocr_number(img: "np.ndarray") -> Optional[float]:
    """OCR 讀取數字（金額）"""
    if not DEPS_OK:
        return None
    try:
        pil = preprocess_for_ocr(img)
        config = "--psm 7 -c tessedit_char_whitelist=0123456789.,$"
        text = pytesseract.image_to_string(pil, config=config).strip()
        # 提取數字
        text = text.replace(",", "").replace("$", "")
        match = re.search(r'\d+\.?\d*', text)
        if match:
            return float(match.group())
    except Exception as e:
        print(f"OCR 失敗: {e}")
    return None


def read_pot_size(img: Optional["np.ndarray"] = None) -> Optional[float]:
    """
    讀取底池大小
    Args:
        img: 全桌截圖，None 則自動截圖
    Returns:
        底池金額 float 或 None
    """
    if not DEPS_OK:
        return None
    try:
        calib = load_calibration()
        if img is None:
            img = capture_screen()
        if img is None:
            return None
        region = calib.get("pot", DEFAULT_REGIONS["pot"])
        roi = img[region["y"]:region["y"]+region["h"],
                  region["x"]:region["x"]+region["w"]]
        return _ocr_number(roi)
    except Exception as e:
        print(f"read_pot_size 失敗: {e}")
        return None


def read_player_stack(img: Optional["np.ndarray"] = None, seat: int = 0) -> Optional[float]:
    """
    讀取玩家籌碼
    Args:
        img: 全桌截圖
        seat: 座位號 0-5，0=自己
    """
    if not DEPS_OK:
        return None
    try:
        calib = load_calibration()
        if img is None:
            img = capture_screen()
        if img is None:
            return None
        seats = calib.get("seat_stacks", DEFAULT_REGIONS["seat_stacks"])
        if seat >= len(seats):
            return None
        region = seats[seat]
        roi = img[region["y"]:region["y"]+region["h"],
                  region["x"]:region["x"]+region["w"]]
        return _ocr_number(roi)
    except Exception as e:
        print(f"read_player_stack 失敗: {e}")
        return None


def read_bet_amount(img: Optional["np.ndarray"] = None) -> Optional[float]:
    """
    讀取需要 Call 的金額（右下角行動按鈕旁的數字）
    """
    if not DEPS_OK:
        return None
    try:
        calib = load_calibration()
        if img is None:
            img = capture_screen()
        if img is None:
            return None
        region = calib.get("call_amount", DEFAULT_REGIONS["call_amount"])
        roi = img[region["y"]:region["y"]+region["h"],
                  region["x"]:region["x"]+region["w"]]
        return _ocr_number(roi)
    except Exception as e:
        print(f"read_bet_amount 失敗: {e}")
        return None


def detect_dealer_position(img: Optional["np.ndarray"] = None) -> Optional[int]:
    """
    偵測 Dealer 按鈕位置（白色圓形 D 按鈕）
    使用顏色偵測：尋找白色圓形
    Returns:
        座位號 0-5 或 None
    """
    if not DEPS_OK:
        return None
    try:
        calib = load_calibration()
        if img is None:
            img = capture_screen()
        if img is None:
            return None

        dealer_positions = calib.get("dealer_positions", DEFAULT_REGIONS["dealer_positions"])
        # 轉 HSV
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        # 白色範圍
        lower_white = np.array([0, 0, 200])
        upper_white = np.array([180, 40, 255])
        mask = cv2.inRange(hsv, lower_white, upper_white)

        best_seat = None
        best_score = 0
        for i, pos in enumerate(dealer_positions):
            roi_mask = mask[pos["y"]:pos["y"]+pos["h"],
                           pos["x"]:pos["x"]+pos["w"]]
            score = np.sum(roi_mask) / 255
            # Dealer 按鈕應該有相當多白色像素
            if score > 200 and score > best_score:
                best_score = score
                best_seat = i

        return best_seat
    except Exception as e:
        print(f"detect_dealer_position 失敗: {e}")
        return None


def get_my_position(dealer_seat: int, my_seat: int = 0, total_players: int = 6) -> str:
    """
    根據 Dealer 座位計算我的位置名稱
    Args:
        dealer_seat: dealer 座位號 0-5
        my_seat: 我的座位號（預設 0，下方中間）
        total_players: 人數
    Returns:
        位置名稱 "BTN"/"SB"/"BB"/"LJ"/"HJ"/"CO"
    """
    if dealer_seat is None:
        return "unknown"
    # 相對位置
    relative = (my_seat - dealer_seat) % total_players
    return POSITION_NAMES_6.get(relative, f"seat_{relative}")


def read_hole_cards(img: Optional["np.ndarray"] = None) -> Optional[List[str]]:
    """
    讀取自己的手牌（使用模板匹配）
    需要 card_templates/ 目錄存放 52 張牌的模板圖片
    模板命名: As.png, Kh.png, 2c.png 等

    Returns:
        ["As", "Kh"] 格式或 None（讀取失敗）
    """
    if not DEPS_OK:
        return None

    # 檢查模板目錄
    if not os.path.exists(TEMPLATES_DIR):
        print(f"⚠️  找不到 card_templates/ 目錄")
        print("    請先執行 calibration_tool.py 提取手牌模板")
        return None

    templates = {}
    try:
        for fname in os.listdir(TEMPLATES_DIR):
            if fname.endswith(".png"):
                card_name = fname[:-4]  # 去掉 .png
                tpl_path = os.path.join(TEMPLATES_DIR, fname)
                tpl = cv2.imread(tpl_path, cv2.IMREAD_GRAYSCALE)
                if tpl is not None:
                    templates[card_name] = tpl
    except Exception as e:
        print(f"讀取模板失敗: {e}")
        return None

    if not templates:
        print("⚠️  card_templates/ 目錄為空，請先校準")
        return None

    try:
        calib = load_calibration()
        if img is None:
            img = capture_screen()
        if img is None:
            return None

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        cards = []

        for region_key in ["my_card1", "my_card2"]:
            region = calib.get(region_key, DEFAULT_REGIONS[region_key])
            roi = gray[region["y"]:region["y"]+region["h"],
                       region["x"]:region["x"]+region["w"]]

            best_card = None
            best_score = -1

            for card_name, tpl in templates.items():
                # 調整模板大小匹配 ROI
                tpl_resized = cv2.resize(tpl, (roi.shape[1], roi.shape[0]))
                result = cv2.matchTemplate(roi, tpl_resized, cv2.TM_CCOEFF_NORMED)
                score = float(np.max(result))
                if score > best_score:
                    best_score = score
                    best_card = card_name

            # 信心度門檻：0.7 以上才接受
            if best_card and best_score > 0.70:
                cards.append(best_card)
            else:
                print(f"⚠️  {region_key} 識別信心度不足 ({best_score:.2f})")
                return None

        return cards if len(cards) == 2 else None

    except Exception as e:
        print(f"read_hole_cards 失敗: {e}")
        return None


def get_table_state(my_seat: int = 0) -> Dict:
    """
    一次性讀取桌面狀態
    Returns:
        dict with: pot, my_stack, call_amount, hole_cards, dealer_seat, my_position, raw_img
    """
    img = capture_screen()
    if img is None:
        return {"error": "截圖失敗，確認 Natural8 正在執行"}

    dealer = detect_dealer_position(img)
    position = get_my_position(dealer, my_seat) if dealer is not None else "unknown"

    return {
        "pot":          read_pot_size(img),
        "my_stack":     read_player_stack(img, my_seat),
        "call_amount":  read_bet_amount(img),
        "hole_cards":   read_hole_cards(img),
        "dealer_seat":  dealer,
        "my_position":  position,
        "raw_img":      img,
        "ocr_ready":    DEPS_OK,
        "template_ready": os.path.exists(TEMPLATES_DIR) and bool(os.listdir(TEMPLATES_DIR)) if os.path.exists(TEMPLATES_DIR) else False,
    }


if __name__ == "__main__":
    print("=== Natural8 螢幕讀取測試 ===")
    if not DEPS_OK:
        print("❌ 缺少依賴套件，請執行 install.bat")
    else:
        state = get_table_state()
        for k, v in state.items():
            if k != "raw_img":
                print(f"  {k:18}: {v}")
