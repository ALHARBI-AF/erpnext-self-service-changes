# STEP 7 (read only) - Show the current leave approval setup. Changes NOTHING.
# Paste into: Desk > System Console (type Python). Commit UNTICKED. Click Execute, copy ALL the output back.
DT = "Leave Application"

def section(t):
    print("\n========== " + t + " ==========")

def has(dt, f):
    return frappe.get_meta(dt).has_field(f)

# ---------- 1. Workflows ----------
section("1. Workflows on " + DT)
wfs = frappe.get_all("Workflow", {"document_type": DT}, ["name", "is_active", "workflow_state_field",
                     "override_status", "send_email_alert"])
if not wfs:
    print("none")
for w in wfs:
    print(f"\nWORKFLOW '{w.name}'  active={w.is_active}  state_field={w.workflow_state_field}  "
          f"override_status={w.override_status}  email_alert={w.send_email_alert}")
    d = frappe.get_doc("Workflow", w.name)
    print("  STATES (state | docstatus | who can edit | update field = value):")
    for s in d.states:
        upd = f" | {s.update_field} = {s.update_value}" if s.update_field else ""
        print(f"    {s.state} | {s.doc_status} | {s.allow_edit}{upd}")
    print("  TRANSITIONS (from -> action -> to | role | self-approval | condition):")
    for t in d.transitions:
        print(f"    {t.state} -> {t.action} -> {t.next_state} | {t.allowed} | {t.allow_self_approval} | {t.condition or ''}")

# ---------- 2. HR Settings ----------
section("2. HR Settings (leave related)")
for f in ["leave_approver_mandatory_in_leave_application", "restrict_backdated_leave_application",
          "role_allowed_to_create_backdated_leave_application", "prevent_self_leave_approval",
          "send_leave_notification", "leave_approval_notification_template", "leave_status_notification_template",
          "show_leaves_of_all_department_members_in_calendar", "auto_leave_encashment"]:
    if has("HR Settings", f):
        print(f"{f} = {frappe.db.get_single_value('HR Settings', f)}")

# ---------- 3. Leave approvers ----------
section("3. Leave approvers")
emps = frappe.get_all("Employee", {"status": "Active"}, ["name", "employee_name", "user_id", "reports_to",
                      "department", "company"] + (["leave_approver"] if has("Employee", "leave_approver") else []),
                      order_by="name")
with_login = [e for e in emps if e.user_id]
set_la = [e for e in emps if e.get("leave_approver")]
print(f"Active employees: {len(emps)}, with login: {len(with_login)}, with 'Leave Approver' set on Employee: {len(set_la)}")
same = diff = 0
for e in set_la:
    mu = frappe.db.get_value("Employee", e.reports_to, "user_id") if e.reports_to else None
    if mu == e.leave_approver:
        same += 1
    else:
        diff += 1
        if diff <= 30:
            print(f"  DIFF {e.name} {e.employee_name}: leave approver {e.leave_approver}, Reports To user {mu}")
print(f"Leave Approver = Reports To user: {same}, different: {diff}")
cnt = {}
for e in set_la:
    cnt[e.leave_approver] = cnt.get(e.leave_approver, 0) + 1
print("Leave approvers on Employee records (user: number of employees):")
for u, n in sorted(cnt.items(), key=lambda x: -x[1]):
    print(f"  {u}: {n}")
dept_rows = frappe.get_all("Department Approver", {"parentfield": "leave_approvers"}, ["parent", "approver"], order_by="parent")
print(f"Department leave approver rows: {len(dept_rows)}")
for r in dept_rows:
    print(f"  {r.parent}: {r.approver}")
print("Users with role 'Leave Approver':", ", ".join(sorted(set(
    frappe.get_all("Has Role", {"role": "Leave Approver", "parenttype": "User"}, pluck="parent")))) or "nobody")

# ---------- 4. Customisations ----------
section("4. Customisations on " + DT)
for s in frappe.get_all("Server Script", {"reference_doctype": DT}, ["name", "doctype_event", "disabled"]):
    print(f"SERVER SCRIPT '{s.name}' event={s.doctype_event} disabled={s.disabled}")
for s in frappe.get_all("Client Script", {"dt": DT}, ["name", "enabled"]):
    print(f"CLIENT SCRIPT '{s.name}' enabled={s.enabled}")
for c in frappe.get_all("Custom Field", {"dt": DT}, ["fieldname", "label", "fieldtype", "options"]):
    print(f"CUSTOM FIELD {c.fieldname} ({c.label}) {c.fieldtype} {c.options or ''}")
for n in frappe.get_all("Notification", {"document_type": DT}, ["name", "enabled", "event", "channel"]):
    print(f"NOTIFICATION '{n.name}' enabled={n.enabled} event={n.event} channel={n.channel}")
for a in frappe.get_all("Assignment Rule", {"document_type": DT}, ["name", "disabled"]):
    print(f"ASSIGNMENT RULE '{a.name}' disabled={a.disabled}")
src = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": DT}) else "DocPerm"
print(f"PERMISSIONS ({src}):")
for p in frappe.get_all(src, {"parent": DT}, ["role", "permlevel", "if_owner", "read", "write", "create",
                        "submit", "cancel", "amend", "delete"], order_by="role"):
    print(f"  {p.role} lvl{p.permlevel} owner_only={p.if_owner} r{p.read} w{p.write} c{p.create} "
          f"s{p.submit} x{p.cancel} a{p.amend} d{p.delete}")

# ---------- 5. Existing leave applications ----------
section("5. Existing leave applications")
fields = ["status", "docstatus"] + (["workflow_state"] if has(DT, "workflow_state") else [])
rows = frappe.get_all(DT, fields=fields, limit_page_length=0)
summary = {}
for r in rows:
    k = f"status={r.status} docstatus={r.docstatus}" + (f" workflow_state={r.get('workflow_state')}" if "workflow_state" in r else "")
    summary[k] = summary.get(k, 0) + 1
print(f"Total: {len(rows)}")
for k, n in sorted(summary.items()):
    print(f"  {k}: {n}")
print("Leave types:", ", ".join(frappe.get_all("Leave Type", pluck="name")))
print("\nDONE (nothing was changed)")
