# Employee Self-Service Permissions: Change Log and Reversal Key

**Date:** 10 December 2026
**Systems:** staging (staging.example.com, a copy of live), then live
**Versions:** Frappe v15.102.1, ERPNext v15.101.0, HRMS v15.58.3
**How it was applied:** Desk > System Console (Python), one script per step. Each step was previewed first (`DRY_RUN = True`, Commit unticked), then run for real (`DRY_RUN = False`, Commit ticked).

## 1. Purpose

Employees who log in should see and act on **their own HR records only**: leave, attendance, check-in, shifts, expenses, advances, travel, payslips, their profile and grievances. They should land on a single **Employee Dashboard** with everything grouped in sections. They should also be able to open their leave balance without errors. HR staff and users with other work roles (purchasing, accounts, projects) must keep working as before.

## 2. Summary of changes

| Step | Script | What it changes |
|---|---|---|
| 1 | `1_employee_permissions.py` | Employee role permissions, plus an "own employee record only" User Permission for each employee login. HR staff are skipped. |
| 2 | `2_tighten_ess_role.py` | Cuts the Employee Self Service role down to self-service doctypes. **Run twice on staging**: the second run added `report` on Employee, which is needed for the leave balance report. |
| 3 | `3_create_employee_dashboard.py` | **Adds** sections to the existing Employee Dashboard and keeps everything already on it. Lets both employee roles open the Employee Leave Balance report. |
| 4 | `4_self_service_module_profile.py` | Self-service-only users see only the Employee Dashboard in the sidebar (Module Profile "Self Service Only"). |
| 5 | `5_default_company.py` | Gives each employee login a default Company (their own), so the leave balance report opens without an error. |
| 7 | `leave-workflow/7_leave_approval_workflow.py` | Leave approval workflow "Leave Approval" (FLOW B): Employee > Leave Approver on the Employee record > Pending HR Review (role Travel HR Reviewer) > Approved. Board Chair (role MD, board.chair@) approves for those who report to him; his own leave is outside the system. Switches off "Leave Application Workflow", relabels old leave states (nothing cancelled), adds 4 server scripts and Travel HR Reviewer permissions on Leave Application. Undo: `leave-workflow/7_undo_leave_approval_workflow.py`. |
| 8 | `advance-workflow/8_employee_advance_workflow.py` | Employee Advance workflow "Employee Advance Approval" with a new **Advance Type** field (Personal / Petty Cash). Personal: Employee > Direct Manager (Reports To; skipped when it is the CEO) > Pending HR Review (Travel HR Reviewer) > Pending CEO Approval > Approved. Petty Cash: Employee > Direct Manager (always, even the CEO) > Pending Finance Review (CFO role, or Accounts Manager of the same company) > Approved; at 100,000+ the CEO approves after Finance unless he already approved as manager. Finance is notified when any advance is approved. Switches off "Employee Advance Workflow", adds 3 custom fields, 4 server scripts, and Travel HR Reviewer / CFO / Accounts Manager permissions on Employee Advance. Staging also got add-ons 8a (badge), 8b (manager first), 8c (rename); live got them built into step 8. Undo: `advance-workflow/8_undo_employee_advance_workflow.py`. |

### Step 1: Employee role, own records only
- **Employee role can create and edit its own records in:** Leave Application, Attendance Request, Employee Checkin, Shift Request, Expense Claim, Travel Request, Employee Advance, Employee Grievance, Exit Interview.
- **Employee role can read its own records in:** Salary Slip, Attendance, Shift Assignment, Employee Promotion, Employee Transfer, Full and Final Statement, Additional Salary, Employee Incentive, Retention Bonus, Employee.
- **Employee role loses access to:** Employee Separation, Salary Withholding.
- **Own-record rule:** each employee login (except HR staff: System Manager, HR Manager, HR User) gets a User Permission tying it to its own Employee record. Every document that has an Employee field is then filtered to their own.
- **Home page:** employees with only employee roles get Employee Dashboard as their home page. Users with work roles keep their current home page.

### Step 2: Employee Self Service role
- Create and edit own: Leave Application, Compensatory Leave Request, Attendance Request, Shift Request, Expense Claim, Employee Advance, Travel Request, Employee Grievance.
- Read own: Salary Slip, Attendance, Shift Assignment, Employee (read, print, report). Report is needed for the leave balance report.
- Check-in: Employee Checkin (read and create), used by the Check In button in /hrms.
- Read: Leave Type, Holiday List, Expense Claim Type, Company, and Payroll Period (needed for the /hrms salary page).
- Attachments: File.
- Pick from dropdowns only (select): Shift Type, Purpose of Travel, Grievance Type, Identification Document Type, Currency, Department, Designation, Branch, Cost Center, Project, Mode of Payment, Employment Type, Employee Grade, Gender, Salutation, Country, DocType, Account.
- **Every other permission the role had was removed.**

### Step 3: Employee Dashboard (additive)
- Every existing card, link, shortcut, label and block is kept unchanged.
- Adds only what is missing, and never adds a second link to something already on the page.
- **Sections:** Leave & Attendance (leave balance, Leave Application, Compensatory Leave, Attendance Request, Attendance, Holiday List), Shifts & Check-in, Expenses & Travel, My Pay, My Profile & Requests.
- **Quick actions:** Leave Application, Attendance Request, Expense Claim, Employee Advance, Shift Request.
- **Report access:** adds the Employee and Employee Self Service roles to the **Employee Leave Balance** report. Rows are still filtered, so each employee sees only their own balance.
- **On staging:** kept the existing workspace with its 5 shortcuts, and added 5 cards and 3 quick actions.

