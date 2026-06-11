@echo off
echo ========================================
echo   植物养护助手 - 完整服务启动
echo ========================================
echo.
echo 正在启动后端服务...
start "PlantPulse Backend" cmd /k "cd backend && python main.py"
echo.
echo 等待后端启动...
timeout /t 3 /nobreak >nul
echo.
echo 正在启动前端服务...
start "PlantPulse Frontend" cmd /k "cd frontend && npm run dev"
echo.
echo ========================================
echo   服务启动完成!
echo ========================================
echo.
echo 后端地址: http://localhost:8000
echo 前端地址: http://localhost:5173
echo API文档: http://localhost:8000/docs
echo.
echo 按任意键打开浏览器访问应用...
pause >nul
start http://localhost:5173
