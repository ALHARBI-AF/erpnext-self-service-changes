# STEP 17b - turns the installed step 17 ("Employee Request") into "Purchase Request", with a shorter flow. Run it on a system where step 17 is already applied.
#   Employee sends -> Direct Manager (Reports To) approves or rejects
#   -> Office Manager (مدير المكتب) of the employee's office (Branch) decides:
#        "Issue from Office"   everything is here: the request is Delivered
#        "Send to Purchasing"  creates a Material Request in Buying. If the office has only part of it, the office manager chooses:
#              1. issue what we have now, buy the rest     2. buy the rest, deliver everything together     3. buy everything
#        "Reject"
#   -> when the goods arrive the office manager gets a bell and presses "Mark as Delivered".
# The Stores step and its page are gone. The role "Supplies Storekeeper" stays but opens nothing any more.
# Office without an office manager yet: after the direct manager approves, everything goes straight to Purchasing.
#   Later: User > give the role "Office Manager"; Employee > set the Branch. Waiting requests follow within an hour. No script needed.
# Employee without a direct manager (or whose direct manager IS the office manager): goes straight to the office manager.
# Lines without an Item Code go to Purchasing as the general item below, with the text in the Description. Purchasing can put the right Item there.
# Existing requests are kept, with their old numbers (ER-...). New ones are numbered PR-2026-00001 ...
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# To go back to the step 17 of before: UNDO = True (preview first, the same way). To remove step 17 completely: this UNDO first, then the step 17 undo.
DRY_RUN = True
UNDO = False
OFFICE_MANAGERS = ["office.manager@example.com"]     # logins that must have the role "Office Manager". Each one covers the office (Branch) on their Employee record.
#   If such a login has a Role Profile, ERPNext throws away every role that is not in the profile. Then this script takes the profile off that login and keeps all its roles.
GENERAL_ITEM = "Office Supplies"      # Item Code used for lines without an Item Code. Created as a non-stock item if it does not exist.

OLD = "Employee Request"
OLD_CHILD = "Employee Request Item"
OLD_WF = "Employee Request Approval"
DT = "Purchase Request"
CHILD = "Purchase Request Item"
WF = "Purchase Request Approval"
LIST = "Supply Item"
WS = "Employee Dashboard"
OLD_PAGES = ["Supplies Store", "Office Supplies"]
PAGE = "Purchase Requests"            # sidebar page for the office managers
OFFICE_ROLE = "Office Manager"
STORE_ROLE = "Supplies Storekeeper"
PROC_ROLES = ["Purchase User", "Purchase Manager"]
OLD_SCRIPTS = ["Employee Request - Rules and Stock", "Employee Request - Share and Notify", "Employee Request - Merge", "Employee Request - Stock Check",
               "Employee Request - Refresh Approvers", "Employee Request - Goods Arrived"]
OLD_CLIENT = ["Employee Request - Form", "Employee Request - List"]
SCRIPTS = {"rules": "Purchase Request - Rules and Stock", "after": "Purchase Request - Share and Notify", "merge": "Purchase Request - Merge",
           "stock": "Purchase Request - Stock Check", "sync": "Purchase Request - Refresh Approvers", "receipt": "Purchase Request - Goods Arrived"}
CLIENT = {"Form": "Purchase Request - Form", "List": "Purchase Request - List"}
API = "merge_purchase_requests"
API_STOCK = "purchase_request_stock"
UNDO_PREFIX = "permission_undo_purchase_request_"
OPT_NOW = "Issue now, buy the rest"
OPT_TOGETHER = "Buy the rest, deliver together"
OPT_ALL = "Buy everything"

S_DRAFT = "Draft"
S_MGR = "Pending Manager Approval"
S_OFFICE = "Pending Office Manager"
S_PROC = "Sent to Purchasing"
S_DONE = "Delivered"
S_MERGED = "Merged"
S_NO = "Rejected"
S_CANCEL = "Cancelled"

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

def plain(d):
    # a saved document without its database details, ready to be inserted again
    out = {}
    for k in d:
        if k in ["name", "owner", "creation", "modified", "modified_by", "parent", "parentfield", "parenttype", "idx", "docstatus", "__islocal", "__unsaved"] or k.startswith("_"):
            continue
        out[k] = [plain(x) for x in d[k]] if isinstance(d[k], list) else d[k]
    return out

def undo_files():
    return frappe.get_all("File", [["file_name", "like", "permission_undo_purchase_request_%.json"], ["file_name", "not like", "%.done.json"]], pluck="file_name", order_by="creation desc", limit=1)

def remove(dt, name):
    if frappe.db.exists(dt, name):
        frappe.delete_doc(dt, name, ignore_permissions=True, force=True)

def relabel(ws_name, doctype, old_label, new_label):
    # renames only our shortcut and link on the dashboard, everything else stays
    ws = frappe.get_doc("Workspace", ws_name)
    content = json.loads(ws.content or "[]")
    for b in content:
        if b.get("type") == "shortcut" and (b.get("data") or {}).get("shortcut_name") == old_label:
            b["data"]["shortcut_name"] = new_label
    for row in list(ws.shortcuts) + list(ws.links):
        if row.link_to == doctype and row.label == old_label:
            row.label = new_label
    ws.content = json.dumps(content, ensure_ascii=False)
    ws.save(ignore_permissions=True)

stops = []
half = undo_files()      # a saved undo file that was not used: either applied, or an earlier run stopped half way

# =====================================================================================================================
if UNDO:
    if not half:
        frappe.throw("No undo file found for step 17b, so there is nothing to undo.")
    fdoc = frappe.get_doc("File", {"file_name": half[0]})
    undo = json.loads(fdoc.get_content())
    cur = DT if frappe.db.exists("DocType", DT) else OLD
    n_new = frappe.db.count(cur, {"workflow_state": S_PROC}) if frappe.db.exists("Workflow State", S_PROC) else 0
    print(f"Undo step 17b from {half[0]}")
    print(f"NAME '{DT}' becomes '{OLD}' again. All {frappe.db.count(cur)} requests are kept.")
    print(f"MOVE {n_new} request(s) 'Sent to Purchasing' go to 'With Procurement' (Stores issues them)")
    print("BACK scripts, workflow, pages 'Supplies Store' and 'Office Supplies', permissions, dashboard names of step 17")
    print("KEEP Material Requests and Stock Entries that were created")
    for x in undo.get("managers", []):
        print(f"USER {x[0]}: back to the roles of before" + (f" (Role Profile '{x[1]}')" if x[1] else ""))
    if DRY_RUN:
        print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
    else:
        for x in list(SCRIPTS.values()):
            remove("Server Script", x)
        for x in list(CLIENT.values()):
            remove("Client Script", x)
        remove("Workflow", WF)
        remove("Workspace", PAGE)
        if frappe.db.exists("DocType", DT):
            frappe.rename_doc("DocType", DT, OLD, force=True, show_alert=False)
        if frappe.db.exists("DocType", CHILD):
            frappe.rename_doc("DocType", CHILD, OLD_CHILD, force=True, show_alert=False)
        for d in undo["doctypes"]:
            x = frappe.get_doc("DocType", d["name"])
            x.autoname = d["autoname"]
            x.set("fields", d["fields"])
            x.set("permissions", d["permissions"])
            x.save(ignore_permissions=True)
        for r in undo["requests"]:       # moved by this step and not touched since: back to where they were
            if r[1] != r[2] and frappe.db.get_value(OLD, r[0], "workflow_state") == r[2]:
                frappe.db.set_value(OLD, r[0], "workflow_state", r[1], update_modified=False)
        for r in frappe.get_all(OLD, {"workflow_state": S_PROC}, pluck="name", limit_page_length=0):
            frappe.db.set_value(OLD, r, "workflow_state", "With Procurement", update_modified=False)
        for c in undo["custom_fields"]:
            if frappe.db.exists("Custom Field", c["name"]):
                frappe.db.set_value("Custom Field", c["name"], {"label": c["label"], "description": c["description"]})
        for d in undo["workspaces"] + undo["workflow"] + undo["scripts"]:
            key = d["name"]
            if not frappe.db.exists(d["doctype"], key):
                new = plain(d)
                new["doctype"] = d["doctype"]
                new["__newname"] = key
                new["name"] = key
                frappe.get_doc(new).insert(ignore_permissions=True)
        relabel(WS, OLD, "Purchase Request", "Request Supplies")
        for x in undo["states_created"]:
            if not frappe.db.exists("Workflow Document State", {"state": x}):
                remove("Workflow State", x)
        for x in undo["actions_created"]:
            if not frappe.db.exists("Workflow Transition", {"action": x}):
                remove("Workflow Action Master", x)
        if undo["item_created"] and not frappe.db.exists("Material Request Item", {"item_code": undo["item_created"]}) and not frappe.db.exists("Purchase Order Item", {"item_code": undo["item_created"]}):
            remove("Item", undo["item_created"])
        for x in undo.get("managers", []):
            if frappe.db.exists("User", x[0]):
                ud = frappe.get_doc("User", x[0])
                if not x[2]:
                    ud.set("roles", [z for z in ud.roles if z.role != OFFICE_ROLE])
                if x[1] and not ud.role_profile_name and frappe.db.exists("Role Profile", x[1]):
                    ud.role_profile_name = x[1]
                ud.save(ignore_permissions=True)
        fdoc.file_name = half[0].replace(".json", ".done.json")
        fdoc.save(ignore_permissions=True)
        print("UNDONE. Everyone: refresh the browser (Ctrl+Shift+R).")