### Step 4: Sidebar
- Creates module **Self Service** and a small doctype **Employee Notice** (HR posts notices, employees read them). Frappe only shows a module to users who can read a doctype in it.
- Moves the Employee Dashboard into the Self Service module.
- Creates Module Profile **Self Service Only**, which blocks every other module.
- Assigns that profile, and the Employee Dashboard home page, to users whose only roles are Employee or Employee Self Service.

### Step 5: Default company
- For each active employee login without a default Company, sets the default to their Employee record's company.
- It only pre-fills forms and does not restrict anything.
- It fixes `get_leave_period() missing 1 required positional argument: 'company'` on the leave balance report.

## 3. Decisions and why

| Decision | Why |
|---|---|
| HR staff (System Manager, HR Manager, HR User) are skipped by the own-records rule | They need to see all employees. |
| Approvers (Leave or Expense Approver) are **not** skipped | They still see their team's requests, because those documents are assigned or shared with them as approver. Their own records stay private. |
| Contract, Job Offer and Employee Onboarding were **removed** from the Employee read list | Contract and Job Offer have no Employee field, so the own-records rule cannot filter them. Every employee would have seen all contracts and job offers, salaries included. Onboarding can have an empty Employee field. |
| Home page only changed for plain employees | Purchasing, accounts and project users keep their normal start page. |
| Existing Employee Dashboard **kept**, step 3 only adds | The team's own links and labels (Leave request, Attandance Request, the leave balance link) stay. |
| Leave Allocation and Leave Policy Assignment not given to employees | The balance still shows (HRMS reads it on the server), and employees don't need the allocation records. |
| Default company is a default, not a User Permission | A Company User Permission would restrict multi-company users. A default only pre-fills. |
| Every script previews first and refuses a real run if Commit is unticked | This avoids half-applied changes. Step 4 creates its doctype last, because creating a table saves to the database straight away. |

## 4. Known caveats

- **Account names visible through the API.** Employee Self Service has *select* on Account, which Expense Claim and Employee Advance need to auto-fill accounts. A technical user could list account **names** through the API, but cannot see balances or entries.
- **Helpdesk is hidden from the sidebar** for self-service-only users, because Module Profile "Self Service Only" blocks every other module. If they need Helpdesk, untick it in that Module Profile, then re-save each affected user.
- **hr.user1@example.com** (HR User) already had an Employee User Permission before these changes, so he sees only his own employee record. This wasn't changed by the scripts. If he should see everyone, go to `/app/user-permission`, filter User = hr.user1@, and delete the row where Allow = Employee.
- **New employees** added later won't get the User Permission, home page, sidebar profile or default company automatically. Re-run steps 1, 4 and 5. They only change what is missing, and each run saves a new undo file.
- **HRMS updates** may reset the roles on the standard "Employee Leave Balance" report. If employees lose access after an update, re-run step 3.
- Leave balance dates need an active **Leave Period** for the company covering today. Step 5's preview warns if one is missing.

## 5. Undo files (the reversal key)

Each real run saved a **private File** at `/app/file`, with a name starting `permission_undo_`. **Do not delete these files.** Every console run is also recorded at `/app/console-log`.

### Staging (staging.example.com)

| Step | Undo file |
|---|---|
| 1 | permission_undo_step1_YYYYMMDD_HHMMSS.json |
| 2 (1st run) | permission_undo_step2_YYYYMMDD_HHMMSS.json |
| 2 (2nd run: report on Employee) | permission_undo_step2_YYYYMMDD_HHMMSS.json |
| 3 | permission_undo_step3_YYYYMMDD_HHMMSS.json |
| 4 | permission_undo_step4_YYYYMMDD_HHMMSS.json |
| 5 | permission_undo_step5_YYYYMMDD_HHMMSS.json |
| 7 (leave workflow, 2026-12-11) | permission_undo_step7_YYYYMMDD_HHMMSS.json |
| 8 (employee advance workflow, 2026-12-11) | permission_undo_step8_*.json (name not recorded); add-ons 8a (no undo file, rerun with SHOW = False), 8b, 8c (UNDO = True) |
| 10 (Contract form: hide fields on customer contracts, 2026-12-12) | permission_undo_step10_YYYYMMDD_HHMMSS.json (undo script: crm-marketing/10_undo_contract_form.py) |
| 10b (Marketing User role, Our Company field, restriction, 2026-12-12) | (name not reported yet) |
| 10d (Marketing Full Access for the marketing lead, 2026-12-12) | no file: undo by re-running 10d with UNDO = True |

### Live (fill in after each real run)

| Step | Undo file | Run by | Date / time |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 2 (if run twice) | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |
| 7 (leave workflow) | permission_undo_step7_YYYYMMDD_HHMMSS.json | admin | 2026-12-11 23:02 |
| 8 (employee advance workflow) | permission_undo_step8_YYYYMMDD_HHMMSS.json | admin | 2026-12-12 01:27 |
| 10 (Contract form, customer contracts) | permission_undo_step10_YYYYMMDD_HHMMSS.json | admin | 2026-12-12 |
| 10b (Marketing User role + Full Access, Our Company field, restriction) | permission_undo_step10b_YYYYMMDD_HHMMSS.json | admin | 2026-12-12 |
| 10f (re-saved the 2 Marketing restriction scripts so they take effect; no change, no undo) | none | admin | 2026-12-12 |
| 10h (Customer Group select+read for Sales User, Sales Manager, Marketing User; live had only an Integration User row) | permission_undo_step10h_YYYYMMDD_HHMMSS.json (undo: crm-marketing/10h_customer_group_access.py with UNDO = True) | admin | 2026-12-16 11:03 |

