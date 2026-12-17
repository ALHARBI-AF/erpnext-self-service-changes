# Running the go-live scripts from System Console

These five files are made for **Desk > System Console** (search "System Console" in the awesome bar).
Each one is pasted whole. You don't need a server, file path or terminal. They were tested on the local copy
by running the System Console itself: all 4 steps applied, 100/100 checks passed, and undoing 4, 3, 2, 1
brought the site back to the exact starting state.

| File | What it does |
|---|---|
| `1_employee_permissions.py` | Employee role permissions, plus "own records only" for each employee user |
| `2_tighten_ess_role.py` | Cuts the Employee Self Service role down to self-service doctypes |
| `3_create_employee_dashboard.py` | Builds the Employee Dashboard workspace with its 5 sections |
| `4_self_service_module_profile.py` | Self-service users see only the Employee Dashboard in the sidebar |
| `undo.py` | Undoes one step, using the undo file that step saved |

## 0. Before you start

1. **Back up.** Plain Frappe v15 has no "back up now" button in Desk, so use whichever of these you have:
   - **Frappe Cloud:** site dashboard > **Backups** > **Schedule a backup**, then download it.
   - **S3 / Dropbox / Google Drive backup set up:** open that settings page and click **Take Backup Now**.
   - **Otherwise:** open `/app/backups` (search "Download Backups") and download the newest database file.
     That's the latest automatic backup, so check its time. If it's old, ask whoever runs the server to run
     `bench --site <site> backup` first.
   Each script also saves its own undo file (section 2) covering everything it changes. The full backup is the last resort.
2. **System Console needs server scripts enabled.** If running a script shows "Server Scripts are disabled",
   whoever runs the server has to execute `bench set-config -g server_script_enabled 1` and restart the server.
   Without that, System Console can't run Python.
3. Log in as **Administrator** or another System Manager.
4. Pick a quiet time. Logged-in users may need to refresh to see the changes.

## 1. For each step, 1 to 4 in order

**A. Preview, which saves nothing**
1. Open System Console and set **Type = Python**.
2. Paste the whole file. Leave the top line as `DRY_RUN = True`.
3. Leave **Commit unticked**.
4. Press **Ctrl+Enter** (or click Execute). Read the output:
   - `ADD` / `SET` / `REMOVE` lines show what would change.
   - `SKIP` / `WARN` lines (step 1) show staff accounts that are left alone. If an HR or finance person
     is missing from the SKIP list, add their role to `STAFF_ROLES` at the top of step 1 before the real run.

**B. Real run**
1. Change the top line to `DRY_RUN = False`.
2. **Tick Commit.**
3. Run it again. The output ends with
   `DONE. Undo data saved as File: permission_undo_stepN_YYYYMMDD_HHMMSS.json`.

There's a safety check: if `DRY_RUN = False` but Commit is not ticked, the script stops before changing anything.

After step 4, log in as a plain employee in a private window. The sidebar should show only **Employee Dashboard**.

## 2. Where the undo data is

- Each real run saves a **private File**: `permission_undo_step1_….json`, `…step2_…`, `…step3_…` and `…step4_…`.
  You can see them at `/app/file` (filter by name `permission_undo`). Don't delete them.
- Every console run is also recorded under `/app/console-log`, including the script and whether it was committed.

## 3. How to undo

Undo in **reverse order**: 4, then 3, then 2, then 1. You can stop at any step.

1. Paste `undo.py` into System Console and set `STEP = 4` (or 3, 2, 1).
2. Preview with `DRY_RUN = True` and Commit unticked.
3. Real undo with `DRY_RUN = False` and **Commit ticked**.

By default the undo uses the newest undo file for that step. To use an older one, paste its name into `UNDO_FILE`.
Once an undo is done, its file is renamed to `….done.json`, so it won't be used twice.

If something goes badly wrong, restore the backup from step 0. That's the last resort.

## Notes

- Step 4 creates the small doctype "Employee Notice". Creating a table saves to the database immediately, so step 4 does it
  **last**, after everything else has succeeded.
- Running a step a second time is safe. It only changes what is still different, and it saves a new undo file.
