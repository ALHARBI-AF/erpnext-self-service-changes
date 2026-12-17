# STEP 21 - Give accountants back access to ALL companies, ALL employees and the master lists (UOM, Item Group...).
# Paste into: Desk > System Console (type Python). No imports (live runs in safe mode).
#   PREVIEW : MODE = "PREVIEW", Commit UNTICKED  -> read the DIAGNOSIS and PLAN, send it before applying
#   APPLY   : MODE = "APPLY",   Commit TICKED    -> prints the UNDO file name, keep it
#   UNDO    : MODE = "UNDO", UNDO_FILE = exact name printed by APPLY, Commit TICKED
# What APPLY does, only for accountants (users with a role in ACCOUNT_ROLES, plus EXTRA_USERS):
#   A. Employee "own record, all doctypes" rule -> own record only on personal HR doctypes (KEEP_PRIVATE).
#   B. Removes their User Permissions on Company / Cost Center / Account / Finance Book / Warehouse.
#   C. Master lists: gives ACCOUNT_ROLES select+read on MASTERS (UOM, Item Group, Account, Employee...).
#      Nothing else: no HR doctypes, no other roles. Personal HR records (leave, salary, claims...) stay own-only.
MODE = "PREVIEW"
UNDO_FILE = ""      # e.g. "accounting_access_restore_20261216_160000.json"
EXTRA_USERS = []    # logins to treat as accountants even without an accounting role
SKIP_USERS = []     # logins to leave alone completely
# Keep their single-company limit, but still let them pick employees (of that company) in accounting:
KEEP_COMPANY_USERS = ["finance@example.org", "hr.user1@example.com", "marketing.user3@example.com"]
FIND_NAME = ""      # optional: prints users whose full name contains this text

ACCOUNT_ROLES = ["Accounts User", "Accounts Manager", "Auditor", "Group Accountant", "Group Project Accountant",
                 "Company GL Report"]
OPEN_ALLOWS = ["Company", "Cost Center", "Account", "Finance Book", "Warehouse"]
NEVER_RESTORE = ["Employee", "Employee Self Service", "All", "Guest"]
MASTERS = ["Company", "Employee", "Account", "Cost Center", "Finance Book", "Fiscal Year", "Currency",
           "Mode of Payment", "UOM", "UOM Conversion Factor", "Item", "Item Group", "Brand", "Warehouse",
           "Batch", "Serial No", "Customer", "Customer Group", "Supplier", "Supplier Group", "Territory",
           "Price List", "Project", "Department", "Branch", "Designation", "Bank", "Bank Account",
           "Payment Terms Template", "Sales Taxes and Charges Template", "Purchase Taxes and Charges Template",
           "Item Tax Template", "Tax Category", "Asset Category", "Location", "Vehicle", "Address", "Contact",
           "Letter Head", "Accounting Dimension"]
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
UP_FIELDS = ["name", "user", "allow", "for_value", "apply_to_all_doctypes", "applicable_for", "is_default"]
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]

if MODE != "PREVIEW" and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("MODE is " + MODE + " but Commit is not ticked. Tick Commit and run again.")


def can(dt, u):
    try:
        return frappe.has_permission(dt, "read", user=u) or frappe.has_permission(dt, "select", user=u)
    except Exception:
        return "?"


def rows_for(dt, u, field):
    # list as that user would see it; no read access = empty list (never stops the script)
    try:
        return frappe.get_list(dt, fields=[field], limit_page_length=0, user=u)
    except Exception:
        return []


def read_roles(table, dt):
    return set([r.role for r in frappe.get_all(table, {"parent": dt, "permlevel": 0}, ["role", "read", "select"])
                if r.read or r.select])


def run_undo():
    if not UNDO_FILE:
        frappe.throw("Set UNDO_FILE to the exact file name printed by the APPLY run.")
    fname = frappe.db.get_value("File", {"file_name": UNDO_FILE}, "name")
    if not fname:
        frappe.throw("Undo file " + UNDO_FILE + " not found.")
    fdoc = frappe.get_doc("File", fname)
    u = json.loads(fdoc.get_content())
    for b in u["perm_before"]:
        if frappe.db.exists("Custom DocPerm", b["name"]):
            p = frappe.get_doc("Custom DocPerm", b["name"])
            p.select = b["select"]
            p.read = b["read"]
            p.report = b["report"]
            p.save(ignore_permissions=True)
    gone = 0
    for n in u["perm_created"] + u["perm_seeded"]:
        if frappe.db.exists("Custom DocPerm", n):
            frappe.delete_doc("Custom DocPerm", n, ignore_permissions=True, force=True)
            gone += 1
    for n in u["up_created"]:
        if frappe.db.exists("User Permission", n):
            frappe.delete_doc("User Permission", n, ignore_permissions=True, force=True)
    back = 0
    for old in u["up_removed"]:
        f = {"user": old["user"], "allow": old["allow"], "for_value": old["for_value"],
             "apply_to_all_doctypes": old["apply_to_all_doctypes"], "applicable_for": old["applicable_for"]}
        if not frappe.db.exists("User Permission", f):
            d = {"doctype": "User Permission"}
            for k in UP_FIELDS:
                if k != "name":
                    d[k] = old.get(k)
            frappe.get_doc(d).insert(ignore_permissions=True)
            back += 1
    fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
    fdoc.save(ignore_permissions=True)
    print("UNDO done: " + str(len(u["perm_before"])) + " permission rows reverted, " + str(gone) +
          " permission rows removed, " + str(len(u["up_created"])) + " per-doctype rules removed, " +
          str(back) + " user permissions restored. Users: refresh the browser (Ctrl+Shift+R).")


