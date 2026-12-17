# STEP 7a (read only) - Who should the Board Chair approve leave for? Changes NOTHING.
# Paste into: Desk > System Console (type Python). Commit UNTICKED. Click Execute, copy ALL the output back.
CEO_USER = "ceo@example.com"
CHAIR_USER = "board.chair@example.com"
F = ["name", "employee_name", "user_id", "designation", "department", "reports_to", "leave_approver", "status"]

def show(e):
    mgr = frappe.db.get_value("Employee", e.reports_to, ["employee_name", "user_id"], as_dict=True) if e.reports_to else None
    print(f"  {e.name} | {e.employee_name} | {e.user_id or '-'} | {e.designation or '-'} | {e.department or '-'} | "
          f"Reports To: {e.reports_to or '-'} {('(' + (mgr.user_id or 'no login') + ')') if mgr else ''} | Leave Approver: {e.leave_approver or '-'} | {e.status}")

print("== CEO and Board Chair employee records ==")
for u in [CEO_USER, CHAIR_USER]:
    rows = frappe.get_all("Employee", {"user_id": u}, F)
    print(f"{u}: {len(rows)} record(s)")
    for e in rows:
        show(e)
    print(f"  roles: {', '.join(sorted(frappe.get_all('Has Role', {'parent': u, 'parenttype': 'User'}, pluck='role')))}" if frappe.db.exists("User", u) else "  (no user)")
ceo_emp = frappe.db.get_value("Employee", {"user_id": CEO_USER}, "name")
chair_emp = frappe.db.get_value("Employee", {"user_id": CHAIR_USER}, "name")

print("\n== Active employees reporting directly to the Board Chair ==")
for e in frappe.get_all("Employee", {"reports_to": chair_emp or "x", "status": "Active"}, F, order_by="name"):
    show(e)
print("\n== Active employees whose Leave Approver is the Board Chair ==")
for e in frappe.get_all("Employee", {"leave_approver": CHAIR_USER, "status": "Active"}, F, order_by="name"):
    show(e)
print("\n== Active employees with no Reports To ==")
for e in frappe.get_all("Employee", {"reports_to": ["is", "not set"], "status": "Active"}, F, order_by="name"):
    show(e)

print("\n== Department tree (department | parent | active employees | leave approvers on Employee) ==")
for d in frappe.get_all("Department", fields=["name", "parent_department", "company", "is_group"], order_by="lft"):
    emps = frappe.get_all("Employee", {"department": d.name, "status": "Active"}, ["leave_approver"])
    las = {}
    for x in emps:
        k = x.leave_approver or "-"
        las[k] = las.get(k, 0) + 1
    print(f"  {d.name} | {d.parent_department or '-'} | {len(emps)} | " + ", ".join(f"{k}:{v}" for k, v in las.items()))
print("\nDONE (nothing was changed)")
