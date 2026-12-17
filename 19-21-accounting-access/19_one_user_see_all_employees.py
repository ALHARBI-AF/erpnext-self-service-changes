# Let ONE user (accountant 2) pick any employee in accounting (General Ledger party filter, link fields),
# while his own self-service records (leave, expense claims, advances, travel...) stay limited to him.
# How: his one "Employee = EMP-0000, apply to ALL doctypes" User Permission is replaced by the same
# rule applied ONLY to the personal HR / self-service doctypes in KEEP_PRIVATE below.
# Everything else (Employee list, accounting, assets, vehicles, timesheets...) is no longer limited.
#
# Paste into: Desk > System Console (type Python). No imports (System Console runs in safe mode).
#   PREVIEW : MODE = "PREVIEW", Commit UNTICKED
#   APPLY   : MODE = "APPLY",   Commit TICKED   -> prints the UNDO file name, keep it
#   UNDO    : MODE = "UNDO", UNDO_FILE = exact file name printed by APPLY, Commit TICKED
MODE = "PREVIEW"
USER = "accountant2@example.com"
UNDO_FILE = ""   # e.g. "accounting_employee_access_user_20261213_101500.json"

if MODE != "PREVIEW" and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("MODE is " + MODE + " but Commit is not ticked. Tick Commit and run again.")

# Personal HR / payroll / self-service records: he keeps seeing only his own in these.
KEEP_PRIVATE = [
    "Additional Salary", "Appraisal", "Attendance", "Attendance Request", "Compensatory Leave Request",
    "Employee Advance", "Employee Benefit Application", "Employee Benefit Claim", "Employee Checkin",
    "Employee Grievance", "Employee HR Letter", "Employee Incentive", "Employee Leave End",
    "Employee Onboarding", "Employee Other Income", "Employee Performance Feedback", "Employee Promotion",
    "Employee Referral", "Employee Salary Details", "Employee Separation", "Employee Skill Map",
    "Employee Tax Exemption Declaration", "Employee Tax Exemption Proof Submission", "Employee Transfer",
    "Exit Interview", "Expense Claim", "Full and Final Statement", "Goal", "Gratuity",
    "Leave Allocation", "Leave Application", "Leave Encashment", "Leave Ledger Entry",
    "Leave Policy Assignment", "Purchase Request", "Retention Bonus", "Salary Slip",
    "Salary Structure Assignment", "Salary Withholding", "Shift Assignment", "Shift Request",
    "Shift Schedule Assignment", "Travel Request", "ZK Punch", "ZK Time Card Snapshot",
]

UP_FIELDS = ["name", "user", "allow", "for_value", "apply_to_all_doctypes", "applicable_for",
             "is_default", "hide_descendants"]

def visibility(label, emp_id):
    """Count what the user can see, with HIS permissions (read-only check)."""
    emp = len(frappe.get_list("Employee", fields=["name"], limit_page_length=0, user=USER))
    out = ["Employee records: " + str(emp)]
    for dt in ["Leave Application", "Expense Claim", "Employee Advance", "Travel Request", "Salary Slip"]:
        if not frappe.db.exists("DocType", dt):
            continue
        try:
            rows = frappe.get_list(dt, fields=["employee"], limit_page_length=0, user=USER)
            others = len(set([r.employee for r in rows if r.employee and r.employee != emp_id]))
            out.append(dt + ": " + str(len(rows)) + " (other employees' records: " + str(others) + ")")
        except Exception:
            out.append(dt + ": no access")
    print("CHECK [" + label + "] as " + USER + ": " + " | ".join(out))

