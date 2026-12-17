# UNDO STEP 10b - removes the Marketing restriction, the "Our Company" fields, the Contract access row
# and the "Marketing User" role, using the newest "permission_undo_step10b_....json" file.
# Note: removing the "Our Company" field also removes the company values typed into it since step 10b.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
UNDO_FILE = ""      # leave empty for the newest one, or paste a File name like permission_undo_step10b_20261212_101500.json

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not UNDO_FILE:
    names = [n for n in frappe.get_all("File", [["file_name", "like", "permission_undo_step10b_%.json"]],
                                       pluck="file_name", order_by="creation desc") if n.startswith("permission_undo_step10b_")][:1]
    if not names:
        frappe.throw("No undo file found for step 10b")
    UNDO_FILE = names[0]
undo = json.loads(frappe.get_doc("File", {"file_name": UNDO_FILE}).get_content())
print(f"Undo step 10b from {UNDO_FILE}")

# 1. restriction scripts
for s in undo["server_scripts"]:
    if frappe.db.exists("Server Script", s):
        print(f"DEL  restriction '{s}'")
        if not DRY_RUN:
            frappe.delete_doc("Server Script", s, ignore_permissions=True)

# 2. "Our Company" fields (contract values go with the field)
for cf in undo["custom_fields"]:
    if frappe.db.exists("Custom Field", cf):
        print(f"DEL  field {cf}")
        if not DRY_RUN:
            frappe.delete_doc("Custom Field", cf, ignore_permissions=True)

# 3. Contract permission rows
for r in undo["perm_rows_created"] + undo["seeded_custom_perms"]:
    if frappe.db.exists("Custom DocPerm", r):
        print(f"DEL  Contract permission row {r} ({frappe.db.get_value('Custom DocPerm', r, 'role')}, added by step 10b)")
        if not DRY_RUN:
            frappe.delete_doc("Custom DocPerm", r, ignore_permissions=True)

# 4. roles from users, then the roles themselves
for u in undo.get("full_roles_added", []):
    if frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": "Marketing Full Access"}):
        print(f"DEL  Marketing Full Access from {u}")
        if not DRY_RUN:
            ud = frappe.get_doc("User", u)
            ud.set("roles", [r for r in ud.roles if r.role != "Marketing Full Access"])
            ud.save(ignore_permissions=True)
if undo.get("full_role_created") and frappe.db.exists("Role", undo["full_role_created"]):
    if frappe.get_all("Has Role", {"role": undo["full_role_created"], "parenttype": "User", "parent": ["not in", undo["full_roles_added"] or ["-"]]}):
        print("KEEP role 'Marketing Full Access': it was also given by hand to other users. Remove it from them first.")
    else:
        print("DEL  role 'Marketing Full Access'")
        if not DRY_RUN:
            frappe.delete_doc("Role", undo["full_role_created"], ignore_permissions=True, force=True)
role = "Marketing User"
for u in undo["roles_added"]:
    if frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": role}):
        print(f"DEL  {role} from {u}")
        if not DRY_RUN:
            ud = frappe.get_doc("User", u)
            ud.set("roles", [r for r in ud.roles if r.role != role])
            ud.save(ignore_permissions=True)
if undo["role_created"] and frappe.db.exists("Role", undo["role_created"]):
    others = [u for u in frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent") if u not in undo["roles_added"]]
    if others:
        print(f"KEEP role '{role}': it was also given by hand to {', '.join(others)}. Remove it from them first, then run the undo again.")
    else:
        print(f"DEL  role '{role}'")
        if not DRY_RUN:
            frappe.delete_doc("Role", role, ignore_permissions=True, force=True)

if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    print("DONE. Everyone: refresh the browser (Ctrl+Shift+R).")
