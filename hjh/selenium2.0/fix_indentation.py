#!/usr/bin/env python3

# Read the file
with open('timesheet_automation.py', 'r') as f:
    lines = f.readlines()

# Fix line 663 (index 662) - add proper indentation
if len(lines) > 662:
    lines[662] = '                driver.execute_script("arguments[0].click();", option)\n'

# Fix line 742 (index 741) - add proper indentation
if len(lines) > 741:
    lines[741] = '                driver.execute_script("arguments[0].click();", save_btn)\n'

# Write back
with open('timesheet_automation.py', 'w') as f:
    f.writelines(lines)

print('Fixed indentation')
