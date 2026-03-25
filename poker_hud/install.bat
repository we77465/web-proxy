@echo off
echo ========================================
echo  Poker Advisor - 安裝套件
echo ========================================
echo.
echo 正在安裝 Python 套件...
pip install mss pillow pytesseract opencv-python numpy
echo.
echo ========================================
echo  還需要安裝 Tesseract OCR (用於讀取數字)
echo ========================================
echo.
echo 請下載安裝：
echo https://github.com/UB-Mannheim/tesseract/wiki
echo 安裝路徑選: C:\Program Files\Tesseract-OCR\
echo.
echo 安裝完成後執行：python poker_advisor.py
echo.
pause
