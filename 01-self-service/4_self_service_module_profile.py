# STEP 4 of 4 - self-service users see ONLY the Employee Dashboard in the sidebar.
# Creates module "Self Service", a small "Employee Notice" doctype (HR posts, employees read; Frappe only
# shows a module to users who can read a doctype in it), Module Profile "Self Service Only" that blocks
# every other module, and assigns it to users whose only roles are Employee / Employee Self Service.
# Run step 3 first. Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# (The preview does not create the doctype: creating a table cannot be rolled back.)
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
MODULE = "Self Service"
PROFILE = "Self Service Only"
WS = "Employee Dashboard"
NOTICE = "Employee Notice"
SELF_ROLES = ["Employee", "Employee Self Service", "All", "Guest", "Desk User"]

if not frappe.db.exists("Workspace", WS):
    frappe.throw(f"Workspace {WS} not found. Run step 3 first.")

undo = {"step": 4, "module_created": False, "notice_created": False, "profile_created": False,
        "workspace_old_module": None, "users": {}}
old_module = frappe.db.get_value("Workspace", WS, "module")
if old_module != MODULE:
    print(f"SET  workspace {WS} module {old_module} -> {MODULE}")
    undo["workspace_old_module"] = old_module
    if not DRY_RUN:
        frappe.db.set_value("Workspace", WS, "module", MODULE)

others = [m for m in frappe.get_all("Module Def", pluck="name") if m != MODULE]  # Self Service is never blocked
undo["profile_created"] = not frappe.db.exists("Module Profile", PROFILE)
print(f"SET  module profile {PROFILE}: blocks {len(others)} modules")
if not DRY_RUN:
    # Written directly instead of .save(): saving a Module Profile queues a background job and locks the
    # record, and a run without "Commit" leaves that lock behind. The users are updated below instead.
    if not undo["profile_created"]:
        undo["profile_old_blocks"] = frappe.get_all("Block Module", {"parent": PROFILE, "parenttype": "Module Profile"}, pluck="module")
        frappe.db.delete("Block Module", {"parent": PROFILE, "parenttype": "Module Profile"})
    mp = frappe.new_doc("Module Profile") if undo["profile_created"] else frappe.get_doc("Module Profile", PROFILE)
    mp.module_profile_name = PROFILE
    mp.name = PROFILE
    mp.owner = frappe.session.user
    mp.modified_by = frappe.session.user
    mp.creation = mp.modified = frappe.utils.now()
    mp.set("block_modules", [])
    for m in others:
        mp.append("block_modules", {"module": m})
    if undo["profile_created"]:
        mp.db_insert()
    for i, d in enumerate(mp.block_modules):
        d.idx = i + 1
        d.set_new_name()
        d.owner = d.modified_by = frappe.session.user
        d.creation = d.modified = mp.creation
        d.db_insert()

for u in frappe.get_all("User", {"enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest"]]}, pluck="name"):
    roles = frappe.get_all("Has Role", {"parent": u, "parenttype": "User"}, pluck="role")
    if not roles or [r for r in roles if r not in SELF_ROLES]:
        continue
    if "Employee" not in roles and "Employee Self Service" not in roles:
        continue
    cur = frappe.db.get_value("User", u, ["module_profile", "default_workspace"], as_dict=True)
    if cur.module_profile == PROFILE and cur.default_workspace == WS:
        continue
    print(f"SET  user {u:40} sidebar = Employee Dashboard only")
    undo["users"][u] = cur
    if not DRY_RUN:
        user = frappe.get_doc("User", u)
        user.module_profile = PROFILE
        user.default_workspace = WS
        user.save(ignore_permissions=True)

# Created last on purpose: creating a table commits the database, so everything else must already be done.
if not frappe.db.exists("Module Def", MODULE):
    print(f"ADD  module {MODULE}")
    undo["module_created"] = True
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Module Def", "module_name": MODULE, "custom": 1, "app_name": "hrms"}).insert(ignore_permissions=True)
if not frappe.db.exists("DocType", NOTICE):
    print(f"ADD  doctype {NOTICE}")
    undo["notice_created"] = True
    if not DRY_RUN:
        perms = [{"role": r, "read": 1, "write": 1, "create": 1, "delete": 1} for r in ["System Manager", "HR Manager"]]
        perms += [{"role": r, "read": 1, "write": 0, "create": 0, "delete": 0} for r in ["Employee", "Employee Self Service"]]
        frappe.get_doc({"doctype": "DocType", "name": NOTICE, "module": MODULE, "custom": 1, "autoname": "hash",
            "title_field": "title",
            "fields": [{"fieldname": "title", "label": "Title", "fieldtype": "Data", "reqd": 1, "in_list_view": 1},
                       {"fieldname": "message", "label": "Message", "fieldtype": "Text Editor"}],
            "permissions": perms}).insert(ignore_permissions=True)

if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step4_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("If Commit was not ticked, nothing was saved.")
