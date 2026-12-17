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
