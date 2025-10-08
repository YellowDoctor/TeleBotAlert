@echo off
setlocal enableextensions enabledelayedexpansion
cd /d "%~dp0"

set VENV_DIR=venv

rem Ensure Python is available and create venv if missing
where python >nul 2>&1
if errorlevel 1 (
	where py >nul 2>&1
	if errorlevel 1 (
		echo Python not found. Please install Python 3.10+ from https://www.python.org/downloads/ and run this file again.
		pause
		exit /b 1
	) else (
		if not exist "%VENV_DIR%\Scripts\python.exe" (
			py -3 -m venv "%VENV_DIR%"
		)
	)
) else (
	if not exist "%VENV_DIR%\Scripts\python.exe" (
		python -m venv "%VENV_DIR%"
	)
)

call "%VENV_DIR%\Scripts\activate.bat"

python -m pip install --upgrade pip
python -m pip install -r "bot\requirements.txt"

if not exist "bot\config.json" (
	echo Первый запуск создаст bot\config.json. Откройте и заполните api_id, api_hash, target_channel, затем запустите этот файл снова.
)

python "bot\TeleBot.py"

echo.
echo Готово. Окно можно закрыть. Нажмите любую клавишу...
pause >nul
