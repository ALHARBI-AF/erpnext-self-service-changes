# STEP 8c - Rename the step "Pending Finance Approval" to "Pending Finance Review" on Employee Advance.
# Works whatever state step 8 / 8b are in. Finance still gives the final approval. Nothing else changes.
# It also prints the current petty cash path, so you can see whether 8b ("manager always first") is in place.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: UNDO = True (renames it back).
DRY_RUN = True
UNDO = False
WORKFLOW_NAME = "Employee Advance Approval"
SCRIPTS = ["Employee Advance - Share With Next Approver", "Employee Advance - Only Submit Through Workflow"]

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not frappe.db.exists("Workflow", WORKFLOW_NAME):
    frappe.throw(f"Workflow '{WORKFLOW_NAME}' not found. Run step 8 first.")
OLD = "Pending Finance Review" if UNDO else "Pending Finance Approval"
NEW = "Pending Finance Approval" if UNDO else "Pending Finance Review"
OLD_MSG = "is waiting for Finance review" if UNDO else "is waiting for Finance approval"
NEW_MSG = "is waiting for Finance approval" if UNDO else "is waiting for Finance review"
wf = frappe.get_doc("Workflow", WORKFLOW_NAME)

# Read-only: show the petty cash path as it is now
send = [t for t in wf.transitions if t.state == "Draft"]
skip = [t for t in send if t.next_state in (OLD, NEW)]
print("NOW  petty cash when the manager is the CEO: " + ("skips the manager (8b NOT applied)" if skip else "goes to the manager first (8b applied)"))

n_states = len([s for s in wf.states if s.state == OLD])
n_trans = len([t for t in wf.transitions if OLD in (t.state, t.next_state)])
waiting = frappe.get_all("Employee Advance", {"docstatus": 0, "workflow_state": OLD}, pluck="name")
scripts = [s for s in SCRIPTS if frappe.db.exists("Server Script", s) and OLD in (frappe.db.get_value("Server Script", s, "script") or "")]
if not (n_states or n_trans or waiting or scripts):
    print(f"NOTHING TO DO: no '{OLD}' left. The step is already called '{NEW}'.")
else:
    print(f"RENAME '{OLD}' -> '{NEW}': {n_states} state row, {n_trans} transition(s)")
    for d in waiting:
        print(f"MOVE   {d} (waiting for Finance) to '{NEW}'")
    for s in scripts:
        print(f"CHANGE server script '{s}': step name updated")
    if not DRY_RUN:
        if not frappe.db.exists("Workflow State", NEW):
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": NEW, "style": "Warning"}).insert(ignore_permissions=True)
        for s in wf.states:
            if s.state == OLD:
                s.state = NEW
        for t in wf.transitions:
            if t.state == OLD:
                t.state = NEW
            if t.next_state == OLD:
                t.next_state = NEW
        wf.save(ignore_permissions=True)
        for s in scripts:
            ss = frappe.get_doc("Server Script", s)
            ss.script = ss.script.replace(OLD, NEW).replace(OLD_MSG, NEW_MSG)
            ss.save(ignore_permissions=True)
        for d in waiting:
            frappe.db.set_value("Employee Advance", d, "workflow_state", NEW, update_modified=False)
        print("DONE. Refresh the browser (Ctrl+Shift+R). To reverse: UNDO = True.")
    else:
        print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