# =====================================================================================================================
else:
    has_old = bool(frappe.db.exists("DocType", OLD))
    has_new = bool(frappe.db.exists("DocType", DT))
    resume = bool(half) and not frappe.db.exists("Client Script", CLIENT["List"])
    if not resume:
        if has_new:
            stops.append(f"'{DT}' already exists. Step 17b was already applied.")
        elif not has_old:
            stops.append("step 17 (Employee Request) is not installed here. Run step 17 first.")
        else:
            for x in OLD_SCRIPTS:
                if not frappe.db.exists("Server Script", x):
                    stops.append(f"server script '{x}' not found. This needs the newest version of step 17 (with office managers).")
        if frappe.db.exists("Workspace", PAGE):
            stops.append(f"a page '{PAGE}' already exists")
    else:
        print("NOTE an earlier run stopped half way. This run finishes it.")
    cur = DT if has_new else OLD

    # office managers: do the listed logins really have the role, and will they keep it?
    give = []            # [login, its Role Profile, has the role already]
    for u in OFFICE_MANAGERS:
        if not frappe.db.get_value("User", u, "enabled"):
            stops.append(f"OFFICE_MANAGERS: login {u} not found or disabled")
            continue
        if not frappe.db.exists("Employee", {"user_id": u, "status": "Active", "branch": ["is", "set"]}):
            stops.append(f"OFFICE_MANAGERS: {u} has no active Employee record with a Branch, so they would get no requests. Set it on the Employee record first")
            continue
        prof = frappe.db.get_value("User", u, "role_profile_name")
        safe = not prof or bool(frappe.db.exists("Has Role", {"parent": prof, "parenttype": "Role Profile", "role": OFFICE_ROLE}))
        has = bool(frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": OFFICE_ROLE}))
        if not has or not safe:
            give.append([u, None if safe else prof, has])
            print(f"USER {u}: " + ("has the role" if has else "does NOT have the role") + f" '{OFFICE_ROLE}'. This script " + ("keeps it" if has else "gives it")
                  + ("" if safe else f", and takes the Role Profile '{prof}' off this login, because it would remove the role again. All other roles stay"))
    for u in frappe.get_all("Has Role", {"role": OFFICE_ROLE, "parenttype": "User"}, pluck="parent"):
        prof = frappe.db.get_value("User", u, "role_profile_name")
        if u not in OFFICE_MANAGERS and prof and not frappe.db.exists("Has Role", {"parent": prof, "parenttype": "Role Profile", "role": OFFICE_ROLE}):
            print(f"WARN {u} is an office manager, but loses the role the next time the User is saved (Role Profile '{prof}'). Add this login to OFFICE_MANAGERS")
    for x in stops:
        print(f"STOP {x}")
    if stops and not DRY_RUN:
        frappe.throw(f"{len(stops)} problem(s) marked STOP. Nothing was changed.<br>" + "<br>".join(stops))

    # ---------- 1. Who approves what ----------
    oms = {}             # office: its office managers
    for u in frappe.get_all("Has Role", {"role": OFFICE_ROLE, "parenttype": "User"}, pluck="parent", order_by="creation") + [x[0] for x in give]:
        if frappe.db.get_value("User", u, "enabled"):
            for b in frappe.get_all("Employee", {"user_id": u, "status": "Active", "branch": ["is", "set"]}, pluck="branch"):
                if u not in oms.get(b, []):
                    oms.setdefault(b, []).append(u)
    for b in oms:
        print(f"OFFICE {b}: office manager {', '.join(oms[b])}")
    bosses = {}          # employee: login of the direct manager
    owners = {}
    offices = {}
    none = {}
    for e in frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, ["name", "employee_name", "user_id", "branch", "reports_to"], order_by="name", limit_page_length=0):
        mu = frappe.db.get_value("Employee", e.reports_to, "user_id") if e.reports_to else None
        if mu and mu != e.user_id and frappe.db.get_value("User", mu, "enabled"):
            bosses[e.name] = mu
        offices[e.name] = e.branch
        owners[e.name] = e.user_id
        if e.branch not in oms:
            none[e.branch or "no Branch set"] = none.get(e.branch or "no Branch set", 0) + 1
        if e.name not in bosses:
            if e.branch not in oms:
                print(f"WARN {e.name} {e.employee_name} (office: {e.branch or 'none'}): no direct manager with a login and no office manager, so they cannot send a request yet")
            elif oms[e.branch] == [e.user_id]:
                print(f"WARN {e.name} {e.employee_name} is the office manager and has no direct manager with a login: nobody else approves their own requests")
            else:
                print(f"NOTE {e.name} {e.employee_name}: no direct manager with a login, their requests go straight to the office manager")
    for b in sorted(none):
        print(f"WARN office {b}: no office manager yet ({none[b]} employee(s)). After the direct manager approves, everything goes straight to Purchasing")

    # ---------- 2. What changes ----------
    print(f"NAME '{OLD}' becomes '{DT}' (form, list, dashboard, notifications, Material Request and Stock Entry field)")
    state_style = {S_DRAFT: "", S_MGR: "Warning", S_OFFICE: "Warning", S_PROC: "Info", S_DONE: "Success", S_MERGED: "Info", S_NO: "Danger", S_CANCEL: "Inverse"}
    actions = ["Send for Approval", "Approve", "Reject", "Withdraw", "Issue from Office", "Send to Purchasing", "Mark as Delivered"]
    new_states = [x for x in state_style if not frappe.db.exists("Workflow State", x)]
    new_actions = [x for x in actions if not frappe.db.exists("Workflow Action Master", x)]
    OWN = "doc.owner == frappe.session.user"
    APPR = '("," + frappe.session.user + ",") in (doc.approvers or "")'
    transitions = [
        [S_DRAFT, "Send for Approval", S_MGR, OWN + " and not doc.by_office_manager and not doc.is_group_order", "the employee"],
        [S_DRAFT, "Send for Approval", S_OFFICE, OWN + " and doc.by_office_manager", "the employee (no direct manager, or the direct manager is the office manager)"],
        [S_DRAFT, "Send for Approval", S_PROC, OWN + " and not doc.by_office_manager and doc.is_group_order", "a direct manager, for a merged order (no office manager)"],
        [S_DRAFT, "Withdraw", S_CANCEL, OWN, "the employee"],
        [S_MGR, "Approve", S_OFFICE, APPR + " and doc.office_managers", "the direct manager"],
        [S_MGR, "Approve", S_PROC, APPR + " and not doc.office_managers", "the direct manager (the office has no office manager yet)"],
        [S_MGR, "Reject", S_NO, APPR, "the direct manager"],
        [S_MGR, "Withdraw", S_CANCEL, OWN, "the employee"],
        [S_OFFICE, "Issue from Office", S_DONE, APPR, "the office manager (the office has it)"],
        [S_OFFICE, "Send to Purchasing", S_PROC, APPR, "the office manager (creates the Material Request)"],
        [S_OFFICE, "Reject", S_NO, APPR, "the office manager"],
        [S_OFFICE, "Withdraw", S_CANCEL, OWN, "the employee"],
        [S_PROC, "Mark as Delivered", S_DONE, APPR, "the office manager (the goods arrived)"],
        [S_PROC, "Reject", S_NO, APPR, "the office manager (it cannot be bought)"],
    ]
    for t in transitions:
        print(f"FLOW {t[0]:24} --{t[1]:>18}--> {t[2]:24} by {t[4]}")
    for x in OLD_PAGES:
        print(f"DEL  page '{x}'")
    print(f"ADD  page '{PAGE}' in the sidebar, only for {OFFICE_ROLE}")
    print(f"PERM {STORE_ROLE} no longer sees the requests. {', '.join(PROC_ROLES)} see them all and manage the short list ('{LIST}')")
    item = frappe.db.exists("Item", GENERAL_ITEM)
    if item:
        if frappe.db.get_value("Item", GENERAL_ITEM, "is_stock_item") or frappe.db.get_value("Item", GENERAL_ITEM, "disabled"):
            stops.append(f"GENERAL_ITEM '{GENERAL_ITEM}' must be a non-stock item that is not disabled. Use another code.")
            print("STOP " + stops[-1])
            if not DRY_RUN:
                frappe.throw(stops[-1])
    else:
        print(f"ADD  Item '{GENERAL_ITEM}' (not a stock item), for lines without an Item Code")
    loose = frappe.get_all(LIST, {"enabled": 1, "item": ["is", "not set"]}, pluck="name", order_by="name") if frappe.db.exists("DocType", LIST) else []
    if loose:
        print(f"NOTE not linked to an Item yet: {', '.join(loose)}. They go to Purchasing as '{GENERAL_ITEM}' until you set 'Stock Item' in {LIST}.")
    mr_wf = frappe.db.get_value("Workflow", {"document_type": "Material Request", "is_active": 1}, "name")
    print("Material Requests will be created as " + (f"Draft, because the workflow '{mr_wf}' must approve them" if mr_wf else "Submitted, ready for a Purchase Order"))
    for dt, known in [["Material Request", ["naming_series", "material_request_type", "transaction_date", "company", "status", "items", "title"]],
                      ["Material Request Item", ["item_code", "item_name", "description", "qty", "uom", "stock_uom", "conversion_factor", "schedule_date", "warehouse"]]]:
        for f in frappe.get_meta(dt).fields:
            if f.reqd and f.fieldname not in known and not f.default:
                print(f"NOTE '{f.label}' is mandatory on {dt}. " + ("It is left empty, Purchasing fills it in." if mr_wf else "Material Requests cannot be submitted without it."))

    # ---------- 3. Requests that already exist ----------
    moves = []
    if has_old or has_new:
        cols = ["name", "owner", "employee", "employee_name", "office", "company", "workflow_state", "approvers", "approver_names", "by_office_manager", "is_group_order"]
        for r in frappe.get_all(cur, {"workflow_state": ["in", [S_DRAFT, S_MGR, S_OFFICE, "Pending Stores", "With Procurement"]]}, cols, order_by="name", limit_page_length=0):
            office = r.office or offices.get(r.employee)
            om = oms.get(office, [])
            boss = bosses.get(r.employee)
            to = r.workflow_state
            who = [x for x in (r.approvers or "").split(",") if x]
            if to == S_DRAFT:
                office = offices.get(r.employee)
                om = oms.get(office, [])
                who = [boss] if boss and boss not in om else om
            elif to == S_MGR:
                who = [boss] if boss else who
            elif to == S_OFFICE:
                who = om or who
            elif to == "Pending Stores":
                to = S_OFFICE if om else S_MGR
                who = om or ([boss] if boss else who)
            else:
                to = S_PROC
                who = om or ([boss] if boss else who)
            moves.append({"name": r.name, "from": r.workflow_state, "to": to, "who": who, "office": office, "om": om, "owner": r.owner})
            names = ", ".join([frappe.db.get_value("User", x, "full_name") or x for x in who]) or "nobody"
            print(f"MOVE {r.name} {r.employee_name}: {r.workflow_state} -> {to} ({names})" if to != r.workflow_state else f"KEEP {r.name} {r.employee_name}: {to} ({names})")
        print(f"KEEP {frappe.db.count(cur) - len(moves)} finished request(s) as they are")

    # ---------- 4. Server scripts ----------
    # (inside a server script a function or comprehension cannot see the script's own variables, so plain loops are used)
    rules = """# Made by step 17b. Fills employee and approver, protects the request after it is sent, issues stock, creates the Material Request.
def num(v):
    return str(int(v)) if int(v) == v else str(v)

user = frappe.session.user
before = doc.get_doc_before_save()
old = before.workflow_state if before else "Draft"
state = doc.workflow_state or "Draft"
is_appr = bool(before) and old in ("S_MGR", "S_OFFICE", "S_PROC") and ("," + user + ",") in (before.approvers or "")
is_office = is_appr and old in ("S_OFFICE", "S_PROC")

# --- fields nobody may set by hand
if before:
    for f in ["owner", "employee", "employee_name", "department", "company", "office", "approvers", "approver_names", "by_office_manager", "office_managers", "approved_by",
              "office_storage", "warehouse", "is_group_order", "merged_into", "merged_from", "material_request", "stock_entry"]:
        doc.set(f, before.get(f))
else:
    doc.owner = user
    emp = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, ["name", "employee_name", "department", "company"], as_dict=True)
    if not emp:
        frappe.throw("Your login is not linked to an active Employee record. Please ask HR.")
    doc.employee = emp.name
    doc.employee_name = emp.employee_name
    doc.department = emp.department
    doc.company = emp.company
    for f in ["office", "approvers", "approver_names", "office_managers", "approved_by", "office_storage", "merged_into", "merged_from", "material_request", "stock_entry", "warehouse"]:
        doc.set(f, None)
    doc.is_group_order = 0
    doc.by_office_manager = 0
deciding = is_office and old == "S_OFFICE"
if not deciding:
    doc.buy_option = before.buy_option if before else None
old_rows = {}
if before:
    for r in before.items:
        old_rows[r.name] = r
for r in doc.items:
    o = old_rows.get(r.name)
    r.issued_qty = o.issued_qty if o else 0
    r.ordered_qty = o.ordered_qty if o else 0
    r.held_qty = o.held_qty if o else 0
    if not deciding:
        r.office_qty = o.office_qty if o else 0

# --- who may edit what, and when
editor = user == "Administrator" or (old == "Draft" and doc.owner == user) or (is_appr and old in ("S_MGR", "S_OFFICE"))
if before and not editor:
    sigs = []
    for d in [before, doc]:
        s = [str(d.get("reason") or ""), str(d.get("priority") or ""), str(d.get("required_by") or ""), str(d.get("attachment") or "")]
        for r in d.items:
            s.append(str(r.supply_item or "") + "|" + str(r.description or "") + "|" + str(float(r.qty or 0)))
        sigs.append(s)
    if sigs[0] != sigs[1]:
        frappe.throw("This request was already sent, so it can no longer be changed.")
if not (is_appr and old == "S_MGR") and user != "Administrator":
    doc.approver_note = before.approver_note if before else None
if not is_office and user != "Administrator":
    doc.stores_note = before.stores_note if before else None
for r in doc.items:
    r.description = (r.description or "").strip()
    if not r.supply_item and not r.description:
        frappe.throw("Line " + str(r.idx) + ": pick an item from the list, or write what you need.")
    if (r.qty or 0) <= 0:
        frappe.throw("Line " + str(r.idx) + ": the quantity must be more than 0.")
    if r.qty < r.issued_qty:
        frappe.throw("Line " + str(r.idx) + ": " + num(r.issued_qty) + " were already issued.")
    if r.supply_item and not r.item_code and old in ("Draft", "S_MGR", "S_OFFICE"):
        r.item_code = frappe.db.get_value("Supply Item", r.supply_item, "item")
parts = []
for r in doc.items:
    parts.append((r.supply_item or r.description) + " x " + num(r.qty))
doc.summary = ", ".join(parts)[:140]

# --- approver: first the direct manager, then the office managers of the employee's Branch
if (old == "Draft" and not doc.is_group_order and state in ("Draft", "S_MGR", "S_OFFICE")) or (old == "S_MGR" and state in ("S_OFFICE", "S_PROC")):
    office = frappe.db.get_value("Employee", doc.employee, "branch") if old == "Draft" else doc.office
    managers = []
    if office:
        for u in frappe.get_all("Has Role", {"role": "OFFICE_ROLE", "parenttype": "User"}, pluck="parent", order_by="creation"):
            if u not in managers and frappe.db.get_value("User", u, "enabled") and frappe.db.exists("Employee", {"user_id": u, "status": "Active", "branch": office}):
                managers.append(u)
    if old == "S_MGR":
        doc.approved_by = frappe.db.get_value("User", user, "full_name") or user
        found = []
        if state == "S_OFFICE" and managers:
            found = managers
            doc.by_office_manager = 1
    else:
        boss = frappe.db.get_value("Employee", doc.employee, "reports_to")
        bu = frappe.db.get_value("Employee", boss, "user_id") if boss else None
        found = []
        direct = 0
        if bu and bu != doc.owner and frappe.db.get_value("User", bu, "enabled") and bu not in managers:
            found.append(bu)
        elif managers:
            direct = 1
            for u in managers:
                if u != doc.owner or len(managers) == 1:
                    found.append(u)
        if state != "Draft" and direct != (doc.by_office_manager or 0):
            if not doc.approvers:
                frappe.throw("Your approver has changed since you saved this draft. Edit and save the request, then send it again.")
            found = []     # keep the approver from the saved draft
        else:
            doc.office = office
            doc.by_office_manager = direct
            doc.approvers = None
            doc.approver_names = None
    doc.office_managers = ("," + ",".join(managers) + ",") if managers else None
    if found:
        names = []
        for u in found:
            names.append(frappe.db.get_value("User", u, "full_name") or u)
        doc.approvers = "," + ",".join(found) + ","
        doc.approver_names = ", ".join(names)
    if state != "Draft" and not doc.approvers:
        frappe.throw("No direct manager is set for you, and your office has no office manager yet. Please ask HR.")

if state == "Rejected" and old == "S_MGR" and not doc.approver_note:
    frappe.throw("Please write the reason in 'Manager Note' and save, then press Reject.")
if state == "Rejected" and old in ("S_OFFICE", "S_PROC") and not doc.stores_note:
    frappe.throw("Please write the reason in 'Office Manager Note' and save, then press Reject.")

# --- "Issue from Office", "Send to Purchasing" and "Mark as Delivered"
buying = state == "S_PROC" and old != "S_PROC"
giving = state == "Delivered" and old in ("S_OFFICE", "S_PROC")
if buying or giving:
    room = frappe.db.get_value("Branch", doc.office, "office_storage") if doc.office else None
    if old == "S_OFFICE":
        doc.office_storage = room
    source = room if old != "S_PROC" else doc.warehouse
    option = (doc.buy_option or "OPT_NOW") if old == "S_OFFICE" else "OPT_ALL"
    if buying:
        doc.buy_option = option
    avail = {}
    issue = []
    short = []
    order = []
    for r in doc.items:
        left = r.qty - r.issued_qty
        if left <= 0:
            continue
        label = r.supply_item or r.description
        it = frappe.db.get_value("Item", r.item_code, ["is_stock_item", "stock_uom", "disabled"], as_dict=True) if r.item_code else None
        counted = bool(source) and bool(it) and bool(it.is_stock_item)
        want = left
        if old == "S_PROC" and source != doc.office_storage:
            want = min(left, r.ordered_qty or 0)     # what was kept in an office without a counted storage room is not in any warehouse
        have = min(max(r.office_qty or 0, 0), left)
        if counted:
            if r.item_code not in avail:
                have = frappe.db.get_value("Bin", {"item_code": r.item_code, "warehouse": source}, "actual_qty") or 0
                held = frappe.db.sql("select sum(i.held_qty) from `tabPurchase Request Item` i join `tabPurchase Request` p on p.name = i.parent where p.workflow_state = 'S_PROC' and p.office_storage = %s and i.item_code = %s and p.name != %s", (source, r.item_code, doc.name))
                avail[r.item_code] = have - (held[0][0] or 0)
            have = max(min(avail[r.item_code], want), 0)
        if giving:
            if counted:
                if have < want:
                    short.append(label + ": need " + num(want) + ", in " + source + " " + num(have))
                if want > 0:
                    avail[r.item_code] = avail[r.item_code] - want
                    issue.append([r, want, it.stock_uom])
            r.issued_qty = r.qty
            r.held_qty = 0
            continue
        if option == "OPT_ALL":
            have = 0
        if have and counted:
            avail[r.item_code] = avail[r.item_code] - have
        if have and option == "OPT_NOW":
            r.issued_qty = r.issued_qty + have
            if counted:
                issue.append([r, have, it.stock_uom])
        if have and option == "OPT_TOGETHER":
            r.held_qty = have
        if have < left:
            r.ordered_qty = left - have
            order.append([r, left - have, it])
    if short and old == "S_OFFICE":
        frappe.throw("Not enough in the office:<br>" + "<br>".join(short) + "<br><br>Press 'Send to Purchasing' instead. There you choose what to do with the part you have.")
    if short:
        frappe.throw("The goods are not in stock yet:<br>" + "<br>".join(short) + "<br><br>They must be received first (Purchase Receipt). Then press 'Mark as Delivered' again.")
    if buying and not order:
        frappe.throw("The office has everything, so there is nothing to buy. Press 'Issue from Office', or choose 'OPT_ALL'.")
    if issue:
        se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Issue", "purpose": "Material Issue", "company": frappe.db.get_value("Warehouse", source, "company"),
                             "from_warehouse": source, "employee_request": doc.name, "remarks": "Purchase Request " + doc.name + " - " + (doc.employee_name or "")})
        for x in issue:
            se.append("items", {"item_code": x[0].item_code, "qty": x[1], "uom": x[2], "stock_uom": x[2], "conversion_factor": 1, "s_warehouse": source})
        se.flags.ignore_permissions = True
        se.insert(ignore_permissions=True)
        se.submit()
        doc.stock_entry = se.name
    if buying:
        store = room or (frappe.db.get_value("Branch", doc.office, "supplies_store") if doc.office else None) or frappe.db.get_value("Company", doc.company, "supplies_store")
        store = store or frappe.db.get_value("Warehouse", {"company": doc.company, "warehouse_name": "Stores", "is_group": 0, "disabled": 0}, "name")
        doc.warehouse = store
        need_by = doc.required_by
        if not need_by or str(need_by) < frappe.utils.nowdate():
            need_by = frappe.utils.add_days(frappe.utils.nowdate(), 7)
        # one line per item. Lines without a usable Item Code use the general item, with the text in the description
        several = frappe.utils.cint(frappe.db.get_single_value("Buying Settings", "allow_multiple_items"))
        lines = []
        for x in order:
            r = x[0]
            label = r.supply_item or r.description
            detail = r.description if r.supply_item and r.description else ""
            code = r.item_code
            if not x[2] or x[2].disabled or (x[2].is_stock_item and not store):
                code = GENERAL_ITEM
                text = label + (" (" + detail + ")" if detail else "")
            else:
                text = (frappe.db.get_value("Item", code, "description") or label) + ("<br>" + detail if detail else "")
            same = None
            for ln in lines:
                if ln["code"] == code and (code != GENERAL_ITEM or not several):
                    same = ln
            if not same:
                lines.append({"code": code, "qty": x[1], "text": [text], "parts": [label + (" (" + detail + ")" if detail else "") + " x " + num(x[1])]})
            else:
                same["qty"] = same["qty"] + x[1]
                same["parts"].append(label + (" (" + detail + ")" if detail else "") + " x " + num(x[1]))
                if detail and code != GENERAL_ITEM:
                    same["text"].append(detail)
        mr = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": frappe.db.get_value("Warehouse", store, "company") if store else doc.company,
                             "transaction_date": frappe.utils.nowdate(), "schedule_date": need_by, "set_warehouse": store, "employee_request": doc.name})
        for ln in lines:
            uom = frappe.db.get_value("Item", ln["code"], "stock_uom")
            text = "<br>".join(ln["parts"] if ln["code"] == GENERAL_ITEM and len(ln["parts"]) > 1 else ln["text"])
            mr.append("items", {"item_code": ln["code"], "qty": ln["qty"], "uom": uom, "stock_uom": uom, "conversion_factor": 1, "schedule_date": need_by, "warehouse": store, "description": text})
        approval = frappe.db.exists("Workflow", {"document_type": "Material Request", "is_active": 1})
        mr.flags.ignore_permissions = True
        mr.flags.ignore_mandatory = bool(approval)
        mr.insert(ignore_permissions=True)
        if not approval:
            mr.submit()
        doc.material_request = mr.name
"""
    after = """# Made by step 17b. On every new step: gives the approvers access, and sends bell notifications.
before = doc.get_doc_before_save()
old = before.workflow_state if before else None
state = doc.workflow_state
if state and state != old and state != "Draft":
    what = doc.name + " (" + (doc.employee_name or "") + ": " + (doc.summary or "") + ")"
    out = []
    if state in ("S_MGR", "S_OFFICE", "S_PROC"):
        for a in (doc.approvers or "").split(","):
            if not a:
                continue
            targets = []
            if a != doc.owner:
                targets.append([doc.doctype, doc.name, 1])
            if state == "S_PROC" and doc.material_request:
                targets.append(["Material Request", doc.material_request, 0])
            for t in targets:
                existing = frappe.db.get_value("DocShare", {"share_doctype": t[0], "share_name": t[1], "user": a})
                sh = frappe.get_doc("DocShare", existing) if existing else frappe.new_doc("DocShare")
                sh.update({"user": a, "share_doctype": t[0], "share_name": t[1], "everyone": 0, "read": 1, "write": t[2]})
                sh.flags.ignore_share_permission = True
                sh.save(ignore_permissions=True)
            if state != "S_PROC" and (a != doc.owner or old == "S_MGR"):
                out.append([a, "Purchase Request " + what + (" was approved by " + doc.approved_by if old == "S_MGR" and doc.approved_by else "") + " is waiting for you", doc.doctype, doc.name])
    people = [[doc.owner, doc.name]]
    if doc.is_group_order:
        for s in frappe.get_all("Purchase Request", {"merged_into": doc.name}, ["name", "owner"]):
            people.append([s.owner, s.name])
            if state in ("Delivered", "Rejected"):
                frappe.db.set_value("Purchase Request", s.name, "workflow_state", state)
                if state == "Delivered":
                    for r in frappe.get_all("Purchase Request Item", {"parent": s.name, "parenttype": "Purchase Request"}, ["name", "qty"]):
                        frappe.db.set_value("Purchase Request Item", r.name, "issued_qty", r.qty)
                else:
                    frappe.db.set_value("Purchase Request", s.name, {"stores_note": doc.stores_note, "approver_note": doc.approver_note})
    me = frappe.db.get_value("User", frappe.session.user, "full_name") or "your office manager"
    tell = None
    if state == "S_OFFICE" and old == "S_MGR":
        tell = "was approved by " + me + " and is now with the office manager"
    elif state == "S_PROC":
        given = 0
        held = 0
        for r in doc.items:
            given += r.issued_qty or 0
            held += r.held_qty or 0
        tell = "was approved and sent to Purchasing. You will be told when it is ready"
        if given:
            tell = "was approved. Part of it is ready, please collect it from " + me + ". The rest is being bought"
        elif held:
            tell = "was approved. Part of it is being bought, and you will get everything together"
        for u in frappe.get_all("Has Role", {"role": ["in", PROC_ROLES], "parenttype": "User"}, pluck="parent"):
            out.append([u, "Material Request " + doc.material_request + " to buy, for Purchase Request " + what, "Material Request", doc.material_request])
    elif state == "Delivered":
        tell = "is ready. Please collect it from " + me
    elif state == "Rejected":
        tell = "was rejected: " + ((doc.approver_note if old == "S_MGR" else doc.stores_note) or "")
    if tell:
        for p in people:
            out.append([p[0], "Your Purchase Request " + p[1] + " " + tell, doc.doctype, p[1]])
    sent = []
    for n in out:
        key = n[0] + "|" + n[3]
        if key in sent or n[0] in (frappe.session.user, "Administrator", "Guest") or not frappe.db.get_value("User", n[0], "enabled"):
            continue
        sent.append(key)
        frappe.get_doc({"doctype": "Notification Log", "for_user": n[0], "type": "Alert", "subject": n[1], "document_type": n[2],
                        "document_name": n[3], "from_user": frappe.session.user}).insert(ignore_permissions=True)
"""
    merge = """# Made by step 17b. Called by the list button "Merge into One Order": one group order for several waiting requests.
names = frappe.form_dict.get("names") or "[]"
if isinstance(names, str):
    names = json.loads(names)
user = frappe.session.user
clean = []
for n in names:
    if n not in clean:
        clean.append(n)
if len(clean) < 2:
    frappe.throw("Select at least two requests.")
lines = {}
keys = []
label = []
companies = []
states = []
offices = []
need_by = None
urgent = False
for n in clean:
    r = frappe.get_doc("Purchase Request", n, for_update=True)
    if ("," + user + ",") not in (r.approvers or ""):
        frappe.throw(n + ": you are not the approver of this request.")
    if r.workflow_state not in ("S_MGR", "S_OFFICE"):
        frappe.throw(n + " is not waiting for you (status: " + str(r.workflow_state) + ").")
    if r.is_group_order:
        frappe.throw(n + " is already a group order.")
    if r.workflow_state not in states:
        states.append(r.workflow_state)
    if r.company not in companies:
        companies.append(r.company)
    if (r.office or "") not in offices:
        offices.append(r.office or "")
    label.append(n + " " + (r.employee_name or "") + ": " + (r.summary or ""))
    if r.required_by and (not need_by or r.required_by < need_by):
        need_by = r.required_by
    if r.priority == "Urgent":
        urgent = True
    for i in r.items:
        if i.issued_qty:
            frappe.throw(n + ": part of it was already issued, so it cannot be merged.")
        k = (i.supply_item or "") + "|" + (i.description or "").lower()
        if k not in lines:
            lines[k] = {"supply_item": i.supply_item, "description": i.description, "qty": 0}
            keys.append(k)
        lines[k]["qty"] = lines[k]["qty"] + i.qty
if len(companies) > 1:
    frappe.throw("These requests are for different companies. Merge them per company.")
if len(offices) > 1:
    frappe.throw("These requests are for different offices. Merge them per office.")
if len(states) > 1:
    frappe.throw("Merge the requests you handle as office manager separately from the ones you handle as direct manager.")
managers = []
if offices[0]:
    for u in frappe.get_all("Has Role", {"role": "OFFICE_ROLE", "parenttype": "User"}, pluck="parent", order_by="creation"):
        if u not in managers and frappe.db.get_value("User", u, "enabled") and frappe.db.exists("Employee", {"user_id": u, "status": "Active", "branch": offices[0]}):
            managers.append(u)
g = frappe.get_doc({"doctype": "Purchase Request", "reason": "Group order for " + str(len(clean)) + " requests", "required_by": need_by,
                    "priority": "Urgent" if urgent else "Normal"})
for k in keys:
    g.append("items", lines[k])
g.insert(ignore_permissions=True)
who = managers or [user]
full = []
for u in who:
    full.append(frappe.db.get_value("User", u, "full_name") or u)
frappe.db.set_value("Purchase Request", g.name, {"is_group_order": 1, "merged_from": "\\n".join(label), "company": companies[0], "office": offices[0] or None,
    "by_office_manager": 1 if managers else 0, "office_managers": ("," + ",".join(managers) + ",") if managers else None,
    "approvers": "," + ",".join(who) + ",", "approver_names": ", ".join(full), "approved_by": frappe.db.get_value("User", user, "full_name")})
for n in clean:
    frappe.db.set_value("Purchase Request", n, {"workflow_state": "Merged", "merged_into": g.name})
    o = frappe.db.get_value("Purchase Request", n, "owner")
    if o != user:
        frappe.get_doc({"doctype": "Notification Log", "for_user": o, "type": "Alert", "from_user": user, "document_type": "Purchase Request", "document_name": n,
                        "subject": "Your Purchase Request " + n + " was approved and added to a group order"}).insert(ignore_permissions=True)
g = frappe.get_doc("Purchase Request", g.name)
g.workflow_state = "S_OFFICE" if managers else "S_PROC"
g.save(ignore_permissions=True)
frappe.response["message"] = g.name
"""
    stock = """# Made by step 17b. Tells the approver of one request what the office has, and how far the purchase is.
doc = frappe.get_doc("Purchase Request", frappe.form_dict.get("name"))
user = frappe.session.user
if ("," + user + ",") not in (doc.approvers or "") or doc.workflow_state not in ("S_OFFICE", "S_PROC"):
    frappe.throw("Only the office manager of this request can see this.")
where = doc.warehouse
if doc.workflow_state == "S_OFFICE":
    where = frappe.db.get_value("Branch", doc.office, "office_storage") if doc.office else None
rows = []
left = {}
for r in doc.items:
    need = r.qty - (r.issued_qty or 0)
    if need <= 0:
        continue
    counted = bool(where) and bool(r.item_code) and bool(frappe.db.get_value("Item", r.item_code, "is_stock_item"))
    have = 0
    if counted:
        if r.item_code not in left:
            held = frappe.db.sql("select sum(i.held_qty) from `tabPurchase Request Item` i join `tabPurchase Request` p on p.name = i.parent where p.workflow_state = 'S_PROC' and p.office_storage = %s and i.item_code = %s and p.name != %s", (where, r.item_code, doc.name))
            left[r.item_code] = (frappe.db.get_value("Bin", {"item_code": r.item_code, "warehouse": where}, "actual_qty") or 0) - (held[0][0] or 0)
        have = max(left[r.item_code], 0)
        left[r.item_code] = left[r.item_code] - need
    rows.append({"name": r.name, "label": r.supply_item or r.description, "need": need, "have": have, "counted": counted, "held": r.held_qty or 0, "ordered": r.ordered_qty or 0})
mr = None
if doc.material_request:
    mr = frappe.db.get_value("Material Request", doc.material_request, ["name", "status", "docstatus"], as_dict=True)
frappe.response["message"] = {"warehouse": where, "rows": rows, "mr": mr}
"""
    sync = """# Made by step 17b, every hour. If an office manager or direct manager was changed, open requests follow the new one.
for d in frappe.get_all("Purchase Request", {"workflow_state": ["in", ["Draft", "S_MGR", "S_OFFICE", "S_PROC"]]}, ["name", "owner", "employee", "employee_name", "summary", "office", "workflow_state", "approvers", "by_office_manager", "office_managers", "is_group_order", "material_request"], limit_page_length=0):
    step = d.workflow_state
    office = frappe.db.get_value("Employee", d.employee, "branch") if step == "Draft" else d.office
    managers = []
    if office:
        for u in frappe.get_all("Has Role", {"role": "OFFICE_ROLE", "parenttype": "User"}, pluck="parent", order_by="creation"):
            if u not in managers and frappe.db.get_value("User", u, "enabled") and frappe.db.exists("Employee", {"user_id": u, "status": "Active", "branch": office}):
                managers.append(u)
    boss = frappe.db.get_value("Employee", d.employee, "reports_to")
    bu = frappe.db.get_value("Employee", boss, "user_id") if boss else None
    if bu and (bu == d.owner or not frappe.db.get_value("User", bu, "enabled")):
        bu = None
    was = []
    for u in (d.approvers or "").split(","):
        if u:
            was.append(u)
    found = []
    kind = d.by_office_manager or 0
    if step == "Draft":
        if bu and bu not in managers:
            found = [bu]
            kind = 0
        elif managers:
            kind = 1
            for u in managers:
                if u != d.owner or len(managers) == 1:
                    found.append(u)
    elif step == "S_MGR":
        if bu:
            found = [bu]
    elif managers:
        kind = 1
        for u in managers:
            if u != d.owner or len(managers) == 1 or u in was:
                found.append(u)
    elif step == "S_OFFICE" and bu:
        found = [bu]
        kind = 0
    if not found:
        found = was
    om = ("," + ",".join(managers) + ",") if managers else None
    if sorted(found) == sorted(was) and kind == (d.by_office_manager or 0) and om == d.office_managers:
        continue
    names = []
    for u in found:
        names.append(frappe.db.get_value("User", u, "full_name") or u)
    frappe.db.set_value("Purchase Request", d.name, {"approvers": "," + ",".join(found) + "," if found else None, "approver_names": ", ".join(names), "by_office_manager": kind, "office_managers": om, "office": office})
    if step == "Draft":
        continue
    for u in was:
        if u not in found and u != d.owner and step != "S_PROC":
            for s in frappe.get_all("DocShare", {"share_doctype": "Purchase Request", "share_name": d.name, "user": u}, pluck="name"):
                frappe.delete_doc("DocShare", s, ignore_permissions=True, force=True)
    for u in found:
        if u in was:
            continue
        targets = []
        if u != d.owner:
            targets.append(["Purchase Request", d.name, 1])
        if step == "S_PROC" and d.material_request:
            targets.append(["Material Request", d.material_request, 0])
        for t in targets:
            existing = frappe.db.get_value("DocShare", {"share_doctype": t[0], "share_name": t[1], "user": u})
            sh = frappe.get_doc("DocShare", existing) if existing else frappe.new_doc("DocShare")
            sh.update({"user": u, "share_doctype": t[0], "share_name": t[1], "everyone": 0, "read": 1, "write": t[2]})
            sh.flags.ignore_share_permission = True
            sh.save(ignore_permissions=True)
        frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "document_type": "Purchase Request", "document_name": d.name,
                        "subject": "Purchase Request " + d.name + " (" + (d.employee_name or "") + ": " + (d.summary or "") + ") is now with you"}).insert(ignore_permissions=True)
"""
    receipt = """# Made by step 17b. Tells the office manager that goods bought for a Purchase Request have arrived.
done = []
for i in doc.items:
    if i.material_request and i.material_request not in done:
        done.append(i.material_request)
        pr = frappe.db.get_value("Material Request", i.material_request, "employee_request")
        row = frappe.db.get_value("Purchase Request", pr, ["workflow_state", "approvers", "employee_name", "summary"], as_dict=True) if pr else None
        if row and row.workflow_state == "S_PROC":
            for u in (row.approvers or "").split(","):
                if u and frappe.db.get_value("User", u, "enabled"):
                    frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "from_user": frappe.session.user, "document_type": "Purchase Request",
                                    "document_name": pr, "subject": "Goods arrived for Purchase Request " + pr + " (" + (row.employee_name or "") + ": " + (row.summary or "") + "). Give them to the employee, then press Mark as Delivered."}).insert(ignore_permissions=True)
"""
    form_js = """// Made by step 17b.
const esc = frappe.utils.escape_html;
const num = v => format_number(v, null, v % 1 ? 2 : 0);
const ask_office = (frm, info) => new Promise(resolve => {
    // only part of it is here: the office manager chooses
    frappe.dom.unfreeze();
    let sent = false;
    const options = ["OPT_NOW", "OPT_TOGETHER", "OPT_ALL"];
    const has = (d, r, i) => Math.min(r.counted ? r.have : Math.max(d.get_value("have_" + i) || 0, 0), r.need);
    const show = () => {
        const d = dialog, opt = d.get_value("option"), all = opt === options[2];
        info.rows.forEach((r, i) => d.set_df_property("have_" + i, "hidden", all ? 1 : 0));
        const list = f => info.rows.map((r, i) => [r, f(r, all ? 0 : has(d, r, i))]).filter(x => x[1] > 0).map(x => `${num(x[1])} ${esc(x[0].label)}`).join(", ") || __("nothing");
        const now = list((r, h) => opt === options[0] ? h : 0), buy = list((r, h) => r.need - h), keep = list((r, h) => h);
        d.fields_dict.result.$wrapper.html(`<div class="alert alert-info" style="margin-top:8px">` +
            (opt === options[0] ? `<b>${__("Issue now")}:</b> ${now}<br>` : "") + (opt === options[1] ? `<b>${__("Keep in the office")}:</b> ${keep}<br>` : "") +
            `<b>${__("Buy")}:</b> ${buy}</div>`);
    };
    const dialog = new frappe.ui.Dialog({
        title: __("Send to Purchasing"),
        fields: [
            { fieldname: "option", fieldtype: "Select", label: __("What do you want to do?"), options: options.map(o => ({ value: o, label: __(o) })), default: options[0], reqd: 1, onchange: show },
            ...info.rows.map((r, i) => ({ fieldname: "have_" + i, fieldtype: "Float", label: __("{0}: how many are in the office? (needs {1})", [esc(r.label), num(r.need)]),
                default: r.counted ? Math.min(r.have, r.need) : 0, read_only: r.counted ? 1 : 0, onchange: show })),
            { fieldname: "result", fieldtype: "HTML" }
        ],
        primary_action_label: __("Send to Purchasing"),
        primary_action: async v => {
            if (v.option !== options[2] && info.rows.every((r, i) => has(dialog, r, i) >= r.need))
                return frappe.msgprint(__("The office has everything. Close this and press Issue from Office, or choose Buy everything."));
            sent = true;
            dialog.hide();
            frappe.dom.freeze();
            await frm.set_value("buy_option", v.option);
            for (let i = 0; i < info.rows.length; i++) {
                const row = (frm.doc.items || []).find(x => x.name === info.rows[i].name);
                if (row && !info.rows[i].counted) await frappe.model.set_value(row.doctype, row.name, "office_qty", has(dialog, info.rows[i], i));
            }
            if (frm.is_dirty()) await frm.save();
            resolve();
        }
    });
    dialog.onhide = () => { if (!sent) frm.selected_workflow_action = null; };
    dialog.show();
    show();
});
frappe.ui.form.on("Purchase Request", {
    setup(frm) {
        frm.set_query("supply_item", "items", () => ({ filters: { enabled: 1 } }));
    },
    before_workflow_action(frm) {
        if (frm.selected_workflow_action !== "Send to Purchasing" || frm.doc.workflow_state !== "S_OFFICE") return;
        return frappe.call("API_STOCK", { name: frm.doc.name }).then(r => {
            const info = r.message;
            // every line is counted and the office has none of it: nothing to choose
            if (info.rows.every(x => x.counted && !x.have)) return;
            return ask_office(frm, info);
        });
    },
    refresh(frm) {
        const me = frappe.session.user, st = frm.doc.workflow_state || "Draft";
        const is_appr = ["S_MGR", "S_OFFICE", "S_PROC"].includes(st) && (frm.doc.approvers || "").includes("," + me + ",");
        const mine = frm.is_new() || (st === "Draft" && frm.doc.owner === me);
        ["reason", "priority", "required_by", "attachment"].forEach(f => frm.set_df_property(f, "read_only", mine ? 0 : 1));
        frm.set_df_property("items", "read_only", mine || (is_appr && st !== "S_PROC") ? 0 : 1);
        frm.set_df_property("approver_note", "read_only", is_appr && st === "S_MGR" ? 0 : 1);
        frm.set_df_property("stores_note", "read_only", is_appr && st !== "S_MGR" ? 0 : 1);
        if (frm.is_new()) {
            frm.set_intro(__("Add what you need, save, then press Actions > Send for Approval."), "blue");
            if (!frm.doc.employee) {
                frappe.db.get_value("Employee", { user_id: me }, ["name", "employee_name", "department", "company"]).then(r => {
                    const e = r.message || {};
                    if (frm.is_new() && e.name) ["employee_name", "department", "company"].forEach(f => { frm.doc[f] = e[f]; frm.refresh_field(f); });
                });
            }
            return;
        }
        if (is_appr && st === "S_MGR") frm.set_intro(__("Waiting for you. You can correct quantities before approving. To reject, write a Manager Note first."), "orange");
        if (is_appr && st !== "S_MGR") {
            frappe.call("API_STOCK", { name: frm.doc.name }).then(r => {
                const m = r.message, at_office = st === "S_OFFICE";
                let t = at_office ? __("Waiting for you. Issue it from the office, or send it to Purchasing. To reject, write an Office Manager Note first.")
                    : __("Being bought. When the goods arrive, give them to the employee and press Mark as Delivered.");
                if (m.mr) t += "<br>" + __("Material Request") + ` <a href="/app/material-request/${encodeURIComponent(m.mr.name)}">${esc(m.mr.name)}</a>: ${esc(__(m.mr.status || "Draft"))}`;
                m.rows.forEach(i => {
                    t += `<br>${esc(i.label)}: ` + __("need {0}", [num(i.need)]);
                    if (i.counted) t += `, ${at_office ? __("in the office") : __("in {0}", [esc(m.warehouse)])} ${num(i.have)} ${i.have >= i.need ? "&#10003;" : "&#10007;"}`;
                    if (i.held) t += `, ${__("{0} kept in the office", [num(i.held)])}`;
                });
                if (at_office && !m.warehouse) t += "<br>" + __("This office has no counted storage room. When you send it to Purchasing you can write how many you have.");
                frm.set_intro(t, at_office ? "orange" : "blue");
            });
        }
        const next = {
            "S_MGR": __("Next: {0} approves it.", [esc(frm.doc.approver_names || "")]),
            "S_OFFICE": __("Next: the office manager ({0}) issues it from the office or sends it to Purchasing.", [esc(frm.doc.approver_names || "")]),
            "S_PROC": __("Next: Purchasing buys it, then {0} gives it to you.", [esc(frm.doc.approver_names || "")]),
            "Delivered": __("Finished: the items were delivered.")
        }[st];
        if (next && !is_appr) frm.set_intro(next, "blue");
        if (st === "Rejected") frm.set_intro(__("Rejected: {0}", [esc(frm.doc.stores_note || frm.doc.approver_note || "")]), "red");
        if (frm.doc.merged_into) frm.set_intro(__("This request is part of a group order."), "blue");
    }
});
"""
    list_js = """// Made by step 17b.
frappe.listview_settings["Purchase Request"] = {
    onload(listview) {
        listview.page.add_actions_menu_item(__("Merge into One Order"), () => {
            const names = listview.get_checked_items(true);
            if (names.length < 2) return frappe.msgprint(__("Select at least two requests that are waiting for your approval."));
            frappe.confirm(__("Put these {0} requests together in one order?", [names.length]), () =>
                frappe.call({ method: "API_NAME", args: { names: JSON.stringify(names) }, freeze: true }).then(r => {
                    if (r.message) frappe.set_route("Form", "Purchase Request", r.message);
                }));
        }, false);
    }
};
"""
    code = {"rules": rules, "after": after, "merge": merge, "stock": stock, "sync": sync, "receipt": receipt, "Form": form_js, "List": list_js}
    for k in code:
        for a, b in [["OFFICE_ROLE", OFFICE_ROLE], ["PROC_ROLES", repr(PROC_ROLES)], ["S_OFFICE", S_OFFICE], ["S_MGR", S_MGR], ["S_PROC", S_PROC], ["OPT_NOW", OPT_NOW],
                     ["OPT_TOGETHER", OPT_TOGETHER], ["OPT_ALL", OPT_ALL], ["API_STOCK", API_STOCK], ["API_NAME", API]]:
            code[k] = code[k].replace(a, b)

    # ---------- 5. Apply ----------
    if DRY_RUN:
        print("STOP lines must be fixed before the real run." if stops else "No blocking problems.")
        print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
    else:
        if resume:
            undo = json.loads(frappe.get_doc("File", {"file_name": half[0]}).get_content())
        else:
            undo = {"step": "17b", "doctypes": [], "workspaces": [], "workflow": [], "scripts": [], "custom_fields": [], "states_created": new_states, "actions_created": new_actions,
                    "item_created": None if item else GENERAL_ITEM, "managers": give,
                    "requests": [[m["name"], m["from"], m["to"]] for m in moves]}
            for x in [OLD, OLD_CHILD, LIST]:
                d = frappe.get_doc("DocType", x).as_dict()
                undo["doctypes"].append({"name": x, "autoname": d.autoname, "fields": [plain(f) for f in d.fields], "permissions": [plain(p) for p in d.permissions]})
            for key, dt, names in [["workspaces", "Workspace", OLD_PAGES], ["workflow", "Workflow", [OLD_WF]], ["scripts", "Server Script", OLD_SCRIPTS], ["scripts", "Client Script", OLD_CLIENT]]:
                for x in names:
                    if frappe.db.exists(dt, x):
                        undo[key].append(frappe.get_doc(dt, x).as_dict())
            undo["custom_fields"] = frappe.get_all("Custom Field", [["fieldname", "in", ["employee_request", "office_storage", "supplies_store"]], ["dt", "in", ["Branch", "Company", "Material Request", "Stock Entry"]]], ["name", "label", "description"])
            # Saved first on purpose: renaming a table commits the database, so the undo data must already be there.
            f = frappe.get_doc({"doctype": "File", "file_name": UNDO_PREFIX + frappe.utils.now()[:19].replace("-", "").replace(":", "").replace(" ", "_") + ".json",
                                "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
            print(f"Undo data saved as File: {f.file_name}")

        for x in give:
            ud = frappe.get_doc("User", x[0])
            if x[1]:
                ud.role_profile_name = None
            if not x[2]:
                ud.append("roles", {"role": OFFICE_ROLE})
            ud.save(ignore_permissions=True)
            if not frappe.db.exists("Has Role", {"parent": x[0], "parenttype": "User", "role": OFFICE_ROLE}):
                frappe.throw(f"{x[0]} did not keep the role '{OFFICE_ROLE}': something on this system removes it. Nothing was changed. Send this message to Claude.")

        if not item:
            uom = "Nos" if frappe.db.exists("UOM", "Nos") else frappe.db.get_single_value("Stock Settings", "stock_uom") or frappe.get_all("UOM", pluck="name", limit=1)[0]
            group = None
            for g in ["Consumable", "Consumables"]:
                if not group and frappe.db.get_value("Item Group", g, "is_group") == 0:
                    group = g
            group = group or frappe.get_all("Item Group", {"is_group": 0}, pluck="name", limit=1)[0]
            made = frappe.get_doc({"doctype": "Item", "item_code": GENERAL_ITEM, "item_name": GENERAL_ITEM, "item_group": group, "stock_uom": uom, "is_stock_item": 0, "is_purchase_item": 1,
                                   "is_sales_item": 0, "description": "General item for Purchase Requests without an Item Code. The real item is in the description of the line."})
            made.flags.name_set = True      # keep this code even if your Items are numbered automatically
            made.name = GENERAL_ITEM
            made.insert(ignore_permissions=True)
        code["rules"] = code["rules"].replace("GENERAL_ITEM", json.dumps(GENERAL_ITEM))

        # old parts away, then the rename
        for x in OLD_SCRIPTS:
            remove("Server Script", x)
        for x in OLD_CLIENT:
            remove("Client Script", x)
        remove("Workflow", OLD_WF)
        for x in OLD_PAGES:
            remove("Workspace", x)
        if frappe.db.exists("DocType", OLD_CHILD):
            frappe.rename_doc("DocType", OLD_CHILD, CHILD, force=True, show_alert=False)
        if frappe.db.exists("DocType", OLD):
            frappe.rename_doc("DocType", OLD, DT, force=True, show_alert=False)

        for s in new_states:
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": s, "style": state_style[s]}).insert(ignore_permissions=True)
        for a in new_actions:
            frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": a}).insert(ignore_permissions=True)

        # fields and permissions
        c = frappe.get_doc("DocType", CHILD)
        have = [f.fieldname for f in c.fields]
        for f in [{"fieldname": "office_qty", "label": "In the Office", "fieldtype": "Float", "hidden": 1, "no_copy": 1, "precision": "2"},
                  {"fieldname": "held_qty", "label": "Kept in the Office", "fieldtype": "Float", "hidden": 1, "read_only": 1, "permlevel": 1, "no_copy": 1, "precision": "2"}]:
            if f["fieldname"] not in have:
                c.append("fields", f)
        c.save(ignore_permissions=True)

        d = frappe.get_doc("DocType", DT)
        d.autoname = "PR-.YYYY.-.#####"
        have = [f.fieldname for f in d.fields]
        fields = []
        for f in d.fields:
            if f.fieldname == "stores_note":
                f.label = "Office Manager Note"
            if f.fieldname == "sb_store":
                f.label = "Office and Purchasing"
            if f.fieldname == "warehouse":
                f.label = "Goods Arrive In"
                f.read_only = 1
                f.depends_on = "warehouse"
            fields.append(f)
            if f.fieldname == "approvers" and "office_managers" not in have:
                fields.append({"fieldname": "office_managers", "label": "Office Manager Logins", "fieldtype": "Small Text", "read_only": 1, "hidden": 1, "no_copy": 1})
            if f.fieldname == "approver_names" and "approved_by" not in have:
                fields.append({"fieldname": "approved_by", "label": "Approved By", "fieldtype": "Data", "read_only": 1, "no_copy": 1, "depends_on": "approved_by"})
            if f.fieldname == "material_request" and "buy_option" not in have:
                fields.append({"fieldname": "buy_option", "label": "Office Manager Choice", "fieldtype": "Select", "options": "\n" + OPT_NOW + "\n" + OPT_TOGETHER + "\n" + OPT_ALL, "hidden": 1, "no_copy": 1})
        d.set("fields", fields)
        perms = [p for p in d.permissions if p.role not in [STORE_ROLE, OFFICE_ROLE]]
        perms.append({"role": OFFICE_ROLE, "read": 1, "write": 1, "create": 1, "delete": 0, "if_owner": 1, "print": 1, "email": 0, "report": 0, "export": 0, "share": 0})
        perms.append({"role": OFFICE_ROLE, "permlevel": 1, "read": 1, "write": 0, "create": 0, "delete": 0})
        d.set("permissions", perms)
        d.save(ignore_permissions=True)

        s = frappe.get_doc("DocType", LIST)
        perms = [p for p in s.permissions if p.role not in [STORE_ROLE] + PROC_ROLES]
        for r in PROC_ROLES:
            perms.append({"role": r, "read": 1, "write": 1, "create": 1, "delete": 1, "report": 1})
            perms.append({"role": r, "permlevel": 1, "read": 1, "write": 1, "create": 0, "delete": 0})
        s.set("permissions", perms)
        for f in s.fields:
            if f.fieldname == "item":
                f.description = "Used for stock and Material Requests. Employees do not see it."
        s.save(ignore_permissions=True)

        texts = {"Branch-office_storage": "The storage room inside this office. The Office Manager issues Purchase Requests from it, and bought goods arrive in it. Empty = stock in the office is not counted.",
                 "Branch-supplies_store": "Where goods bought for Purchase Requests of this location arrive, if the office has no Office Storage. Empty = the company's store.",
                 "Company-supplies_store": "Where goods bought for Purchase Requests arrive. Empty = the company's 'Stores' warehouse."}
        for n in texts:
            if frappe.db.exists("Custom Field", n):
                frappe.db.set_value("Custom Field", n, "description", texts[n])
        for n in ["Material Request-employee_request", "Stock Entry-employee_request"]:
            if frappe.db.exists("Custom Field", n):
                frappe.db.set_value("Custom Field", n, "label", "Purchase Request")

        # workflow and scripts
        if not frappe.db.exists("Workflow", WF):
            frappe.get_doc({"doctype": "Workflow", "workflow_name": WF, "document_type": DT, "is_active": 1, "workflow_state_field": "workflow_state",
                "send_email_alert": 0, "override_status": 0,
                "states": [{"state": x, "doc_status": "0", "allow_edit": "All" if x in [S_DRAFT, S_MGR, S_OFFICE, S_PROC] else "System Manager"} for x in state_style],
                "transitions": [{"state": t[0], "action": t[1], "next_state": t[2], "allowed": "All", "condition": t[3], "allow_self_approval": 1} for t in transitions]}).insert(ignore_permissions=True)

        # existing requests
        for m in moves:
            names = [frappe.db.get_value("User", x, "full_name") or x for x in m["who"]]
            frappe.db.set_value(DT, m["name"], {"workflow_state": m["to"], "office": m["office"], "approvers": ("," + ",".join(m["who"]) + ",") if m["who"] else None, "approver_names": ", ".join(names),
                "office_managers": ("," + ",".join(m["om"]) + ",") if m["om"] else None,
                "by_office_manager": 1 if m["om"] and m["who"] == m["om"] and m["to"] != S_MGR else 0}, update_modified=False)
            if m["to"] == S_DRAFT:
                continue
            for u in m["who"]:
                targets = [[DT, m["name"], 1]] if u != m["owner"] else []
                mr = frappe.db.get_value(DT, m["name"], "material_request")
                if m["to"] == S_PROC and mr:
                    targets.append(["Material Request", mr, 0])
                for t in targets:
                    existing = frappe.db.get_value("DocShare", {"share_doctype": t[0], "share_name": t[1], "user": u})
                    sh = frappe.get_doc("DocShare", existing) if existing else frappe.new_doc("DocShare")
                    sh.update({"user": u, "share_doctype": t[0], "share_name": t[1], "everyone": 0, "read": 1, "write": t[2]})
                    sh.flags.ignore_share_permission = True
                    sh.save(ignore_permissions=True)
                if m["from"] != m["to"]:
                    frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "document_type": DT, "document_name": m["name"],
                                    "subject": f"Purchase Request {m['name']} is now with you"}).insert(ignore_permissions=True)

        for k, dt, ev in [["rules", DT, "Before Save"], ["after", DT, "After Save"], ["receipt", "Purchase Receipt", "After Submit"]]:
            if not frappe.db.exists("Server Script", SCRIPTS[k]):
                frappe.get_doc({"doctype": "Server Script", "name": SCRIPTS[k], "__newname": SCRIPTS[k], "script_type": "DocType Event", "reference_doctype": dt,
                                "doctype_event": ev, "script": code[k], "disabled": 0}).insert(ignore_permissions=True)
        for k, method in [["merge", API], ["stock", API_STOCK]]:
            if not frappe.db.exists("Server Script", SCRIPTS[k]):
                frappe.get_doc({"doctype": "Server Script", "name": SCRIPTS[k], "__newname": SCRIPTS[k], "script_type": "API", "api_method": method,
                                "allow_guest": 0, "script": code[k], "disabled": 0}).insert(ignore_permissions=True)
        if not frappe.db.exists("Server Script", SCRIPTS["sync"]):
            frappe.get_doc({"doctype": "Server Script", "name": SCRIPTS["sync"], "__newname": SCRIPTS["sync"], "script_type": "Scheduler Event", "event_frequency": "Hourly",
                            "script": code["sync"], "disabled": 0}).insert(ignore_permissions=True)

        # dashboard names and the office managers' page
        relabel(WS, DT, "Request Supplies", "Purchase Request")
        if not frappe.db.exists("Workspace", PAGE):
            cuts = []
            blocks = [{"id": "pr17h", "type": "header", "data": {"text": '<span class="h4"><b>Purchase Requests</b></span>', "col": 12}}]
            for x in [["Waiting for Office Manager", json.dumps({"workflow_state": S_OFFICE}), "Orange", "{} waiting"], ["Sent to Purchasing", json.dumps({"workflow_state": S_PROC}), "Blue", "{} being bought"],
                      ["Delivered Requests", json.dumps({"workflow_state": S_DONE}), "Green", "{} delivered"], ["All Purchase Requests", "", "Grey", ""]]:
                cuts.append({"type": "DocType", "link_to": DT, "label": x[0], "doc_view": "List", "stats_filter": x[1], "color": x[2], "format": x[3]})
                blocks.append({"id": "pr17s" + str(len(blocks)), "type": "shortcut", "data": {"shortcut_name": x[0], "col": 3}})
            frappe.get_doc({"doctype": "Workspace", "name": PAGE, "label": PAGE, "title": PAGE, "module": "Self Service" if frappe.db.exists("Module Def", "Self Service") else "Stock",
                "public": 1, "icon": "stock", "sequence_id": 0.7, "roles": [{"role": OFFICE_ROLE}], "shortcuts": cuts, "content": json.dumps(blocks)}).insert(ignore_permissions=True)
        # last on purpose: if this one is missing, the next run knows it has to finish the job
        for view in CLIENT:
            if not frappe.db.exists("Client Script", CLIENT[view]):
                frappe.get_doc({"doctype": "Client Script", "name": CLIENT[view], "__newname": CLIENT[view], "dt": DT, "view": view, "enabled": 1, "script": code[view]}).insert(ignore_permissions=True)
        print("DONE. Everyone: refresh the browser (Ctrl+Shift+R).")