Backup taken before step 1 (file name and time): ______________________

## 6. How to undo

Undo in **reverse order: 5, 4, 3, 2, 1**. You can stop at any step.

1. Open System Console, set Type to Python, and paste `undo.py` (section 8).
2. Set `STEP = 5`, then 4, and so on. Leave `UNDO_FILE = ""` to use the newest undo file for that step, or paste a file name from the table above.
3. Preview with `DRY_RUN = True` and Commit unticked, then run with `DRY_RUN = False` and Commit ticked.
4. A used undo file is renamed to `….done.json`, so it can't be applied twice.
5. **Step 2 was run twice**, so undo step 2 **twice**. The first undo uses the newest file (the 2nd run) and the second undo uses the older one.

**Last resort:** restore the backup taken before step 1.

## 7. Post-run checklist

- [ ] Backup taken and downloaded before step 1
- [ ] Each step previewed, then run with Commit ticked; undo file names written in the table above
- [ ] Plain employee (e.g. office.manager@): sidebar shows only Employee Dashboard; can create a Leave Application and an Expense Claim; leave balance opens with company and dates filled; sees only own records
- [ ] Employee Self Service-only user: same as above, plus /hrms Check In, salary page and "My shifts" work
- [ ] Approver (e.g. board.chair@): normal menu; still sees and approves the team's requests
- [ ] Accountant (e.g. accountant3@) and procurement (e.g. purchasing@): usual screens and home page unchanged
- [ ] HR user (e.g. hr.user2@): still sees all employees
- [ ] Employees cannot open Contract, Job Offer, Employee Separation or Salary Withholding

## 8. Final code (as run on staging)

Paste each script whole into System Console. Every script starts with `DRY_RUN = True` for the preview.

### Step 1
```python
# STEP 1 of 4 - Employee role permissions + "own records only" User Permissions.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
ROLE = "Employee"
WORKSPACE = "Employee Dashboard"
# Staff who must keep seeing everyone: no self-only User Permission, no default workspace change.
# Add your own HR / finance roles here if the preview does not list all HR staff under SKIP.
STAFF_ROLES = ["System Manager", "HR Manager", "HR User"]
# Only users whose roles are all in this list get the Employee Dashboard as their home page.
# Anyone with a work role (purchasing, projects, accounts...) keeps their current home page.
SELF_ONLY_ROLES = ["Employee", "Employee Self Service", "All", "Guest", "Desk User"]

CREATE_DOCTYPES = ["Leave Application", "Attendance Request", "Employee Checkin", "Shift Request",
                   "Expense Claim", "Travel Request", "Employee Advance", "Employee Grievance", "Exit Interview"]
READ_DOCTYPES = ["Salary Slip", "Attendance", "Shift Assignment", "Employee Promotion", "Employee Transfer", "Full and Final Statement", "Additional Salary",
                 "Employee Incentive", "Retention Bonus", "Employee"]
DENY_DOCTYPES = ["Employee Separation", "Salary Withholding"]
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
ALL_FLAGS = ["select", "read", "write", "create", "delete", "submit", "cancel", "amend", "report",
             "export", "import", "share", "print", "email"]

def roles_of(user):
    return frappe.get_all("Has Role", {"parent": user, "parenttype": "User"}, pluck="role")

def make_custom(dt):
    # Frappe ignores standard permissions once a doctype has any Custom DocPerm row,
    # so copy the standard rows first (same as Role Permissions Manager does).
    if frappe.db.exists("Custom DocPerm", {"parent": dt}):
        return
    for row in frappe.get_all("DocPerm", {"parent": dt}, PERM_FIELDS):
        d = {"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions"}
        d.update(row)
        frappe.get_doc(d).insert(ignore_permissions=True)

undo = {"step": 1, "custom_docperm": {}, "user_permissions": [], "roles_added": [], "default_workspace": {}}
for dt in CREATE_DOCTYPES + READ_DOCTYPES + DENY_DOCTYPES:
    undo["custom_docperm"][dt] = frappe.get_all("Custom DocPerm", {"parent": dt}, PERM_FIELDS)

def set_role_perm(dt, create):
    flags = {k: 0 for k in ALL_FLAGS}
    flags.update({"read": 1, "select": 1, "print": 1, "email": 1, "report": 1})
    if create:
        flags.update({"write": 1, "create": 1, "submit": 1 if frappe.get_meta(dt).is_submittable else 0})
    name = frappe.db.get_value("Custom DocPerm", {"parent": dt, "role": ROLE, "permlevel": 0, "if_owner": 0})
    print(("KEEP" if name else "ADD ") + f" {dt:32} {'create' if create else 'read-only'}")
    if DRY_RUN:
        return
    make_custom(dt)
    name = frappe.db.get_value("Custom DocPerm", {"parent": dt, "role": ROLE, "permlevel": 0, "if_owner": 0})
    if name:
        doc = frappe.get_doc("Custom DocPerm", name)
        doc.update(flags)
        doc.save(ignore_permissions=True)
    else:
        d = {"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions",
             "role": ROLE, "permlevel": 0, "if_owner": 0}
        d.update(flags)
        frappe.get_doc(d).insert(ignore_permissions=True)

def deny(dt):
    rows = frappe.get_all("Custom DocPerm", {"parent": dt, "role": ROLE}, pluck="name")
    std = frappe.get_all("DocPerm", {"parent": dt, "role": ROLE}, pluck="name")
    if not rows and not std:
        print(f"OK   {dt:32} no {ROLE} access")
        return
    print(f"DENY {dt:32} remove {ROLE} access")
    if DRY_RUN:
        return
    make_custom(dt)
    for r in frappe.get_all("Custom DocPerm", {"parent": dt, "role": ROLE}, pluck="name"):
        frappe.delete_doc("Custom DocPerm", r, ignore_permissions=True)

for dt in CREATE_DOCTYPES:
    if frappe.db.exists("DocType", dt):
        set_role_perm(dt, True)
for dt in READ_DOCTYPES:
    if frappe.db.exists("DocType", dt):
        set_role_perm(dt, False)
for dt in DENY_DOCTYPES:
    if frappe.db.exists("DocType", dt):
        deny(dt)

employees = frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, ["name", "employee_name", "user_id"])
staff = []
for e in employees:
    hit = [r for r in roles_of(e.user_id) if r in STAFF_ROLES]
    if hit:
        staff.append(e.user_id)
        print(f"SKIP {e.user_id:40} ({', '.join(hit)}): keeps seeing everyone")
        if frappe.db.exists("User Permission", {"user": e.user_id, "allow": "Employee"}):
            print(f"WARN {e.user_id:40} already has an Employee User Permission, so only sees own records")

added = 0
for e in employees:
    if e.user_id in staff or frappe.db.exists("User Permission", {"user": e.user_id, "allow": "Employee", "for_value": e.name}):
        continue
    added += 1
    print(f"ADD  user-perm {e.user_id:40} -> {e.name} ({e.employee_name})")
    if not DRY_RUN:
        up = frappe.get_doc({"doctype": "User Permission", "user": e.user_id, "allow": "Employee", "for_value": e.name,
                             "apply_to_all_doctypes": 1, "is_default": 1}).insert(ignore_permissions=True)
        undo["user_permissions"].append(up.name)

for e in employees:
    user = frappe.get_doc("User", e.user_id)
    r = roles_of(e.user_id)
    changed = []
    if ROLE not in r and "Employee Self Service" in r:
        print(f"SKIP {e.user_id:40} is Employee Self Service only: no {ROLE} role added")
    elif ROLE not in r:
        changed.append("add Employee role")
        if not DRY_RUN:
            user.append("roles", {"role": ROLE})
            undo["roles_added"].append(e.user_id)
    work_roles = [x for x in r if x not in SELF_ONLY_ROLES and x != ROLE]
    if e.user_id not in staff and work_roles and user.default_workspace != WORKSPACE:
        print(f"KEEP {e.user_id:40} home page (has work roles: {', '.join(work_roles[:3])}{'...' if len(work_roles) > 3 else ''})")
    if e.user_id not in staff and not work_roles and frappe.db.exists("Workspace", WORKSPACE) and user.default_workspace != WORKSPACE:
        changed.append("default workspace")
        if not DRY_RUN:
            undo["default_workspace"][e.user_id] = user.default_workspace
            user.default_workspace = WORKSPACE
    if changed:
        print(f"SET  {e.user_id:40} {', '.join(changed)}")
        if not DRY_RUN:
            user.save(ignore_permissions=True)

print(f"Employees with a login: {len(employees)}, staff skipped: {len(staff)}, user permissions to add: {added}")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step1_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("If Commit was not ticked, nothing was saved.")
```

