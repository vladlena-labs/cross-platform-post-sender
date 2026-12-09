Cross-platform Post Sender v2 

Теперь поддерживает:
- текст;
- одну картинку;
- несколько картинок;
- текст + картинки;
- Telegram + Discord одновременно;
- PNG / JPG / JPEG / WebP / GIF;
- Ctrl+Enter на Windows и Cmd+Enter на Mac.

Windows:
1. Установи Python 3.
2. Запусти run_windows.bat.

macOS:
1. Установи Python 3.
2. Запусти run_macos.command.
3. Если macOS блокирует файл: Right Click → Open.

Telegram:
- Bot Token
- Chat ID / @имя канала
- бот должен иметь право публиковать в канале

Discord:
- Webhook URL нужного канала

Настройки сохраняются локально в:
~/.crossplatform_post_sender/config.json

Не показывай config.json, Telegram Bot Token и Discord webhook другим людям.

В архиве также есть build_windows.bat и build_macos.command для сборки
отдельного .exe / .app через PyInstaller.
