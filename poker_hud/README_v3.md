# Poker Advisor v3 - Nature8 完整輔助系統

## 📁 檔案清單

| 檔案 | 功能 |
|------|------|
| `poker_advisor.py` | **主程式**，整合所有功能，這是你每次打牌要開的 |
| `gto_ranges.py` | GTO 開牌範圍資料庫（Pluribus AI + PokerCoaching 數據） |
| `bet_calculator.py` | 下注計算器（具體金額計算） |
| `screen_reader.py` | 螢幕 OCR 讀取模組 |
| `calibration_tool.py` | 座標校準工具（第一次使用必做） |
| `poker_hud.py` | 對手統計記錄工具（記錄對手 HUD 數據） |
| `install.bat` | 安裝套件腳本（Windows） |

---

## 🚀 安裝步驟

### 1. 安裝 Python 套件
```
雙擊執行 install.bat
```

### 2. 安裝 Tesseract OCR（讀取數字必需）
- 下載：https://github.com/UB-Mannheim/tesseract/wiki
- 安裝路徑選預設：`C:\Program Files\Tesseract-OCR\`

---

## 📖 使用方式

### 方式 A：手動輸入模式（不需要 OCR，馬上可用）

1. 執行 `python poker_advisor.py`
2. 填入手牌（格式：`As` `Kh`）
3. 選位置（LJ/HJ/CO/BTN/SB/BB）
4. 選情境（主動開注/面對開注/面對3-Bet...）
5. 填底池大小、我的籌碼、要 Call 的金額、1BB 金額
6. 點「🔍 取得建議」→ 立即顯示具體操作

### 方式 B：自動掃描模式（需要 OCR + 校準）

1. 先完成校準（見下方）
2. 打開 Natural8 並進入桌面
3. 開啟 `poker_advisor.py`
4. 點「自動」開關 → 每 2 秒自動讀取桌面
5. 自動顯示位置、底池、手牌建議

---

## 🎯 校準步驟（第一次使用）

1. 執行 `python calibration_tool.py`
2. 點「📸 截取螢幕」（會最小化 3 秒，請先開好 Natural8）
3. 依序點左側每個區域，在截圖上框選對應位置：
   - 底池大小文字
   - 我的手牌第一張
   - 我的手牌第二張
   - 我的籌碼
   - Call 金額
4. 提取手牌模板：
   - 在下拉選單選牌（如 `As`）
   - 點「🃏 框選提取模板」
   - 在截圖上框選對應的牌面圖案
   - 重複 52 次（每張牌一個模板）
5. 點「💾 儲存校準」

---

## 💡 建議說明

### 翻前建議範例

| 情境 | 建議顯示 |
|------|---------|
| BTN 主動開注 AKs | ✅ 開注加到 $5.00 (2.5BB) |
| BTN 面對 CO 開注 AKs | ✅ 3-Bet 加到 $15.00 (3x IP) |
| BTN 面對 3-Bet JJ | 🔄 跟注 $XX.XX (底池賠率 XX%) |
| BTN 72o | ❌ 棄牌 |

### 翻後建議範例

| 牌面 | C-Bet 建議 |
|------|-----------|
| 乾燥 (A72 rainbow) | C-Bet $5.00 (33%) |
| 濕潤 (987 兩色) | C-Bet $10.00 (67%) |

---

## 📊 GTO 數據來源

1. **Pluribus AI**（Facebook/CMU 2019） — 目前最強 6-max NL Holdem AI
2. **PokerCoaching.com** — Exploitative 100BB 開牌範圍
3. **Beasts of Poker 2026** — 6-max 開牌百分比
4. **Hand2Note** — 玩家分類標準統計數值

---

## ⚠️ 已知限制

1. **手牌模板識別**需要 52 張模板全部提取才準確
2. **螢幕解析度**預設 1920x1080，其他解析度需重新校準
3. **OCR 數字讀取**可能受字體影響，金額顯示不清楚時改手動輸入
4. Natural8 的 **手牌圖案** 每次更新版本可能改變，需重新提取模板
5. GTO 範圍基於 100BB 深度，其他深度需調整

---

## 🔄 工作流程建議

```
打開 Natural8
    ↓
執行 poker_advisor.py（置頂）
    ↓
看到手牌 → 輸入兩張牌
    ↓
選位置 + 情境
    ↓
看建議 → 執行
    ↓
手牌結束 → 開啟 poker_hud.py 記錄對手行為
    ↓
下一手重複
```
