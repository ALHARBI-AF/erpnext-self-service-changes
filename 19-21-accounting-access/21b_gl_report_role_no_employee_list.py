# STEP 21b - Undo ONE line of step 21: "Company GL Report" role reading the Employee list.
# Why: marketing user 3 (only accounting role = Company GL Report) went from 14 to 348 employees after step 21.
# Everyone else who has Company GL Report also has another accounting role that reads Employee, so only he changes.
# Paste into: Desk > System Console (type Python). No imports.
#   PREVIEW : MODE = "PREVIEW", Commit UNTICKED
#   APPLY   : MODE = "APPLY",   Commit TICKED
#   UNDO    : MODE = "UNDO",    Commit TICKED   (turns the read back on)
MODE = "PREVIEW"
ROLE = "Company GL Report"
DT = "Employee"
WATCH = "marketing.user3@example.com"

if MODE != "PREVIEW" and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("MODE is " + MODE + " but Commit is not ticked. Tick Commit and run again.")


def count_emp(u):
    try:
        return len(frappe.get_list(DT, fields=["name"], limit_page_length=0, user=u))
    except Exception:
        return 0


def main():
    rows = frappe.get_all("Custom DocPerm", {"parent": DT, "role": ROLE, "permlevel": 0},
                          ["name", "select", "read", "report"])
    others = []
    for u in frappe.get_all("Has Role", {"role": ROLE, "parenttype": "User"}, pluck="parent"):
        if u != WATCH and frappe.db.get_value("User", u, "enabled"):
            others.append(u)
    print("Rows for " + ROLE + " on " + DT + ": " + (", ".join([r.name + " (read=" + str(r.read) + ")" for r in rows]) or "none"))
    print(WATCH + " sees " + str(count_emp(WATCH)) + " employees now")
    for u in others:
        print("  other " + ROLE + " user " + u + " sees " + str(count_emp(u)) + " employees")
    if MODE == "PREVIEW":
        print("")
        print("PLAN: set select/read/report = 0 on " + DT + " for " + ROLE + " (back to how it was before step 21)")
        print('PREVIEW ONLY. To apply: MODE = "APPLY", tick Commit, run again.')
        return
    v = 0 if MODE == "APPLY" else 1
    for r in rows:
        p = frappe.get_doc("Custom DocPerm", r.name)
        p.select = v
        p.read = v
        p.report = v
        p.save(ignore_permissions=True)
    print(("TURNED OFF" if v == 0 else "TURNED BACK ON") + " read on " + DT + " for " + ROLE + " (" + str(len(rows)) + " row)")
    print("AFTER: " + WATCH + " sees " + str(count_emp(WATCH)) + " employees")
    for u in others:
        print("  other " + ROLE + " user " + u + " sees " + str(count_emp(u)) + " employees")


main()
