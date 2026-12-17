# STEP 8b - Petty cash: the direct manager ALWAYS approves first, even when the manager is the CEO. Finance approves last.
#   Petty cash, manager is not the CEO:  Draft -> Pending Manager Approval -> Pending Finance Review -> Approved
#                                         (at 100,000 or more: -> Pending CEO Approval -> Approved, as before)
#   Petty cash, manager IS the CEO:      Draft -> Pending Manager Approval (CEO) -> Pending Finance Review -> Approved
#                                         (no second CEO step at 100,000 or more, because the CEO already approved)
#   Also renames the step "Pending Finance Approval" to "Pending Finance Review" (Finance still gives the final approval).
#   Personal advances: no change (manager step still skipped when the manager is the CEO).
# Changes the existing "Employee Advance Approval" workflow in place. Advances already in progress keep their current step.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
UNDO = False        # True = put the workflow back to how it was before 8b (uses the newest permission_undo_step8b_*.json)
CEO_ROLE = "CEO"
WORKFLOW_NAME = "Employee Advance Approval"
OLD_FIN = "Pending Finance Approval"
NEW_FIN = "Pending Finance Review"
SCRIPTS = ["Employee Advance - Share With Next Approver", "Employee Advance - Only Submit Through Workflow"]

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not frappe.db.exists("Workflow", WORKFLOW_NAME):
    frappe.throw(f"Workflow '{WORKFLOW_NAME}' not found. Run step 8 first.")
FIELDS = ["state", "action", "next_state", "allowed", "condition", "allow_self_approval"]
wf = frappe.get_doc("Workflow", WORKFLOW_NAME)

