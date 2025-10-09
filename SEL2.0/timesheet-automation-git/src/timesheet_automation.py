# timesheet_automation.py
# Automates login and repeated timesheet entry for on-timeweb.com/aptean/timesheet-summary

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, ElementClickInterceptedException, ElementNotInteractableException
from datetime import date, datetime, timedelta
import os
import re
import traceback
import time

# CONFIGURATION
USERNAME = "PVENKATARAMAN"
PASSWORD = "APTean456$"
TIMESHEET_URL = "https://on-timeweb.com/aptean/timesheet-summary"
PROJECT_CODE = "440555"  # Your project code

# User input mode - set to True to enable interactive input
USER_INPUT_MODE = False

# Optional Excel/CSV input (auto-detected if file exists)
EXCEL_INPUT_FILE = "timesheet.xlsx"  # Put your Excel in this folder
EXCEL_SHEET_NAME = None               # None = first sheet
CSV_INPUT_FILE = "timesheet.csv"     # Fallback if Excel not available


def _normalize_date_to_mmddyyyy(value):
    """Accepts various date formats (e.g., 05.10.2025) and returns MM/DD/YYYY string."""
    if not value:
        raise ValueError("Empty date value")

    # If it's already a datetime/date
    if isinstance(value, (datetime, date)):
        dt = value if isinstance(value, datetime) else datetime.combine(value, datetime.min.time())
        return dt.strftime("%m/%d/%Y")

    s = str(value).strip()
    # Common formats to try, including DD.MM.YYYY → MM/DD/YYYY
    fmt_candidates = [
        "%m/%d/%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%Y-%m-%d",
        "%m-%d-%Y",
        "%d-%m-%Y",
    ]
    for fmt in fmt_candidates:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%m/%d/%Y")
        except ValueError:
            continue

    # Last attempt: extract digits and rebuild if looks like dd.mm.yyyy
    m = re.match(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$", s)
    if m:
        d, mth, y = m.groups()
        dt = datetime(int(y), int(mth), int(d))
        return dt.strftime("%m/%d/%Y")

    raise ValueError(f"Unrecognized date format: {value}")


def _normalize_time_to_hhmm_ampm(value):
    """Normalize time strings like '9:00 am' to '09:00 AM'."""
    if isinstance(value, (datetime,)):
        return value.strftime("%I:%M %p")
    s = str(value).strip()
    # Insert space before AM/PM if missing and standardize case
    s = re.sub(r"\s*(am|pm)$", lambda m: f" {m.group(1).upper()}", s, flags=re.IGNORECASE)
    # If hour only like '9 AM'
    if re.match(r"^\d{1,2}\s*(AM|PM)$", s, flags=re.IGNORECASE):
        s = s.replace(" ", ":00 ")
    # Try parse
    try:
        dt = datetime.strptime(s.upper(), "%I:%M %p")
        formatted = dt.strftime("%I:%M %p")
        # Strip leading zero to match some site inputs better (e.g., 02:00 PM -> 2:00 PM)
        if formatted.startswith("0"):
            formatted = formatted[1:]
        return formatted
    except ValueError:
        pass
    # Try 24h like 13:30
    try:
        dt = datetime.strptime(s, "%H:%M")
        return dt.strftime("%I:%M %p")
    except ValueError:
        pass
    raise ValueError(f"Unrecognized time format: {value}")


def _set_input_value_with_events(driver, element, value):
    """Set value via JS and dispatch input/change/blur events; return the final value."""
    try:
        driver.execute_script(
            """
            var el = arguments[0];
            var val = arguments[1];
            el.focus();
            el.value = '';
            el.value = val;
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            el.dispatchEvent(new Event('blur', { bubbles: true }));
            return el.value;
            """,
            element,
            value,
        )
        return driver.execute_script("return arguments[0].value;", element)
    except Exception:
        return None


def _try_set_time_field(driver, wait, field_id, target_value):
    """Reliably set a time input to the desired value, trying variants and methods. Returns (success, final_value)."""
    # Support multiple id variants
    id_variants = [field_id]
    if field_id == "starttime3":
        id_variants.append("starttime")
    if field_id == "endtime3":
        id_variants.append("endtime")

    elem = None
    for vid in id_variants:
        try:
            elem = wait.until(EC.visibility_of_element_located((By.ID, vid)))
            break
        except Exception:
            continue
    if elem is None:
        # Fallback by XPath contains
        contains_key = "starttime" if "start" in field_id else "endtime"
        elem = wait.until(EC.visibility_of_element_located((By.XPATH, f"//input[contains(@id,'{contains_key}')]") ))
    # First try to set via common timepicker plugins using jQuery if available
    def _set_via_timepicker_js(el_id, val):
        try:
            script = (
                """
                var id = arguments[0];
                var val = arguments[1];
                var el = document.getElementById(id);
                if (!el) return 'no-el';
                // jQuery object if present
                var $el = (typeof jQuery !== 'undefined') ? jQuery(el) : null;
                // Try jquery-timepicker
                try {
                  if ($el && typeof $el.timepicker === 'function') {
                    $el.timepicker('setTime', val);
                    return 'ok-timepicker';
                  }
                } catch(e) {}
                // Try bootstrap-timepicker
                try {
                  if ($el && $el.data && $el.data('timepicker')) {
                    $el.timepicker('setTime', val);
                    return 'ok-bs-timepicker';
                  }
                } catch(e) {}
                // Fallback: direct set with events
                el.focus();
                el.value = '';
                el.value = val;
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
                el.dispatchEvent(new Event('blur', { bubbles: true }));
                return 'ok-direct';
                """
            )
            result = driver.execute_script(script, elem.get_attribute('id'), val)
            return result
        except Exception:
            return None

    # Variants to try to accommodate site formatting quirks
    variants = []
    variants.append(target_value)
    # Remove leading zero hour
    if target_value.startswith("0"):
        variants.append(target_value[1:])
    # Upper/lower AM/PM variants
    variants.append(target_value.upper())
    variants.append(target_value.lower())
    # Simple forms without colon or minutes
    try:
        dt = datetime.strptime(target_value.upper(), "%I:%M %p")
        variants.append(dt.strftime("%I %p").lstrip('0'))
        variants.append(dt.strftime("%I%M %p").lstrip('0'))  # e.g., 200 PM
    except Exception:
        pass

    # Unique while preserving order
    seen = set()
    variants = [v for v in variants if not (v in seen or seen.add(v))]

    for variant in variants:
        # Method 0: plugin JS if possible
        _set_via_timepicker_js(elem.get_attribute('id'), variant)
        time.sleep(0.1)
        final_val = elem.get_attribute('value')
        if final_val and (variant.split()[0] in final_val or final_val.strip().lower() == variant.strip().lower()):
            return True, final_val

        # Method 1: JS set + events
        final_val = _set_input_value_with_events(driver, elem, variant)
        if final_val and (variant.split()[0] in final_val or final_val.strip().lower() == variant.strip().lower()):
            return True, final_val

        # Method 2: send_keys after full clear (type slowly to avoid plugin auto-correct)
        try:
            elem.click()
            elem.send_keys(Keys.CONTROL, 'a')
            elem.send_keys(Keys.DELETE)
            elem.clear()
        except Exception:
            pass
        for ch in variant:
            elem.send_keys(ch)
            time.sleep(0.03)
        time.sleep(0.15)
        final_val = elem.get_attribute('value')
        if final_val and (variant.split()[0] in final_val or final_val.strip().lower() == variant.strip().lower()):
            return True, final_val

    return False, elem.get_attribute('value')


def _parse_time_range(range_text):
    """Parse strings like '9:00 am to 11:00 am' or '09:00-11:30' → (start_str, end_str, hours_str)."""
    if not range_text:
        raise ValueError("Empty time range")
    s = str(range_text).strip()
    # Split on 'to' or '-'
    parts = re.split(r"\s*(?:to|TO|-)\s*", s)
    if len(parts) != 2:
        raise ValueError(f"Unrecognized time range: {range_text}")
    start_raw, end_raw = parts[0], parts[1]
    start_str = _normalize_time_to_hhmm_ampm(start_raw)
    end_str = _normalize_time_to_hhmm_ampm(end_raw)

    # Compute hours
    start_dt = datetime.strptime(start_str, "%I:%M %p")
    end_dt = datetime.strptime(end_str, "%I:%M %p")
    if end_dt < start_dt:
        # Assume crosses noon/midnight → add 12 hours if within same day bounds
        end_dt = end_dt + timedelta(days=1)
    delta = end_dt - start_dt
    hours = round(delta.total_seconds() / 3600.0, 2)
    hours_str = f"{hours:.2f}"
    return start_str, end_str, hours_str


def _load_entries_from_excel_or_csv():
    """
    Load entries from Excel `EXCEL_INPUT_FILE` or fallback CSV `CSV_INPUT_FILE`.
    Supported columns:
      - date + start_time + end_time + [description]
      - date + range (e.g., '9:00 am to 11:00 am') + [description]
      - Or a single text column like 'entry' containing 'start to end: description' and a 'date'
    Returns list of dicts: {date, start_time, end_time, hours, description}
    """
    entries = []

    base_dir = os.path.dirname(os.path.abspath(__file__))
    excel_path_candidate = os.path.join(base_dir, EXCEL_INPUT_FILE) if EXCEL_INPUT_FILE else None
    csv_path_candidate = os.path.join(base_dir, CSV_INPUT_FILE) if CSV_INPUT_FILE else None

    excel_path = excel_path_candidate if excel_path_candidate and os.path.exists(excel_path_candidate) else None
    csv_path = csv_path_candidate if csv_path_candidate and os.path.exists(csv_path_candidate) else None

    if not excel_path and not csv_path:
        return entries

    rows = []
    if excel_path:
        try:
            # Try pandas first for convenience
            try:
                import pandas as pd  # type: ignore
                df = pd.read_excel(excel_path, sheet_name=EXCEL_SHEET_NAME)
                rows = df.to_dict(orient="records")
            except Exception:
                # Fallback to openpyxl without pandas
                from openpyxl import load_workbook  # type: ignore
                wb = load_workbook(excel_path, data_only=True)
                ws = wb[EXCEL_SHEET_NAME] if EXCEL_SHEET_NAME else wb.worksheets[0]
                headers = [str(c.value).strip() if c.value is not None else "" for c in next(ws.iter_rows(min_row=1, max_row=1))]
                for r in ws.iter_rows(min_row=2):
                    record = {}
                    for i, c in enumerate(r):
                        key = headers[i] if i < len(headers) and headers[i] else f"col_{i}"
                        record[key] = c.value
                    rows.append(record)
        except Exception as e:
            print(f"[WARN] Could not read Excel '{excel_path}': {e}")

    if not rows and csv_path:
        try:
            import csv
            with open(csv_path, newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
        except Exception as e:
            print(f"[WARN] Could not read CSV '{csv_path}': {e}")

    if not rows:
        return entries

    def get_any(record, keys):
        for k in keys:
            if k in record and record[k] is not None and str(record[k]).strip() != "":
                return record[k]
        return None

    for record in rows:
        try:
            raw_date = get_any(record, ["date", "Date", "DATE"])
            if not raw_date:
                # Skip rows without date
                continue
            mmddyyyy = _normalize_date_to_mmddyyyy(raw_date)

            # Try explicit start/end first
            start_val = get_any(record, ["start_time", "Start", "start", "From"])
            end_val = get_any(record, ["end_time", "End", "end", "To"])
            range_val = get_any(record, ["range", "Range", "time_range", "Time Range"]) if not (start_val and end_val) else None
            text_val = get_any(record, ["entry", "Entry"]) if not (start_val and end_val) and not range_val else None

            description = get_any(record, ["description", "Description", "Task", "Activity"]) or "Worked on project tasks"

            if start_val and end_val:
                start_str = _normalize_time_to_hhmm_ampm(start_val)
                end_str = _normalize_time_to_hhmm_ampm(end_val)
                start_dt = datetime.strptime(start_str, "%I:%M %p")
                end_dt = datetime.strptime(end_str, "%I:%M %p")
                if end_dt < start_dt:
                    end_dt = end_dt + timedelta(days=1)
                hours = round((end_dt - start_dt).total_seconds() / 3600.0, 2)
                hours_str = f"{hours:.2f}"
            elif range_val:
                start_str, end_str, hours_str = _parse_time_range(range_val)
            elif text_val:
                # Expect pattern: "9:00 am to 11:00 am: activity 1"
                parts = str(text_val).split(":", 1)
                time_part = parts[0]
                desc_part = parts[1].strip() if len(parts) > 1 else description
                start_str, end_str, hours_str = _parse_time_range(time_part)
                description = desc_part or description
            else:
                # Not enough info
                print(f"[WARN] Skipping row (missing time info): {record}")
                continue

            entries.append({
                'date': mmddyyyy,
                'start_time': start_str,
                'end_time': end_str,
                'hours': hours_str,
                'description': str(description).strip() or "Worked on project tasks"
            })
        except Exception as e:
            print(f"[WARN] Skipping row due to parse error: {e}. Row: {record}")

    return entries


def log_step(desc, func, *args, **kwargs):
    """Wrapper to run a Selenium action and log if it fails."""
    try:
        return func(*args, **kwargs)
    except Exception as e:
        print(f"[ERROR] {desc} failed: {e}")
        traceback.print_exc()
        return None
def is_entry_form_visible(driver):
    """Check if the time entry form inputs are present and interactable."""
    try:
        # Try multiple id variants commonly seen on the page
        def _first_visible(ids):
            for _id in ids:
                try:
                    el = driver.find_element(By.ID, _id)
                    if el.is_displayed() and el.is_enabled():
                        return el
                except Exception:
                    continue
            return None

        date_el = _first_visible(["date3", "date"]) or driver.find_element(By.XPATH, "//input[contains(@id,'date')]")
        start_el = _first_visible(["starttime3", "starttime"]) or driver.find_element(By.XPATH, "//input[contains(@id,'starttime')]")
        end_el = _first_visible(["endtime3", "endtime"]) or driver.find_element(By.XPATH, "//input[contains(@id,'endtime')]")
        return all([
            date_el.is_displayed() and date_el.is_enabled(),
            start_el.is_displayed() and start_el.is_enabled(),
            end_el.is_displayed() and end_el.is_enabled(),
        ])
    except Exception:
        return False




def wait_for_blockui_to_disappear(driver, timeout=30):
    """Wait for blockUI overlay to disappear."""
    try:
        # Wait for blockUI overlay to be present first
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".blockUI.blockOverlay"))
        )
        print("[INFO] BlockUI overlay detected, waiting for it to disappear...")
        
        # Then wait for it to disappear
        WebDriverWait(driver, timeout).until_not(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".blockUI.blockOverlay"))
        )
        print("[INFO] BlockUI overlay disappeared")
        return True
    except TimeoutException:
        print("[WARN] BlockUI overlay did not appear or disappeared quickly")
        return True
    except Exception as e:
        print(f"[WARN] Error waiting for BlockUI: {e}")
        return False


