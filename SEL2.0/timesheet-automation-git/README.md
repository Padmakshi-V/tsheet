# Timesheet Automation Tool

A robust Selenium-based automation tool for filling timesheet entries on web-based timesheet systems. This tool handles complex timepicker interactions, Select2 dropdowns, and various UI quirks commonly found in enterprise timesheet applications.

## 🚀 Features

- **Automated Timesheet Entry**: Fill multiple timesheet entries automatically
- **Multiple Input Methods**: Support for CSV, Excel, and interactive input
- **Robust Time Handling**: Advanced timepicker handling with multiple fallback methods
- **Select2 Integration**: Smart handling of AJAX-powered dropdowns
- **Error Recovery**: Comprehensive error handling and retry logic
- **Alert Management**: Automatic handling of unexpected alerts and confirmations
- **Flexible Configuration**: Easy customization of project codes and settings

## 📋 Prerequisites

- Python 3.7 or higher
- Google Chrome browser
- ChromeDriver (automatically managed by webdriver-manager)
- Access to the target timesheet system

## 🛠️ Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd timesheet-automation-git
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure credentials:**
   - Edit `src/timesheet_automation.py` and update the credentials:
     ```python
     USERNAME = "your_username"
     PASSWORD = "your_password"
     PROJECT_CODE = "your_project_code"
     ```

## 📖 Usage

### Method 1: CSV Input (Recommended)

1. **Prepare your CSV file:**
   ```csv
   date,start_time,end_time,hours,description
   10/09/2025,08:00 AM,09:00 AM,1.00,"Bug fixes"
   10/09/2025,09:00 AM,09:40 AM,0.67,"Code review"
   ```

2. **Place the CSV file in the project root:**
   ```bash
   cp examples/timesheet.csv .
   ```

3. **Run the automation:**
   ```bash
   python src/timesheet_automation.py
   ```

### Method 2: Excel Input

1. **Create an Excel file with the same structure as the CSV**
2. **Place it in the project root as `timesheet.xlsx`**
3. **Run the automation:**
   ```bash
   python src/timesheet_automation.py
   ```

### Method 3: Interactive Input

1. **Enable interactive mode:**
   ```python
   USER_INPUT_MODE = True
   ```

2. **Run the automation:**
   ```bash
   python src/timesheet_automation.py
   ```

## 📁 Project Structure

```
timesheet-automation-git/
├── src/
│   └── timesheet_automation.py    # Main automation script
├── examples/
│   ├── timesheet.csv              # Sample CSV input file
│   └── setup_credentials.ps1     # PowerShell setup script
├── docs/
│   └── (documentation files)
├── requirements.txt               # Python dependencies
├── .gitignore                    # Git ignore rules
└── README.md                     # This file
```

## ⚙️ Configuration

### Main Configuration Variables

Edit `src/timesheet_automation.py` to customize:

```python
# Credentials
USERNAME = "your_username"
PASSWORD = "your_password"

# Target URL
TIMESHEET_URL = "https://your-timesheet-system.com"

# Project Code
PROJECT_CODE = "your_project_code"

# Input Mode
USER_INPUT_MODE = False  # Set to True for interactive input

# File Names
CSV_INPUT_FILE = "timesheet.csv"
EXCEL_INPUT_FILE = "timesheet.xlsx"
```

### Supported Time Formats

The tool accepts various time formats:
- `9:00 AM`, `09:00 AM`
- `9:00 am`, `09:00 am`
- `14:30` (24-hour format)
- `9 AM` (hour only, minutes default to :00)

### Supported Date Formats

- `MM/DD/YYYY` (e.g., `10/09/2025`)
- `DD/MM/YYYY` (e.g., `09/10/2025`)
- `DD.MM.YYYY` (e.g., `09.10.2025`)
- `YYYY-MM-DD` (e.g., `2025-10-09`)

## 🔧 Advanced Features

### Timepicker Handling

The tool includes advanced timepicker handling to combat common issues:
- Multiple format variants
- Continuous monitoring and correction
- jQuery timepicker integration
- Post-update value re-assertion

### Select2 Dropdown Support

Smart handling of AJAX-powered Select2 dropdowns:
- Automatic option loading
- Search-based selection
- Fallback methods for different Select2 versions

### Error Recovery

Comprehensive error handling:
- Automatic retry logic
- Alert management
- Form validation error detection
- Save verification

## 🐛 Troubleshooting

### Common Issues

1. **ChromeDriver Issues:**
   ```bash
   pip install --upgrade webdriver-manager
   ```

2. **Timepicker Not Working:**
   - The tool includes multiple fallback methods
   - Check the debug output for timepicker interaction details

3. **Select2 Dropdown Issues:**
   - Ensure the project code exists in the system
   - Check network connectivity for AJAX requests

4. **Login Issues:**
   - Verify credentials are correct
   - Check if the URL is accessible
   - Ensure no additional authentication is required

### Debug Mode

Enable detailed logging by modifying the script:
```python
# Add at the top of the script
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 📝 CSV/Excel Format

### Required Columns

| Column | Description | Example |
|--------|-------------|---------|
| `date` | Date in MM/DD/YYYY format | `10/09/2025` |
| `start_time` | Start time in HH:MM AM/PM | `08:00 AM` |
| `end_time` | End time in HH:MM AM/PM | `09:00 AM` |
| `hours` | Hours worked (decimal) | `1.00` |
| `description` | Task description | `"Bug fixes"` |

### Optional Columns

- `range`: Time range format (e.g., `"8:00 AM to 9:00 AM"`)
- `entry`: Combined format (e.g., `"8:00 AM to 9:00 AM: Bug fixes"`)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This tool is for educational and personal use only. Please ensure you have permission to automate interactions with the target system. The authors are not responsible for any misuse or damage caused by this tool.

## 🆘 Support

If you encounter issues:

1. Check the [Troubleshooting](#-troubleshooting) section
2. Review the debug output for specific error messages
3. Ensure all dependencies are installed correctly
4. Verify your credentials and network connectivity

## 📊 Version History

- **v2.0**: Enhanced timepicker handling, Select2 integration, comprehensive error recovery
- **v1.0**: Initial release with basic automation functionality
