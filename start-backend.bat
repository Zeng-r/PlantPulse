@echo off
echo ========================================
echo   植物养护助手 - 后端服务启动
echo ========================================
echo.

cd backend
echo 正在启动后端服务...
echo 后端地址: http://localhost:8000
echo API文档: http://localhost:8000/docs
echo.

python main.py

pause