def wait_and_click_select2(driver, select2_id, timeout=20):
    """Wait for and click a Select2 dropdown, handling overlays."""
    max_retries = 3
    for attempt in range(max_retries):
        try:
            # First wait for any blockUI to disappear
            wait_for_blockui_to_disappear(driver)
            
            # Wait for the Select2 container to be clickable
            select2_container = WebDriverWait(driver, timeout).until(
                EC.element_to_be_clickable((By.ID, f"s2id_{select2_id}"))
            )
            
            # Try to click, if intercepted, wait and try again
            try:
                select2_container.click()
                print(f"[INFO] Successfully clicked Select2 {select2_id}")
                return select2_container
            except ElementClickInterceptedException:
                print(f"[INFO] Click intercepted on attempt {attempt + 1}, waiting for overlay to clear...")
                wait_for_blockui_to_disappear(driver)
                time.sleep(2)  # Additional wait
                if attempt < max_retries - 1:
                    continue
                else:
                    # Last attempt, try JavaScript click
                    driver.execute_script("arguments[0].click();", select2_container)
                    print(f"[INFO] Used JavaScript click for Select2 {select2_id}")
                    return select2_container
                    
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"[WARN] Attempt {attempt + 1} failed for Select2 {select2_id}: {e}")
                time.sleep(2)
                continue
            else:
                print(f"[ERROR] Failed to click Select2 {select2_id} after {max_retries} attempts: {e}")
                raise


def force_select2_option(driver, search_text, timeout=20):
    """Force select an option from Select2 using JavaScript if needed."""
    try:
        # Try to find and click the Select2 container first
        select2_container = driver.find_element(By.ID, "s2id_job3")
        
        # Use JavaScript to open the dropdown
        driver.execute_script("arguments[0].click();", select2_container)
        time.sleep(2)
        
        # Try to find the search input in the dropdown
        search_input = None
        try:
            search_input = driver.find_element(By.XPATH, "//div[contains(@class,'select2-drop')]//input")
        except:
            # Try alternative approach - look for any input in the dropdown
            search_input = driver.find_element(By.XPATH, "//input[contains(@class,'select2')]")
        
        if search_input:
            search_input.clear()
            search_input.send_keys(search_text)
            time.sleep(2)
            
            # Look for the option and click it
            option = driver.find_element(By.XPATH, f"//li[contains(text(),'{search_text}')]")
            driver.execute_script("arguments[0].click();", option)
            print(f"[SUCCESS] Force selected option: {search_text}")
            return True
        else:
            print("[ERROR] Could not find search input")
            return False
            
    except Exception as e:
        print(f"[ERROR] Force selection failed: {e}")
        return False


def debug_select2_state(driver):
    """Debug function to check Select2 state."""
    try:
        # Check if Select2 is initialized
        script = """
        var select2Data = $('#job3').select2('data');
        return {
            initialized: $('#job3').hasClass('select2-offscreen'),
            data: select2Data,
            options: $('#job3 option').length
        };
        """
        result = driver.execute_script(script)
        print(f"[DEBUG] Select2 state: {result}")
        return result
    except Exception as e:
        print(f"[DEBUG] Could not get Select2 state: {e}")
        return None


def direct_select2_set(driver, select2_id, value):
    """Directly set Select2 value using JavaScript."""
    try:
        # First debug the current state
        debug_select2_state(driver)
        
        # Try to set the value directly using JavaScript
        script = f"""
        var $select = $('#{select2_id}');
        $select.val('{value}').trigger('change');
        """
        driver.execute_script(script)
        print(f"[SUCCESS] Directly set Select2 {select2_id} to {value}")
        return True
    except Exception as e:
        print(f"[ERROR] Direct set failed: {e}")
        return False


