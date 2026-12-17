# Go-live runbook: Employee self-service permissions

Tested on 10 Dec 2026 on the local copy (Frappe v15.102.1, ERPNext v15.101.0, HRMS v15.58.3),
starting from the Employee Self Service role you mirrored from live, with realistic data:
5 employees, an approver (sara), an HR manager (huda), an ESS-only user (noor), leave
allocations, salary slips, attendance and a payroll period.

## Result

| Area | Result |
|---|---|
| Permission checks as noor (ESS only), ahmed (Employee), sara (approver), huda (HR), Administrator | **100 / 100 pass** |
| Real logins over HTTP: API, direct URLs, export, someone else's slip | **27 / 28 pass** (see "Account names" below) |
| /hrms mobile app as noor: home, Check In, leave request, attendance, expenses, salary slips + PDF | **pass, after 3 fixes** |
| Desk: sidebar shows only Employee Dashboard; Payroll Entry URL shows "Not permitted" | **pass** |
| Undo all 4 scripts → database matches the starting point exactly | **pass** |
| Re-apply → matches the first apply exactly; running again changes nothing | **pass** |

### Problems found and fixed during testing
1. **Check In button failed** for ESS-only users (role had read-only on Employee Checkin). Now Read + Create.
2. **Salary page in /hrms showed "No salary slips found"**: the app reads Payroll Period dates. Removing
   Payroll Period broke it; Select alone is not enough. Now Read on Payroll Period.
3. **"My shifts" in /hrms** needs Shift Assignment. Now Read (own only).
4. **Monday's script would have given noor the Employee role**, undoing the ESS-only setup. It now skips
   users who have Employee Self Service but not Employee.
5. **Monday's script would have restricted HR staff to their own record** (Employee User Permission
   for every employee with a login). It now skips System Manager / HR Manager / HR User and prints them.
6. **Employee Notice**: employees could create notices (Frappe defaults new permission rows to
   Write + Create). Now read-only for employees.
7. Sidebar and workspace scripts had no undo. Both now save an undo file.
8. (Your decision, 10 Dec) Monday's script no longer gives the Employee role Leave Allocation or
   Leave Policy Assignment. Leave balances still show in /hrms and on the leave form (checked as
   ahmed and noor), and leave requests still save and get approved.

### What each user can do now (verified)
- Create own: Leave Application, Attendance Request, Shift Request, Expense Claim, Employee Advance,
  Travel Request, Employee Grievance, Check In. Cannot file for someone else (blocked).
- See own only: Salary Slip (+ PDF), Attendance, Employee record, Shift Assignment. Someone else's
  salary slip by direct link → 403.
- Cannot: approve/submit own leave or expense claim, delete drafts, export, edit own Employee record,
  open Payroll Entry, Journal Entry, Account, Sales Invoice, Customer, Supplier, Role,
  Salary Structure (+ Assignment), Salary Withholding, Employee Separation, Leave Allocation,
  Leave Policy Assignment,
  run General Ledger or other employees' attendance.
- Approver (sara) sees the employee's leave/expense, approves and submits both.
- HR (huda) and Administrator: unchanged, see everyone, full menus.

## Run it on live

1. **Backup first** (from the frappe-bench folder):
   `bench --site <site> backup --with-files`
2. Copy `live_run.sh` into the frappe-bench folder and the 4 scripts anywhere on the server.
3. Run each script as a **dry run** first (they all start with `DRY_RUN = True`), read the output,
   then set `DRY_RUN = False` and run it again. Order matters:

| # | Script | Check in the dry run |
|---|---|---|
| 1 | `1_employee_permissions.py` | `SKIP` lines list every HR/staff user. If someone who must see all employees is **not** skipped, add their role to `STAFF_ROLES` at the top. `WARN` lines = HR staff who already only see themselves. |
| 2 | `2_tighten_ess_role.py` | `REMOVE` lines: is anything there your staff actually use (e.g. Timesheet, Training)? |
| 3 | `3_create_employee_dashboard.py` | `REPLACE` means live already has an "Employee Dashboard"; it is saved before being replaced. |
| 4 | `4_self_service_module_profile.py` | `SET user` lines = who will see only the Employee Dashboard. Anyone with another role is not touched. |

   Command: `./live_run.sh <site> /path/to/script.py`
4. Each real run prints an undo file path in `sites/<site>/private/permission_undo/`. Keep them.
5. Log in as one plain employee and one HR user and click through, like the table above.

## Undo on live (reverse order)
Set `DRY_RUN = False` and the `RESTORE_FILE` printed by that step, then run:
4. `4_self_service_module_profile.py`  3. `3_create_employee_dashboard.py` (use `"DELETE"` if there was
no previous workspace)  2. `2_tighten_ess_role.py`  1. `undo_1_employee_permissions.py` (picks the
newest file itself). Last resort: restore the backup from step 1.

## Watch out for
- **Employees with both roles.** Permissions add up. Monday's script gives the *Employee* role read
  access (own records only) to Contract, Job Offer, Onboarding, Promotion,
  Transfer, Full and Final Statement, Additional Salary, Incentive, Retention Bonus. ERPNext's own
  Employee role also includes Timesheet. Anyone with the Employee role still sees those (own records
  only). Tightening Employee Self Service does not change that.
- **Account names.** Employee Self Service keeps *Select* on Account (Expense Claim and Employee Advance
  break without it). Select lets a user list account **names** through the API, not balances or entries.
- **User list.** Any logged-in desk user can list other users' names/emails. Standard Frappe; not changed here.
- **Custom apps** (a custom HR app, KSA customization, Zatca, etc.) are not on the test site. They may add
  their own permissions, roles or workspaces. Check the dry-run output carefully on live.
- **Live setup the forms rely on**: company default payable / employee advance accounts, Expense Claim
  Type accounts, a holiday list, leave/expense/shift approvers on each employee, and a Payroll Period
  (the /hrms Salary page shows nothing without one).
- **New modules** installed later are not blocked automatically; re-run step 4 after installing an app.
- Re-running step 1 always prints a `DENY Salary Withholding` line. It's harmless.
