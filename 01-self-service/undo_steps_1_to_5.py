# UNDO one step (run in reverse order: 5, 4, 3, 2, 1).
# Uses the newest "permission_undo_step<N>_....json" file that the real run saved (File list, private).
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
STEP = 4            # which step to undo: 5, 4, 3, 2 or 1
UNDO_FILE = ""      # leave empty for the newest one, or paste a File name like permission_undo_step2_20261210_101500.json

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
if not UNDO_FILE:
    names = frappe.get_all("File", [["file_name", "like", f"permission_undo_step{STEP}_%.json"], ["file_name", "not like", "%.done.json"]], pluck="file_name", order_by="creation desc", limit=1)
    if not names:
        frappe.throw(f"No undo file found for step {STEP}")
    UNDO_FILE = names[0]
fdoc = frappe.get_doc("File", {"file_name": UNDO_FILE})
undo = json.loads(fdoc.get_content())
print(f"Undo step {undo['step']} from {UNDO_FILE}")

def restore_perms(saved):
    for dt, rows in saved.items():
        now = frappe.get_all("Custom DocPerm", {"parent": dt}, pluck="name")
        if not now and not rows:
            continue
        print(f"PERM {dt:34} {len(now)} row(s) now -> {len(rows)} before" + ("  (back to standard)" if not rows else ""))
        if DRY_RUN:
            continue
        for n in now:
            frappe.delete_doc("Custom DocPerm", n, ignore_permissions=True)
        for r in rows:
            d = {"doctype": "Custom DocPerm", "parent": dt, "parenttype": "DocType", "parentfield": "permissions"}
            d.update({k: r.get(k) for k in PERM_FIELDS})
            frappe.get_doc(d).insert(ignore_permissions=True)

if undo["step"] in (1, 2):
    restore_perms(undo["custom_docperm"])
if undo["step"] == 1:
    for name in undo["user_permissions"]:
        if frappe.db.exists("User Permission", name):
            print(f"DEL  user permission {name}")
            if not DRY_RUN:
                frappe.delete_doc("User Permission", name, ignore_permissions=True)
    users = set(undo["roles_added"]) | set(undo["default_workspace"])
    for u in users:
        user = frappe.get_doc("User", u)
        if u in undo["roles_added"]:
            print(f"USER {u:40} remove Employee role")
            if not DRY_RUN:
                user.set("roles", [r for r in user.roles if r.role != "Employee"])
        if u in undo["default_workspace"]:
            print(f"USER {u:40} default workspace -> {undo['default_workspace'][u] or '(none)'}")
            if not DRY_RUN:
                user.default_workspace = undo["default_workspace"][u]
        if not DRY_RUN:
            user.save(ignore_permissions=True)
if undo["step"] == 3:
    print("WORKSPACE Employee Dashboard -> " + ("previous version" if undo["old_workspace"] else "deleted (did not exist before)"))
    for n in undo.get("report_roles_added", []):
        print(f"DEL  role on report Employee Leave Balance ({frappe.db.get_value('Has Role', n, 'role')})")
        if not DRY_RUN:
            frappe.delete_doc("Has Role", n, ignore_permissions=True, force=True)
    if not DRY_RUN:
        if frappe.db.exists("Workspace", "Employee Dashboard"):
            frappe.delete_doc("Workspace", "Employee Dashboard", ignore_permissions=True, force=True)
        if undo["old_workspace"]:
            frappe.get_doc(undo["old_workspace"]).insert(ignore_permissions=True)
if undo["step"] == 5:
    for u, n in undo["defaults_added"].items():
        if frappe.db.exists("DefaultValue", n):
            print(f"DEL  default company of {u}")
            if not DRY_RUN:
                frappe.delete_doc("DefaultValue", n, ignore_permissions=True, force=True)
                frappe.get_doc("User", u).save(ignore_permissions=True)
if undo["step"] == 4:
    for u, old in undo["users"].items():
        print(f"USER {u:40} sidebar back to normal")
        if not DRY_RUN:
            user = frappe.get_doc("User", u)
            user.module_profile = old["module_profile"]
            user.default_workspace = old["default_workspace"]
            if not old["module_profile"]:
                user.set("block_modules", [])
            user.save(ignore_permissions=True)
    if undo["workspace_old_module"]:
        print(f"WORKSPACE module -> {undo['workspace_old_module']}")
        if not DRY_RUN:
            frappe.db.set_value("Workspace", "Employee Dashboard", "module", undo["workspace_old_module"])
    if undo.get("profile_old_blocks") is not None:
        print("PROFILE Self Service Only -> previous blocked modules")
        if not DRY_RUN:
            for bm in frappe.get_all("Block Module", {"parent": "Self Service Only", "parenttype": "Module Profile"}, pluck="name"):
                frappe.delete_doc("Block Module", bm, ignore_permissions=True, force=True)
            mp = frappe.get_doc("Module Profile", "Self Service Only")
            for i, m in enumerate(undo["profile_old_blocks"]):
                d = mp.append("block_modules", {"module": m, "idx": i + 1})
                d.set_new_name()
                d.owner = d.modified_by = frappe.session.user
                d.creation = d.modified = frappe.utils.now()
                d.db_insert()
    for flag, dt, name in [("profile_created", "Module Profile", "Self Service Only"),
                           ("notice_created", "DocType", "Employee Notice"),
                           ("module_created", "Module Def", "Self Service")]:
        if undo[flag] and frappe.db.exists(dt, name):
            print(f"DEL  {dt} {name}")
            if not DRY_RUN:
                frappe.delete_doc(dt, name, ignore_permissions=True, force=True)

if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
    fdoc.save(ignore_permissions=True)
    print("UNDONE. (If Commit was not ticked, nothing was changed.)")