def main():
    emp_id = frappe.db.get_value("Employee", {"user_id": USER}, "name")
    if not frappe.db.exists("User", USER) or not emp_id:
        frappe.throw(USER + " not found, or no Employee record has it as User ID.")
    print("User " + USER + " = " + emp_id + " (" + str(frappe.db.get_value("Employee", emp_id, "employee_name")) + ")")
    roles = frappe.get_all("Has Role", {"parent": USER, "parenttype": "User"}, pluck="role")
    print("Roles: " + ", ".join(sorted(roles)))

    # ------------------------------------------------------------------ UNDO
    if MODE == "UNDO":
        if not UNDO_FILE:
            frappe.throw("Set UNDO_FILE to the exact file name printed by the APPLY run.")
        fname = frappe.db.get_value("File", {"file_name": UNDO_FILE}, "name")
        if not fname:
            frappe.throw("Undo file " + UNDO_FILE + " not found.")
        fdoc = frappe.get_doc("File", fname)
        data = json.loads(fdoc.get_content())
        if data.get("user") != USER:
            frappe.throw("Undo file is for " + str(data.get("user")) + ", not " + USER)
        removed = 0
        for name in data["created"]:
            if frappe.db.exists("User Permission", name):
                frappe.delete_doc("User Permission", name, ignore_permissions=True, force=True)
                removed += 1
        for old in data["removed"]:
            if not frappe.db.exists("User Permission", {"user": old["user"], "allow": old["allow"],
                                                        "for_value": old["for_value"], "apply_to_all_doctypes": 1}):
                d = {"doctype": "User Permission"}
                for k in UP_FIELDS:
                    if k != "name":
                        d[k] = old.get(k)
                frappe.get_doc(d).insert(ignore_permissions=True)
                print("RESTORED all-doctypes rule Employee = " + old["for_value"])
        fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
        fdoc.save(ignore_permissions=True)
        print("UNDO done: removed " + str(removed) + " per-doctype rules, original rule restored.")
        visibility("after undo", emp_id)
        return

    # ------------------------------------------------------------------ PREVIEW / APPLY
    current = frappe.get_all("User Permission", {"user": USER, "allow": "Employee"}, UP_FIELDS)
    for c in current:
        print("NOW  rule Employee = " + c.for_value + "  all-doctypes=" + str(c.apply_to_all_doctypes) +
              "  applies-to=" + (c.applicable_for or "-") + "  default=" + str(c.is_default))
    all_rules = [c for c in current if c.apply_to_all_doctypes]
    if not all_rules:
        print("Nothing to do: no 'apply to all doctypes' Employee rule for this user (already changed?).")
        visibility("current", emp_id)
        return
    for c in all_rules:
        if c.for_value != emp_id:
            frappe.throw("Unexpected: an all-doctypes Employee rule points to someone else. Stopping, check by hand.")

    # every doctype with a Link to Employee (standard + custom fields), to show what gets opened up
    linked = set(frappe.get_all("DocField", {"fieldtype": "Link", "options": "Employee"}, pluck="parent"))
    linked = linked | set(frappe.get_all("Custom Field", {"fieldtype": "Link", "options": "Employee"}, pluck="dt"))
    have = set([c.applicable_for for c in current if not c.apply_to_all_doctypes and c.for_value == emp_id])
    todo = [dt for dt in KEEP_PRIVATE if frappe.db.exists("DocType", dt) and dt not in have]
    missing = [dt for dt in KEEP_PRIVATE if not frappe.db.exists("DocType", dt)]
    opened = sorted([dt for dt in linked if dt not in KEEP_PRIVATE and frappe.db.exists("DocType", dt)])
    print("")
    print("REMOVE all-doctypes rule Employee = " + emp_id + " (this is what hides other employees in accounting)")
    print("KEEP   own records only in " + str(len(todo)) + " personal HR doctypes:")
    print("       " + ", ".join(todo))
    if missing:
        print("SKIP   not installed: " + ", ".join(missing))
    print("OPEN   no longer limited to " + emp_id + " (" + str(len(opened)) + "):")
    print("       " + ", ".join(opened))
    visibility("before", emp_id)

    if MODE != "APPLY":
        print("")
        print('PREVIEW ONLY, nothing changed. To apply: MODE = "APPLY", tick Commit, run again.')
        return

    undo = {"created_at": frappe.utils.now(), "user": USER, "created": [],
            "removed": [dict(r) for r in all_rules]}
    stamp = frappe.utils.now()[:19].replace("-", "").replace(":", "").replace(" ", "_")
    fname = "accounting_employee_access_user_" + stamp + ".json"
    for r in all_rules:
        frappe.delete_doc("User Permission", r.name, ignore_permissions=True, force=True)
    for dt in todo:
        up = frappe.get_doc({"doctype": "User Permission", "user": USER, "allow": "Employee", "for_value": emp_id,
                             "apply_to_all_doctypes": 0, "applicable_for": dt, "is_default": 1}
                            ).insert(ignore_permissions=True)
        undo["created"].append(up.name)
    frappe.get_doc({"doctype": "File", "file_name": fname, "is_private": 1,
                    "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print("")
    print("APPLIED: removed " + str(len(all_rules)) + " all-doctypes rule, added " + str(len(undo["created"])) + " per-doctype rules.")
    print("UNDO FILE: " + fname)
    visibility("after", emp_id)

main()
