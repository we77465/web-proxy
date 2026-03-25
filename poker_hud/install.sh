#!/bin/bash
echo "=== Poker Advisor 安裝套件 ==="
pip install mss pillow pytesseract opencv-python numpy
# macOS
if [[ "$OSTYPE" == "darwin"* ]]; then
    brew install tesseract
fi
# Linux
if [[ "$OSTYPE" == "linux"* ]]; then
    sudo apt-get install -y tesseract-ocr
fi
echo "安裝完成！執行: python poker_advisor.py"