### Step 2
```python
# STEP 2 of 4 - "Employee Self Service" role: self-service only.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
ROLE = "Employee Self Service"

R  = {"read": 1, "print": 1}                                         # read own
RW = {"read": 1, "write": 1, "create": 1, "print": 1, "email": 1}    # create / edit own drafts
S  = {"select": 1}                                                    # pick in a dropdown only
TARGET = {
    "Leave Application": RW, "Compensatory Leave Request": RW, "Attendance Request": RW,
    "Shift Request": RW, "Expense Claim": RW, "Employee Advance": RW, "Travel Request": RW,
    "Employee Grievance": RW,
    "Salary Slip": R, "Attendance": R, "Shift Assignment": R,
    "Employee": {"read": 1, "print": 1, "report": 1},                # report: leave balance (رصيد الاجازات)
    "Employee Checkin": {"read": 1, "create": 1, "print": 1},        # Check In button in /hrms
    "Leave Type": R, "Holiday List": R, "Expense Claim Type": R, "Company": R,
    "Payroll Period": R,                                              # /hrms Salary page
    "File": {"read": 1, "write": 1, "create": 1},                    # attachments
    "Shift Type": S, "Purpose of Travel": S, "Grievance Type": S, "Identification Document Type": S,
    "Currency": S, "Department": S, "Designation": S, "Branch": S, "Cost Center": S, "Project": S,
    "Mode of Payment": S, "Employment Type": S, "Employee Grade": S, "Gender": S, "Salutation": S,
    "Country": S, "DocType": S,
    "Account": S,   # Expense Claim / Employee Advance auto-fill accounts and fail without it
}
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
ALL_FLAGS = PERM_FIELDS[3:]

def make_custom(dt):
    if frappe.db.exists("Custom DocPerm", {"parent": dt}):
        return
    for row in frappe.get_all("DocPerm", {"parent": dt}, PERM_FIELDS):
        d = {"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions"}
        d.update(row)
        frappe.get_doc(d).insert(ignore_permissions=True)

def flags_of(row):
    return {k: 1 for k in ALL_FLAGS if row.get(k)}

current = frappe.get_all("Custom DocPerm", {"role": ROLE}, ["parent"] + PERM_FIELDS)
std = frappe.get_all("DocPerm", {"role": ROLE}, ["parent"] + PERM_FIELDS)
old = {}
for r in std + current:
    old[r.parent] = flags_of(r)
# rows of every doctype this step touches, for undo
touched = sorted(set(old) | set(TARGET))
undo = {"step": 2, "custom_docperm": {}}
for dt in touched:
    undo["custom_docperm"][dt] = frappe.get_all("Custom DocPerm", {"parent": dt}, PERM_FIELDS)

missing = [dt for dt in TARGET if not frappe.db.exists("DocType", dt)]
for dt in touched:
    if dt in missing:
        continue
    want = TARGET.get(dt)
    if not want:
        print(f"REMOVE {dt:34} (was {', '.join(old[dt])})")
    elif old.get(dt) != want:
        print(f"SET    {dt:34} {', '.join(want):34} (was {', '.join(old.get(dt, {})) or 'nothing'})")
    if DRY_RUN:
        continue
    make_custom(dt)
    for name in frappe.get_all("Custom DocPerm", {"parent": dt, "role": ROLE}, pluck="name"):
        frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True)
    if want:
        d = {"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions",
             "role": ROLE, "permlevel": 0, "if_owner": 0}
        d.update({k: 0 for k in ALL_FLAGS})
        d.update(want)
        frappe.get_doc(d).insert(ignore_permissions=True)
if missing:
    print("Not installed, skipped:", ", ".join(missing))

if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step2_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("If Commit was not ticked, nothing was saved.")
```

