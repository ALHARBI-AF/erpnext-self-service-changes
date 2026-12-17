# UNDO STEP 6 - removes the Travel Request approval workflow and everything step 6 added.
# Uses the newest "permission_undo_step6_....json" file that the real run saved (File list, private).
# Travel Requests that are part-way through approval become plain drafts again (nothing is deleted).
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
UNDO_FILE = ""      # leave empty for the newest one, or paste a File name like permission_undo_step6_20261211_101500.json

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

DT = "Travel Request"
if not UNDO_FILE:
    names = frappe.get_all("File", [["file_name", "like", "permission_undo_step6_%.json"], ["file_name", "not like", "%.done.json"]],
                           pluck="file_name", order_by="creation desc", limit=1)
    if not names:
        frappe.throw("No undo file found for step 6")
    UNDO_FILE = names[0]
fdoc = frappe.get_doc("File", {"file_name": UNDO_FILE})
undo = json.loads(fdoc.get_content())
print(f"Undo step 6 from {UNDO_FILE}")

# 1. Workflow
wf = undo["workflow"]
if frappe.db.exists("Workflow", wf):
    pending = frappe.db.count(DT, {"docstatus": 0, "workflow_state": ["not in", ["", "Draft"]]})
    print(f"DEL  workflow '{wf}'" + (f"  ({pending} request(s) part-way through approval become plain drafts)" if pending else ""))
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

# 3. Custom fields (Direct Manager, Workflow State)
for cf in undo["custom_fields"]:
    if frappe.db.exists("Custom Field", cf):
        print(f"DEL  custom field {cf}")
        if not DRY_RUN:
            frappe.delete_doc("Custom Field", cf, ignore_permissions=True)

# 4. HR role permission on Travel Request
PERM_FIELDS = ["select", "read", "write", "create", "delete", "submit", "cancel", "amend", "report", "export",
               "import", "share", "print", "email"]
if undo["hr_perm_before"] and frappe.db.exists("Custom DocPerm", undo["hr_perm_before"]["name"]):
    print(f"PERM {undo['hr_perm_before']['role']} on {DT} back to what it was")
    if not DRY_RUN:
        p = frappe.get_doc("Custom DocPerm", undo["hr_perm_before"]["name"])
        p.update({k: undo["hr_perm_before"].get(k) or 0 for k in PERM_FIELDS})
        p.save(ignore_permissions=True)
elif undo["hr_perm_row"] and frappe.db.exists("Custom DocPerm", undo["hr_perm_row"]):
    print(f"DEL  permission row {undo['hr_perm_row']} (HR role on {DT}, added by step 6)")
    if not DRY_RUN:
        frappe.delete_doc("Custom DocPerm", undo["hr_perm_row"], ignore_permissions=True)
for n in undo["seeded_custom_perms"]:
    if frappe.db.exists("Custom DocPerm", n):
        print(f"DEL  copied standard permission row {n}")
        if not DRY_RUN:
            frappe.delete_doc("Custom DocPerm", n, ignore_permissions=True)

# 5. CEO role
role = undo["role_created"]
for u in undo["ceo_roles_added"]:
    r = frappe.db.get_value("Has Role", {"parent": u, "parenttype": "User", "role": role or "CEO"})
    if r:
        print(f"USER {u}: remove role {role or 'CEO'}")
        if not DRY_RUN:
            ud = frappe.get_doc("User", u)
            ud.set("roles", [x for x in ud.roles if x.role != (role or "CEO")])
            ud.save(ignore_permissions=True)
if role and frappe.db.exists("Role", role):
    others = [x for x in frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent") if x not in undo["ceo_roles_added"]]
    if others:
        print(f"KEEP role {role}: also given to {', '.join(others)} by someone else")
    else:
        print(f"DEL  role {role}")
        if not DRY_RUN:
            frappe.delete_doc("Role", role, ignore_permissions=True, force=True)

# 6. Workflow states / actions that step 6 created and no other workflow uses
for s in undo["states_created"]:
    if frappe.db.exists("Workflow State", s) and not frappe.db.exists("Workflow Document State", {"state": s, "parent": ["!=", wf]}):
        print(f"DEL  workflow state '{s}'")
        if not DRY_RUN:
            frappe.delete_doc("Workflow State", s, ignore_permissions=True, force=True)
for a in undo["actions_created"]:
    if frappe.db.exists("Workflow Action Master", a) and not frappe.db.exists("Workflow Transition", {"action": a, "parent": ["!=", wf]}):
        print(f"DEL  workflow action '{a}'")
        if not DRY_RUN:
            frappe.delete_doc("Workflow Action Master", a, ignore_permissions=True, force=True)

print("Note: requests already shared with managers / the CEO stay shared (read access to those few documents).")
if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
    fdoc.save(ignore_permissions=True)
    print(f"UNDONE. Undo file renamed to {fdoc.file_name} so it is not used twice.")
    print("Everyone: refresh the browser (Ctrl+Shift+R).")
