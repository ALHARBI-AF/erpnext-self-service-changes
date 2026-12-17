# UNDO STEP 18 - removes the Expense Claim Approval workflow and puts back what step 18 changed.
# Uses the newest "permission_undo_step18_....json" file that the real run saved (File list, private).
# Expense claims are never deleted. Claims already approved stay approved. The old "Expense Claim Workflow" is switched back on.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
UNDO_FILE = ""      # leave empty for the newest one, or paste a File name like permission_undo_step18_20261212_101500.json

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

DT = "Expense Claim"
if not UNDO_FILE:
    # (in LIKE, "_" matches any character, so also filter in Python: skip step 18a/8b files)
    names = [n for n in frappe.get_all("File", [["file_name", "like", "permission_undo_step18%.json"], ["file_name", "not like", "%.done.json"]],
                                       pluck="file_name", order_by="creation desc") if n.startswith("permission_undo_step18_")][:1]
    if not names:
        frappe.throw("No undo file found for step 18")
    UNDO_FILE = names[0]
fdoc = frappe.get_doc("File", {"file_name": UNDO_FILE})
undo = json.loads(fdoc.get_content())
print(f"Undo step 18 from {UNDO_FILE}")

# 1. Workflow
wf = undo["workflow"]
if frappe.db.exists("Workflow", wf):
    print(f"DEL  workflow '{wf}'")
    if not DRY_RUN:
        frappe.delete_doc("Workflow", wf, ignore_permissions=True)
for w in undo["deactivated_workflows"]:
    if frappe.db.exists("Workflow", w):
        print(f"ON   workflow '{w}' switched back on")
        if not DRY_RUN:
            frappe.db.set_value("Workflow", w, "is_active", 1)

# 2. Server scripts
for s in undo["server_scripts"]:
    if frappe.db.exists("Server Script", s):
        print(f"DEL  server script '{s}'")
        if not DRY_RUN:
            frappe.delete_doc("Server Script", s, ignore_permissions=True)

# 3. Workflow state of older claims back to what it was
n = 0
for name, old in undo["workflow_state_before"].items():
    if frappe.db.exists(DT, name):
        n += 1
        if not DRY_RUN:
            frappe.db.set_value(DT, name, "workflow_state", old, update_modified=False)
print(f"SET  {n} older claim(s) back to their old workflow state")
waiting = frappe.db.count(DT, {"docstatus": 0, "workflow_state": ["like", "Pending%"]})
if waiting:
    print(f"NOTE {waiting} claim(s) are still waiting for approval under the new workflow. After undo, move them to a state of the old workflow (for example Draft) by hand.")

# 4. Custom field Workflow State (only if step 18 added it)
for cf in undo["custom_fields"]:
    if frappe.db.exists("Custom Field", cf):
        print(f"DEL  field {cf}")
        if not DRY_RUN:
            frappe.delete_doc("Custom Field", cf, ignore_permissions=True)

# 5. Permission rows
PERM_FIELDS = ["select", "read", "write", "create", "delete", "submit", "cancel", "amend", "report", "export",
               "import", "share", "print", "email"]
for b in undo["perm_rows_before"]:
    if frappe.db.exists("Custom DocPerm", b["name"]):
        print(f"PERM {b['role']} level {b['permlevel']} on {DT} back to what it was")
        if not DRY_RUN:
            p = frappe.get_doc("Custom DocPerm", b["name"])
            p.update({k: b.get(k) or 0 for k in PERM_FIELDS})
            p.save(ignore_permissions=True)
for r in undo["perm_rows_created"]:
    if frappe.db.exists("Custom DocPerm", r):
        print(f"DEL  permission row {r} ({frappe.db.get_value('Custom DocPerm', r, 'role')}, added by step 18)")
        if not DRY_RUN:
            frappe.delete_doc("Custom DocPerm", r, ignore_permissions=True)

# 6. Workflow states / actions that step 18 created and no other workflow uses
for s in undo["states_created"]:
    if frappe.db.exists("Workflow State", s) and not frappe.db.exists("Workflow Document State", {"state": s, "parent": ["!=", wf]}) \
            and not frappe.db.exists(DT, {"workflow_state": s}):
        print(f"DEL  workflow state '{s}'")
        if not DRY_RUN:
            frappe.delete_doc("Workflow State", s, ignore_permissions=True, force=True)
for a in undo["actions_created"]:
    if frappe.db.exists("Workflow Action Master", a) and not frappe.db.exists("Workflow Transition", {"action": a, "parent": ["!=", wf]}):
        print(f"DEL  workflow action '{a}'")
        if not DRY_RUN:
            frappe.delete_doc("Workflow Action Master", a, ignore_permissions=True, force=True)

print("Note: claims already shared with approvers stay shared (access to those few documents only).")
if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
    fdoc.save(ignore_permissions=True)
    print(f"UNDONE. Undo file renamed to {fdoc.file_name} so it is not used twice.")
    print("Everyone: refresh the browser (Ctrl+Shift+R).")
