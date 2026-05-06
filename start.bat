@echo off
cd /d "%~dp0"
echo YouTube アナライザーを起動中...
echo.
echo ブラウザで http://127.0.0.1:5000 を開きます
echo 終了するにはこのウィンドウを閉じてください
echo.
start http://127.0.0.1:5000
python app.py
pause
