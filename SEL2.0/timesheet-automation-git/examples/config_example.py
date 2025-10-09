# Configuration Example for Timesheet Automation
# Copy this file to config.py and update with your settings

# Credentials
USERNAME = "your_username_here"
PASSWORD = "your_password_here"

# Target URL
TIMESHEET_URL = "https://on-timeweb.com/aptean/timesheet-summary"

# Project Code
PROJECT_CODE = "440555"  # Your project code

# Input Mode
USER_INPUT_MODE = False  # Set to True for interactive input

# File Names
CSV_INPUT_FILE = "timesheet.csv"
EXCEL_INPUT_FILE = "timesheet.xlsx"
EXCEL_SHEET_NAME = None  # None = first sheet

# Chrome Options (optional)
CHROME_OPTIONS = [
    "--log-level=3",  # Errors only
    "--disable-logging",
    "--disable-dev-shm-usage",
    "--no-sandbox",
    "--disable-gpu"
]

# Timeout Settings
DEFAULT_TIMEOUT = 20
RETRY_ATTEMPTS = 2
RETRY_DELAY = 3

# Debug Settings
ENABLE_DEBUG_LOGGING = False
SAVE_SCREENSHOTS = False
SCREENSHOT_DIR = "screenshots"