### Step 3
```python
# STEP 3 of 4 - "Employee Dashboard": ADD the self-service sections to the existing workspace.
# Everything already on the page (links, shortcuts, labels, blocks) is kept exactly as it is.
# Only missing items are added; a doctype or report already linked anywhere on the page is not added again.
# Paste into: Desk > System Console (type Python). Run as Administrator.
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
NAME = "Employee Dashboard"
LB_REPORT = "Employee Leave Balance"     # leave balance
LB_LABEL = "Leave Balance"
# Section -> items. ("Report", name, label) for reports, plain names for doctypes.
SECTIONS = {
    "Leave & Attendance": [("Report", LB_REPORT, LB_LABEL), "Leave Application", "Compensatory Leave Request",
                           "Attendance Request", "Attendance", "Holiday List"],
    "Shifts & Check-in": ["Shift Request", "Employee Checkin"],
    "Expenses & Travel": ["Expense Claim", "Employee Advance", "Travel Request"],
    "My Pay": ["Salary Slip"],
    "My Profile & Requests": ["Employee", "Employee Grievance"],
}
QUICK = ["Leave Application", "Attendance Request", "Expense Claim", "Employee Advance", "Shift Request"]
ROLES = ["Employee", "Employee Self Service"]
LINK_FIELDS = ["type", "label", "link_type", "link_to", "is_query_report", "link_count", "onboard", "only_for",
               "dependencies", "hidden", "icon", "description", "report_ref_doctype"]
SC_FIELDS = ["type", "link_to", "url", "doc_view", "kanban_board", "label", "icon", "restrict_to_domain",
             "report_ref_doctype", "stats_filter", "color", "format"]

def item_key(it):
    return ("Report", it[1]) if isinstance(it, tuple) else ("DocType", it)

def installed(it):
    k = item_key(it)
    return frappe.db.exists(k[0], k[1])

exists = frappe.db.exists("Workspace", NAME)
if exists:
    ws = frappe.get_doc("Workspace", NAME)
    links = [{k: l.get(k) for k in LINK_FIELDS} for l in ws.links]
    shortcuts = [{k: s.get(k) for k in SC_FIELDS} for s in ws.shortcuts]
    content = json.loads(ws.content or "[]")
    ws_roles = [r.role for r in ws.roles]
    print(f"KEEP workspace {NAME}: {len([l for l in links if l['type'] == 'Card Break'])} cards, "
          f"{len([l for l in links if l['type'] == 'Link'])} links, {len(shortcuts)} shortcuts (all kept as they are)")
else:
    links = []
    shortcuts = []
    ws_roles = []
    content = [{"id": "hq", "type": "header", "data": {"text": '<span class="h4"><b>Quick Actions</b></span>', "col": 12}},
               {"id": "hs", "type": "header", "data": {"text": '<span class="h4"><b>My HR</b></span>', "col": 12}}]
    print(f"ADD  workspace {NAME} (did not exist)")

# what the page already points to (links and shortcuts)
have = set()
for l in links:
    if l["type"] == "Link":
        have.add((l["link_type"], l["link_to"]))
for s in shortcuts:
    have.add((s["type"], s["link_to"]))
for l in links:
    if l["type"] == "Link" and (l["link_type"], l["link_to"]) in [("Report", LB_REPORT)]:
        print(f"KEEP {l['label']} -> report {l['link_to']}")
for l in links:
    if l["type"] == "Link" and l["link_type"] == "Report" and l["link_to"] != LB_REPORT:
        print(f"NOTE {l['label']} -> report {l['link_to']} (kept; this script only opens {LB_REPORT} to employees)")

def card_ranges():
    # [(label, start index of Card Break, index after its last link)]
    out = []
    for i, l in enumerate(links):
        if l["type"] == "Card Break":
            out.append([l["label"], i, i + 1])
        elif out:
            out[-1][2] = i + 1
    return out

new_blocks = []
n_added = 0
for section, items in SECTIONS.items():
    todo = [it for it in items if installed(it) and item_key(it) not in have]
    if not todo:
        continue
    # put missing items into the existing card that already holds one of this section's items
    target = None
    for label, start, end in card_ranges():
        keys = {(l["link_type"], l["link_to"]) for l in links[start + 1:end]}
        if keys & {item_key(it) for it in items}:
            target = (label, start, end)
            break
    if not target:
        for label, start, end in card_ranges():
            if label == section:
                target = (label, start, end)
                break
    rows = []
    for it in todo:
        k = item_key(it)
        t = k[0]
        n = k[1]
        rows.append({"type": "Link", "link_type": t, "link_to": n, "label": it[2] if isinstance(it, tuple) else n,
                     "is_query_report": 1 if t == "Report" else 0, "onboard": 0, "link_count": 0})
        have.add((t, n))
        n_added += 1
    if target:
        label = target[0]
        start = target[1]
        end = target[2]
        for r in rows:
            print(f"ADD  {r['label']:30} into existing card \"{label}\"")
        links[end:end] = rows
        links[start]["link_count"] = (links[start].get("link_count") or 0) + len(rows)
    else:
        print(f"ADD  card \"{section}\": " + ", ".join(r["label"] for r in rows))
        links.append({"type": "Card Break", "label": section, "link_count": len(rows), "link_type": "DocType"})
        links.extend(rows)
        new_blocks.append({"id": "nc" + str(len(new_blocks)), "type": "card", "data": {"card_name": section, "col": 4}})

new_sc = []
for d in QUICK:
    if frappe.db.exists("DocType", d) and not [s for s in shortcuts if s["type"] == "DocType" and s["link_to"] == d]:
        print(f"ADD  quick action {d}")
        shortcuts.append({"type": "DocType", "link_to": d, "label": d, "doc_view": "List", "color": "Blue"})
        new_sc.append({"id": "ns" + str(len(new_sc)), "type": "shortcut", "data": {"shortcut_name": d, "col": 3}})
if not new_sc and not n_added:
    print("Nothing to add: every item is already on the page.")

# new shortcut blocks go right after the last existing shortcut block (or after the first header)
pos = 0
for i, b in enumerate(content):
    if b.get("type") == "shortcut" or (pos == 0 and b.get("type") == "header"):
        pos = i + 1
content[pos:pos] = new_sc
content.extend(new_blocks)

add_roles = [r for r in ROLES if ws_roles and r not in ws_roles]
for r in add_roles:
    print(f"ADD  role {r} can see the workspace")
lb_roles = frappe.get_all("Has Role", {"parent": LB_REPORT, "parenttype": "Report"}, pluck="role") if frappe.db.exists("Report", LB_REPORT) else []
lb_add = [r for r in ROLES if frappe.db.exists("Report", LB_REPORT) and r not in lb_roles]
for r in lb_add:
    print(f"ADD  role {r} on report {LB_REPORT} (each employee sees only own balance)")

if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    undo = {"step": 3, "old_workspace": None, "report_roles_added": []}
    for r in lb_add:
        hr = frappe.get_doc({"doctype": "Has Role", "parent": LB_REPORT, "parenttype": "Report", "parentfield": "roles",
                             "role": r, "idx": len(lb_roles) + 1})
        hr.set_new_name()
        hr.owner = hr.modified_by = frappe.session.user
        hr.creation = hr.modified = frappe.utils.now()
        hr.db_insert()
        lb_roles.append(r)
        undo["report_roles_added"].append(hr.name)
    if exists:
        undo["old_workspace"] = ws.as_dict()
        ws.content = json.dumps(content, ensure_ascii=False)
        ws.set("links", links)
        ws.set("shortcuts", shortcuts)
        for r in add_roles:
            ws.append("roles", {"role": r})
        ws.save(ignore_permissions=True)
    else:
        module = "Self Service" if frappe.db.exists("Module Def", "Self Service") else "HR"
        frappe.get_doc({"doctype": "Workspace", "name": NAME, "label": NAME, "title": NAME, "module": module,
                        "public": 1, "icon": "users", "sequence_id": 0.5, "content": json.dumps(content, ensure_ascii=False),
                        "roles": [{"role": r} for r in ROLES], "shortcuts": shortcuts, "links": links}).insert(ignore_permissions=True)
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step3_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("If Commit was not ticked, nothing was saved.")
```