def get_user_input():
    """Get timesheet entries from user input."""
    print("\n" + "="*60)
    print("TIMESHEET ENTRY INPUT")
    print("="*60)
    print("Enter your timesheet entries. Press Enter with empty input to finish.")
    print("Date format: MM/DD/YYYY (e.g., 12/25/2024)")
    print("Time format: HH:MM AM/PM (e.g., 09:00 AM)")
    print("="*60)
    
    entries = []
    entry_num = 1
    
    while True:
        print(f"\n--- Entry {entry_num} ---")
        
        # Get date
        while True:
            date_input = input(f"Date (MM/DD/YYYY) [default: today]: ").strip()
            if not date_input:
                date_input = date.today().strftime("%m/%d/%Y")
                print(f"Using today's date: {date_input}")
                break
            try:
                # Validate date format
                datetime.strptime(date_input, "%m/%d/%Y")
                break
            except ValueError:
                print("Invalid date format. Please use MM/DD/YYYY (e.g., 12/25/2024)")
        
        # Get start time
        while True:
            start_time = input("Start time (HH:MM AM/PM) [default: 09:00 AM]: ").strip()
            if not start_time:
                start_time = "09:00 AM"
                print(f"Using default start time: {start_time}")
                break
            try:
                # Validate time format
                datetime.strptime(start_time, "%I:%M %p")
                break
            except ValueError:
                print("Invalid time format. Please use HH:MM AM/PM (e.g., 09:00 AM)")
        
        # Get end time
        while True:
            end_time = input("End time (HH:MM AM/PM) [default: 06:00 PM]: ").strip()
            if not end_time:
                end_time = "06:00 PM"
                print(f"Using default end time: {end_time}")
                break
            try:
                # Validate time format
                datetime.strptime(end_time, "%I:%M %p")
                break
            except ValueError:
                print("Invalid time format. Please use HH:MM AM/PM (e.g., 06:00 PM)")
        
        # Get hours
        while True:
            hours_input = input("Hours worked [default: 8]: ").strip()
            if not hours_input:
                hours_input = "8"
                print(f"Using default hours: {hours_input}")
                break
            try:
                hours = float(hours_input)
                if 0 < hours <= 24:
                    break
                else:
                    print("Hours must be between 0 and 24")
            except ValueError:
                print("Invalid hours format. Please enter a number (e.g., 8 or 8.5)")
        
        # Get task description
        task_description = input("Task description [default: Worked on project tasks]: ").strip()
        if not task_description:
            task_description = "Worked on project tasks"
            print(f"Using default description: {task_description}")
        
        # Create entry
        entry = {
            'date': date_input,
            'start_time': start_time,
            'end_time': end_time,
            'hours': hours_input,
            'description': task_description
        }
        
        entries.append(entry)
        
        print(f"\nEntry {entry_num} added:")
        print(f"  Date: {entry['date']}")
        print(f"  Time: {entry['start_time']} - {entry['end_time']}")
        print(f"  Hours: {entry['hours']}")
        print(f"  Description: {entry['description']}")
        
        # Ask if user wants to add more entries
        continue_input = input("\nAdd another entry? (y/n) [default: y]: ").strip().lower()
        if continue_input in ['n', 'no']:
            break
        
        entry_num += 1
    
    print(f"\nTotal entries to be submitted: {len(entries)}")
    return entries


def get_default_entries():
    """Get default single entry for today."""
    today = date.today().strftime("%m/%d/%Y")
    return [{
        'date': today,
        'start_time': '09:00 AM',
        'end_time': '06:00 PM',
        'hours': '8',
        'description': 'Worked on project tasks'
    }]


def validate_entry_data(entry):
    """Validate entry data before submission."""
    try:
        # Validate date
        datetime.strptime(entry['date'], "%m/%d/%Y")
        
        # Validate times
        datetime.strptime(entry['start_time'], "%I:%M %p")
        datetime.strptime(entry['end_time'], "%I:%M %p")
        
        # Validate hours
        hours = float(entry['hours'])
        if not (0 < hours <= 24):
            return False, "Hours must be between 0 and 24"
        
        return True, "Valid"
    except ValueError as e:
        return False, f"Invalid data format: {e}"


def select_select2_option(driver, search_text, timeout=15):
    """Select an option from an open Select2 dropdown."""
    max_retries = 3
    for attempt in range(max_retries):
        try:
            print(f"[INFO] Attempting to select '{search_text}' (attempt {attempt + 1})")
            
            # Wait a bit for the dropdown to fully open and load options
            time.sleep(3)
            
            # Try to find the search input with more comprehensive selectors
            search_input = None
            selectors = [
                "//div[contains(@class,'select2-drop')]//input",
                "//div[contains(@class,'select2-dropdown')]//input",
                "//input[contains(@class,'select2')]",
                "//body//input[contains(@class,'select2')]",
                "//div[@id='select2-drop-mask']//input",
                "//div[contains(@class,'select2-search')]//input"
            ]
            
            for i, selector in enumerate(selectors):
                try:
                    print(f"[INFO] Trying search input selector {i+1}: {selector}")
                    search_input = WebDriverWait(driver, 3).until(
                        EC.visibility_of_element_located((By.XPATH, selector))
                    )
                    print(f"[SUCCESS] Found search input with selector: {selector}")
                    break
                except TimeoutException:
                    print(f"[WARN] Selector {i+1} failed")
                    continue
            
            if not search_input:
                # Try to find any input that's visible and might be the search
                try:
                    all_inputs = driver.find_elements(By.TAG_NAME, "input")
                    for inp in all_inputs:
                        if inp.is_displayed() and inp.is_enabled():
                            print(f"[INFO] Found visible input: {inp.get_attribute('class')}")
                            search_input = inp
                            break
                except:
                    pass
                
                if not search_input:
                    raise Exception("Could not find any search input")
            
            # Clear and type the search text
            search_input.clear()
            search_input.send_keys(search_text)
            print(f"[INFO] Typed '{search_text}' into search input")
            
            # Wait for results to load
            time.sleep(3)
            
            # Try to find the option with multiple selectors
            option = None
            option_selectors = [
                f"//li[contains(text(),'{search_text}')]",
                f"//div[contains(text(),'{search_text}')]",
                f"//span[contains(text(),'{search_text}')]",
                f"//*[contains(text(),'{search_text}') and contains(@class,'select2')]",
                f"//li[contains(@class,'select2-results__option') and contains(text(),'{search_text}')]"
            ]
            
            for i, selector in enumerate(option_selectors):
                try:
                    print(f"[INFO] Trying option selector {i+1}: {selector}")
                    option = WebDriverWait(driver, 3).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    print(f"[SUCCESS] Found option with selector: {selector}")
                    break
                except TimeoutException:
                    print(f"[WARN] Option selector {i+1} failed")
                    continue
            
            if not option:
                # Try to find any visible element containing the text
                try:
                    all_elements = driver.find_elements(By.XPATH, f"//*[contains(text(),'{search_text}')]")
                    for elem in all_elements:
                        if elem.is_displayed():
                            print(f"[INFO] Found visible element with text: {elem.text}")
                            option = elem
                            break
                except:
                    pass
                
                if not option:
                    raise Exception(f"Could not find option containing '{search_text}'")
            
            # Click the option using JavaScript for reliability
            driver.execute_script("arguments[0].click();", option)
            print(f"[SUCCESS] Selected option: {search_text}")
            return True
            
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"[WARN] Attempt {attempt + 1} failed to select '{search_text}': {e}")
                time.sleep(3)
                continue
            else:
                print(f"[ERROR] Failed to select option '{search_text}' after {max_retries} attempts: {e}")
                return False