if UNDO:
    names = [n for n in frappe.get_all("File", [["file_name", "like", "permission_undo_step8b%.json"], ["file_name", "not like", "%.done.json"]],
                                       pluck="file_name", order_by="creation desc") if n.startswith("permission_undo_step8b_")][:1]
    if not names:
        frappe.throw("No undo file found for step 8b")
    fdoc = frappe.get_doc("File", {"file_name": names[0]})
    u = json.loads(fdoc.get_content())
    old = u["transitions"]
    print(f"UNDO from {names[0]}: workflow goes back to its {len(old)} earlier transitions and step '{OLD_FIN}'")
    if not DRY_RUN:
        for st in wf.states:
            if st.state == NEW_FIN:
                st.state = OLD_FIN
        wf.set("transitions", [])
        for t in old:
            wf.append("transitions", t)
        wf.save(ignore_permissions=True)
        for name, code in u.get("scripts", {}).items():
            if frappe.db.exists("Server Script", name):
                frappe.db.set_value("Server Script", name, "script", code)
        for d in frappe.get_all("Employee Advance", {"docstatus": 0, "workflow_state": NEW_FIN}, pluck="name"):
            frappe.db.set_value("Employee Advance", d, "workflow_state", OLD_FIN, update_modified=False)
        fdoc.file_name = names[0].replace(".json", ".done.json")
        fdoc.save(ignore_permissions=True)
        print("UNDONE. Refresh the browser (Ctrl+Shift+R).")
    else:
        print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    MGR_IS_CEO = f'frappe.db.get_value("Has Role", {{"parent": doc.direct_manager_user or "-", "parenttype": "User", "role": "{CEO_ROLE}"}}, "name") is not None'
    MGR_NOT_CEO = MGR_IS_CEO.replace("is not None", "is None")
    PETTY = 'doc.advance_type == "Petty Cash"'
    before = [{k: t.get(k) for k in FIELDS} for t in wf.transitions]
    send_mgr = [t for t in wf.transitions if t.state == "Draft" and t.next_state == "Pending Manager Approval"]
    send_fin = [t for t in wf.transitions if t.state == "Draft" and t.next_state == OLD_FIN]
    fin_ok = [t for t in wf.transitions if t.state == OLD_FIN and t.action == "Approve" and t.next_state == "Approved"]
    fin_ceo = [t for t in wf.transitions if t.state == OLD_FIN and t.action == "Approve" and t.next_state == "Pending CEO Approval"]
    if len(send_mgr) != 1 or (send_mgr[0].condition or "") != MGR_NOT_CEO:
        frappe.throw("Step 8b looks already applied, or the workflow is not the one step 8 made. Nothing changed.")
    if len(send_fin) != 1 or not fin_ok or not fin_ceo:
        frappe.throw("The workflow is not the one step 8 made. Nothing changed.")
    print(f"CHANGE  Draft --Send for Approval--> Pending Manager Approval   now also for Petty Cash when the manager is the CEO")
    print(f"REMOVE  Draft --Send for Approval--> {OLD_FIN}   (petty cash no longer skips the manager)")
    print(f"RENAME  step '{OLD_FIN}' -> '{NEW_FIN}' (Finance still gives the final approval)")
    if not frappe.db.exists("Workflow State", NEW_FIN):
        print(f"ADD     workflow state '{NEW_FIN}'")
    for t in fin_ok:
        print(f"CHANGE  {NEW_FIN} --Approve--> Approved              by {t.allowed}: also when the CEO already approved as manager")
    for t in fin_ceo:
        print(f"CHANGE  {NEW_FIN} --Approve--> Pending CEO Approval  by {t.allowed}: only when the manager is not the CEO")
    waiting = frappe.get_all("Employee Advance", {"docstatus": 0, "workflow_state": OLD_FIN}, pluck="name")
    for d in waiting:
        print(f"MOVE    {d}: '{OLD_FIN}' -> '{NEW_FIN}' (still waiting for Finance)")
    for name in SCRIPTS:
        if frappe.db.exists("Server Script", name) and OLD_FIN in (frappe.db.get_value("Server Script", name, "script") or ""):
            print(f"CHANGE  server script '{name}': step name updated")
    if not DRY_RUN:
        scripts_before = {}
        for name in SCRIPTS:
            code = frappe.db.get_value("Server Script", name, "script") if frappe.db.exists("Server Script", name) else None
            if code and OLD_FIN in code:
                scripts_before[name] = code
                ss = frappe.get_doc("Server Script", name)
                ss.script = code.replace(OLD_FIN, NEW_FIN).replace("is waiting for Finance approval", "is waiting for Finance review")
                ss.save(ignore_permissions=True)
        if not frappe.db.exists("Workflow State", NEW_FIN):
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": NEW_FIN, "style": "Warning"}).insert(ignore_permissions=True)
        for st in wf.states:
            if st.state == OLD_FIN:
                st.state = NEW_FIN
        for t in wf.transitions:
            if t.state == OLD_FIN:
                t.state = NEW_FIN
            if t.next_state == OLD_FIN:
                t.next_state = NEW_FIN
        send_mgr[0].condition = f"({MGR_NOT_CEO}) or {PETTY}"
        wf.transitions.remove(send_fin[0])
        for t in fin_ok:
            t.condition = t.condition.replace("is not None)", f"is not None or {MGR_IS_CEO})", 1)
        for t in fin_ceo:
            parts = t.condition.split(" and frappe.db.get_value(\"Employee\"", 1)
            t.condition = parts[0] + f" and {MGR_NOT_CEO}" + (" and frappe.db.get_value(\"Employee\"" + parts[1] if len(parts) > 1 else "")
        for i, t in enumerate(wf.transitions):
            t.idx = i + 1
        wf.save(ignore_permissions=True)
        for d in waiting:
            frappe.db.set_value("Employee Advance", d, "workflow_state", NEW_FIN, update_modified=False)
        f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step8b_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                            "is_private": 1, "content": json.dumps({"step": "8b", "transitions": before, "scripts": scripts_before, "docs": waiting}, default=str)}).insert(ignore_permissions=True)
        print(f"DONE. Undo data saved as File: {f.file_name}  (to undo: UNDO = True)")
        print("Everyone: refresh the browser (Ctrl+Shift+R).")
    else:
        print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
