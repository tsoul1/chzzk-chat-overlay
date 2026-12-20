@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -r requirements.txt || goto :err
python -m PyInstaller --noconfirm --onefile --windowed --icon app.ico --add-data "app.ico;." --name ChzzkChatOverlay3 chat_overlay3.py || goto :err
echo 완료: dist\ChzzkChatOverlay3.exe
pause
exit /b 0
:err
echo 빌드 실패
pause
exit /b 1
