@echo off
echo ============================================
echo    定投记录本 - 启动中...
echo ============================================
echo.
echo 访问地址: http://localhost:5002
echo.
echo 按 Ctrl+C 停止服务器
echo ============================================
echo.

cd /d "%~dp0"
python app.py

pause
