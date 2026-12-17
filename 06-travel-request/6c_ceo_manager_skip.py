# STEP 6c - When an employee's direct manager IS the CEO, skip the manager step.
#   Manager is not the CEO:  Draft -> Pending Manager Approval -> Pending HR Review -> Pending CEO Approval -> Approved  (as now)
#   Manager is the CEO:      Draft ----------------------------> Pending HR Review -> Pending CEO Approval -> Approved
# So the CEO approves once, at the end, after HR has reviewed (same order as the Authority Matrix).
# Changes the existing "Travel Request Approval" workflow in place. Requests already in progress are not touched.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
CEO_ROLE = "CEO"
WORKFLOW_NAME = "Travel Request Approval"
DT = "Travel Request"

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not frappe.db.exists("Workflow", WORKFLOW_NAME):
    frappe.throw(f"Workflow '{WORKFLOW_NAME}' not found. Run step 6 first.")

S_DRAFT = "Draft"
S_MGR = "Pending Manager Approval"
CEO_LOOKUP = f'frappe.db.get_value("Has Role", {{"parent": doc.direct_manager_user or "-", "parenttype": "User", "role": "{CEO_ROLE}"}}, "name")'
IS_CEO = CEO_LOOKUP + " is not None"
NOT_CEO = CEO_LOOKUP + " is None"

wf = frappe.get_doc("Workflow", WORKFLOW_NAME)
send = [t for t in wf.transitions if t.state == S_DRAFT and t.action == "Send for Approval" and t.next_state == S_MGR]
mgr_ok = [t for t in wf.transitions if t.state == S_MGR and t.action == "Approve"]
if len(send) != 1 or not mgr_ok:
    frappe.throw("The workflow does not look like the one step 6 made (Draft -> Send for Approval -> Pending Manager Approval). Nothing changed.")
S_HR = mgr_ok[0].next_state
skip = [t for t in wf.transitions if t.state == S_DRAFT and t.action == "Send for Approval" and t.next_state == S_HR]
if skip:
    frappe.throw("Step 6c is already applied (Draft -> Send for Approval -> " + S_HR + " exists). Nothing changed.")

ceo_users = sorted(set(u for u in frappe.get_all("Has Role", {"role": CEO_ROLE, "parenttype": "User"}, pluck="parent")
                       if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")))
print(f"CEO role '{CEO_ROLE}' holders: {', '.join(ceo_users) or 'nobody'}")
if not ceo_users:
    print("WARN nobody has the CEO role, so this change will not skip anything yet.")

n = 0
for e in frappe.get_all("Employee", {"status": "Active", "reports_to": ["is", "set"]}, ["name", "employee_name", "reports_to"], order_by="name"):
    mu = frappe.db.get_value("Employee", e.reports_to, "user_id")
    if mu and mu in ceo_users:
        n += 1
        print(f"SKIP-MGR {e.name} {e.employee_name}: reports to the CEO ({mu}), goes straight to HR")
print(f"Employees who report directly to the CEO: {n}")

stuck = frappe.get_all(DT, {"docstatus": 0, "workflow_state": S_MGR, "direct_manager_user": ["in", ceo_users or ["-"]]}, pluck="name")
if stuck:
    print(f"NOTE {len(stuck)} request(s) already waiting for the CEO as manager: {', '.join(stuck)}. They keep the old path (CEO approves, then HR, then CEO).")

print(f"CHANGE  Draft --Send for Approval--> {S_MGR}   only when the manager is NOT the CEO")
print(f"ADD     Draft --Send for Approval--> {S_HR}   when the manager IS the CEO")
undo = {"step": "6c", "workflow": WORKFLOW_NAME, "old_condition": send[0].condition or "", "added": {"state": S_DRAFT, "action": "Send for Approval", "next_state": S_HR}}
if not DRY_RUN:
    send[0].condition = NOT_CEO
    wf.append("transitions", {"state": S_DRAFT, "action": "Send for Approval", "next_state": S_HR, "allowed": send[0].allowed,
                              "allow_self_approval": 1, "condition": IS_CEO})
    wf.save(ignore_permissions=True)
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step6c_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Everyone: refresh the browser (Ctrl+Shift+R).")
else:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