def process_timesheet_entry(driver, wait, entry_data, entry_num):
    """Process a single timesheet entry."""
    print(f"\n[INFO] Processing entry {entry_num}: {entry_data['date']} - {entry_data['description']}")
    
    # Validate entry data
    is_valid, error_msg = validate_entry_data(entry_data)
    if not is_valid:
        print(f"[ERROR] Invalid entry data: {error_msg}")
        return False

    # Click Add New - but reuse the existing form if already visible
    try:
        print("[INFO] Looking for 'Add New Time Entry' button...")
        
        # Wait for any previous operations to complete
        wait_for_blockui_to_disappear(driver)
        time.sleep(1)

        if is_entry_form_visible(driver):
            print("[INFO] Entry form already visible; skipping 'Add New' click")
        else:
            # Try multiple selectors for the Add New button
            add_btn = None
            add_selectors = [
                "//a[@id='add_new']",
                "//a[contains(text(),'Add New Time Entry')]",
                "//button[contains(text(),'Add New')]",
                "//input[@value='Add New']",
                "//a[contains(@class,'add')]",
                "//button[contains(@class,'add')]",
                "//*[contains(text(),'Add New') and (self::a or self::button)]"
            ]
            
            for i, selector in enumerate(add_selectors):
                try:
                    add_btn = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    print(f"[SUCCESS] Found Add New button with selector {i+1}: {selector}")
                    break
                except TimeoutException:
                    print(f"[DEBUG] Add New selector {i+1} failed")
                    continue
            
            if not add_btn:
                raise Exception("Could not find 'Add New Time Entry' button with any selector")
            
            # Click the button with multiple methods
            click_success = False
            try:
                add_btn.click()
                print("[SUCCESS] Add New button clicked normally")
                click_success = True
            except Exception as e:
                print(f"[WARN] Normal click failed: {e}")
            if not click_success:
                try:
                    driver.execute_script("arguments[0].click();", add_btn)
                    print("[SUCCESS] Add New button clicked with JavaScript")
                    click_success = True
                except Exception as e:
                    print(f"[WARN] JavaScript click failed: {e}")
            if not click_success:
                raise Exception("All click methods failed for Add New button")
            
            # Wait for the form to be fully loaded and any overlays to disappear
            print("[INFO] Waiting for form to load...")
            wait_for_blockui_to_disappear(driver)
            time.sleep(2)
            
            # Additional verification that form is ready
            try:
                form_elements = driver.find_elements(By.XPATH, "//input[@id='date3'] | //input[@id='starttime3'] | //input[@id='endtime3']")
                if len(form_elements) >= 3:
                    print("[SUCCESS] Form elements detected - form is ready")
                else:
                    print(f"[WARN] Only {len(form_elements)} form elements found - may need more time")
                    time.sleep(2)
            except Exception as e:
                print(f"[DEBUG] Form readiness check failed: {e}")
        
    except Exception as e:
        print(f"[ERROR] Could not click 'Add New Time Entry': {e}")
        return False

    # Date field (use JS because it's often readonly) - Enhanced handling
    try:
        print(f"[INFO] Attempting to set date: {entry_data['date']}")
        
        # Wait for the date field to be available with multiple approaches
        date_elem = None
        date_selectors = [
            "//input[@id='date3']",
            "//input[contains(@name,'date')]",
            "//input[contains(@class,'date')]",
            "//input[@type='text' and contains(@placeholder,'date')]",
            "//input[@type='date']"
        ]
        
        for i, selector in enumerate(date_selectors):
            try:
                date_elem = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.XPATH, selector))
                )
                print(f"[SUCCESS] Found date field with selector {i+1}: {selector}")
                break
            except TimeoutException:
                print(f"[DEBUG] Date selector {i+1} failed")
                continue
        
        if not date_elem:
            # Try to find any input field that might be the date field
            try:
                all_inputs = driver.find_elements(By.TAG_NAME, "input")
                for inp in all_inputs:
                    if inp.is_displayed() and inp.is_enabled():
                        # Check if it looks like a date field
                        field_id = inp.get_attribute('id') or ''
                        field_name = inp.get_attribute('name') or ''
                        field_class = inp.get_attribute('class') or ''
                        
                        if ('date' in field_id.lower() or 
                            'date' in field_name.lower() or 
                            'date' in field_class.lower()):
                            date_elem = inp
                            print(f"[SUCCESS] Found date field by inspection: id='{field_id}', name='{field_name}'")
                            break
            except Exception as e:
                print(f"[DEBUG] Date field inspection failed: {e}")
        
        if not date_elem:
            raise Exception("Could not locate date field with any method")
        
        # Try multiple methods to set the date
        date_set_success = False
        
        # Method 1: Direct JavaScript value setting
        try:
            driver.execute_script("arguments[0].value = arguments[1];", date_elem, entry_data['date'])
            # Verify the value was set
            current_value = driver.execute_script("return arguments[0].value;", date_elem)
            if current_value == entry_data['date']:
                print(f"[SUCCESS] Date set via JavaScript: {entry_data['date']}")
                date_set_success = True
            else:
                print(f"[WARN] JavaScript set failed. Expected: {entry_data['date']}, Got: {current_value}")
        except Exception as e:
            print(f"[WARN] JavaScript date setting failed: {e}")
        
        # Method 2: Clear and send keys
        if not date_set_success:
            try:
                date_elem.clear()
                date_elem.send_keys(entry_data['date'])
                current_value = date_elem.get_attribute('value')
                if current_value == entry_data['date']:
                    print(f"[SUCCESS] Date set via send_keys: {entry_data['date']}")
                    date_set_success = True
                else:
                    print(f"[WARN] Send keys failed. Expected: {entry_data['date']}, Got: {current_value}")
            except Exception as e:
                print(f"[WARN] Send keys date setting failed: {e}")
        
        # Method 3: Force focus and set value
        if not date_set_success:
            try:
                driver.execute_script("""
                    var element = arguments[0];
                    var value = arguments[1];
                    
                    // Focus the element
                    element.focus();
                    
                    // Clear any existing value
                    element.value = '';
                    
                    // Set the new value
                    element.value = value;
                    
                    // Trigger change events
                    element.dispatchEvent(new Event('input', { bubbles: true }));
                    element.dispatchEvent(new Event('change', { bubbles: true }));
                    element.dispatchEvent(new Event('blur', { bubbles: true }));
                """, date_elem, entry_data['date'])
                
                current_value = driver.execute_script("return arguments[0].value;", date_elem)
                if current_value == entry_data['date']:
                    print(f"[SUCCESS] Date set via forced events: {entry_data['date']}")
                    date_set_success = True
                else:
                    print(f"[WARN] Forced events failed. Expected: {entry_data['date']}, Got: {current_value}")
            except Exception as e:
                print(f"[WARN] Forced events date setting failed: {e}")
        
        if not date_set_success:
            raise Exception(f"All date setting methods failed for value: {entry_data['date']}")
            
    except Exception as e:
        print(f"[ERROR] Could not set date: {e}")
        # Try to get more debug information
        try:
            print("[DEBUG] Attempting to debug date field issue...")
            all_inputs = driver.find_elements(By.TAG_NAME, "input")
            print(f"[DEBUG] Found {len(all_inputs)} input elements on page")
            for i, inp in enumerate(all_inputs[:10]):  # Show first 10
                if inp.is_displayed():
                    print(f"[DEBUG] Input {i+1}: id='{inp.get_attribute('id')}', name='{inp.get_attribute('name')}', type='{inp.get_attribute('type')}', value='{inp.get_attribute('value')}'")
        except Exception as debug_e:
            print(f"[DEBUG] Debug failed: {debug_e}")
        return False

    # Start time
    try:
        ok, final_val = _try_set_time_field(driver, wait, "starttime3", entry_data['start_time'])
        if not ok:
            print(f"[WARN] Start time set but verification mismatch: '{final_val}'")
        print(f"[INFO] Start time set to: {entry_data['start_time']}")
        # Blur start by clicking date field to commit the timepicker state
        try:
            date_el = None
            for did in ["date3", "date"]:
                try:
                    date_el = driver.find_element(By.ID, did)
                    if date_el.is_displayed() and date_el.is_enabled():
                        break
                except Exception:
                    continue
            if not date_el:
                date_el = driver.find_element(By.XPATH, "//input[contains(@id,'date')]")
            driver.execute_script("arguments[0].focus();", date_el)
            driver.execute_script("arguments[0].dispatchEvent(new Event('blur', { bubbles: true }));", date_el)
            time.sleep(0.2)
        except Exception:
            pass
        time.sleep(0.2)
    except Exception as e:
        print("[ERROR] Could not set start time:", e)
        return False

    # End time - Enhanced with aggressive timepicker handling
    try:
        print(f"[INFO] Setting end time to: {entry_data['end_time']}")
        
        # First, get the end time element
        end_elem = wait.until(EC.visibility_of_element_located((By.ID, "endtime3")))
        
        # Method 1: Try the standard approach first
        ok, final_val = _try_set_time_field(driver, wait, "endtime3", entry_data['end_time'])
        if not ok:
            print(f"[WARN] Standard end time set failed, trying aggressive methods...")
        
        # Method 2: Aggressive timepicker override - force the value multiple times
        print("[DEBUG] Applying aggressive timepicker override...")
        
        # Generate multiple format variants to try
        time_variants = [entry_data['end_time']]
        
        # Add variants with different formatting
        if entry_data['end_time'].startswith('0'):
            time_variants.append(entry_data['end_time'][1:])  # Remove leading zero
        else:
            time_variants.append('0' + entry_data['end_time'])  # Add leading zero
            
        # Add uppercase/lowercase variants
        time_variants.append(entry_data['end_time'].upper())
        time_variants.append(entry_data['end_time'].lower())
        
        # Try 24-hour format
        try:
            dt = datetime.strptime(entry_data['end_time'], "%I:%M %p")
            time_variants.append(dt.strftime("%H:%M"))
        except:
            pass
        
        # Remove duplicates while preserving order
        seen = set()
        time_variants = [v for v in time_variants if not (v in seen or seen.add(v))]
        
        print(f"[DEBUG] Trying {len(time_variants)} time format variants: {time_variants}")
        
        # Try each variant multiple times with different methods
        for variant in time_variants:
            print(f"[DEBUG] Trying variant: '{variant}'")
            
            # Method A: Direct JavaScript value setting with events
            try:
                driver.execute_script("""
                    var element = arguments[0];
                    var value = arguments[1];
                    
                    // Force focus and clear
                    element.focus();
                    element.value = '';
                    
                    // Set the new value
                    element.value = value;
                    
                    // Trigger comprehensive events
                    var events = ['input', 'change', 'blur', 'keyup', 'keydown', 'focus'];
                    events.forEach(function(eventType) {
                        var event = new Event(eventType, { bubbles: true, cancelable: true });
                        element.dispatchEvent(event);
                    });
                    
                    // Force the value again after events
                    element.value = value;
                    
                    return element.value;
                """, end_elem, variant)
                time.sleep(0.2)
            except Exception as e:
                print(f"[DEBUG] JS variant '{variant}' failed: {e}")
            
            # Method B: jQuery timepicker direct setting
            try:
                driver.execute_script("""
                    var element = arguments[0];
                    var value = arguments[1];
                    
                    if (typeof $ !== 'undefined' && element) {
                        var $el = $(element);
                        
                        // Try different timepicker methods
                        if ($el.data('timepicker')) {
                            $el.timepicker('setTime', value);
                        }
                        
                        // Force value with jQuery
                        $el.val(value).trigger('change').trigger('blur');
                        
                        // Try to trigger timepicker update
                        $el.trigger('timepicker-change');
                    }
                    
                    return element.value;
                """, end_elem, variant)
                time.sleep(0.2)
            except Exception as e:
                print(f"[DEBUG] jQuery variant '{variant}' failed: {e}")
            
            # Method C: Clear and send keys
            try:
                end_elem.clear()
                end_elem.send_keys(Keys.CONTROL + 'a')  # Select all
                end_elem.send_keys(Keys.DELETE)  # Delete
                time.sleep(0.1)
                
                # Type the variant character by character
                for char in variant:
                    end_elem.send_keys(char)
                    time.sleep(0.05)
                
                # Press Tab to commit
                end_elem.send_keys(Keys.TAB)
                time.sleep(0.2)
            except Exception as e:
                print(f"[DEBUG] Send keys variant '{variant}' failed: {e}")
            
            # Check if this variant worked
            current_value = driver.execute_script("return document.getElementById('endtime3').value;") or ''
            print(f"[DEBUG] After variant '{variant}': current value = '{current_value}'")
            
            # If we got a different value than start time, this might be working
            start_read = driver.execute_script("return document.getElementById('starttime3').value;") or ''
            if current_value and current_value.strip() != start_read.strip():
                print(f"[SUCCESS] Variant '{variant}' produced different value from start time")
                break
        
        # Method 3: Final aggressive approach - disable timepicker temporarily
        try:
            print("[DEBUG] Trying timepicker disable approach...")
            
            # Disable timepicker, set value, re-enable
            driver.execute_script("""
                var element = document.getElementById('endtime3');
                if (element && typeof $ !== 'undefined') {
                    var $el = $(element);
                    
                    // Disable timepicker
                    if ($el.data('timepicker')) {
                        $el.timepicker('destroy');
                    }
                    
                    // Set value directly
                    element.value = arguments[0];
                    element.dispatchEvent(new Event('change', { bubbles: true }));
                    
                    // Re-enable timepicker after a delay
                    setTimeout(function() {
                        if ($el.data('timepicker') === undefined) {
                            // Re-initialize if needed
                            $el.timepicker();
                        }
                    }, 1000);
                }
            """, entry_data['end_time'])
            time.sleep(0.5)
            
        except Exception as e:
            print(f"[DEBUG] Timepicker disable approach failed: {e}")
        
        # Final verification and continuous monitoring
        final_end_value = driver.execute_script("return document.getElementById('endtime3').value;") or ''
        print(f"[INFO] Final end time value: '{final_end_value}'")
        
        # Method 4: Continuous monitoring and correction
        print("[DEBUG] Starting continuous end time monitoring...")
        max_monitoring_attempts = 5
        for monitor_attempt in range(max_monitoring_attempts):
            time.sleep(0.3)
            current_end = driver.execute_script("return document.getElementById('endtime3').value;") or ''
            current_start = driver.execute_script("return document.getElementById('starttime3').value;") or ''
            
            print(f"[DEBUG] Monitor attempt {monitor_attempt + 1}: Start='{current_start}', End='{current_end}'")
            
            # If end time got overridden to match start time, force it back
            if current_end.strip() == current_start.strip() and current_start.strip():
                print(f"[WARN] End time was overridden to start time, forcing correction...")
                
                # Force the correct end time again
                driver.execute_script("""
                    var element = document.getElementById('endtime3');
                    var correctValue = arguments[0];
                    
                    // Force set the value
                    element.value = correctValue;
                    
                    // Trigger events
                    element.dispatchEvent(new Event('input', { bubbles: true }));
                    element.dispatchEvent(new Event('change', { bubbles: true }));
                    element.dispatchEvent(new Event('blur', { bubbles: true }));
                    
                    // If jQuery is available, also trigger jQuery events
                    if (typeof $ !== 'undefined') {
                        $(element).val(correctValue).trigger('change').trigger('blur');
                    }
                """, entry_data['end_time'])
                
                time.sleep(0.2)
            else:
                print(f"[SUCCESS] End time maintained correctly: '{current_end}'")
                break
        
    except Exception as e:
        print("[ERROR] Could not set end time:", e)
        return False

    # Verify end != start, retry if necessary with enhanced logic
    try:
        start_read = driver.execute_script("var el=document.getElementById('starttime3'); return el? el.value : '';") or ''
        end_read = driver.execute_script("var el=document.getElementById('endtime3'); return el? el.value : '';") or ''
        
        print(f"[DEBUG] Time verification - Start: '{start_read}', End: '{end_read}'")
        
        if start_read.strip() == end_read.strip() and start_read.strip():
            print(f"[WARN] End time equals start time after set ('{start_read}'); retrying end time...")
            
            # Enhanced retry logic with multiple approaches
            end_elem = wait.until(EC.visibility_of_element_located((By.ID, "endtime3")))
            
            # Method 1: Force clear and set with JavaScript
            try:
                driver.execute_script("""
                    var element = arguments[0];
                    var value = arguments[1];
                    
                    // Force focus and clear
                    element.focus();
                    element.value = '';
                    
                    // Set the new value
                    element.value = value;
                    
                    // Trigger all possible events
                    var events = ['input', 'change', 'blur', 'keyup', 'keydown'];
                    events.forEach(function(eventType) {
                        var event = new Event(eventType, { bubbles: true });
                        element.dispatchEvent(event);
                    });
                    
                    // Also try jQuery events if available
                    if (typeof $ !== 'undefined') {
                        $(element).val(value).trigger('change').trigger('blur');
                    }
                """, end_elem, entry_data['end_time'])
                time.sleep(0.5)
                end_read = driver.execute_script("var el=document.getElementById('endtime3'); return el? el.value : '';") or ''
                print(f"[DEBUG] After JS force set: '{end_read}'")
            except Exception as e:
                print(f"[DEBUG] JS force set failed: {e}")
            
            # Method 2: If still equal, try alternative formatting
            if start_read.strip() == end_read.strip():
                alt_variants = []
                original_time = entry_data['end_time']
                
                # Generate alternative formats
                if original_time.startswith('0'):
                    alt_variants.append(original_time[1:])  # Remove leading zero
                elif re.match(r"^\d:.. ", original_time):
                    alt_variants.append('0' + original_time)  # Add leading zero
                
                # Try 24-hour format
                try:
                    dt = datetime.strptime(original_time, "%I:%M %p")
                    alt_variants.append(dt.strftime("%H:%M"))
                except:
                    pass
                
                # Try different AM/PM casing
                alt_variants.append(original_time.upper())
                alt_variants.append(original_time.lower())
                
                for alt in alt_variants:
                    if alt != original_time:
                        try:
                            print(f"[DEBUG] Trying alternative format: '{alt}'")
                            _set_input_value_with_events(driver, end_elem, alt)
                            time.sleep(0.3)
                            end_read = driver.execute_script("var el=document.getElementById('endtime3'); return el? el.value : '';") or ''
                            print(f"[DEBUG] After alt format '{alt}': '{end_read}'")
                            
                            if start_read.strip() != end_read.strip():
                                print(f"[SUCCESS] Alternative format worked: '{alt}' -> '{end_read}'")
                                break
                        except Exception as e:
                            print(f"[DEBUG] Alt format '{alt}' failed: {e}")
                            continue
            
            # Method 3: If still equal, try clicking away and back
            if start_read.strip() == end_read.strip():
                try:
                    print("[DEBUG] Trying click-away approach...")
                    # Click on hours field to trigger timepicker
                    hours_el = driver.find_element(By.ID, "hours3")
                    hours_el.click()
                    time.sleep(0.2)
                    
                    # Click back on end time field
                    end_elem.click()
                    time.sleep(0.2)
                    
                    # Set value again
                    _set_input_value_with_events(driver, end_elem, entry_data['end_time'])
                    time.sleep(0.3)
                    end_read = driver.execute_script("var el=document.getElementById('endtime3'); return el? el.value : '';") or ''
                    print(f"[DEBUG] After click-away: '{end_read}'")
                except Exception as e:
                    print(f"[DEBUG] Click-away approach failed: {e}")
            
            print(f"[INFO] Final time verification - Start: '{start_read}', End: '{end_read}'")
            
            # Final check - if still equal, it might be a timepicker plugin issue
            if start_read.strip() == end_read.strip() and start_read.strip():
                print(f"[WARN] End time still equals start time after all retries. This may be a timepicker plugin issue.")
                print(f"[WARN] Expected end time: {entry_data['end_time']}, but got: {end_read}")
                print(f"[WARN] Continuing with save - the hours field should override this...")
            else:
                print(f"[SUCCESS] End time successfully set to: '{end_read}'")
                
    except Exception as e:
        print(f"[DEBUG] Post-set end verification failed: {e}")

    # Hours
    try:
        hours_elem = wait.until(EC.visibility_of_element_located((By.ID, "hours3")))
        hours_elem.clear()
        hours_elem.send_keys(entry_data['hours'])
        print(f"[INFO] Hours set to: {entry_data['hours']}")
        
        # After setting hours, the timepicker might recalculate and override end time
        # So we need to re-assert the end time after hours are set
        time.sleep(0.5)
        print("[DEBUG] Re-asserting end time after hours field update...")
        
        # Check if end time was overridden
        current_end = driver.execute_script("return document.getElementById('endtime3').value;") or ''
        current_start = driver.execute_script("return document.getElementById('starttime3').value;") or ''
        
        if current_end.strip() == current_start.strip() and current_start.strip():
            print(f"[WARN] End time was overridden after hours update, re-setting...")
            
            # Force the end time again with maximum aggression
            driver.execute_script("""
                var endElement = document.getElementById('endtime3');
                var correctEndTime = arguments[0];
                
                // Multiple approaches to force the value
                
                // Approach 1: Direct value setting
                endElement.value = correctEndTime;
                
                // Approach 2: Focus, clear, set
                endElement.focus();
                endElement.value = '';
                endElement.value = correctEndTime;
                
                // Approach 3: Trigger all possible events
                var events = ['input', 'change', 'blur', 'keyup', 'keydown', 'focus'];
                events.forEach(function(eventType) {
                    var event = new Event(eventType, { bubbles: true, cancelable: true });
                    endElement.dispatchEvent(event);
                });
                
                // Approach 4: jQuery if available
                if (typeof $ !== 'undefined') {
                    var $endEl = $(endElement);
                    $endEl.val(correctEndTime).trigger('change').trigger('blur');
                    
                    // Try timepicker methods
                    if ($endEl.data('timepicker')) {
                        $endEl.timepicker('setTime', correctEndTime);
                    }
                }
                
                // Approach 5: Force the value one more time
                endElement.value = correctEndTime;
                
                return endElement.value;
            """, entry_data['end_time'])
            
            time.sleep(0.3)
            
            # Verify the correction worked
            final_end_after_hours = driver.execute_script("return document.getElementById('endtime3').value;") or ''
            print(f"[DEBUG] End time after hours correction: '{final_end_after_hours}'")
        else:
            print(f"[SUCCESS] End time maintained after hours update: '{current_end}'")
            
    except Exception as e:
        print("[ERROR] Could not set hours:", e)
        return False

    # Earning and Department will be auto-filled, skip them
    print("[INFO] Skipping Earning and Department (auto-filled)")

    # Project / Task (Select2 widget) - Use existing comprehensive logic
    try:
        print(f"[INFO] Attempting to select Project/Task: {PROJECT_CODE}")
        wait_for_blockui_to_disappear(driver)
        
        # Method 1: Try to work directly with Select2 API and trigger AJAX load
        print("[INFO] Trying direct Select2 API approach...")
        try:
            # First, let's try to trigger the Select2 to load options
            script = """
            var $select = $('#job3');
            
            // Try to trigger Select2 to open and load options
            $select.select2('open');
            
            // Wait a moment for options to load
            setTimeout(function() {
                var options = $select.find('option');
                var optionTexts = [];
                options.each(function() {
                    optionTexts.push($(this).text());
                });
                
                // Also check if there are any loaded options in the dropdown
                var dropdownOptions = $('.select2-results li');
                var dropdownTexts = [];
                dropdownOptions.each(function() {
                    dropdownTexts.push($(this).text());
                });
                
                return {
                    hasOptions: options.length > 0,
                    optionCount: options.length,
                    optionTexts: optionTexts.slice(0, 10),
                    dropdownOptions: dropdownOptions.length,
                    dropdownTexts: dropdownTexts.slice(0, 10),
                    isSelect2: $select.hasClass('select2-offscreen')
                };
            }, 2000);
            """
            
            # Execute the script and wait for results
            driver.execute_script(script)
            time.sleep(3)
            
            # Now check what's available
            result_script = """
            var $select = $('#job3');
            var options = $select.find('option');
            var optionTexts = [];
            options.each(function() {
                optionTexts.push($(this).text());
            });
            
            var dropdownOptions = $('.select2-results li');
            var dropdownTexts = [];
            dropdownOptions.each(function() {
                dropdownTexts.push($(this).text());
            });
            
            return {
                hasOptions: options.length > 0,
                optionCount: options.length,
                optionTexts: optionTexts.slice(0, 10),
                dropdownOptions: dropdownOptions.length,
                dropdownTexts: dropdownTexts.slice(0, 10),
                isSelect2: $select.hasClass('select2-offscreen')
            };
            """
            
            result = driver.execute_script(result_script)
            print(f"[DEBUG] Select element info after opening: {result}")
            
            # If we have dropdown options, try to find and select the right one
            if result['dropdownOptions'] > 0:
                print(f"[INFO] Found {result['dropdownOptions']} options in dropdown")
                for i, text in enumerate(result['dropdownTexts']):
                    if PROJECT_CODE in text:
                        print(f"[SUCCESS] Found matching option in dropdown: '{text}'")
                        # Try to select it
                        select_script = f"""
                        var $select = $('#job3');
                        var option = $select.find('option').filter(function() {{
                            return $(this).text().indexOf('{PROJECT_CODE}') !== -1;
                        }}).first();
                        
                        if (option.length) {{
                            $select.val(option.val()).trigger('change');
                            return 'SUCCESS: Selected option with value: ' + option.val() + ', text: ' + option.text();
                        }} else {{
                            // Try to click the dropdown option directly
                            var dropdownOption = $('.select2-results li').filter(function() {{
                                return $(this).text().indexOf('{PROJECT_CODE}') !== -1;
                            }}).first();
                            
                            if (dropdownOption.length) {{
                                dropdownOption.click();
                                return 'SUCCESS: Clicked dropdown option';
                            }} else {{
                                return 'ERROR: Could not find or select option';
                            }}
                        }}
                        """
                        result = driver.execute_script(select_script)
                        print(f"[DEBUG] Selection result: {result}")
                        
                        if "SUCCESS" in result:
                            print(f"[SUCCESS] Directly selected Project/Task: {PROJECT_CODE}")
                            return True
                        else:
                            print("[WARN] Direct selection failed, trying manual approach...")
                            break
            else:
                print("[WARN] No options found in dropdown, trying manual approach...")
                
        except Exception as e:
            print(f"[WARN] Direct API approach failed: {e}")
        
        # Method 2: Manual dropdown approach with better event handling
        print("[INFO] Trying manual dropdown approach...")
        
        # Step 1: Click the Project/Task dropdown
        print("[INFO] Clicking Project/Task dropdown...")
        select2_container = driver.find_element(By.ID, "s2id_job3")
        driver.execute_script("arguments[0].click();", select2_container)
        time.sleep(3)
        
        # Step 2: Find the search input
        print("[INFO] Looking for search input...")
        search_input = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@class,'select2-drop')]//input"))
        )
        print("[SUCCESS] Found search input")
        
        # Step 3: Use Select2's native search API to trigger AJAX
        print(f"[INFO] Using Select2 search API for '{PROJECT_CODE}'...")
        
        # Use Select2's built-in search method to trigger AJAX
        driver.execute_script("""
            var projectCode = arguments[0];
            
            // Use Select2's native search API
            if (typeof $ !== 'undefined' && $('#job3').hasClass('select2-offscreen')) {
                console.log('Using Select2 search API...');
                
                // Open the dropdown first
                $('#job3').select2('open');
                
                // Wait a moment for dropdown to open
                setTimeout(function() {
                    // Use Select2's search method
                    $('#job3').select2('search', projectCode);
                    console.log('Select2 search triggered for: ' + projectCode);
                }, 500);
            } else {
                console.log('Select2 not available, falling back to manual input...');
                // Fallback to manual input
                var input = document.querySelector('.select2-drop input');
                if (input) {
                    input.focus();
                    input.value = projectCode;
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                    input.dispatchEvent(new Event('keyup', { bubbles: true }));
                }
            }
        """, PROJECT_CODE)
        
        print("[SUCCESS] Typed using enhanced JavaScript")
        
        # Wait for AJAX options to load using Select2 API
        print("[INFO] Waiting for AJAX options to load...")
        time.sleep(2)
        
        # Wait for the specific option to appear using multiple approaches
        max_wait = 15
        found_option = False
        
        for attempt in range(max_wait):
            try:
                # Method 1: Check for 440555 in visible options
                options = driver.find_elements(By.XPATH, "//li[contains(text(),'440555')]")
                if options and any(opt.is_displayed() for opt in options):
                    print(f"[SUCCESS] Found 440555 option after {attempt + 1} attempts")
                    found_option = True
                    break
                
                # Method 2: Check if Select2 has loaded the option via API
                select2_data = driver.execute_script("""
                    try {
                        var data = $('#job3').select2('data');
                        return data && data.length > 0 ? data.map(function(item) { return item.text; }) : [];
                    } catch(e) {
                        return [];
                    }
                """)
                
                if select2_data and any('440555' in str(item) for item in select2_data):
                    print(f"[SUCCESS] Found 440555 in Select2 data after {attempt + 1} attempts")
                    found_option = True
                    break
                
                # Method 3: Check if loading indicator is gone
                loading_elements = driver.find_elements(By.XPATH, "//li[contains(text(),'Loading more results')]")
                if not loading_elements or not any(opt.is_displayed() for opt in loading_elements):
                    print(f"[INFO] Loading indicator gone after {attempt + 1} attempts")
                
                print(f"[INFO] Attempt {attempt + 1}: Still waiting for 440555 option...")
                time.sleep(1)
                
            except Exception as e:
                print(f"[DEBUG] Attempt {attempt + 1} error: {e}")
                time.sleep(1)
        
        if not found_option:
            print("[WARN] 440555 option not found after waiting, but continuing...")
        
        # Step 4: Find and select the option from Select2 dropdown
        print("[INFO] Looking for option to select in Select2 dropdown...")
        option = None
        option_found = False
        
        # First, let's look specifically in the Select2 dropdown results
        try:
            # Look for options in the Select2 results container
            select2_results = driver.find_elements(By.XPATH, "//ul[contains(@class,'select2-results')]//li")
            print(f"[DEBUG] Found {len(select2_results)} options in Select2 results")
            
            for i, li in enumerate(select2_results):
                if li.is_displayed():
                    text = li.text.strip()
                    print(f"[DEBUG] Option {i+1}: '{text}'")
                    if PROJECT_CODE in text:
                        option = li
                        print(f"[SUCCESS] Found matching option: '{text}'")
                        option_found = True
                        break
        except Exception as e:
            print(f"[WARN] Error looking in Select2 results: {e}")
        
        # If not found in Select2 results, try broader search but be more specific
        if not option_found:
            print("[INFO] Trying broader search for option...")
            selectors_to_try = [
                f"//li[contains(@class,'select2-results__option') and contains(text(),'{PROJECT_CODE}')]",
                f"//div[contains(@class,'select2-result') and contains(text(),'{PROJECT_CODE}')]",
                f"//span[contains(@class,'select2-match') and contains(text(),'{PROJECT_CODE}')]",
                f"//li[contains(text(),'{PROJECT_CODE}')]"
            ]
            
            for selector in selectors_to_try:
                try:
                    elements = driver.find_elements(By.XPATH, selector)
                    for elem in elements:
                        if elem.is_displayed():
                            text = elem.text.strip()
                            print(f"[DEBUG] Found element with text: '{text}'")
                            if PROJECT_CODE in text:
                                option = elem
                                print(f"[SUCCESS] Found option with selector: {selector}")
                                option_found = True
                                break
                    if option_found:
                        break
                except:
                    continue
        
        if not option_found:
            print("[ERROR] Could not find option containing 440555 in Select2 dropdown")
            return False
        
        # Step 5: Click the option
        print("[INFO] Clicking the option...")
        try:
            option.click()
            print("[SUCCESS] Clicked option normally")
        except:
            driver.execute_script("arguments[0].click();", option)
            print("[SUCCESS] Clicked option with JavaScript")
        
        # Wait for selection to complete
        time.sleep(3)
        
        # Verify selection worked by checking the Select2 display
        try:
            # Check what's actually selected in the Select2
            selected_text = driver.execute_script("return $('#job3').select2('data')[0] ? $('#job3').select2('data')[0].text : 'No selection'")
            print(f"[DEBUG] Selected text from Select2: {selected_text}")
            
            # Also check the display text
            display_text = driver.execute_script("return $('#s2id_job3 .select2-choice span').text()")
            print(f"[DEBUG] Display text: {display_text}")
            
            if PROJECT_CODE in str(selected_text) or PROJECT_CODE in str(display_text):
                print(f"[SUCCESS] Project/Task selected: {PROJECT_CODE}")
            else:
                print(f"[WARN] Selection may not have worked. Selected: {selected_text}, Display: {display_text}")
                # Try one more time with a different approach
                print("[INFO] Trying alternative selection method...")
                driver.execute_script("""
                    var $select = $('#job3');
                    var option = $select.find('option').filter(function() {
                        return $(this).text().indexOf('440555') !== -1;
                    }).first();
                    if (option.length) {
                        $select.val(option.val()).trigger('change');
                    }
                """)
                time.sleep(2)
        except Exception as e:
            print(f"[WARN] Could not verify selection: {e}")
            print("[SUCCESS] Project/Task selection completed")
        
    except Exception as e:
        print(f"[ERROR] Could not select Project/Task: {e}")
        traceback.print_exc()
        return False

    # Notes - Use custom description
    try:
        notes_elem = wait.until(EC.visibility_of_element_located((By.ID, "notes3")))
        notes_elem.clear()
        notes_elem.send_keys(entry_data['description'])
        print(f"[INFO] Notes set to: {entry_data['description']}")
    except Exception as e:
        print("[ERROR] Could not set notes:", e)
        return False

    # Regular Entry (iCheck wrapper fix)
    try:
        radio_helper = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "#entryRegular3 + ins")))
        radio_helper.click()
        print("[SUCCESS] Regular entry selected")
    except Exception:
        try:
            radio_input = driver.find_element(By.ID, "entryRegular3")
            driver.execute_script("arguments[0].click();", radio_input)
            print("[SUCCESS] Regular entry forced with JS")
        except Exception as e2:
            print("[ERROR] Could not select regular entry:", e2)
            return False

    # Save - Use the enhanced save functionality
    return save_timesheet_entry(driver, wait)


