#!/bin/bash
cd "$(dirname "$0")"
python3 -m pip install --upgrade pyinstaller
python3 -m PyInstaller --noconfirm --clean --windowed --name "Cross-platform Post Sender" crossplatform_post_sender_v2.pyw
