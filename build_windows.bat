@echo off
chcp 65001 >nul
py -m pip install --upgrade pyinstaller
py -m PyInstaller --noconfirm --clean --windowed --onefile --name "Cross-platform Post Sender" "%~dp0crossplatform_post_sender_v2.pyw"
pause
