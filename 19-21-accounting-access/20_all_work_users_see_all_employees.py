# Same fix as the accountant 2 script, for EVERY user who has a working role (Accounts, Fleet, Purchase,
# Sales, Projects, Stock...). Their step-1 rule "Employee = own record, apply to ALL doctypes" is
# replaced by the same rule on the personal HR / self-service doctypes in KEEP_PRIVATE only.
# Users whose roles are ALL in BASIC_ROLES (plain employees) are left exactly as they are, so they
# still cannot browse the employee list.
#
# Paste into: Desk > System Console (type Python). No imports (System Console runs in safe mode).
#   PREVIEW : MODE = "PREVIEW", Commit UNTICKED   -> check the CONVERT and KEEP-AS-IS lists
#   APPLY   : MODE = "APPLY",   Commit TICKED     -> prints the UNDO file name, keep it
#   UNDO    : MODE = "UNDO", UNDO_FILE = exact file name printed by APPLY, Commit TICKED
MODE = "PREVIEW"
UNDO_FILE = ""          # e.g. "work_users_employee_access_20261213_101500.json"
ONLY_USERS = []         # optional: limit to these logins, e.g. ["someone@example.com"]
SKIP_USERS = []         # optional: never convert these logins

if MODE != "PREVIEW" and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("MODE is " + MODE + " but Commit is not ticked. Tick Commit and run again.")

# Roles that do NOT count as a working role. A user with only these stays locked down.
BASIC_ROLES = ["Employee", "Employee Self Service", "All", "Guest", "Desk User",
               "Leave Approver", "Expense Approver", "Customer", "Supplier"]

# Personal HR / payroll / self-service records: converted users keep seeing only their own in these.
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

def main():
    # ------------------------------------------------------------------ UNDO
    if MODE == "UNDO":
        if not UNDO_FILE:
            frappe.throw("Set UNDO_FILE to the exact file name printed by the APPLY run.")
        fname = frappe.db.get_value("File", {"file_name": UNDO_FILE}, "name")
        if not fname:
            frappe.throw("Undo file " + UNDO_FILE + " not found.")
        fdoc = frappe.get_doc("File", fname)
        data = json.loads(fdoc.get_content())
        removed = 0
        for name in data["created"]:
            if frappe.db.exists("User Permission", name):
                frappe.delete_doc("User Permission", name, ignore_permissions=True, force=True)
                removed += 1
        restored = 0
        for old in data["removed"]:
            if not frappe.db.exists("User Permission", {"user": old["user"], "allow": old["allow"],
                                                        "for_value": old["for_value"], "apply_to_all_doctypes": 1}):
                d = {"doctype": "User Permission"}
                for k in UP_FIELDS:
                    if k != "name":
                        d[k] = old.get(k)
                frappe.get_doc(d).insert(ignore_permissions=True)
                restored += 1
        fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
        fdoc.save(ignore_permissions=True)
        print("UNDO done: removed " + str(removed) + " per-doctype rules, restored " + str(restored) + " all-doctypes rules.")
        return

    # ------------------------------------------------------------------ PREVIEW / APPLY
    private = [dt for dt in KEEP_PRIVATE if frappe.db.exists("DocType", dt)]
    rules = frappe.get_all("User Permission", {"allow": "Employee", "apply_to_all_doctypes": 1}, UP_FIELDS,
                           order_by="user")
    convert, keep, odd = [], [], []
    for r in rules:
        if ONLY_USERS and r.user not in ONLY_USERS:
            continue
        own = frappe.db.get_value("Employee", {"user_id": r.user}, "name")
        if own != r.for_value:
            odd.append(r)               # rule points to someone else's record: leave it, check by hand
            continue
        roles = frappe.get_all("Has Role", {"parent": r.user, "parenttype": "User"}, pluck="role")
        work = sorted([x for x in roles if x not in BASIC_ROLES])
        if work and r.user not in SKIP_USERS and frappe.db.get_value("User", r.user, "enabled"):
            convert.append([r, work])
        else:
            keep.append(r)

    print("CONVERT " + str(len(convert)) + " users (have a working role; will see all employees, own HR records only):")
    for r, work in convert:
        print("  " + r.user + "  " + r.for_value + "  roles: " + ", ".join(work))
    print("")
    print("KEEP AS IS " + str(len(keep)) + " users (plain employees, skipped, or disabled): stay locked to own record")
    print("  " + ", ".join([r.user for r in keep]))
    if odd:
        print("")
        print("CHECK BY HAND " + str(len(odd)) + " rules that point to another employee (not touched):")
        for r in odd:
            print("  " + r.user + " -> " + r.for_value)
    print("")
    print("Each converted user gets own-records-only on " + str(len(private)) + " HR doctypes: " + ", ".join(private))

    if MODE != "APPLY":
        print("")
        print('PREVIEW ONLY, nothing changed. To apply: MODE = "APPLY", tick Commit, run again.')
        return

    undo = {"created_at": frappe.utils.now(), "created": [], "removed": []}
    stamp = frappe.utils.now()[:19].replace("-", "").replace(":", "").replace(" ", "_")
    fname = "work_users_employee_access_" + stamp + ".json"
    for r, work in convert:
        have = set(frappe.get_all("User Permission", {"user": r.user, "allow": "Employee", "for_value": r.for_value,
                                                      "apply_to_all_doctypes": 0}, pluck="applicable_for"))
        undo["removed"].append(dict(r))
        frappe.delete_doc("User Permission", r.name, ignore_permissions=True, force=True)
        for dt in private:
            if dt in have:
                continue
            up = frappe.get_doc({"doctype": "User Permission", "user": r.user, "allow": "Employee",
                                 "for_value": r.for_value, "apply_to_all_doctypes": 0, "applicable_for": dt,
                                 "is_default": 1}).insert(ignore_permissions=True)
            undo["created"].append(up.name)
    frappe.get_doc({"doctype": "File", "file_name": fname, "is_private": 1,
                    "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print("")
    print("APPLIED: converted " + str(len(convert)) + " users, added " + str(len(undo["created"])) + " per-doctype rules.")
    print("UNDO FILE: " + fname)

main()