### Step 4
```python
# STEP 4 of 4 - self-service users see ONLY the Employee Dashboard in the sidebar.
# Creates module "Self Service", a small "Employee Notice" doctype (HR posts, employees read; Frappe only
# shows a module to users who can read a doctype in it), Module Profile "Self Service Only" that blocks
# every other module, and assigns it to users whose only roles are Employee / Employee Self Service.
# Run step 3 first. Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# (The preview does not create the doctype: creating a table cannot be rolled back.)
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
MODULE = "Self Service"
PROFILE = "Self Service Only"
WS = "Employee Dashboard"
NOTICE = "Employee Notice"
SELF_ROLES = ["Employee", "Employee Self Service", "All", "Guest", "Desk User"]

if not frappe.db.exists("Workspace", WS):
    frappe.throw(f"Workspace {WS} not found. Run step 3 first.")

undo = {"step": 4, "module_created": False, "notice_created": False, "profile_created": False,
        "workspace_old_module": None, "users": {}}
old_module = frappe.db.get_value("Workspace", WS, "module")
if old_module != MODULE:
    print(f"SET  workspace {WS} module {old_module} -> {MODULE}")
    undo["workspace_old_module"] = old_module
    if not DRY_RUN:
        frappe.db.set_value("Workspace", WS, "module", MODULE)

others = [m for m in frappe.get_all("Module Def", pluck="name") if m != MODULE]  # Self Service is never blocked
undo["profile_created"] = not frappe.db.exists("Module Profile", PROFILE)
print(f"SET  module profile {PROFILE}: blocks {len(others)} modules")
if not DRY_RUN:
    # Written directly instead of .save(): saving a Module Profile queues a background job and locks the
    # record, and a run without "Commit" leaves that lock behind. The users are updated below instead.
    if not undo["profile_created"]:
        undo["profile_old_blocks"] = frappe.get_all("Block Module", {"parent": PROFILE, "parenttype": "Module Profile"}, pluck="module")
        for bm in frappe.get_all("Block Module", {"parent": PROFILE, "parenttype": "Module Profile"}, pluck="name"):
            frappe.delete_doc("Block Module", bm, ignore_permissions=True, force=True)
    mp = frappe.new_doc("Module Profile") if undo["profile_created"] else frappe.get_doc("Module Profile", PROFILE)
    mp.module_profile_name = PROFILE
    mp.name = PROFILE
    mp.owner = frappe.session.user
    mp.modified_by = frappe.session.user
    mp.creation = mp.modified = frappe.utils.now()
    mp.set("block_modules", [])
    for m in others:
        mp.append("block_modules", {"module": m})
    if undo["profile_created"]:
        mp.db_insert()
    for i, d in enumerate(mp.block_modules):
        d.idx = i + 1
        d.set_new_name()
        d.owner = d.modified_by = frappe.session.user
        d.creation = d.modified = mp.creation
        d.db_insert()

for u in frappe.get_all("User", {"enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest"]]}, pluck="name"):
    roles = frappe.get_all("Has Role", {"parent": u, "parenttype": "User"}, pluck="role")
    if not roles or [r for r in roles if r not in SELF_ROLES]:
        continue
    if "Employee" not in roles and "Employee Self Service" not in roles:
        continue
    cur = frappe.db.get_value("User", u, ["module_profile", "default_workspace"], as_dict=True)
    if cur.module_profile == PROFILE and cur.default_workspace == WS:
        continue
    print(f"SET  user {u:40} sidebar = Employee Dashboard only")
    undo["users"][u] = cur
    if not DRY_RUN:
        user = frappe.get_doc("User", u)
        user.module_profile = PROFILE
        user.default_workspace = WS
        user.save(ignore_permissions=True)

# Created last on purpose: creating a table commits the database, so everything else must already be done.
if not frappe.db.exists("Module Def", MODULE):
    print(f"ADD  module {MODULE}")
    undo["module_created"] = True
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Module Def", "module_name": MODULE, "custom": 1, "app_name": "hrms"}).insert(ignore_permissions=True)
if not frappe.db.exists("DocType", NOTICE):
    print(f"ADD  doctype {NOTICE}")
    undo["notice_created"] = True
    if not DRY_RUN:
        perms = [{"role": r, "read": 1, "write": 1, "create": 1, "delete": 1} for r in ["System Manager", "HR Manager"]]
        perms += [{"role": r, "read": 1, "write": 0, "create": 0, "delete": 0} for r in ["Employee", "Employee Self Service"]]
        frappe.get_doc({"doctype": "DocType", "name": NOTICE, "module": MODULE, "custom": 1, "autoname": "hash",
            "title_field": "title",
            "fields": [{"fieldname": "title", "label": "Title", "fieldtype": "Data", "reqd": 1, "in_list_view": 1},
                       {"fieldname": "message", "label": "Message", "fieldtype": "Text Editor"}],
            "permissions": perms}).insert(ignore_permissions=True)

if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step4_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("If Commit was not ticked, nothing was saved.")
```

