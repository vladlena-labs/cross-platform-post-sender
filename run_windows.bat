@echo off
chcp 65001 >nul
pyw "%~dp0crossplatform_post_sender_v2.pyw"
if errorlevel 1 pythonw "%~dp0crossplatform_post_sender_v2.pyw"
