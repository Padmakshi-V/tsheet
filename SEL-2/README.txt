Timesheet Automation Script Instructions
=======================================

1. Install Python and Chrome WebDriver.
2. Install Selenium:
   pip install selenium

3. Open timesheet_automation.py and update:
   - USERNAME and PASSWORD with your credentials.
   - TIMESHEET_URL if needed.
   - ENTRIES_PER_DAY for how many times to fill per day.
   - Update field selectors (By.ID, etc.) to match your portal’s HTML.

4. Run the script:
   python timesheet_automation.py

5. The script will log in and attempt to fill the timesheet the specified number of times.

Note:
- You may need to inspect the portal’s HTML to get correct field IDs/names.
- This script is a template; adjust logic for your portal’s workflow.


Power Automate Desktop (PAD) Migration
--------------------------------------
Prefer a no-code approach instead of Selenium? See README_PAD.md for a step-by-step PAD flow that replaces this script, including CSV-driven entries, Select2 handling, and verification.