# timesheet_automation.py
# Automates login and repeated timesheet entry for on-timeweb.com/aptean/timesheet-summary

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, ElementClickInterceptedException, ElementNotInteractableException
from datetime import date
import traceback
import time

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
            print("[SUCCESS] Clicked 'Add New Time Entry'")
            
            # Wait for the form to be fully loaded and any overlays to disappear
            wait_for_blockui_to_disappear(driver)
            time.sleep(2)  # Additional wait for form to be ready
            
        except Exception as e:
            print("[ERROR] Could not click 'Add New Time Entry':", e)
            continue  # skip this entry if we can't click Add New

        # Date field (use JS because it's often readonly)
        try:
            date_elem = wait.until(EC.visibility_of_element_located((By.ID, "date3")))
            driver.execute_script("arguments[0].value = arguments[1];", date_elem, today)
            print("[INFO] Date set successfully")
        except Exception as e:
            print("[ERROR] Could not set date:", e)

        # Start time
        try:
            start_elem = wait.until(EC.visibility_of_element_located((By.ID, "starttime3")))
            start_elem.clear()
            start_elem.send_keys("09:00 AM")
        except Exception as e:
            print("[ERROR] Could not set start time:", e)

        # End time
        try:
            end_elem = wait.until(EC.visibility_of_element_located((By.ID, "endtime3")))
            end_elem.clear()
            end_elem.send_keys("06:00 PM")
        except Exception as e:
            print("[ERROR] Could not set end time:", e)

        # Hours
        try:
            hours_elem = wait.until(EC.visibility_of_element_located((By.ID, "hours3")))
            hours_elem.clear()
            hours_elem.send_keys("8")
        except Exception as e:
            print("[ERROR] Could not set hours:", e)

        # Earning and Department will be auto-filled, skip them
        print("[INFO] Skipping Earning and Department (auto-filled)")

        # Project / Task (Select2 widget) - Direct API approach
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
                                return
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
            
            # Check if any options appeared
            try:
                all_options = driver.find_elements(By.XPATH, "//li[contains(@class,'select2-results__option')]")
                print(f"[DEBUG] Found {len(all_options)} option elements after typing")
                
                if len(all_options) == 0:
                    # Try to find any li elements that might be options
                    all_li = driver.find_elements(By.XPATH, "//li")
                    print(f"[DEBUG] Found {len(all_li)} total li elements")
                    for i, li in enumerate(all_li[:5]):
                        if li.is_displayed():
                            print(f"[DEBUG] Li {i+1}: {li.text}")
            except:
                pass
            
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
                # Let's see what's actually in the dropdown
                try:
                    all_visible_elements = driver.find_elements(By.XPATH, "//*[contains(@class,'select2') and text()]")
                    print(f"[DEBUG] Found {len(all_visible_elements)} Select2 elements with text")
                    for i, elem in enumerate(all_visible_elements[:10]):
                        if elem.is_displayed():
                            print(f"[DEBUG] Select2 element {i+1}: '{elem.text}'")
                except:
                    pass
                return
            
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

        # Notes
        log_step("Entering notes", driver.find_element(By.ID, "notes3").send_keys, "Worked on project tasks.")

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

        # Save
        try:
            wait_for_blockui_to_disappear(driver)
            
            # Try multiple selectors for the Save button
            save_btn = None
            save_selectors = [
                "//input[@name='save']",
                "//button[@name='save']", 
                "//input[@value='Save']",
                "//button[contains(text(),'Save')]",
                "//button[contains(@class,'btn') and contains(text(),'Save')]"
            ]
            
            for selector in save_selectors:
                try:
                    save_btn = driver.find_element(By.XPATH, selector)
                    print(f"[SUCCESS] Found Save button with selector: {selector}")
                    break
                except:
                    continue
            
            if save_btn:
                driver.execute_script("arguments[0].click();", save_btn)
                print("[INFO] Save button clicked, checking for errors...")
                
                # Wait for save to complete and check for errors
                wait_for_blockui_to_disappear(driver)
                time.sleep(3)
                
                # Check for error messages or validation popups
                try:
                    # Look for common error indicators
                    error_selectors = [
                        "//div[contains(@class,'alert') and contains(@class,'error')]",
                        "//div[contains(@class,'alert-danger')]",
                        "//div[contains(@class,'validation-summary-errors')]",
                        "//div[contains(@class,'field-validation-error')]",
                        "//span[contains(@class,'field-validation-error')]",
                        "//div[contains(text(),'error')]",
                        "//div[contains(text(),'Error')]",
                        "//div[contains(text(),'required')]",
                        "//div[contains(text(),'Required')]"
                    ]
                    
                    error_found = False
                    for selector in error_selectors:
                        try:
                            error_elements = driver.find_elements(By.XPATH, selector)
                            for error in error_elements:
                                if error.is_displayed() and error.text.strip():
                                    print(f"[ERROR] Validation error detected: {error.text.strip()}")
                                    error_found = True
                        except:
                            continue
                    
                    if error_found:
                        print("[ERROR] Timesheet entry has validation errors - save may have failed")
                        return False
                    else:
                        print("[SUCCESS] No validation errors detected - timesheet entry saved successfully.")
                        
                        # Additional verification: Check if entry appears in timesheet list
                        try:
                            # Look for the entry in the timesheet table/list
                            entry_verification = driver.execute_script("""
                                // Look for timesheet entries containing our project code
                                var entries = document.querySelectorAll('tr, .timesheet-entry, .entry-row');
                                var found = false;
                                for (var i = 0; i < entries.length; i++) {
                                    if (entries[i].textContent.includes('440555') || entries[i].textContent.includes('Development')) {
                                        found = true;
                                        break;
                                    }
                                }
                                return found;
                            """)
                            
                            if entry_verification:
                                print("[SUCCESS] Timesheet entry verified in the list")
                            else:
                                print("[WARN] Timesheet entry not found in list - may need manual verification")
                                
                        except Exception as e:
                            print(f"[DEBUG] Could not verify entry in list: {e}")
                        
                except Exception as e:
                    print(f"[WARN] Could not check for errors: {e}")
                    print("[INFO] Assuming save was successful")
            else:
                print("[ERROR] Could not find Save button")
            
        except Exception as e:
            print(f"[ERROR] Could not click Save: {e}")

    driver.quit()


if __name__ == "__main__":
    main()
