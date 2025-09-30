# timesheet_automation.py
# Automates login and repeated timesheet entry for on-timeweb.com/aptean/timesheet-summary

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from datetime import date
import traceback

# CONFIGURATION
USERNAME = "PVENKATARAMAN"
PASSWORD = "APTean456$"
TIMESHEET_URL = "https://on-timeweb.com/aptean/timesheet-summary"
ENTRIES_PER_DAY = 1  # Number of entries per day
PROJECT_CODE = "440555"  # Your project code


def log_step(desc, func, *args, **kwargs):
    """Wrapper to run a Selenium action and log if it fails."""
    try:
        return func(*args, **kwargs)
    except Exception as e:
        print(f"[ERROR] {desc} failed: {e}")
        traceback.print_exc()
        return None


def main():
    driver = webdriver.Chrome()
    wait = WebDriverWait(driver, 20)

    driver.get(TIMESHEET_URL)
    today = date.today().strftime("%m/%d/%Y")
    print(f"[INFO] Using entry date: {today}")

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

    # Timesheet entry loop
    for i in range(ENTRIES_PER_DAY):
        print(f"[INFO] Adding entry {i+1}")

        # Click Add New
        try:
            add_btn = wait.until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//a[@id='add_new' or contains(text(),'Add New Time Entry')]")
                )
            )
            driver.execute_script("arguments[0].click();", add_btn)
            print("✅ Clicked 'Add New Time Entry'")
        except Exception as e:
            print("❌ Could not click 'Add New Time Entry':", e)
            continue  # skip this entry if we can’t click Add New

        # Date field (use JS because it's often readonly)
        try:
            date_elem = wait.until(EC.visibility_of_element_located((By.ID, "date3")))
            driver.execute_script("arguments[0].value = arguments[1];", date_elem, today)
            print("[INFO] Date set successfully")
        except Exception as e:
            print("❌ Could not set date:", e)

        # Start time
        try:
            start_elem = wait.until(EC.visibility_of_element_located((By.ID, "starttime3")))
            start_elem.clear()
            start_elem.send_keys("09:00 AM")
        except Exception as e:
            print("❌ Could not set start time:", e)

        # End time
        try:
            end_elem = wait.until(EC.visibility_of_element_located((By.ID, "endtime3")))
            end_elem.clear()
            end_elem.send_keys("06:00 PM")
        except Exception as e:
            print("❌ Could not set end time:", e)

        # Hours
        try:
            hours_elem = wait.until(EC.visibility_of_element_located((By.ID, "hours3")))
            hours_elem.clear()
            hours_elem.send_keys("8")
        except Exception as e:
            print("❌ Could not set hours:", e)

        # Earning
        log_step("Entering earning", driver.find_element(By.ID, "earning3").send_keys, "Development-CST")

        # Department
        log_step("Entering department", driver.find_element(By.ID, "department3").send_keys, "731")

        # Project / Task (Select2 widget with robust wait)
        try:
            select2_box = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.ID, "s2id_job3"))
            )
            select2_box.click()

            search_input = WebDriverWait(driver, 15).until(
                EC.visibility_of_element_located((By.XPATH, "//body//input[contains(@class,'select2-input')]"))
            )
            search_input.clear()
            search_input.send_keys(PROJECT_CODE)

            # Wait for suggestion(s) to appear (up to 15 seconds)
            option = WebDriverWait(driver, 15).until(
                EC.visibility_of_element_located(
                    (By.XPATH, f"//div[@class='select2-result-label' and contains(text(),'{PROJECT_CODE}')]")
                )
            )

            driver.execute_script("arguments[0].click();", option)
            search_input.send_keys(Keys.ENTER)
            print(f"✅ Project/Task selected: {PROJECT_CODE}")

        except Exception as e:
            print("❌ Could not select Project/Task:", e)
            traceback.print_exc()

        # Notes
        log_step("Entering notes", driver.find_element(By.ID, "notes3").send_keys, "Worked on project tasks.")

        # Regular Entry (iCheck wrapper fix)
        try:
            radio_helper = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "#entryRegular3 + ins")))
            radio_helper.click()
            print("✅ Regular entry selected")
        except Exception:
            try:
                radio_input = driver.find_element(By.ID, "entryRegular3")
                driver.execute_script("arguments[0].click();", radio_input)
                print("✅ Regular entry forced with JS")
            except Exception as e2:
                print("❌ Could not select regular entry:", e2)

        # Save
        try:
            save_btn = wait.until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//input[@name='save' or @value='Save'] | //button[contains(text(),'Save')]")
                )
            )
            driver.execute_script("arguments[0].click();", save_btn)
            print("✅ Timesheet entry saved successfully.")
        except Exception as e:
            print("❌ Could not click Save:", e)

    driver.quit()


if __name__ == "__main__":
    main()
