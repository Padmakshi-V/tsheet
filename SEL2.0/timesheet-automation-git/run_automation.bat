@echo off
echo Timesheet Automation Tool
echo ========================

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed or not in PATH
    echo Please install Python 3.7+ from https://python.org
    pause
    exit /b 1
)

REM Check if requirements are installed
echo Checking dependencies...
pip show selenium >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo Error: Failed to install dependencies
        pause
        exit /b 1
    )
)

REM Check if timesheet.csv exists
if not exist "timesheet.csv" (
    echo Warning: timesheet.csv not found
    echo Please create a CSV file with your timesheet entries
    echo See examples/timesheet.csv for format
    pause
    exit /b 1
)

REM Run the automation
echo Starting timesheet automation...
python src/timesheet_automation.py

echo.
echo Automation completed!
pause