def main():
    if MODE == "UNDO":
        run_undo()
        return

    # ---------------- who is an accountant
    role_users = frappe.get_all("Has Role", {"role": ["in", ACCOUNT_ROLES], "parenttype": "User"}, pluck="parent")
    users = sorted(set([x for x in role_users + EXTRA_USERS if x not in SKIP_USERS and x != "Administrator"
                        and frappe.db.get_value("User", x, "enabled")]))
    if FIND_NAME:
        found = frappe.get_all("User", [["full_name", "like", "%" + FIND_NAME + "%"]], ["name", "full_name", "enabled"])
        for f in found:
            print("NAME MATCH '" + FIND_NAME + "': " + f.name + " (" + str(f.full_name) + ") enabled=" + str(f.enabled) +
                  (" -> included" if f.name in users else " -> NOT an accountant here: add to EXTRA_USERS if needed"))
    masters = [m for m in MASTERS if frappe.db.exists("DocType", m)]

    print("")
    print("=== 1. DIAGNOSIS per accountant (" + str(len(users)) + ") ===")
    n_companies = frappe.db.count("Company")
    n_emp = frappe.db.count("Employee")
    for u in users:
        roles = frappe.get_all("Has Role", {"parent": u, "parenttype": "User"}, pluck="role")
        ups = frappe.get_all("User Permission", {"user": u}, UP_FIELDS)
        comp = len(rows_for("Company", u, "name"))
        emp = len(rows_for("Employee", u, "name"))
        blocked = [m for m in masters if not can(m, u)]
        print("")
        print(u + " (" + str(frappe.db.get_value("User", u, "full_name")) + ")")
        print("  accounting roles: " + ", ".join(sorted([r for r in roles if r in ACCOUNT_ROLES])) or "  accounting roles: none")
        print("  companies visible: " + str(comp) + " of " + str(n_companies) + " | employees visible: " + str(emp) + " of " + str(n_emp))
        if ups:
            print("  user permissions: " + "; ".join([p.allow + "=" + p.for_value + (" (all doctypes)" if p.apply_to_all_doctypes else " (only " + str(p.applicable_for) + ")") for p in ups]))
        print("  masters blocked: " + (", ".join(blocked) if blocked else "none"))

    # ---------------- plan: permissions on masters
    print("")
    print("=== 2. PLAN: master lists ===")
    stripped_any = []
    for dt in frappe.get_all("Custom DocPerm", distinct=True, pluck="parent"):
        std = read_roles("DocPerm", dt) - set(NEVER_RESTORE)
        if std and not (std & read_roles("Custom DocPerm", dt)) and dt not in masters:
            stripped_any.append(dt)
    if stripped_any:
        print("FYI, not changed: doctypes none of their standard roles can read: " + ", ".join(sorted(stripped_any)))
    acc_roles = [r for r in ACCOUNT_ROLES if frappe.db.exists("Role", r)]
    perm_plan = []   # [dt, role]  only accounting roles, only master lists
    for dt in masters:
        custom = frappe.db.exists("Custom DocPerm", {"parent": dt})
        have = read_roles("Custom DocPerm" if custom else "DocPerm", dt)
        for r in acc_roles:
            if r not in have:
                perm_plan.append([dt, r])
    by_dt = {}
    for x in perm_plan:
        by_dt.setdefault(x[0], []).append(x[1])
    for dt in sorted(by_dt):
        print("  GIVE select+read on " + dt + ": " + ", ".join(by_dt[dt]))
    if not perm_plan:
        print("  nothing to change")

    # ---------------- plan: user permissions
    print("")
    print("=== 3. PLAN: user permissions ===")
    private = [dt for dt in KEEP_PRIVATE if frappe.db.exists("DocType", dt)]
    up_remove = []
    emp_convert = []
    for u in users:
        own = frappe.db.get_value("Employee", {"user_id": u}, "name")
        for p in frappe.get_all("User Permission", {"user": u}, UP_FIELDS):
            if p.allow in OPEN_ALLOWS and u in KEEP_COMPANY_USERS:
                print("  KEEP   " + u + ": " + p.allow + " = " + p.for_value + " (company limit kept on purpose)")
            elif p.allow in OPEN_ALLOWS:
                up_remove.append(p)
                print("  REMOVE " + u + ": " + p.allow + " = " + p.for_value)
            elif p.allow == "Employee" and p.apply_to_all_doctypes and p.for_value == own:
                emp_convert.append(p)
                print("  OPEN   " + u + ": Employee = " + p.for_value + " -> own record only on " + str(len(private)) + " HR doctypes")
            elif p.allow == "Employee" and p.apply_to_all_doctypes:
                print("  CHECK  " + u + ": Employee = " + p.for_value + " is not their own record, not touched")
            elif not (p.allow == "Employee" and p.applicable_for in KEEP_PRIVATE):
                print("  KEEP   " + u + ": " + p.allow + " = " + p.for_value + " (not a finance restriction)")

    if MODE != "APPLY":
        print("")
        print('PREVIEW ONLY, nothing changed. To apply: MODE = "APPLY", tick Commit, run again.')
        return

    # ---------------- apply
    undo = {"created_at": frappe.utils.now(), "perm_seeded": [], "perm_created": [], "perm_before": [],
            "up_removed": [], "up_created": []}
    stamp = frappe.utils.now()[:19].replace("-", "").replace(":", "").replace(" ", "_")
    fname = "accounting_access_restore_" + stamp + ".json"
    for dt in sorted(by_dt):
        if not frappe.db.exists("Custom DocPerm", {"parent": dt}):
            for r in frappe.get_all("DocPerm", {"parent": dt}, PERM_FIELDS):
                d = {"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions"}
                d.update(r)
                undo["perm_seeded"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
    for x in perm_plan:
        dt = x[0]
        r = x[1]
        row = frappe.get_all("Custom DocPerm", {"parent": dt, "role": r, "permlevel": 0, "if_owner": 0},
                             ["name", "select", "read", "report"])
        if row:
            undo["perm_before"].append({"name": row[0].name, "select": row[0].select, "read": row[0].read, "report": row[0].report})
            p = frappe.get_doc("Custom DocPerm", row[0].name)
            p.select = 1
            p.read = 1
            p.report = 1
            p.save(ignore_permissions=True)
        else:
            p = frappe.get_doc({"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions",
                                "role": r, "permlevel": 0, "select": 1, "read": 1, "report": 1, "print": 1})
            p.insert(ignore_permissions=True)
            undo["perm_created"].append(p.name)
    for p in up_remove + emp_convert:
        undo["up_removed"].append(dict(p))
        frappe.delete_doc("User Permission", p.name, ignore_permissions=True, force=True)
    for p in emp_convert:
        have = set(frappe.get_all("User Permission", {"user": p.user, "allow": "Employee", "for_value": p.for_value,
                                                      "apply_to_all_doctypes": 0}, pluck="applicable_for"))
        for dt in private:
            if dt not in have:
                n = frappe.get_doc({"doctype": "User Permission", "user": p.user, "allow": "Employee", "for_value": p.for_value,
                                    "apply_to_all_doctypes": 0, "applicable_for": dt, "is_default": 1}).insert(ignore_permissions=True)
                undo["up_created"].append(n.name)
    frappe.get_doc({"doctype": "File", "file_name": fname, "is_private": 1,
                    "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print("")
    print("APPLIED: " + str(len(perm_plan)) + " permission rows, " + str(len(up_remove)) + " finance restrictions removed, " +
          str(len(emp_convert)) + " users opened to all employees.")
    print("UNDO FILE: " + fname)
    print("")
    print("=== 4. CHECK after ===")
    for u in users:
        comp = len(rows_for("Company", u, "name"))
        emp = len(rows_for("Employee", u, "name"))
        blocked = [m for m in masters if not can(m, u)]
        lv = rows_for("Leave Application", u, "employee")
        own = frappe.db.get_value("Employee", {"user_id": u}, "name")
        others = len(set([x.employee for x in lv if x.employee != own]))
        print(u + ": companies " + str(comp) + ", employees " + str(emp) + ", masters blocked: " +
              (", ".join(blocked) if blocked else "none") + ", other people's leave visible: " + str(others))
    print("Accountants: refresh the browser (Ctrl+Shift+R).")


main()
