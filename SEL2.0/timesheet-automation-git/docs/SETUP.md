# Setup Guide

## Quick Start

1. **Install Python 3.7+** from [python.org](https://python.org)

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure credentials:**
   - Edit `src/timesheet_automation.py`
   - Update `USERNAME`, `PASSWORD`, and `PROJECT_CODE`

4. **Prepare your data:**
   - Create a CSV file with your timesheet entries
   - Place it in the project root as `timesheet.csv`

5. **Run the automation:**
   ```bash
   python src/timesheet_automation.py
   ```

## Detailed Setup

### 1. Python Environment

Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. ChromeDriver Setup

The tool uses `webdriver-manager` to automatically manage ChromeDriver. No manual setup required.

### 3. Configuration

#### Method 1: Direct Edit
Edit `src/timesheet_automation.py` and update:
```python
USERNAME = "your_username"
PASSWORD = "your_password"
PROJECT_CODE = "your_project_code"
```

#### Method 2: Configuration File
1. Copy `examples/config_example.py` to `config.py`
2. Update the configuration values
3. Import in the main script

### 4. Data Preparation

#### CSV Format
```csv
date,start_time,end_time,hours,description
10/09/2025,08:00 AM,09:00 AM,1.00,"Bug fixes"
10/09/2025,09:00 AM,09:40 AM,0.67,"Code review"
```

#### Excel Format
Same structure as CSV, save as `timesheet.xlsx`

### 5. Testing

Test with a single entry first:
```csv
date,start_time,end_time,hours,description
10/09/2025,08:00 AM,09:00 AM,1.00,"Test entry"
```

## Troubleshooting

### Common Issues

1. **ImportError: No module named 'selenium'**
   ```bash
   pip install selenium
   ```

2. **ChromeDriver issues**
   ```bash
   pip install --upgrade webdriver-manager
   ```

3. **Permission denied**
   - Run as administrator (Windows)
   - Use `sudo` (Linux/Mac)

4. **Login failures**
   - Verify credentials
   - Check URL accessibility
   - Ensure no 2FA is required

### Debug Mode

Enable detailed logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Security Notes

- Never commit credentials to version control
- Use environment variables for sensitive data
- Consider using a dedicated service account
- Regularly rotate passwords
