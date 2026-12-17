# STEP 10h - Customer Group access for the two marketing users
# PREVIEW: DRY_RUN = True, Commit UNTICKED. REAL RUN: DRY_RUN = False, Commit TICKED. UNDO: UNDO = True.
DRY_RUN = True
UNDO = False
USERS = ["marketing.lead@example.com", "marketing.user4@example.com"]
GIVE_TO = ["Sales User", "Sales Manager", "Marketing User"]
DT = "Customer Group"
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

print("=== 1. DIAGNOSIS (read-only) ===")
custom = frappe.db.exists("Custom DocPerm", {"parent": DT})
rows = frappe.get_all("Custom DocPerm" if custom else "DocPerm", {"parent": DT, "permlevel": 0}, ["role", "select", "read", "write"])
print(("Custom" if custom else "Standard") + f" permission rows on {DT}: " + ", ".join(f"{r.role}(sel={r.select} read={r.read} write={r.write})" for r in rows))
for u in USERS:
    if not frappe.db.exists("User", u):
        print(f"{u}: user not found")
        continue
    roles = frappe.get_all("Has Role", {"parent": u, "parenttype": "User"}, pluck="role")
    print(f"\n{u} enabled={frappe.db.get_value('User', u, 'enabled')}")
    print("  roles:", sorted(roles))
    print("  roles that give Customer Group access:", [r.role for r in rows if r.role in roles and (r.read or r.select)] or "NONE")
    ups = frappe.get_all("User Permission", {"user": u}, ["allow", "for_value", "apply_to_all_doctypes", "applicable_for"])
    print("  user permissions:", [f"{p.allow}={p.for_value} (all={p.apply_to_all_doctypes}, for={p.applicable_for or '-'})" for p in ups] or "none")
    try:
        n = len(frappe.get_list(DT, user=u, pluck="name", limit_page_length=0))
    except Exception as e:
        n = "BLOCKED (" + str(e)[:60] + ")"
    print(f"  Customer Groups this user can see: {n} of {frappe.db.count(DT)}")

print("\n=== 2. FIX ===")
if UNDO:
    names = [n for n in frappe.get_all("File", [["file_name", "like", "permission_undo_step10h_%.json"]],
                                       pluck="file_name", order_by="creation desc") if n.startswith("permission_undo_step10h_")][:1]
    if not names:
        frappe.throw("No undo file found for step 10h")
    undo = json.loads(frappe.get_doc("File", {"file_name": names[0]}).get_content())
    for b in undo["rows_before"]:
        print(f"PERM {b['role']} on {DT} back to select={b['select']} read={b['read']}")
        if not DRY_RUN and frappe.db.exists("Custom DocPerm", b["name"]):
            p = frappe.get_doc("Custom DocPerm", b["name"])
            p.select = b["select"]
            p.read = b["read"]
            p.save(ignore_permissions=True)
    for r in undo["rows_created"] + undo["seeded"]:
        if frappe.db.exists("Custom DocPerm", r):
            print(f"DEL  permission row {r} ({frappe.db.get_value('Custom DocPerm', r, 'role')})")
            if not DRY_RUN:
                frappe.delete_doc("Custom DocPerm", r, ignore_permissions=True)
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again." if DRY_RUN else "UNDONE. Refresh the browser (Ctrl+Shift+R).")
else:
    undo = {"step": "10h", "seeded": [], "rows_created": [], "rows_before": []}
    if not custom:
        for r in frappe.get_all("DocPerm", {"parent": DT}, PERM_FIELDS):
            print(f"COPY standard {DT} permission row for {r.role} (needed before changing rows)")
            if not DRY_RUN:
                d = {"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions"}
                d.update(r)
                undo["seeded"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
    for role in GIVE_TO:
        if not frappe.db.exists("Role", role):
            print(f"SKIP role {role} does not exist")
            continue
        src = "Custom DocPerm" if (custom or not DRY_RUN) else "DocPerm"
        row = frappe.get_all(src, {"parent": DT, "role": role, "permlevel": 0, "if_owner": 0}, ["name", "select", "read"])
        if row and row[0].read and row[0].select:
            print(f"KEEP {role} already has select + read on {DT}")
            continue
        print(f"SET  {role}: select + read on {DT}")
        if not DRY_RUN:
            if row:
                undo["rows_before"].append({"name": row[0].name, "role": role, "select": row[0].select, "read": row[0].read})
                p = frappe.get_doc("Custom DocPerm", row[0].name)
                p.select = 1
                p.read = 1
                p.save(ignore_permissions=True)
            else:
                p = frappe.get_doc({"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions",
                                    "role": role, "permlevel": 0, "select": 1, "read": 1, "report": 1})
                p.insert(ignore_permissions=True)
                undo["rows_created"].append(p.name)
    if DRY_RUN:
        print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
    else:
        f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step10h_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                            "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
        print(f"DONE. Undo data saved as File: {f.file_name}")
        for u in USERS:
            if frappe.db.exists("User", u):
                print(f"AFTER {u} can see {len(frappe.get_list(DT, user=u, pluck='name', limit_page_length=0))} Customer Groups")
        print("the two marketing users: refresh the browser (Ctrl+Shift+R).")