### Step 5
```python
# STEP 5 - Give every employee login a default Company (their own Employee.company).
# Fixes "get_leave_period() missing 1 required positional argument: 'company'" when an employee opens
# رصيد الاجازات (Employee Leave Balance): the report fills Company and the dates from this default.
# It is only a default (pre-filled value). It does NOT limit which companies anyone can see.
# Users who already have a default Company are left alone.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

undo = {"step": 5, "defaults_added": {}}
added = 0
kept = 0
for e in frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"], "company": ["is", "set"]},
                        ["name", "user_id", "company"], order_by="user_id"):
    if not frappe.db.exists("User", e.user_id):
        continue
    has_default = frappe.db.exists("DefaultValue", {"parent": e.user_id, "defkey": ["in", ["company", "Company"]]}) \
        or frappe.db.exists("User Permission", {"user": e.user_id, "allow": "Company", "is_default": 1})
    if has_default:
        kept += 1
        continue
    added += 1
    print(f"SET  {e.user_id:42} default company -> {e.company}")
    if not DRY_RUN:
        d = frappe.get_doc({"doctype": "DefaultValue", "parent": e.user_id, "parenttype": "__default",
                            "parentfield": "system_defaults", "defkey": "company", "defvalue": e.company})
        d.set_new_name()
        d.db_insert()
        undo["defaults_added"][e.user_id] = d.name
        frappe.get_doc("User", e.user_id).save(ignore_permissions=True)   # refreshes the user's cached defaults

# The report also needs a Leave Period covering today for the company, to fill From/To dates.
for c in sorted(set(frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, pluck="company"))):
    if not c:
        continue
    t = frappe.utils.today()
    if not frappe.db.exists("Leave Period", {"company": c, "is_active": 1, "from_date": ["<=", t], "to_date": [">=", t]}):
        print(f"WARN company {c}: no active Leave Period covering today. Create one (HR > Leave Period) or the report dates stay empty.")

print(f"Users to set: {added}, already had a default company: {kept}")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step5_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Employees who are logged in: refresh the page (or log out and in) to pick up the default.")
```

