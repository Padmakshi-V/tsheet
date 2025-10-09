Power Automate Desktop (PAD) Migration Guide
============================================

Overview
--------
This guide replaces the Selenium script with an equivalent Power Automate Desktop (PAD) flow for automating entries at `https://on-timeweb.com/aptean/timesheet-summary`.

What you'll build
-----------------
- A PAD flow that:
  - Launches Chrome and logs in with your username/password
  - Navigates to My Time Summary
  - Adds one or more time entries from a CSV or manual input
  - Handles Select2 project dropdown and readonly date field via JavaScript
  - Clicks Save and verifies success

Prerequisites
-------------
- Power Automate Desktop installed
- Google Chrome and PAD browser extension enabled
- Credentials stored in Windows Credential Manager (recommended)

Variables
---------
- Text: `TimesheetUrl` = `https://on-timeweb.com/aptean/timesheet-summary`
- Text: `Username` (retrieve securely)
- Password: `Password` (retrieve securely)
- Text: `ProjectCode` = `440555`
- List of records: `Entries` with fields: `date`, `start_time`, `end_time`, `hours`, `description`

Optional input
--------------
- CSV file `timesheet.csv` (see template in this folder) or an input dialog loop to collect entries.

Flow steps
---------
1) Initialize
- Set `TimesheetUrl` and `ProjectCode`.
- Get password from Windows Credential Manager into `Password` and username into `Username` (or prompt).
- Read from `timesheet.csv` to data table, convert to list of records → `Entries`.

2) Browser Session
- Launch new Chrome → output `Browser`.
- Navigate to `TimesheetUrl`.
- Wait for element `id=employeeid`.

3) Login
- Populate `id=employeeid` with `%Username%`.
- Populate `id=password` with `%Password%`.
- Click `name=login`.
- Wait for page ready (e.g., look for `//span[contains(text(),'Time Management')]`).

4) Navigate to My Time Summary
- Click `//span[contains(text(),'Time Management')]`.
- Click `//a[contains(text(),'My Time Summary')]`.

5) For each entry in `Entries`
Loop: For each `Current` in `%Entries%`:
- Click Add New (try in order):
  - `id=add_new`
  - `//a[contains(text(),'Add New Time Entry')]`
  - `//*[contains(text(),'Add New') and (self::a or self::button)]`
- Wait for inputs to exist: `id=date3`, `id=starttime3`, `id=endtime3`, `id=hours3`.

- Set Date (readonly-safe)
  - Run JavaScript function on page:
    (returns the set value or 'no-date')
    ```
    (function() {
      var el = document.getElementById('date3');
      if (!el) return 'no-date';
      el.value = '%Current.date%';
      el.dispatchEvent(new Event('input', { bubbles: true }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
      el.dispatchEvent(new Event('blur', { bubbles: true }));
      return el.value;
    })();
    ```
  - If mismatch, fallback to typing into `id=date3`.

- Populate fields
  - `id=starttime3` ← `%Current.start_time%`
  - `id=endtime3` ← `%Current.end_time%`
  - `id=hours3` ← `%Current.hours%`

- Project/Task (Select2)
  Option A (preferred):
  - Click `id=s2id_job3`
  - Wait: `//div[contains(@class,'select2-drop')]//input`
  - Type `%ProjectCode%` in the dropdown input
  - Click `//li[contains(text(),'%ProjectCode%')]`

  Option B (fallback via JS):
  ```
  (function() {
    var $sel = window.jQuery ? window.jQuery('#job3') : null;
    if ($sel && $sel.length && $sel.hasClass('select2-offscreen')) {
      var opt = $sel.find('option').filter(function() { return this.text.indexOf('%ProjectCode%') !== -1; }).first();
      if (opt.length) { $sel.val(opt.val()).trigger('change'); return 'ok'; }
    }
    var li = Array.from(document.querySelectorAll('.select2-results li')).find(x => x.textContent.includes('%ProjectCode%'));
    if (li) { li.click(); return 'clicked'; }
    return 'not-found';
  })();
  ```

- Notes
  - `id=notes3` ← `%Current.description%`

- Regular Entry radio
  - Click `cssselector=#entryRegular3 + ins` (iCheck helper)
  - Fallback JS:
    ```
    (function(){ var el = document.getElementById('entryRegular3'); if (el){ el.click(); return true; } return false; })();
    ```

- Save
  - Click one that exists:
    - `//input[@name='save']`
    - `//button[contains(text(),'Save')]`
    - `//form//button[contains(text(),'Save')]`
  - Wait until BlockUI overlay gone (poll via JS):
    ```
    (function(){ return document.querySelectorAll('.blockUI.blockOverlay').length; })();
    ```
    Repeat until 0.

- Verify
  - Success message: `//div[contains(@class,'alert-success') or contains(text(),'Saved') or contains(text(),'saved')]`
  - Or JS scan rows for `%ProjectCode%` / times.

6) Summary and Close
- Track success/failure counts; close browser.

CSV template
------------
Create `timesheet.csv` with header:
```
date,start_time,end_time,hours,description
10/05/2025,09:00 AM,06:00 PM,8,Worked on project tasks
```

Tips
----
- Use Credential Manager actions in PAD for secure secrets.
- If selectors change, re-record the element and update the selector string.
- Keep small delays (1–3s) where AJAX is expected.

Helper files
------------
- `PAD_Flow_Actions.md`: Exact PAD action list and parameters in order.
- `pad_js_snippets.js`: Reusable JavaScript functions (date set, Select2 select, radio, BlockUI).
- `setup_credentials.ps1`: Script to store username/password in Windows Credential Manager.

Run credential setup (optional)
-------------------------------
Open PowerShell and run:
```
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force
Install-Module -Name CredentialManager -Scope CurrentUser -Force
./setup_credentials.ps1 -Username "YOUR_CORP_USERNAME" -Password "YOUR_PASSWORD"
```

In PAD, retrieve credentials with:
- Get password from Windows Credential Manager (Target: `TimesheetPassword`)
- Get username from Windows Credential Manager (Target: `TimesheetUsername`)