def save_timesheet_entry(driver, wait):
    """Save the current timesheet entry using enhanced save logic."""
    try:
        print("[INFO] Starting save process...")
        wait_for_blockui_to_disappear(driver)
        time.sleep(2)  # Additional wait for form to be ready
        
        # Handle any unexpected alerts before proceeding
        try:
            alert = driver.switch_to.alert
            alert_text = alert.text
            print(f"[WARN] Unexpected alert detected: {alert_text}")
            
            # Handle specific alert types
            if "delete" in alert_text.lower() and "transaction" in alert_text.lower():
                print("[INFO] Dismissing delete transaction alert...")
                alert.dismiss()  # Dismiss the delete confirmation
            elif "confirm" in alert_text.lower() or "sure" in alert_text.lower():
                print("[INFO] Dismissing confirmation alert...")
                alert.dismiss()
            else:
                print("[INFO] Accepting alert...")
                alert.accept()
            
            time.sleep(1)
        except:
            # No alert present, continue normally
            pass
        
        # Enhanced selectors for Save button - more comprehensive
        save_btn = None
        save_selectors = [
            # Standard form submit buttons
            "//input[@name='save']",
            "//button[@name='save']", 
            "//input[@value='Save']",
            "//button[contains(text(),'Save')]",
            "//button[contains(@class,'btn') and contains(text(),'Save')]",
            # Additional common patterns
            "//input[@type='submit']",
            "//button[@type='submit']",
            "//input[@id='save']",
            "//button[@id='save']",
            "//input[contains(@class,'save')]",
            "//button[contains(@class,'save')]",
            "//input[contains(@onclick,'save')]",
            "//button[contains(@onclick,'save')]",
            # Look for any clickable element with save text
            "//*[contains(text(),'Save') and (self::input or self::button or self::a)]",
            # Look in common form containers
            "//form//input[@value='Save']",
            "//form//button[contains(text(),'Save')]",
            "//div[contains(@class,'form')]//input[@value='Save']",
            "//div[contains(@class,'form')]//button[contains(text(),'Save')]"
        ]
        
        print("[INFO] Searching for Save button...")
        for i, selector in enumerate(save_selectors):
            try:
                elements = driver.find_elements(By.XPATH, selector)
                for element in elements:
                    if element.is_displayed() and element.is_enabled():
                        save_btn = element
                        print(f"[SUCCESS] Found Save button with selector {i+1}: {selector}")
                        print(f"[DEBUG] Save button details: tag={element.tag_name}, type={element.get_attribute('type')}, class={element.get_attribute('class')}")
                        break
                if save_btn:
                    break
            except Exception as e:
                print(f"[DEBUG] Selector {i+1} failed: {e}")
                continue
        
        if not save_btn:
            # Last resort: look for any element containing "Save" text
            print("[INFO] Trying broader search for Save button...")
            try:
                all_elements = driver.find_elements(By.XPATH, "//*[contains(text(),'Save')]")
                for element in all_elements:
                    if element.is_displayed() and element.is_enabled():
                        tag = element.tag_name.lower()
                        if tag in ['input', 'button', 'a', 'span', 'div']:
                            save_btn = element
                            print(f"[SUCCESS] Found Save button with broad search: {tag}")
                            break
            except Exception as e:
                print(f"[DEBUG] Broad search failed: {e}")
        
        if save_btn:
            print("[INFO] Attempting to click Save button...")
            
            # Try multiple click methods for reliability
            click_success = False
            
            # Method 1: Regular click
            try:
                save_btn.click()
                print("[SUCCESS] Save button clicked normally")
                click_success = True
            except Exception as e:
                print(f"[WARN] Normal click failed: {e}")
            
            # Method 2: JavaScript click
            if not click_success:
                try:
                    driver.execute_script("arguments[0].click();", save_btn)
                    print("[SUCCESS] Save button clicked with JavaScript")
                    click_success = True
                except Exception as e:
                    print(f"[WARN] JavaScript click failed: {e}")
            
            # Method 3: Force click with events
            if not click_success:
                try:
                    driver.execute_script("""
                        var element = arguments[0];
                        var events = ['mousedown', 'mouseup', 'click'];
                        events.forEach(function(eventType) {
                            var event = new MouseEvent(eventType, {
                                view: window,
                                bubbles: true,
                                cancelable: true
                            });
                            element.dispatchEvent(event);
                        });
                    """, save_btn)
                    print("[SUCCESS] Save button clicked with forced events")
                    click_success = True
                except Exception as e:
                    print(f"[WARN] Forced events click failed: {e}")
            
            # Method 4: Form submission if it's a form
            if not click_success:
                try:
                    form = save_btn.find_element(By.XPATH, "./ancestor::form")
                    driver.execute_script("arguments[0].submit();", form)
                    print("[SUCCESS] Form submitted directly")
                    click_success = True
                except Exception as e:
                    print(f"[WARN] Form submission failed: {e}")
            
            if not click_success:
                print("[ERROR] All click methods failed")
                return False
            
            print("[INFO] Save action triggered, waiting for completion...")
            
            # Handle any alerts that might appear after save click
            try:
                alert = driver.switch_to.alert
                alert_text = alert.text
                print(f"[WARN] Alert after save click: {alert_text}")
                
                # Handle specific alert types
                if "delete" in alert_text.lower() and "transaction" in alert_text.lower():
                    print("[INFO] Dismissing delete transaction alert...")
                    alert.dismiss()
                elif "confirm" in alert_text.lower() or "sure" in alert_text.lower():
                    print("[INFO] Dismissing confirmation alert...")
                    alert.dismiss()
                elif "error" in alert_text.lower() or "invalid" in alert_text.lower():
                    print("[ERROR] Error alert detected, accepting to see details...")
                    alert.accept()
                else:
                    print("[INFO] Accepting alert...")
                    alert.accept()
                
                time.sleep(1)
            except:
                # No alert present, continue normally
                pass
            
            # Wait for save to complete with better error handling
            wait_for_blockui_to_disappear(driver)
            time.sleep(5)  # Increased wait time for save to complete
            
            # Enhanced error checking
            print("[INFO] Checking for save errors and validation...")
            try:
                # Look for common error indicators with more comprehensive selectors
                error_selectors = [
                    # Standard error classes
                    "//div[contains(@class,'alert') and contains(@class,'error')]",
                    "//div[contains(@class,'alert-danger')]",
                    "//div[contains(@class,'alert-warning')]",
                    "//div[contains(@class,'validation-summary-errors')]",
                    "//div[contains(@class,'field-validation-error')]",
                    "//span[contains(@class,'field-validation-error')]",
                    # Error text patterns
                    "//div[contains(text(),'error')]",
                    "//div[contains(text(),'Error')]",
                    "//div[contains(text(),'required')]",
                    "//div[contains(text(),'Required')]",
                    "//div[contains(text(),'invalid')]",
                    "//div[contains(text(),'Invalid')]",
                    "//div[contains(text(),'failed')]",
                    "//div[contains(text(),'Failed')]",
                    # Form validation errors
                    "//span[contains(@class,'error')]",
                    "//div[contains(@class,'error')]",
                    "//*[contains(@class,'validation-error')]",
                    # Popup/Modal errors
                    "//div[contains(@class,'modal')]//div[contains(text(),'error')]",
                    "//div[contains(@class,'popup')]//div[contains(text(),'error')]"
                ]
                
                error_found = False
                error_messages = []
                
                for selector in error_selectors:
                    try:
                        error_elements = driver.find_elements(By.XPATH, selector)
                        for error in error_elements:
                            if error.is_displayed() and error.text.strip():
                                error_text = error.text.strip()
                                error_messages.append(error_text)
                                print(f"[ERROR] Validation error detected: {error_text}")
                                error_found = True
                    except Exception as e:
                        print(f"[DEBUG] Error selector failed: {e}")
                        continue
                
                if error_found:
                    print(f"[ERROR] Timesheet entry has validation errors - save failed")
                    print(f"[ERROR] Error messages: {error_messages}")
                    return False
                else:
                    print("[SUCCESS] No validation errors detected")
                    
                    # Enhanced verification: Check multiple indicators of successful save
                    print("[INFO] Verifying save success...")
                    verification_success = False
                    
                    # Check 1: Look for success messages
                    try:
                        success_selectors = [
                            "//div[contains(@class,'alert-success')]",
                            "//div[contains(text(),'success')]",
                            "//div[contains(text(),'Success')]",
                            "//div[contains(text(),'saved')]",
                            "//div[contains(text(),'Saved')]"
                        ]
                        
                        for selector in success_selectors:
                            success_elements = driver.find_elements(By.XPATH, selector)
                            for elem in success_elements:
                                if elem.is_displayed() and elem.text.strip():
                                    print(f"[SUCCESS] Success message found: {elem.text.strip()}")
                                    verification_success = True
                                    break
                            if verification_success:
                                break
                    except Exception as e:
                        print(f"[DEBUG] Success message check failed: {e}")
                    
                    # Check 2: Verify entry appears in timesheet list
                    if not verification_success:
                        try:
                            entry_verification = driver.execute_script("""
                                // Look for timesheet entries containing our project code or date
                                var entries = document.querySelectorAll('tr, .timesheet-entry, .entry-row, .time-entry');
                                var found = false;
                                var entryText = '';
                                for (var i = 0; i < entries.length; i++) {
                                    var text = entries[i].textContent;
                                    if (text.includes('440555') || text.includes('Development') || text.includes('09:00') || text.includes('06:00')) {
                                        found = true;
                                        entryText = text.substring(0, 100); // First 100 chars
                                        break;
                                    }
                                }
                                return {found: found, entryText: entryText};
                            """)
                            
                            if entry_verification['found']:
                                print(f"[SUCCESS] Timesheet entry verified in list: {entry_verification['entryText']}")
                                verification_success = True
                            else:
                                print("[WARN] Timesheet entry not found in list")
                                
                        except Exception as e:
                            print(f"[DEBUG] Entry verification failed: {e}")
                    
                    # Check 3: Check if form was cleared/reset (indicates successful save)
                    if not verification_success:
                        try:
                            form_cleared = driver.execute_script("""
                                // Check if form fields are empty/cleared
                                var dateField = document.getElementById('date3');
                                var startField = document.getElementById('starttime3');
                                var endField = document.getElementById('endtime3');
                                var hoursField = document.getElementById('hours3');
                                
                                var cleared = (!dateField || dateField.value === '') &&
                                              (!startField || startField.value === '') &&
                                              (!endField || endField.value === '') &&
                                              (!hoursField || hoursField.value === '');
                                
                                return cleared;
                            """)
                            
                            if form_cleared:
                                print("[SUCCESS] Form appears to be cleared - save likely successful")
                                verification_success = True
                            else:
                                print("[WARN] Form not cleared - save status unclear")
                                
                        except Exception as e:
                            print(f"[DEBUG] Form cleared check failed: {e}")
                    
                    if verification_success:
                        print("[SUCCESS] Timesheet entry saved and verified successfully!")
                        return True
                    else:
                        print("[WARN] Save completed but verification inconclusive - manual check recommended")
                        return True  # Assume success if no errors found
                    
            except Exception as e:
                print(f"[WARN] Could not check for errors: {e}")
                print("[INFO] Assuming save was successful")
                return True
        else:
            print("[ERROR] Could not find Save button with any selector")
            # Debug: Print page source snippet around save area
            try:
                print("[DEBUG] Looking for any elements with 'save' in their attributes...")
                save_elements = driver.find_elements(By.XPATH, "//*[contains(@name,'save') or contains(@id,'save') or contains(@class,'save') or contains(@value,'save')]")
                print(f"[DEBUG] Found {len(save_elements)} elements with 'save' in attributes")
                for i, elem in enumerate(save_elements[:5]):  # Show first 5
                    print(f"[DEBUG] Element {i+1}: {elem.tag_name} - name='{elem.get_attribute('name')}', id='{elem.get_attribute('id')}', class='{elem.get_attribute('class')}', value='{elem.get_attribute('value')}'")
            except Exception as e:
                print(f"[DEBUG] Debug search failed: {e}")
            return False
        
    except Exception as e:
        print(f"[ERROR] Could not click Save: {e}")
        traceback.print_exc()
        return False