### Undo
```python
# UNDO one step (run in reverse order: 5, 4, 3, 2, 1).
# Uses the newest "permission_undo_step<N>_....json" file that the real run saved (File list, private).
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
STEP = 4            # which step to undo: 5, 4, 3, 2 or 1
UNDO_FILE = ""      # leave empty for the newest one, or paste a File name like permission_undo_step2_20261210_101500.json

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
if not UNDO_FILE:
    names = frappe.get_all("File", [["file_name", "like", f"permission_undo_step{STEP}_%.json"], ["file_name", "not like", "%.done.json"]], pluck="file_name", order_by="creation desc", limit=1)
    if not names:
        frappe.throw(f"No undo file found for step {STEP}")
    UNDO_FILE = names[0]
fdoc = frappe.get_doc("File", {"file_name": UNDO_FILE})
undo = json.loads(fdoc.get_content())
print(f"Undo step {undo['step']} from {UNDO_FILE}")

def restore_perms(saved):
    for dt, rows in saved.items():
        now = frappe.get_all("Custom DocPerm", {"parent": dt}, pluck="name")
        if not now and not rows:
            continue
        print(f"PERM {dt:34} {len(now)} row(s) now -> {len(rows)} before" + ("  (back to standard)" if not rows else ""))
        if DRY_RUN:
            continue
        for n in now:
            frappe.delete_doc("Custom DocPerm", n, ignore_permissions=True)
        for r in rows:
            d = {"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions"}
            d.update({k: r.get(k) for k in PERM_FIELDS})
            frappe.get_doc(d).insert(ignore_permissions=True)

if undo["step"] in (1, 2):
    restore_perms(undo["custom_docperm"])
if undo["step"] == 1:
    for name in undo["user_permissions"]:
        if frappe.db.exists("User Permission", name):
            print(f"DEL  user permission {name}")
            if not DRY_RUN:
                frappe.delete_doc("User Permission", name, ignore_permissions=True)
    users = set(undo["roles_added"]) | set(undo["default_workspace"])
    for u in users:
        user = frappe.get_doc("User", u)
        if u in undo["roles_added"]:
            print(f"USER {u:40} remove Employee role")
            if not DRY_RUN:
                user.set("roles", [r for r in user.roles if r.role != "Employee"])
        if u in undo["default_workspace"]:
            print(f"USER {u:40} default workspace -> {undo['default_workspace'][u] or '(none)'}")
            if not DRY_RUN:
                user.default_workspace = undo["default_workspace"][u]
        if not DRY_RUN:
            user.save(ignore_permissions=True)
if undo["step"] == 3:
    print("WORKSPACE Employee Dashboard -> " + ("previous version" if undo["old_workspace"] else "deleted (did not exist before)"))
    for n in undo.get("report_roles_added", []):
        print(f"DEL  role on report Employee Leave Balance ({frappe.db.get_value('Has Role', n, 'role')})")
        if not DRY_RUN:
            frappe.delete_doc("Has Role", n, ignore_permissions=True, force=True)
    if not DRY_RUN:
        if frappe.db.exists("Workspace", "Employee Dashboard"):
            frappe.delete_doc("Workspace", "Employee Dashboard", ignore_permissions=True, force=True)
        if undo["old_workspace"]:
            frappe.get_doc(undo["old_workspace"]).insert(ignore_permissions=True)
if undo["step"] == 5:
    for u, n in undo["defaults_added"].items():
        if frappe.db.exists("DefaultValue", n):
            print(f"DEL  default company of {u}")
            if not DRY_RUN:
                frappe.delete_doc("DefaultValue", n, ignore_permissions=True, force=True)
                frappe.get_doc("User", u).save(ignore_permissions=True)
if undo["step"] == 4:
    for u, old in undo["users"].items():
        print(f"USER {u:40} sidebar back to normal")
        if not DRY_RUN:
            user = frappe.get_doc("User", u)
            user.module_profile = old["module_profile"]
            user.default_workspace = old["default_workspace"]
            if not old["module_profile"]:
                user.set("block_modules", [])
            user.save(ignore_permissions=True)
    if undo["workspace_old_module"]:
        print(f"WORKSPACE module -> {undo['workspace_old_module']}")
        if not DRY_RUN:
            frappe.db.set_value("Workspace", "Employee Dashboard", "module", undo["workspace_old_module"])
    if undo.get("profile_old_blocks") is not None:
        print("PROFILE Self Service Only -> previous blocked modules")
        if not DRY_RUN:
            for bm in frappe.get_all("Block Module", {"parent": "Self Service Only", "parenttype": "Module Profile"}, pluck="name"):
                frappe.delete_doc("Block Module", bm, ignore_permissions=True, force=True)
            mp = frappe.get_doc("Module Profile", "Self Service Only")
            for i, m in enumerate(undo["profile_old_blocks"]):
                d = mp.append("block_modules", {"module": m, "idx": i + 1})
                d.set_new_name()
                d.owner = d.modified_by = frappe.session.user
                d.creation = d.modified = frappe.utils.now()
                d.db_insert()
    for flag, dt, name in [("profile_created", "Module Profile", "Self Service Only"),
                           ("notice_created", "DocType", "Employee Notice"),
                           ("module_created", "Module Def", "Self Service")]:
        if undo[flag] and frappe.db.exists(dt, name):
            print(f"DEL  {dt} {name}")
            if not DRY_RUN:
                frappe.delete_doc(dt, name, ignore_permissions=True, force=True)

if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
    fdoc.save(ignore_permissions=True)
    print("UNDONE. (If Commit was not ticked, nothing was changed.)")
```
