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

CREATE_DOCTYPES = ["Leave Application", "Attendance Request", "Employee Checkin", "Shift Request",
                   "Expense Claim", "Travel Request", "Employee Advance", "Employee Grievance", "Exit Interview"]
READ_DOCTYPES = ["Salary Slip", "Attendance", "Shift Assignment", "Contract", "Job Offer", "Employee Onboarding",
                 "Employee Promotion", "Employee Transfer", "Full and Final Statement", "Additional Salary",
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
    if e.user_id not in staff and frappe.db.exists("Workspace", WORKSPACE) and user.default_workspace != WORKSPACE:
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
