#!/bin/bash

echo "Timesheet Automation Tool"
echo "========================"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    echo "Please install Python 3.7+ from https://python.org"
    exit 1
fi

# Check if requirements are installed
echo "Checking dependencies..."
if ! python3 -c "import selenium" &> /dev/null; then
    echo "Installing dependencies..."
    pip3 install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "Error: Failed to install dependencies"
        exit 1
    fi
fi

# Check if timesheet.csv exists
if [ ! -f "timesheet.csv" ]; then
    echo "Warning: timesheet.csv not found"
    echo "Please create a CSV file with your timesheet entries"
    echo "See examples/timesheet.csv for format"
    exit 1
fi

# Run the automation
echo "Starting timesheet automation..."
python3 src/timesheet_automation.py

echo ""
echo "Automation completed!"