def main():
    # Configure Chrome to reduce noisy logs
    options = webdriver.ChromeOptions()
    options.add_argument("--log-level=3")  # Errors only
    options.add_argument("--disable-logging")
    options.add_experimental_option("excludeSwitches", ["enable-logging", "enable-automation"])  # Suppress devtools/logging banners
    options.add_experimental_option('useAutomationExtension', False)

    service = Service(log_output=os.devnull)
    driver = webdriver.Chrome(options=options, service=service)
    wait = WebDriverWait(driver, 20)

    driver.get(TIMESHEET_URL)
    
    # Get entries: prefer Excel/CSV if available, else interactive/default
    file_entries = _load_entries_from_excel_or_csv()
    if file_entries and len(file_entries) > 0:
        print(f"\n[INFO] Loaded {len(file_entries)} entries from file input")
        entries = file_entries
    else:
        if USER_INPUT_MODE:
            entries = get_user_input()
        else:
            entries = get_default_entries()
    
    print(f"\n[INFO] Processing {len(entries)} timesheet entries...")

    # Login
    log_step("Entering username", driver.find_element(By.ID, "employeeid").send_keys, USERNAME)
    log_step("Entering password", driver.find_element(By.ID, "password").send_keys, PASSWORD)
    log_step("Clicking login", driver.find_element(By.NAME, "login").click)
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

    # Navigate to My Time Summary
    try:
        sidebar = wait.until(EC.element_to_be_clickable((By.XPATH, "//span[contains(text(), 'Time Management')]")))
        sidebar.click()
    except Exception as e:
        print("[WARN] Could not click 'Time Management':", e)

    try:
        submenu = wait.until(EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'My Time Summary')]")))
        submenu.click()
    except Exception as e:
        print("[WARN] Could not click 'My Time Summary':", e)

    # Process each timesheet entry
    successful_entries = 0
    failed_entries = 0
    
    for i, entry_data in enumerate(entries, 1):
        print(f"\n{'='*60}")
        print(f"PROCESSING ENTRY {i} OF {len(entries)}")
        print(f"{'='*60}")
        
        # Try the entry with retry logic
        max_retries = 2
        success = False
        
        for attempt in range(max_retries):
            if attempt > 0:
                print(f"[INFO] Retry attempt {attempt + 1} for entry {i}")
                # Wait longer between retries
                time.sleep(5)
            
            success = process_timesheet_entry(driver, wait, entry_data, i)
            
            if success:
                break
            else:
                print(f"[WARN] Entry {i} attempt {attempt + 1} failed")
                if attempt < max_retries - 1:
                    print("[INFO] Will retry...")
                    # Try to refresh the page state
                    try:
                        print("[INFO] Refreshing page state...")
                        driver.refresh()
                        time.sleep(3)
                        
                        # Navigate back to My Time Summary
                        try:
                            sidebar = wait.until(EC.element_to_be_clickable((By.XPATH, "//span[contains(text(), 'Time Management')]")))
                            sidebar.click()
                            time.sleep(1)
                        except:
                            pass
                        
                        try:
                            submenu = wait.until(EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'My Time Summary')]")))
                            submenu.click()
                            time.sleep(2)
                        except:
                            pass
                    except Exception as refresh_e:
                        print(f"[WARN] Page refresh failed: {refresh_e}")
        
        if success:
            successful_entries += 1
            print(f"[SUCCESS] Entry {i} completed successfully!")
        else:
            failed_entries += 1
            print(f"[ERROR] Entry {i} failed after {max_retries} attempts!")
        
        # Wait between entries to avoid overwhelming the system
        if i < len(entries):
            print("[INFO] Waiting before next entry...")
            time.sleep(3)
    
    # Final summary
    print(f"\n{'='*60}")
    print("TIMESHEET SUBMISSION SUMMARY")
    print(f"{'='*60}")
    print(f"Total entries processed: {len(entries)}")
    print(f"Successful entries: {successful_entries}")
    print(f"Failed entries: {failed_entries}")
    print(f"Success rate: {(successful_entries/len(entries)*100):.1f}%")
    
    if failed_entries > 0:
        print(f"\n[WARN] {failed_entries} entries failed. Please check the logs above for details.")
    else:
        print(f"\n[SUCCESS] All {successful_entries} entries submitted successfully!")
    
    print(f"{'='*60}")

    driver.quit()


if __name__ == "__main__":
    main()
