# UNDO STEP 17 - removes "Employee Request" and puts back what step 17 changed.
# Uses the newest "permission_undo_step17_....json" file that the real run saved (File list, private).
# Stock Entries and Material Requests that were created stay: they are real stock and purchasing documents.
# The employee requests themselves ARE deleted, so a real undo stops if there are any, unless DELETE_REQUESTS = True.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
DELETE_REQUESTS = False
UNDO_FILE = ""      # leave empty for the newest one, or paste a File name like permission_undo_step17_20261213_101500.json

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not UNDO_FILE:
    names = frappe.get_all("File", [["file_name", "like", "permission_undo_step17%.json"], ["file_name", "not like", "%.done.json"]], pluck="file_name", order_by="creation desc", limit=1)
    if not names:
        frappe.throw("No undo file found for step 17")
    UNDO_FILE = names[0]
fdoc = frappe.get_doc("File", {"file_name": UNDO_FILE})
undo = json.loads(fdoc.get_content())
print(f"Undo step 17 from {UNDO_FILE}")
if "workspaces" not in undo:
    frappe.throw("This undo file is from the earlier version of step 17 (department coordinators). Use the undo script that came with it.")
DT = undo["doctypes"][0]
WS = "Employee Dashboard"

n = frappe.db.count(DT) if frappe.db.exists("DocType", DT) else 0
print(f"{n} employee request(s) will be deleted for good" + (" (export the list first if you need it)" if n else ""))
if n and not DELETE_REQUESTS:
    print("STOP set DELETE_REQUESTS = True to allow that")
    if not DRY_RUN:
        frappe.throw(f"There are {n} employee requests. Set DELETE_REQUESTS = True if they may be deleted. Nothing was changed.")

def remove(dt, name, why=""):
    if frappe.db.exists(dt, name):
        print(f"DEL  {dt} '{name}'{why}")
        if not DRY_RUN:
            frappe.delete_doc(dt, name, ignore_permissions=True, force=True)

# 1. Dashboard: take out only what step 17 added
ws = frappe.get_doc("Workspace", WS)
print(f"DEL  'Request Supplies' from {WS}")
if not DRY_RUN:
    content = json.loads(ws.content or "[]")
    content = [b for b in content if b.get("id") not in ("er17sc", "er17card") and (b.get("data") or {}).get("shortcut_name") != "Request Supplies"]
    keep = []
    for l in ws.links:
        if l.type == "Link" and l.link_to == DT:
            for k in keep[::-1]:
                if k.type == "Card Break":
                    k.link_count = max((k.link_count or 1) - 1, 0)
                    break
            continue
        keep.append(l)
    if not [l for l in keep if l.type == "Link" and l.label == "Requests"]:
        out = []
        for i, l in enumerate(keep):
            last = i + 1 == len(keep) or keep[i + 1].type == "Card Break"
            if l.type == "Card Break" and l.label == "Requests" and last:
                continue
            out.append(l)
        keep = out
    ws.content = json.dumps(content, ensure_ascii=False)
    ws.set("links", keep)
    ws.set("shortcuts", [s for s in ws.shortcuts if s.link_to != DT])
    ws.save(ignore_permissions=True)

# 2. Stores page, workflow, scripts, fields
for w in undo["workspaces"]:
    remove("Workspace", w)
remove("Workflow", undo["workflow"])
for s in undo["server_scripts"]:
    remove("Server Script", s)
for s in undo["client_scripts"]:
    remove("Client Script", s)
for b in undo["old_office_storage"]:
    if not DRY_RUN and frappe.db.exists("Branch", b):
        frappe.db.set_value("Branch", b, "office_storage", undo["old_office_storage"][b])
for b in undo.get("old_location_stores") or {}:
    if not DRY_RUN and frappe.db.exists("Branch", b):
        frappe.db.set_value("Branch", b, "supplies_store", undo["old_location_stores"][b])
for c in undo["old_stores"]:
    if not DRY_RUN and frappe.db.exists("Company", c):
        frappe.db.set_value("Company", c, "supplies_store", undo["old_stores"][c])
# clear the request number on stock/purchase documents (a later re-install starts numbering again; the Stock Entry remarks keep it)
for dt in ["Material Request", "Stock Entry"]:
    if not DRY_RUN and frappe.db.exists("Custom Field", {"dt": dt, "fieldname": "employee_request"}):
        for x in frappe.get_all(dt, {"employee_request": ["is", "set"]}, pluck="name", limit_page_length=0):
            frappe.db.set_value(dt, x, "employee_request", None, update_modified=False)
for c in undo["custom_fields"]:
    remove("Custom Field", c)

# 3. Shares, notifications and requests, then the doctypes
if not DRY_RUN:
    # shares first: deleting a share needs its request to still exist
    for dt, field in [("DocShare", "share_doctype"), ("Notification Log", "document_type")]:
        for x in frappe.get_all(dt, {field: DT}, pluck="name", limit_page_length=0):
            frappe.delete_doc(dt, x, ignore_permissions=True, force=True)
    if n:
        for r in frappe.get_all(DT, pluck="name", limit_page_length=0):
            frappe.delete_doc(DT, r, ignore_permissions=True, force=True)
    if frappe.db.exists("DocType", undo["doctypes"][2]):
        for x in frappe.get_all(undo["doctypes"][2], pluck="name", limit_page_length=0):
            frappe.delete_doc(undo["doctypes"][2], x, ignore_permissions=True, force=True)
for d in undo["doctypes"]:
    remove("DocType", d)

# 4. Roles and the Arabic role name
pairs = [x for x in undo["roles_added"] if x[1] not in undo["roles_created"]]
for r in undo["roles_created"]:
    for u in frappe.get_all("Has Role", {"role": r, "parenttype": "User"}, pluck="parent"):
        pairs.append([u, r])
for p in pairs:
    print(f"USER {p[0]}: remove role {p[1]}")
    if not DRY_RUN:
        ud = frappe.get_doc("User", p[0])
        keep = []
        for x in ud.roles:
            if x.role != p[1]:
                keep.append(x)
        ud.set("roles", keep)
        ud.save(ignore_permissions=True)
for r in undo["roles_created"]:
    remove("Role", r)
if undo["translation"]:
    for t in frappe.get_all("Translation", {"language": "ar", "source_text": undo["translation"]}, pluck="name"):
        remove("Translation", t)

# 5. Workflow states / actions step 17 created that no other workflow uses
for s in undo["states_created"]:
    if not frappe.db.exists("Workflow Document State", {"state": s, "parent": ["!=", undo["workflow"]]}):
        remove("Workflow State", s)
for a in undo["actions_created"]:
    if not frappe.db.exists("Workflow Transition", {"action": a, "parent": ["!=", undo["workflow"]]}):
        remove("Workflow Action Master", a)

if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
    fdoc.save(ignore_permissions=True)
    print(f"UNDONE. Undo file renamed to {fdoc.file_name} so it is not used twice.")
    print("Everyone: refresh the browser (Ctrl+Shift+R).")
    print("Wait about a minute before you install step 17 again or make new requests: ERPNext still cleans up in the background.")
