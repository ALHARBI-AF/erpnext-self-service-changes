# STEP 17 - "Employee Request": employees ask for office supplies (pens, notebooks ...) from their dashboard.
#   Employee sends -> Office Manager (مدير المكتب) of the employee's office:
#        "Issue from Office" (taken from the office storage room, request = Delivered)
#        or "Send to Stores" (what the office has is issued, the rest goes to Stores), or "Reject"
#   -> Stores (the company warehouses outside the offices, one per location): "Issue Items" (Delivered)
#        or "Send to Procurement" (issues what is in stock, creates a Purchase Material Request for the rest)
#   -> when the goods arrive Stores presses "Issue Items" -> Delivered.
# Office = the employee's "Branch" (Employee record). Office Managers = active employees of that Branch who have the role "Office Manager".
#   One office can have several; any of them can act. If the office has none, the employee's direct manager (Reports To) approves and it goes to Stores.
# Office storage room = Branch > "Office Storage" (a warehouse). If it is empty, "Issue from Office" only closes the request, no stock is counted.
# Store of a location = Branch > "Supplies Store" (a warehouse outside the office). Requests start there; Stores sees the stock of every location
#   and can switch to another one with the "Issue From" button. Empty = the company's "Supplies Store", else its "Stores" warehouse.
# To add an office later: User > give the role "Office Manager"; Employee > set the Branch; Branch > set the two warehouses. No script needed.
# Several waiting requests can be merged into one order from the list.
# Who sees what: employees only their own requests, managers the ones sent to them, Stores and Procurement all.
# Employees never see the Material Request, Stock Entry, warehouse or item code.
# Replaces the earlier version of step 17 (department coordinators). If that one was applied, run its UNDO first.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
STOREKEEPERS = []        # store logins, e.g. ["store@example.com"]. They get the role below.
OFFICE_MANAGERS = ["office.manager@example.com"]   # Riyadh. A name is only searched: the preview lists who it found, then put the LOGIN here instead.
                         # Their office is the Branch on their own Employee record. Tabuk and Hafr Al-Batin can be added later.
OFFICE_STORAGE = {}      # storage room inside the office, e.g. {"Riyadh": "Riyadh Office Storage - XX"} (Branch: warehouse). Can be set later on the Branch.
LOCATION_STORES = {}     # store outside the office, e.g. {"Riyadh": "Riyadh Stores - XX", "Tabuk": "Tabuk Stores - XX"} (Branch: warehouse). Can be set later.
STORES = {}              # e.g. {"Company name": "Stores - XX"}. Empty = the company's "Stores" warehouse. Can be set later on the Company.
SUPPLY_ITEMS = {         # the short list employees pick from: "name they see": "Item code" ("" = Stores links the Item later)
    "Pen": "", "Notebook": "", "Stapler": "", "A4 Paper (ream)": "", "Marker": "", "File Folder": "",
}
STORE_ROLE = "Supplies Storekeeper"                     # created by this script
OFFICE_ROLE = "Office Manager"                          # created by this script, shown as OFFICE_ROLE_AR in Arabic
OFFICE_ROLE_AR = "مدير المكتب"
PROC_ROLES = ["Purchase User", "Purchase Manager"]      # existing roles: can read every request, get the bell when something must be bought

DT = "Employee Request"
CHILD = "Employee Request Item"
LIST = "Supply Item"
WF = "Employee Request Approval"
WS = "Employee Dashboard"
STORE_WS = "Supplies Store"      # page for the storekeepers, with counts of waiting requests
OFFICE_WS = "Office Supplies"    # the same for office managers
API = "merge_employee_requests"
API_STOCK = "employee_request_stock"

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

S_DRAFT = "Draft"
S_OFFICE = "Pending Office Manager"
S_MGR = "Pending Manager Approval"
S_STORE = "Pending Stores"
S_PROC = "With Procurement"
S_DONE = "Delivered"
S_MERGED = "Merged"
S_NO = "Rejected"
S_CANCEL = "Cancelled"
SCRIPTS = {"rules": "Employee Request - Rules and Stock", "after": "Employee Request - Share and Notify",
           "merge": "Employee Request - Merge", "stock": "Employee Request - Stock Check", "sync": "Employee Request - Refresh Approvers",
           "receipt": "Employee Request - Goods Arrived"}
CLIENT = {"Form": "Employee Request - Form", "List": "Employee Request - List"}
EMP_ROLES = [r for r in ["Employee", "Employee Self Service"] if frappe.db.exists("Role", r)]

# ---------- 1. Checks ----------
stops = []
for d in [DT, CHILD, LIST]:
    if frappe.db.exists("DocType", d):
        stops.append(f"doctype '{d}' already exists. Run the step 17 UNDO first if you want to rebuild it.")
for n in SCRIPTS.values():
    if frappe.db.exists("Server Script", n):
        stops.append(f"server script '{n}' already exists. Run the step 17 UNDO first.")
for w in [STORE_WS, OFFICE_WS]:
    if frappe.db.exists("Workspace", w):
        stops.append(f"workspace '{w}' already exists. Run the step 17 UNDO first.")
if frappe.db.exists("Workflow", WF):
    stops.append(f"workflow '{WF}' already exists. Run the step 17 UNDO first.")
def skeleton(text):
    # "John Smith", "Jon Smyth" and the Arabic spelling all become the same letters
    ar = {"ب": "b", "ت": "t", "ة": "", "ث": "th", "ج": "j", "ح": "h", "خ": "kh", "د": "d", "ذ": "d", "ر": "r", "ز": "z", "س": "s", "ش": "sh", "ص": "s", "ض": "d",
          "ط": "t", "ظ": "z", "غ": "gh", "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h"}
    out = ""
    for ch in (text or "").lower():
        ch = ar.get(ch, ch)
        if ch and ch[0] in "bcdfghjklmnpqrstvxz" and not out.endswith(ch):
            out = out + ch
    return out

for who in [x for x in OFFICE_MANAGERS if "@" not in x]:
    n_found = 0
    for e in frappe.get_all("Employee", {"status": "Active"}, ["name", "employee_name", "user_id", "branch"], order_by="name", limit_page_length=0):
        have = skeleton(e.employee_name)
        hit = True
        for word in who.split():
            at = have.find(skeleton(word))
            if at < 0:
                hit = False
                break
            have = have[at + len(skeleton(word)):]
        if hit:
            n_found += 1
            print(f"FOUND '{who}': {e.name} {e.employee_name}, login: {e.user_id or 'none'}, Branch: {e.branch or 'none'}")
    stops.append(f"OFFICE_MANAGERS: '{who}' is a name. " + (f"{n_found} possible match(es) are listed above as FOUND. Put the login of the right person there instead." if n_found else
                 "Nobody found with a name like that. Open their Employee record and put the login (User ID) there instead."))
for u in STOREKEEPERS + [x for x in OFFICE_MANAGERS if "@" in x]:
    if not frappe.db.get_value("User", u, "enabled"):
        stops.append(f"login {u} not found or disabled")
for b in OFFICE_STORAGE:
    if not frappe.db.exists("Branch", b):
        stops.append(f"OFFICE_STORAGE: Branch '{b}' not found")
    if frappe.db.get_value("Warehouse", OFFICE_STORAGE[b], "is_group") != 0:
        stops.append(f"OFFICE_STORAGE: '{OFFICE_STORAGE[b]}' is not a (non-group) warehouse")
for b in LOCATION_STORES:
    if not frappe.db.exists("Branch", b):
        stops.append(f"LOCATION_STORES: Branch '{b}' not found")
    if frappe.db.get_value("Warehouse", LOCATION_STORES[b], "is_group") != 0:
        stops.append(f"LOCATION_STORES: '{LOCATION_STORES[b]}' is not a (non-group) warehouse")
for c in STORES:
    if frappe.db.get_value("Warehouse", STORES[c], "company") != c or frappe.db.get_value("Warehouse", STORES[c], "is_group"):
        stops.append(f"STORES: '{STORES[c]}' is not a (non-group) warehouse of company '{c}'")
for s in SUPPLY_ITEMS:
    if SUPPLY_ITEMS[s] and not frappe.db.exists("Item", SUPPLY_ITEMS[s]):
        stops.append(f"SUPPLY_ITEMS: Item '{SUPPLY_ITEMS[s]}' not found")
if not frappe.db.exists("Workspace", WS):
    stops.append(f"workspace '{WS}' not found. Run step 3 first.")
for s in stops:
    print(f"STOP {s}")
if stops and not DRY_RUN:
    frappe.throw(f"{len(stops)} problem(s) marked STOP. Nothing was changed.<br>" + "<br>".join(stops))

for c in frappe.get_all("Company", pluck="name"):
    w = STORES.get(c) or frappe.db.get_value("Warehouse", {"company": c, "warehouse_name": "Stores", "is_group": 0, "disabled": 0}, "name")
    print(f"STORE {c}: " + (w or "none found, Stores must pick the warehouse on each request (or set Company > Supplies Store)"))
if not STOREKEEPERS:
    print(f"WARN nobody is in STOREKEEPERS. Approved requests will wait until somebody has the role '{STORE_ROLE}'.")
for u in STOREKEEPERS:
    if not frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": ["in", ["Stock User", "Stock Manager"]]}):
        print(f"WARN {u} has no Stock User role: they can issue, but cannot open Items, stock levels or the Stock Entry")

def has_role(user, role):
    return frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": role})

mgrs = [x for x in OFFICE_MANAGERS if "@" in x]
for u in frappe.get_all("Has Role", {"role": OFFICE_ROLE, "parenttype": "User"}, pluck="parent"):
    if u not in mgrs and u != "Administrator" and frappe.db.get_value("User", u, "enabled"):
        mgrs.append(u)
office_mgrs = {}
for u in mgrs:
    b = frappe.db.get_value("Employee", {"user_id": u, "status": "Active"}, "branch")
    if b:
        office_mgrs.setdefault(b, []).append(u)
    else:
        print(f"WARN office manager {u} has no Branch on their Employee record (or no active Employee record), so they get no requests yet")
if not mgrs:
    print(f"NOTE nobody is an {OFFICE_ROLE} yet: every request goes to the employee's direct manager until you give somebody the role.")

n_off = 0
n_mgr = 0
per_office = {}
for e in frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, ["name", "employee_name", "user_id", "branch", "reports_to"], order_by="name", limit_page_length=0):
    per_office[e.branch or ""] = per_office.get(e.branch or "", 0) + 1
    if e.branch in office_mgrs:
        n_off += 1
        continue
    mu = frappe.db.get_value("Employee", e.reports_to, "user_id") if e.reports_to else None
    if mu and mu != e.user_id and frappe.db.get_value("User", mu, "enabled"):
        n_mgr += 1
    else:
        print(f"WARN {e.name} {e.employee_name} (office: {e.branch or 'none'}): no office manager and no direct manager with a login, so they cannot send a request yet")
for b in sorted(per_office):
    if b:
        st = OFFICE_STORAGE.get(b) or (frappe.db.get_value("Branch", b, "office_storage") if frappe.get_meta("Branch").has_field("office_storage") else None)
        ls = LOCATION_STORES.get(b) or (frappe.db.get_value("Branch", b, "supplies_store") if frappe.get_meta("Branch").has_field("supplies_store") else None)
        print(f"OFFICE {b}: {per_office[b]} employee(s) with a login, office manager: {', '.join(office_mgrs.get(b, [])) or 'none'}, storage: {st or 'none (stock not counted)'}, store: {ls or 'the company store'}")
empty = [b for b in frappe.get_all("Branch", pluck="name", order_by="name", limit_page_length=0) if b not in per_office]
if empty:
    print(f"OFFICE without employees: {', '.join(empty)}")
if DRY_RUN:
    names = frappe.get_all("Warehouse", {"is_group": 0, "disabled": 0}, pluck="name", order_by="name", limit_page_length=0)
    print(f"WAREHOUSES you can use in the settings ({len(names)}): {' | '.join(names[:100])}")
if per_office.get(""):
    print(f"OFFICE (no Branch on the Employee record): {per_office['']} employee(s) with a login")
print(f"Employees whose request goes to an office manager: {n_off}, to their direct manager instead: {n_mgr}")
mr_wf = frappe.db.get_value("Workflow", {"document_type": "Material Request", "is_active": 1}, "name")
print("Material Requests will be created as " + (f"Draft, because the workflow '{mr_wf}' must approve them" if mr_wf else "Submitted, ready for a Purchase Order"))

# ---------- 2. What will be added ----------
state_style = {S_DRAFT: "", S_OFFICE: "Warning", S_MGR: "Warning", S_STORE: "Primary", S_PROC: "Info", S_DONE: "Success", S_MERGED: "Info", S_NO: "Danger", S_CANCEL: "Inverse"}
new_states = [s for s in state_style if not frappe.db.exists("Workflow State", s)]
new_actions = [a for a in ["Send for Approval", "Approve", "Reject", "Withdraw", "Issue from Office", "Send to Stores", "Issue Items", "Send to Procurement"] if not frappe.db.exists("Workflow Action Master", a)]
role_people = {STORE_ROLE: STOREKEEPERS, OFFICE_ROLE: [x for x in OFFICE_MANAGERS if "@" in x]}
roles_new = [r for r in role_people if not frappe.db.exists("Role", r)]
role_users = []
for r in role_people:
    for u in role_people[r]:
        if not has_role(u, r):
            role_users.append([u, r])
tr_new = bool(frappe.db.exists("Language", "ar")) and not frappe.db.exists("Translation", {"language": "ar", "source_text": OFFICE_ROLE})
MODULE = "Stock"     # also lists them for Stores under Stock > Custom Documents
custom_fields = [
    {"dt": "Branch", "fieldname": "office_storage", "label": "Office Storage", "fieldtype": "Link", "options": "Warehouse", "insert_after": "branch",
     "description": "The storage room inside this office. The Office Manager issues Employee Requests from it. Empty = stock is not counted."},
    {"dt": "Branch", "fieldname": "supplies_store", "label": "Supplies Store", "fieldtype": "Link", "options": "Warehouse", "insert_after": "office_storage",
     "description": "The store of this location, outside the office. Stores issues Employee Requests from it. Empty = the company's store."},
    {"dt": "Company", "fieldname": "supplies_store", "label": "Supplies Store", "fieldtype": "Link", "options": "Warehouse", "insert_after": "default_holiday_list",
     "description": "Employee Requests are issued from this warehouse. Empty = the company's 'Stores' warehouse."},
    {"dt": "Material Request", "fieldname": "employee_request", "label": "Employee Request", "fieldtype": "Link", "options": DT, "insert_after": "schedule_date",
     "read_only": 1, "no_copy": 1, "in_standard_filter": 1},
    {"dt": "Stock Entry", "fieldname": "employee_request", "label": "Employee Request", "fieldtype": "Link", "options": DT, "insert_after": "purpose",
     "read_only": 1, "no_copy": 1},
]
custom_fields = [f for f in custom_fields if not frappe.db.exists("Custom Field", {"dt": f["dt"], "fieldname": f["fieldname"]})]
print(f"ADD  doctypes '{DT}', '{CHILD}', '{LIST}' (module {MODULE})")
print(f"ADD  short list: {', '.join(SUPPLY_ITEMS)}")
for s in SUPPLY_ITEMS:
    if not SUPPLY_ITEMS[s]:
        print(f"NOTE '{s}' is not linked to an Item yet. Stores can do it later in '{LIST}' or on the request line.")
for r in roles_new:
    print(f"ADD  role {r}" + (f" ({OFFICE_ROLE_AR} in Arabic)" if r == OFFICE_ROLE and tr_new else ""))
for x in role_users:
    print(f"ADD  role {x[1]} to {x[0]}")
for f in custom_fields:
    print(f"ADD  field '{f['label']}' on {f['dt']}")
for b in OFFICE_STORAGE:
    print(f"SET  office storage of {b}: {OFFICE_STORAGE[b]}")
for b in LOCATION_STORES:
    print(f"SET  supplies store of {b}: {LOCATION_STORES[b]}")
for c in STORES:
    print(f"SET  supplies store of {c}: {STORES[c]}")
for s in new_states:
    print(f"ADD  workflow state '{s}'")
for a in new_actions:
    print(f"ADD  workflow action '{a}'")

OWN = "doc.owner == frappe.session.user"
APPR = '("," + frappe.session.user + ",") in (doc.approvers or "")'
transitions = [
    [S_DRAFT, "Send for Approval", S_OFFICE, "All", OWN + " and doc.by_office_manager", "the employee (their office has an office manager)"],
    [S_DRAFT, "Send for Approval", S_MGR, "All", OWN + " and not doc.by_office_manager and not doc.is_group_order", "the employee (no office manager)"],
    [S_DRAFT, "Send for Approval", S_STORE, "All", OWN + " and not doc.by_office_manager and doc.is_group_order", "a direct manager, for a merged order"],
    [S_DRAFT, "Withdraw", S_CANCEL, "All", OWN, "the employee"],
    [S_OFFICE, "Issue from Office", S_DONE, "All", APPR, "the office manager (from the office storage)"],
    [S_OFFICE, "Send to Stores", S_STORE, "All", APPR, "the office manager"],
    [S_OFFICE, "Reject", S_NO, "All", APPR, "the office manager"],
    [S_OFFICE, "Withdraw", S_CANCEL, "All", OWN, "the employee"],
    [S_MGR, "Approve", S_STORE, "All", APPR, "the direct manager"],
    [S_MGR, "Reject", S_NO, "All", APPR, "the direct manager"],
    [S_MGR, "Withdraw", S_CANCEL, "All", OWN, "the employee"],
    [S_STORE, "Issue Items", S_DONE, STORE_ROLE, None, "Stores (everything is in stock)"],
    [S_STORE, "Send to Procurement", S_PROC, STORE_ROLE, None, "Stores (something is missing)"],
    [S_STORE, "Reject", S_NO, STORE_ROLE, None, "Stores"],
    [S_PROC, "Issue Items", S_DONE, STORE_ROLE, None, "Stores (the goods arrived)"],
    [S_PROC, "Reject", S_NO, STORE_ROLE, None, "Stores"],
]
for t in transitions:
    print(f"FLOW {t[0]:24} --{t[1]:>20}--> {t[2]:24} by {t[5]}")
for n in list(SCRIPTS.values()) + list(CLIENT.values()):
    print(f"ADD  script '{n}'")
ws = frappe.get_doc("Workspace", WS) if frappe.db.exists("Workspace", WS) else None
print(f"ADD  shortcut and link 'Request Supplies' on {WS} (everything already there is kept)")

print(f"ADD  page '{STORE_WS}' in the sidebar, only for {STORE_ROLE}, and page '{OFFICE_WS}', only for {OFFICE_ROLE}")

# ---------- 3. Server scripts ----------
# (inside a server script a function or comprehension cannot see the script's own variables, so plain loops are used)
rules = """# Made by step 17. Fills employee and approver, protects the request after it is sent, issues stock, creates the Material Request.
user = frappe.session.user
before = doc.get_doc_before_save()
old = before.workflow_state if before else "Draft"
state = doc.workflow_state or "Draft"
is_appr = bool(before) and old in ("S_OFFICE", "S_MGR") and ("," + user + ",") in (before.approvers or "")
is_store = bool(frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": "STORE_ROLE"}))

# --- fields nobody may set by hand
if before:
    for f in ["owner", "employee", "employee_name", "department", "company", "office", "approvers", "approver_names", "by_office_manager", "office_storage", "is_group_order", "merged_into", "merged_from", "material_request", "stock_entry"]:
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
    for f in ["office", "approvers", "approver_names", "office_storage", "merged_into", "merged_from", "material_request", "stock_entry", "warehouse"]:
        doc.set(f, None)
    doc.is_group_order = 0
    doc.by_office_manager = 0
old_rows = {}
if before:
    for r in before.items:
        old_rows[r.name] = r
for r in doc.items:
    o = old_rows.get(r.name)
    r.issued_qty = o.issued_qty if o else 0
    r.ordered_qty = o.ordered_qty if o else 0

# --- who may edit what, and when
editor = user == "Administrator"
if old == "Draft" and doc.owner == user:
    editor = True
if is_appr:
    editor = True
if old in ("Pending Stores", "With Procurement") and is_store:
    editor = True
if before and not editor:
    sigs = []
    for d in [before, doc]:
        s = [str(d.get("reason") or ""), str(d.get("priority") or ""), str(d.get("required_by") or ""), str(d.get("attachment") or "")]
        for r in d.items:
            s.append(str(r.supply_item or "") + "|" + str(r.description or "") + "|" + str(float(r.qty or 0)))
        sigs.append(s)
    if sigs[0] != sigs[1]:
        frappe.throw("This request was already sent, so it can no longer be changed.")
if not is_appr and user != "Administrator":
    doc.approver_note = before.approver_note if before else None
if not (old in ("Pending Stores", "With Procurement") and is_store) and user != "Administrator":
    doc.stores_note = before.stores_note if before else None
for r in doc.items:
    r.description = (r.description or "").strip()
    if not r.supply_item and not r.description:
        frappe.throw("Line " + str(r.idx) + ": pick an item from the list, or write what you need.")
    if (r.qty or 0) <= 0:
        frappe.throw("Line " + str(r.idx) + ": the quantity must be more than 0.")
    if r.qty < r.issued_qty:
        frappe.throw("Line " + str(r.idx) + ": " + str(r.issued_qty) + " were already issued.")
    if r.supply_item and not r.item_code:
        r.item_code = frappe.db.get_value("Supply Item", r.supply_item, "item")
parts = []
for r in doc.items:
    parts.append((r.supply_item or r.description) + " x " + str(frappe.utils.cint(r.qty) if frappe.utils.cint(r.qty) == r.qty else r.qty))
doc.summary = ", ".join(parts)[:140]

# --- approver: the office managers of the employee's Branch, else the direct manager
if old == "Draft" and state in ("Draft", "S_OFFICE", "S_MGR"):
    found = []
    by_office = 0
    office = frappe.db.get_value("Employee", doc.employee, "branch")
    if office:
        for u in frappe.get_all("Has Role", {"role": "OFFICE_ROLE", "parenttype": "User"}, pluck="parent"):
            if u not in found and frappe.db.get_value("User", u, "enabled") and frappe.db.exists("Employee", {"user_id": u, "status": "Active", "branch": office}):
                found.append(u)
                by_office = 1
    if not found:
        boss = frappe.db.get_value("Employee", doc.employee, "reports_to")
        bu = frappe.db.get_value("Employee", boss, "user_id") if boss else None
        if bu and bu != doc.owner and frappe.db.get_value("User", bu, "enabled"):
            found.append(bu)
    if state != "Draft" and by_office != (doc.by_office_manager or 0):
        if not doc.approvers:
            frappe.throw("Your approver has changed since you saved this draft. Edit and save the request, then send it again.")
        # keep the approver from the saved draft
    else:
        names = []
        for u in found:
            names.append(frappe.db.get_value("User", u, "full_name") or u)
        doc.office = office
        doc.by_office_manager = by_office
        doc.approvers = ("," + ",".join(found) + ",") if found else None
        doc.approver_names = ", ".join(names)
    if state != "Draft" and not doc.approvers:
        frappe.throw("Your office has no office manager yet, and no direct manager is set for you. Please ask HR.")

if state == "Rejected" and old in ("S_OFFICE", "S_MGR") and not doc.approver_note:
    frappe.throw("Please write the reason in 'Manager Note' and save, then press Reject.")
if state == "Rejected" and old in ("Pending Stores", "With Procurement") and not doc.stores_note:
    frappe.throw("Please write the reason in 'Stores Note' and save, then press Reject.")

# --- office manager pressed "Issue from Office" or "Send to Stores"
if old == "S_OFFICE" and state in ("Delivered", "Pending Stores"):
    room = frappe.db.get_value("Branch", doc.office, "office_storage") if doc.office else None
    doc.office_storage = room
    if not room:
        if state == "Delivered":
            for r in doc.items:
                r.issued_qty = r.qty
    else:
        avail = {}
        issue = []
        short = []
        plain = []
        for r in doc.items:
            label = r.supply_item or r.description
            if not r.item_code:
                short.append(label + ": not linked to a stock item, only Stores can handle it")
                continue
            it = frappe.db.get_value("Item", r.item_code, ["is_stock_item", "stock_uom"], as_dict=True)
            if not it.is_stock_item:
                plain.append(r)
                if state == "Pending Stores":
                    short.append(label)
                continue
            if r.item_code not in avail:
                avail[r.item_code] = frappe.db.get_value("Bin", {"item_code": r.item_code, "warehouse": room}, "actual_qty") or 0
            take = max(min(avail[r.item_code], r.qty), 0)
            if take:
                avail[r.item_code] = avail[r.item_code] - take
                issue.append([r, take, it.stock_uom])
            if take < r.qty:
                short.append(label + ": need " + str(r.qty) + ", in the office " + str(take))
        if state == "Delivered":
            if short:
                frappe.throw("Not enough in the office storage:<br>" + "<br>".join(short) + "<br><br>Press 'Send to Stores' instead. What the office has is issued now, and Stores handles the rest.")
            for r in plain:
                r.issued_qty = r.qty
        elif not short:
            issue = []   # everything is in the office, but the manager chose Stores: Stores delivers all of it
        if issue:
            se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Issue", "purpose": "Material Issue",
                                 "company": frappe.db.get_value("Warehouse", room, "company"), "from_warehouse": room, "employee_request": doc.name,
                                 "remarks": "Employee Request " + doc.name + " - " + (doc.employee_name or "") + " (office storage)"})
            for x in issue:
                se.append("items", {"item_code": x[0].item_code, "qty": x[1], "uom": x[2], "stock_uom": x[2], "conversion_factor": 1, "s_warehouse": room})
            se.flags.ignore_permissions = True
            se.insert(ignore_permissions=True)
            se.submit()
            doc.stock_entry = se.name
            for x in issue:
                x[0].issued_qty = x[1]

# --- default store: the one of the employee's location, else the company's
if state == "Pending Stores" and not doc.warehouse:
    doc.warehouse = frappe.db.get_value("Branch", doc.office, "supplies_store") if doc.office else None
if state == "Pending Stores" and not doc.warehouse:
    doc.warehouse = frappe.db.get_value("Company", doc.company, "supplies_store") or frappe.db.get_value("Warehouse",
        {"company": doc.company, "warehouse_name": "Stores", "is_group": 0, "disabled": 0}, "name")

# --- Stores pressed "Issue Items" or "Send to Procurement"
if state != old and old in ("Pending Stores", "With Procurement") and state in ("Delivered", "With Procurement"):
    if not doc.warehouse:
        frappe.throw("Choose the store in 'Issue From Store' and save first.")
    store_company = frappe.db.get_value("Warehouse", doc.warehouse, "company")
    avail = {}
    issue = []
    order = []
    short = []
    for r in doc.items:
        left = r.qty - r.issued_qty
        if left <= 0:
            continue
        label = r.supply_item or r.description
        if not r.item_code:
            frappe.throw("Line " + str(r.idx) + " (" + label + ") has no Item Code. Pick the stock item on that line and save first.")
        it = frappe.db.get_value("Item", r.item_code, ["is_stock_item", "stock_uom"], as_dict=True)
        if not it.is_stock_item:
            if state == "Delivered":
                r.issued_qty = r.qty
            else:
                order.append([r, left, it.stock_uom])
            continue
        if r.item_code not in avail:
            avail[r.item_code] = frappe.db.get_value("Bin", {"item_code": r.item_code, "warehouse": doc.warehouse}, "actual_qty") or 0
        take = max(min(avail[r.item_code], left), 0)
        if take:
            avail[r.item_code] = avail[r.item_code] - take
            issue.append([r, take, it.stock_uom])
        if take < left:
            short.append(label + ": need " + str(left) + ", in store " + str(take))
            order.append([r, left - take, it.stock_uom])
    if state == "Delivered" and short:
        frappe.throw("Not enough stock in " + doc.warehouse + ":<br>" + "<br>".join(short) +
                     ("<br><br>Choose another store with the 'Issue From' button, or press 'Send to Procurement'." if old == "Pending Stores" else "<br><br>Receive the goods first, then press 'Issue Items'."))
    if state == "With Procurement" and not order:
        frappe.throw("Everything is in stock. Press 'Issue Items' instead.")
    if issue:
        se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Issue", "purpose": "Material Issue", "company": store_company,
                             "from_warehouse": doc.warehouse, "employee_request": doc.name, "remarks": "Employee Request " + doc.name + " - " + (doc.employee_name or "")})
        for x in issue:
            se.append("items", {"item_code": x[0].item_code, "qty": x[1], "uom": x[2], "stock_uom": x[2], "conversion_factor": 1, "s_warehouse": doc.warehouse})
        se.flags.ignore_permissions = True
        se.insert(ignore_permissions=True)
        se.submit()
        doc.stock_entry = se.name
        for x in issue:
            x[0].issued_qty = x[0].issued_qty + x[1]
    if state == "With Procurement":
        need_by = doc.required_by
        if not need_by or str(need_by) < frappe.utils.nowdate():
            need_by = frappe.utils.add_days(frappe.utils.nowdate(), 7)
        mr = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": store_company, "transaction_date": frappe.utils.nowdate(),
                             "schedule_date": need_by, "set_warehouse": doc.warehouse, "employee_request": doc.name})
        for x in order:
            mr.append("items", {"item_code": x[0].item_code, "qty": x[1], "uom": x[2], "stock_uom": x[2], "conversion_factor": 1,
                                "schedule_date": need_by, "warehouse": doc.warehouse})
        mr.flags.ignore_permissions = True
        mr.insert(ignore_permissions=True)
        if not frappe.db.exists("Workflow", {"document_type": "Material Request", "is_active": 1}):
            mr.submit()
        doc.material_request = mr.name
        for x in order:
            x[0].ordered_qty = x[1]
""".replace("STORE_ROLE", STORE_ROLE).replace("OFFICE_ROLE", OFFICE_ROLE).replace("S_OFFICE", S_OFFICE).replace("S_MGR", S_MGR)

after = """# Made by step 17. On every new step: gives the approvers access, and sends bell notifications.
before = doc.get_doc_before_save()
old = before.workflow_state if before else None
state = doc.workflow_state
if state and state != old and state != "Draft":
    what = doc.name + " (" + (doc.employee_name or "") + ": " + (doc.summary or "") + ")"
    out = []
    roles = []
    if state in ("S_OFFICE", "S_MGR"):
        for a in (doc.approvers or "").split(","):
            if not a or a == doc.owner:
                continue
            existing = frappe.db.get_value("DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "user": a})
            sh = frappe.get_doc("DocShare", existing) if existing else frappe.new_doc("DocShare")
            sh.update({"user": a, "share_doctype": doc.doctype, "share_name": doc.name, "everyone": 0, "read": 1, "write": 1})
            sh.flags.ignore_share_permission = True
            sh.save(ignore_permissions=True)
            out.append([a, "Employee Request " + what + " is waiting for your approval", doc.doctype, doc.name])
    people = [[doc.owner, doc.name]]
    if doc.is_group_order:
        for s in frappe.get_all("Employee Request", {"merged_into": doc.name}, ["name", "owner"]):
            people.append([s.owner, s.name])
            if state in ("Delivered", "Rejected"):
                frappe.db.set_value("Employee Request", s.name, "workflow_state", state)
                if state == "Delivered":
                    for r in frappe.get_all("Employee Request Item", {"parent": s.name, "parenttype": "Employee Request"}, ["name", "qty"]):
                        frappe.db.set_value("Employee Request Item", r.name, "issued_qty", r.qty)
                else:
                    frappe.db.set_value("Employee Request", s.name, {"stores_note": doc.stores_note, "approver_note": doc.approver_note})
    tell = None
    if state == "Pending Stores":
        roles = ["STORE_ROLE"]
        given = 0
        for r in doc.items:
            given += r.issued_qty or 0
        if given:
            tell = "was approved. Part of it is ready at your office, the rest is now with Stores"
        elif not doc.is_group_order:
            tell = "was approved and is now with Stores"
    elif state == "With Procurement":
        tell = "is being ordered. You will be told when it is delivered"
    elif state == "Delivered":
        tell = "is delivered"
        if old == "S_OFFICE" and not doc.is_group_order:
            tell = "is ready. Please collect it from " + (frappe.db.get_value("User", frappe.session.user, "full_name") or "your office manager")
    elif state == "Rejected":
        tell = "was rejected: " + (doc.stores_note or doc.approver_note or "")
    if tell:
        for p in people:
            extra = ""
            if state == "Delivered" and p[1] != doc.name:
                extra = ". Please collect your items from " + (doc.employee_name or doc.owner)
            out.append([p[0], "Your Employee Request " + p[1] + " " + tell + extra, doc.doctype, p[1]])
    if roles:
        for u in frappe.get_all("Has Role", {"role": ["in", roles], "parenttype": "User"}, pluck="parent"):
            out.append([u, "Employee Request " + what + " is ready for Stores", doc.doctype, doc.name])
    if state == "With Procurement" and doc.material_request:
        for u in frappe.get_all("Has Role", {"role": ["in", PROC_ROLES], "parenttype": "User"}, pluck="parent"):
            out.append([u, "Material Request " + doc.material_request + " to buy, for Employee Request " + what, "Material Request", doc.material_request])
    sent = []
    for n in out:
        key = n[0] + "|" + n[3]
        if key in sent or n[0] in (frappe.session.user, "Administrator", "Guest") or not frappe.db.get_value("User", n[0], "enabled"):
            continue
        sent.append(key)
        frappe.get_doc({"doctype": "Notification Log", "for_user": n[0], "type": "Alert", "subject": n[1], "document_type": n[2],
                        "document_name": n[3], "from_user": frappe.session.user}).insert(ignore_permissions=True)
""".replace("STORE_ROLE", STORE_ROLE).replace("PROC_ROLES", repr(PROC_ROLES)).replace("S_OFFICE", S_OFFICE).replace("S_MGR", S_MGR)

merge = """# Made by step 17. Called by the list button "Merge into One Order": one group order for several waiting requests.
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
kinds = []
need_by = None
urgent = False
for n in clean:
    r = frappe.get_doc("Employee Request", n, for_update=True)
    if ("," + user + ",") not in (r.approvers or ""):
        frappe.throw(n + ": you are not the approver of this request.")
    if r.workflow_state not in ("S_OFFICE", "S_MGR"):
        frappe.throw(n + " is not waiting for you (status: " + str(r.workflow_state) + ").")
    if r.is_group_order:
        frappe.throw(n + " is already a group order.")
    if r.workflow_state + "|" + (r.office or "") not in kinds:
        kinds.append(r.workflow_state + "|" + (r.office if r.office and r.by_office_manager else ""))
    if r.company not in companies:
        companies.append(r.company)
    label.append(n + " " + (r.employee_name or "") + ": " + (r.summary or ""))
    if r.required_by and (not need_by or r.required_by < need_by):
        need_by = r.required_by
    if r.priority == "Urgent":
        urgent = True
    for i in r.items:
        k = (i.supply_item or "") + "|" + (i.description or "").lower()
        if k not in lines:
            lines[k] = {"supply_item": i.supply_item, "description": i.description, "qty": 0}
            keys.append(k)
        lines[k]["qty"] = lines[k]["qty"] + i.qty
if len(companies) > 1:
    frappe.throw("These requests are for different companies. Merge them per company.")
office = False
for k in kinds:
    if k != kinds[0]:
        frappe.throw("Merge the requests you handle as office manager separately from the ones you handle as direct manager.")
    office = k.startswith("S_OFFICE")
g = frappe.get_doc({"doctype": "Employee Request", "reason": "Group order for " + str(len(clean)) + " requests", "required_by": need_by,
                    "priority": "Urgent" if urgent else "Normal"})
for k in keys:
    g.append("items", lines[k])
g.insert(ignore_permissions=True)
frappe.db.set_value("Employee Request", g.name, {"is_group_order": 1, "merged_from": "\\n".join(label), "company": companies[0]})
if not office:
    frappe.db.set_value("Employee Request", g.name, {"by_office_manager": 0, "approvers": "," + user + ",", "approver_names": frappe.db.get_value("User", user, "full_name")})
for n in clean:
    frappe.db.set_value("Employee Request", n, {"workflow_state": "Merged", "merged_into": g.name})
    o = frappe.db.get_value("Employee Request", n, "owner")
    if o != user:
        frappe.get_doc({"doctype": "Notification Log", "for_user": o, "type": "Alert", "from_user": user, "document_type": "Employee Request", "document_name": n,
                        "subject": "Your Employee Request " + n + " was approved and added to a group order"}).insert(ignore_permissions=True)
g = frappe.get_doc("Employee Request", g.name)
if office and not g.by_office_manager:
    frappe.throw("You are no longer the office manager of this office. Please ask HR.")
g.workflow_state = "S_OFFICE" if office else "Pending Stores"
g.save(ignore_permissions=True)
frappe.response["message"] = g.name
""".replace("S_OFFICE", S_OFFICE).replace("S_MGR", S_MGR)

stock = """# Made by step 17. Shows what is in stock for one request: the office storage to its office manager, every location's store to Stores.
doc = frappe.get_doc("Employee Request", frappe.form_dict.get("name"))
user = frappe.session.user
rooms = []
if doc.workflow_state == "S_OFFICE":
    if ("," + user + ",") not in (doc.approvers or ""):
        frappe.throw("You are not the office manager of this request.")
    room = frappe.db.get_value("Branch", doc.office, "office_storage") if doc.office else None
    if room:
        rooms.append(room)
else:
    if doc.workflow_state not in ("Pending Stores", "With Procurement") or not frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": "STORE_ROLE"}):
        frappe.throw("Only Stores can see this.")
    found = [doc.warehouse]
    for b in frappe.get_all("Branch", {"supplies_store": ["is", "set"]}, pluck="supplies_store", order_by="name"):
        found.append(b)
    found.append(frappe.db.get_value("Company", doc.company, "supplies_store") or frappe.db.get_value("Warehouse", {"company": doc.company, "warehouse_name": "Stores", "is_group": 0, "disabled": 0}, "name"))
    for w in found:
        if w and w not in rooms and not frappe.db.get_value("Warehouse", w, "disabled"):
            rooms.append(w)
out = []
for w in rooms:
    rows = []
    for r in doc.items:
        need = r.qty - (r.issued_qty or 0)
        if need <= 0:
            continue
        have = 0
        if r.item_code:
            have = frappe.db.get_value("Bin", {"item_code": r.item_code, "warehouse": w}, "actual_qty") or 0
        rows.append({"label": r.supply_item or r.description, "need": need, "have": have, "linked": bool(r.item_code)})
    out.append({"warehouse": w, "rows": rows})
frappe.response["message"] = out
""".replace("STORE_ROLE", STORE_ROLE).replace("S_OFFICE", S_OFFICE)

sync = """# Made by step 17, every hour. If an office manager or direct manager was changed, drafts and waiting requests follow the new one.
for d in frappe.get_all("Employee Request", {"workflow_state": ["in", ["Draft", "S_OFFICE", "S_MGR"]]}, ["name", "owner", "employee", "office", "workflow_state", "approvers", "by_office_manager", "is_group_order"], limit_page_length=0):
    if d.is_group_order and not d.by_office_manager:
        continue
    waiting = d.workflow_state != "Draft"
    office = d.office if waiting else frappe.db.get_value("Employee", d.employee, "branch")
    found = []
    kind = 0
    if office and d.workflow_state != "S_MGR":
        for u in frappe.get_all("Has Role", {"role": "OFFICE_ROLE", "parenttype": "User"}, pluck="parent", order_by="creation"):
            if u not in found and frappe.db.get_value("User", u, "enabled") and frappe.db.exists("Employee", {"user_id": u, "status": "Active", "branch": office}):
                found.append(u)
                kind = 1
    if not found:
        boss = frappe.db.get_value("Employee", d.employee, "reports_to")
        bu = frappe.db.get_value("Employee", boss, "user_id") if boss else None
        if bu and bu != d.owner and frappe.db.get_value("User", bu, "enabled"):
            found.append(bu)
    was = []
    for u in (d.approvers or "").split(","):
        if u:
            was.append(u)
    if not found or (sorted(found) == sorted(was) and (waiting or kind == (d.by_office_manager or 0))):
        continue
    names = []
    for u in found:
        names.append(frappe.db.get_value("User", u, "full_name") or u)
    new = {"approvers": "," + ",".join(found) + ",", "approver_names": ", ".join(names), "by_office_manager": kind, "office": office}
    if d.workflow_state == "S_OFFICE" and not kind:
        new["workflow_state"] = "S_MGR"
    frappe.db.set_value("Employee Request", d.name, new)
    if not waiting:
        continue
    for u in was:
        if u not in found and u != d.owner:
            for s in frappe.get_all("DocShare", {"share_doctype": "Employee Request", "share_name": d.name, "user": u}, pluck="name"):
                frappe.delete_doc("DocShare", s, ignore_permissions=True, force=True)
    for u in found:
        if u not in was and u != d.owner:
            sh = frappe.new_doc("DocShare")
            sh.update({"user": u, "share_doctype": "Employee Request", "share_name": d.name, "everyone": 0, "read": 1, "write": 1})
            sh.flags.ignore_share_permission = True
            sh.save(ignore_permissions=True)
            frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "document_type": "Employee Request", "document_name": d.name,
                            "subject": "Employee Request " + d.name + " is waiting for your approval"}).insert(ignore_permissions=True)
""".replace("OFFICE_ROLE", OFFICE_ROLE).replace("S_OFFICE", S_OFFICE).replace("S_MGR", S_MGR)

receipt = """# Made by step 17. Tells Stores that goods bought for an Employee Request have arrived.
done = []
for i in doc.items:
    if i.material_request and i.material_request not in done:
        done.append(i.material_request)
        er = frappe.db.get_value("Material Request", i.material_request, "employee_request")
        if er and frappe.db.get_value("Employee Request", er, "workflow_state") == "With Procurement":
            for u in frappe.get_all("Has Role", {"role": "STORE_ROLE", "parenttype": "User"}, pluck="parent"):
                if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled"):
                    frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "from_user": frappe.session.user, "document_type": "Employee Request",
                                    "document_name": er, "subject": "Goods arrived for Employee Request " + er + ". Press Issue Items to deliver."}).insert(ignore_permissions=True)
""".replace("STORE_ROLE", STORE_ROLE)

# ---------- 4. Form and list scripts ----------
form_js = """// Made by step 17.
const esc = frappe.utils.escape_html;
const stock_lines = (w, where, no_item) => `<b>${esc(w.warehouse)}</b><br>` + w.rows.map(i => `${esc(i.label)}: need ${i.need}, ` +
    (i.linked ? `${where} ${i.have} ${i.have >= i.need ? "&#10003;" : "&#10007;"}` : no_item)).join("<br>");
frappe.ui.form.on("Employee Request", {
    setup(frm) {
        frm.set_query("supply_item", "items", () => ({ filters: { enabled: 1 } }));
        frm.set_query("warehouse", () => ({ filters: { is_group: 0, disabled: 0 } }));
    },
    refresh(frm) {
        const me = frappe.session.user, st = frm.doc.workflow_state || "Draft";
        const store = frappe.user.has_role("STORE_ROLE");
        const is_appr = ["S_OFFICE", "S_MGR"].includes(st) && (frm.doc.approvers || "").includes("," + me + ",");
        const at_store = store && ["Pending Stores", "With Procurement"].includes(st);
        const mine = frm.is_new() || (st === "Draft" && frm.doc.owner === me);
        ["reason", "priority", "required_by", "attachment"].forEach(f => frm.set_df_property(f, "read_only", mine ? 0 : 1));
        frm.set_df_property("items", "read_only", mine || is_appr || at_store ? 0 : 1);
        frm.set_df_property("approver_note", "read_only", is_appr ? 0 : 1);
        frm.set_df_property("stores_note", "read_only", at_store ? 0 : 1);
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
        if (is_appr && st === "S_OFFICE") {
            frappe.call("API_STOCK", { name: frm.doc.name }).then(r => {
                const m = (r.message || [])[0];
                let t = __("Waiting for you. Issue it from the office, or send it to Stores. To reject, write a Manager Note first.");
                if (m) t += "<br>" + stock_lines(m, __("in the office"), __("not a stock item yet, send to Stores"));
                else t += "<br>" + __("This office has no storage room set, so Issue from Office only closes the request. No stock is counted.");
                frm.set_intro(t, "orange");
            });
        }
        const next = {
            "S_OFFICE": __("Next: the office manager ({0}) issues it from the office or sends it to Stores.", [frm.doc.approver_names]),
            "S_MGR": __("Next: {0} approves it, then it goes to Stores.", [frm.doc.approver_names]),
            "Pending Stores": __("Next: Stores checks the stock, then issues the items or sends them to Procurement."),
            "With Procurement": __("Next: Procurement buys the missing items, then Stores delivers them."),
            "Delivered": __("Finished: the items were delivered.")
        }[st];
        if (next && !is_appr && !at_store) frm.set_intro(next, "blue");
        if (st === "Rejected") frm.set_intro(__("Rejected: {0}", [esc(frm.doc.stores_note || frm.doc.approver_note || "")]), "red");
        if (frm.doc.merged_into) frm.set_intro(__("This request is part of a group order."), "blue");
        if (at_store) {
            frappe.call("API_STOCK", { name: frm.doc.name }).then(r => {
                const all = r.message || [], now = all.find(x => x.warehouse === frm.doc.warehouse), rest = all.filter(x => x !== now);
                let t = now ? stock_lines(now, __("in store"), __("no Item Code yet")) : __("Choose the store in Issue From Store and save.");
                rest.forEach(x => {
                    if (x.rows.some(i => i.linked)) t += `<br>${esc(x.warehouse)}: ` + x.rows.filter(i => i.linked).map(i => `${esc(i.label)} ${i.have}`).join(", ");
                    frm.add_custom_button(esc(x.warehouse), () => frm.set_value("warehouse", x.warehouse).then(() => frm.save()), __("Issue From"));
                });
                frm.set_intro(t, "blue");
            });
        }
    }
});
""".replace("STORE_ROLE", STORE_ROLE).replace("S_OFFICE", S_OFFICE).replace("S_MGR", S_MGR).replace("API_STOCK", API_STOCK)

list_js = """// Made by step 17.
frappe.listview_settings["Employee Request"] = {
    onload(listview) {
        listview.page.add_actions_menu_item(__("Merge into One Order"), () => {
            const names = listview.get_checked_items(true);
            if (names.length < 2) return frappe.msgprint(__("Select at least two requests that are waiting for your approval."));
            frappe.confirm(__("Put these {0} requests together in one order?", [names.length]), () =>
                frappe.call({ method: "API_NAME", args: { names: JSON.stringify(names) }, freeze: true }).then(r => {
                    if (r.message) frappe.set_route("Form", "Employee Request", r.message);
                }));
        }, false);
    }
};
""".replace("API_NAME", API)

# ---------- 5. Apply ----------
if DRY_RUN:
    print("STOP lines must be fixed before the real run." if stops else "No blocking problems.")
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    old_room = {}
    old_store = {}
    old_loc = {}
    if frappe.get_meta("Branch").has_field("supplies_store"):
        old_loc = {b: frappe.db.get_value("Branch", b, "supplies_store") for b in LOCATION_STORES}
    if frappe.get_meta("Branch").has_field("office_storage"):
        old_room = {b: frappe.db.get_value("Branch", b, "office_storage") for b in OFFICE_STORAGE}
    if frappe.get_meta("Company").has_field("supplies_store"):
        old_store = {c: frappe.db.get_value("Company", c, "supplies_store") for c in STORES}
    undo = {"step": 17, "workflow": WF, "doctypes": [DT, CHILD, LIST], "server_scripts": list(SCRIPTS.values()), "client_scripts": list(CLIENT.values()),
            "custom_fields": [f["dt"] + "-" + f["fieldname"] for f in custom_fields], "states_created": new_states, "actions_created": new_actions,
            "workspaces": [STORE_WS, OFFICE_WS], "roles_created": roles_new, "roles_added": role_users,
            "translation": OFFICE_ROLE if tr_new else None, "old_office_storage": old_room, "old_stores": old_store, "old_location_stores": old_loc}
    # Saved first on purpose: creating a table commits the database, so the undo data must already be there.
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step17_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"Undo data saved as File: {f.file_name}")

    for r in roles_new:
        frappe.get_doc({"doctype": "Role", "role_name": r, "desk_access": 1}).insert(ignore_permissions=True)
    if tr_new:
        frappe.get_doc({"doctype": "Translation", "language": "ar", "source_text": OFFICE_ROLE, "translated_text": OFFICE_ROLE_AR}).insert(ignore_permissions=True)
    for s in new_states:
        frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": s, "style": state_style[s]}).insert(ignore_permissions=True)
    for a in new_actions:
        frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": a}).insert(ignore_permissions=True)

    # the short list
    frappe.get_doc({"doctype": "DocType", "name": LIST, "module": MODULE, "custom": 1, "autoname": "field:item_name", "allow_rename": 1, "track_changes": 1,
        "fields": [{"fieldname": "item_name", "label": "Name", "fieldtype": "Data", "reqd": 1, "unique": 1, "in_list_view": 1, "description": "What employees see, for example: Pen"},
                   {"fieldname": "enabled", "label": "Enabled", "fieldtype": "Check", "default": "1", "in_list_view": 1},
                   {"fieldname": "item", "label": "Stock Item", "fieldtype": "Link", "options": "Item", "permlevel": 1, "in_list_view": 1, "description": "Used by Stores. Employees do not see it."}],
        "permissions": [{"role": r, "read": 1, "select": 1, "write": 0, "create": 0, "delete": 0} for r in EMP_ROLES]
            + [{"role": r, "read": 1, "write": 1, "create": 1, "delete": 1, "report": 1} for r in [STORE_ROLE, "System Manager"]]
            + [{"role": r, "permlevel": 1, "read": 1, "write": 1, "create": 0, "delete": 0} for r in [STORE_ROLE, "System Manager"]]}).insert(ignore_permissions=True)
    for s in SUPPLY_ITEMS:
        frappe.get_doc({"doctype": LIST, "item_name": s, "enabled": 1, "item": SUPPLY_ITEMS[s] or None}).insert(ignore_permissions=True)

    frappe.get_doc({"doctype": "DocType", "name": CHILD, "module": MODULE, "custom": 1, "istable": 1, "editable_grid": 1,
        "fields": [{"fieldname": "supply_item", "label": "Item", "fieldtype": "Link", "options": LIST, "in_list_view": 1, "columns": 2},
                   {"fieldname": "description", "label": "Other / Details", "fieldtype": "Data", "in_list_view": 1, "columns": 3, "description": "Not in the list? Write it here."},
                   {"fieldname": "qty", "label": "Quantity", "fieldtype": "Float", "reqd": 1, "default": "1", "in_list_view": 1, "columns": 1, "precision": "2"},
                   {"fieldname": "issued_qty", "label": "Delivered", "fieldtype": "Float", "read_only": 1, "no_copy": 1, "in_list_view": 1, "columns": 1, "precision": "2"},
                   {"fieldname": "item_code", "label": "Item Code", "fieldtype": "Link", "options": "Item", "permlevel": 1, "in_list_view": 1, "columns": 2, "ignore_user_permissions": 1},
                   {"fieldname": "ordered_qty", "label": "Ordered", "fieldtype": "Float", "read_only": 1, "permlevel": 1, "no_copy": 1, "in_list_view": 1, "columns": 1, "precision": "2"}]}).insert(ignore_permissions=True)

    own = {"read": 1, "write": 1, "create": 1, "delete": 0, "if_owner": 1, "print": 1, "email": 0, "report": 0, "export": 0, "share": 0}
    see = {"read": 1, "write": 0, "create": 0, "delete": 0, "print": 1, "report": 1, "export": 1, "share": 0}
    perms = []
    for r in EMP_ROLES:
        p = {"role": r}
        p.update(own)
        perms.append(p)
    for r in [STORE_ROLE] + PROC_ROLES:
        p = {"role": r}
        p.update(see)
        p["write"] = 1 if r == STORE_ROLE else 0
        perms.append(p)
        perms.append({"role": r, "permlevel": 1, "read": 1, "write": 1 if r == STORE_ROLE else 0, "create": 0, "delete": 0})
    perms.append({"role": "System Manager", "read": 1, "write": 1, "create": 1, "delete": 1, "report": 1, "export": 1, "print": 1, "share": 1})
    perms.append({"role": "System Manager", "permlevel": 1, "read": 1, "write": 1, "create": 0, "delete": 0})
    frappe.get_doc({"doctype": "DocType", "name": DT, "module": MODULE, "custom": 1, "autoname": "ER-.YYYY.-.#####", "naming_rule": "Expression (old style)",
        "title_field": "employee_name", "search_fields": "employee_name,summary", "track_changes": 1, "sort_field": "modified", "sort_order": "DESC",
        "fields": [
            {"fieldname": "workflow_state", "label": "Status", "fieldtype": "Link", "options": "Workflow State", "read_only": 1, "no_copy": 1, "in_standard_filter": 1, "ignore_user_permissions": 1},
            {"fieldname": "employee", "label": "Employee", "fieldtype": "Link", "options": "Employee", "read_only": 1, "hidden": 1, "no_copy": 1, "ignore_user_permissions": 1},
            {"fieldname": "employee_name", "label": "Requested By", "fieldtype": "Data", "read_only": 1, "no_copy": 1, "in_list_view": 1, "in_standard_filter": 1},
            {"fieldname": "department", "label": "Department", "fieldtype": "Link", "options": "Department", "read_only": 1, "no_copy": 1, "in_standard_filter": 1, "ignore_user_permissions": 1},
            {"fieldname": "company", "label": "Company", "fieldtype": "Link", "options": "Company", "read_only": 1, "no_copy": 1, "ignore_user_permissions": 1},
            {"fieldname": "cb1", "fieldtype": "Column Break"},
            {"fieldname": "priority", "label": "Priority", "fieldtype": "Select", "options": "Low\nNormal\nUrgent", "default": "Normal", "in_standard_filter": 1},
            {"fieldname": "required_by", "label": "Needed By", "fieldtype": "Date"},
            {"fieldname": "office", "label": "Office", "fieldtype": "Link", "options": "Branch", "read_only": 1, "no_copy": 1, "in_standard_filter": 1, "ignore_user_permissions": 1},
            {"fieldname": "approver_names", "label": "Approver", "fieldtype": "Data", "read_only": 1, "no_copy": 1},
            {"fieldname": "approvers", "label": "Approver Logins", "fieldtype": "Small Text", "read_only": 1, "hidden": 1, "no_copy": 1},
            {"fieldname": "by_office_manager", "label": "By Office Manager", "fieldtype": "Check", "read_only": 1, "hidden": 1, "no_copy": 1},
            {"fieldname": "sb_items", "label": "What do you need?", "fieldtype": "Section Break"},
            {"fieldname": "items", "label": "Items", "fieldtype": "Table", "options": CHILD, "reqd": 1},
            {"fieldname": "summary", "label": "Summary", "fieldtype": "Data", "read_only": 1, "depends_on": "eval:false", "no_copy": 1, "in_list_view": 1, "columns": 4},
            {"fieldname": "sb_why", "fieldtype": "Section Break"},
            {"fieldname": "reason", "label": "Reason", "fieldtype": "Small Text", "reqd": 1},
            {"fieldname": "cb2", "fieldtype": "Column Break"},
            {"fieldname": "attachment", "label": "Attachment (optional)", "fieldtype": "Attach"},
            {"fieldname": "sb_notes", "label": "Notes", "fieldtype": "Section Break", "depends_on": 'eval:!doc.__islocal && doc.workflow_state != "Draft"'},
            {"fieldname": "approver_note", "label": "Manager Note", "fieldtype": "Small Text", "no_copy": 1},
            {"fieldname": "cb3", "fieldtype": "Column Break"},
            {"fieldname": "stores_note", "label": "Stores Note", "fieldtype": "Small Text", "no_copy": 1},
            {"fieldname": "sb_group", "label": "Group Order", "fieldtype": "Section Break", "depends_on": "eval:doc.is_group_order || doc.merged_into"},
            {"fieldname": "is_group_order", "label": "Is Group Order", "fieldtype": "Check", "read_only": 1, "no_copy": 1},
            {"fieldname": "merged_into", "label": "Merged Into", "fieldtype": "Data", "read_only": 1, "no_copy": 1},
            {"fieldname": "merged_from", "label": "Merged Requests", "fieldtype": "Small Text", "read_only": 1, "no_copy": 1},
            {"fieldname": "sb_store", "label": "Stores and Procurement", "fieldtype": "Section Break", "permlevel": 1},
            {"fieldname": "office_storage", "label": "Office Storage", "fieldtype": "Link", "options": "Warehouse", "permlevel": 1, "read_only": 1, "no_copy": 1, "depends_on": "office_storage"},
            {"fieldname": "warehouse", "label": "Issue From Store", "fieldtype": "Link", "options": "Warehouse", "permlevel": 1, "no_copy": 1},
            {"fieldname": "cb4", "fieldtype": "Column Break", "permlevel": 1},
            {"fieldname": "stock_entry", "label": "Last Stock Entry", "fieldtype": "Link", "options": "Stock Entry", "permlevel": 1, "read_only": 1, "no_copy": 1},
            {"fieldname": "material_request", "label": "Material Request", "fieldtype": "Link", "options": "Material Request", "permlevel": 1, "read_only": 1, "no_copy": 1},
        ],
        "permissions": perms}).insert(ignore_permissions=True)

    for c in custom_fields:
        d = {"doctype": "Custom Field"}
        d.update(c)
        frappe.get_doc(d).insert(ignore_permissions=True)
    for b in OFFICE_STORAGE:
        frappe.db.set_value("Branch", b, "office_storage", OFFICE_STORAGE[b])
    for b in LOCATION_STORES:
        frappe.db.set_value("Branch", b, "supplies_store", LOCATION_STORES[b])
    for c in STORES:
        frappe.db.set_value("Company", c, "supplies_store", STORES[c])
    for x in role_users:
        ud = frappe.get_doc("User", x[0])
        ud.append("roles", {"role": x[1]})
        ud.save(ignore_permissions=True)

    edit = {S_DRAFT: "All", S_OFFICE: "All", S_MGR: "All", S_STORE: STORE_ROLE, S_PROC: STORE_ROLE}
    frappe.get_doc({"doctype": "Workflow", "workflow_name": WF, "document_type": DT, "is_active": 1, "workflow_state_field": "workflow_state",
        "send_email_alert": 0, "override_status": 0,
        "states": [{"state": s, "doc_status": "0", "allow_edit": edit.get(s, "System Manager")} for s in state_style],
        "transitions": [{"state": t[0], "action": t[1], "next_state": t[2], "allowed": t[3], "condition": t[4], "allow_self_approval": 1} for t in transitions]}).insert(ignore_permissions=True)

    for k, dt, ev, code in [("rules", DT, "Before Save", rules), ("after", DT, "After Save", after), ("receipt", "Purchase Receipt", "After Submit", receipt)]:
        frappe.get_doc({"doctype": "Server Script", "name": SCRIPTS[k], "__newname": SCRIPTS[k], "script_type": "DocType Event", "reference_doctype": dt,
                        "doctype_event": ev, "script": code, "disabled": 0}).insert(ignore_permissions=True)
    frappe.get_doc({"doctype": "Server Script", "name": SCRIPTS["merge"], "__newname": SCRIPTS["merge"], "script_type": "API", "api_method": API,
                    "allow_guest": 0, "script": merge, "disabled": 0}).insert(ignore_permissions=True)
    frappe.get_doc({"doctype": "Server Script", "name": SCRIPTS["stock"], "__newname": SCRIPTS["stock"], "script_type": "API", "api_method": API_STOCK,
                    "allow_guest": 0, "script": stock, "disabled": 0}).insert(ignore_permissions=True)
    frappe.get_doc({"doctype": "Server Script", "name": SCRIPTS["sync"], "__newname": SCRIPTS["sync"], "script_type": "Scheduler Event", "event_frequency": "Hourly",
                    "script": sync, "disabled": 0}).insert(ignore_permissions=True)
    for view, code in [("Form", form_js), ("List", list_js)]:
        frappe.get_doc({"doctype": "Client Script", "name": CLIENT[view], "__newname": CLIENT[view], "dt": DT, "view": view, "enabled": 1, "script": code}).insert(ignore_permissions=True)

    # dashboard: one shortcut after the last shortcut, one link in the requests card
    content = json.loads(ws.content or "[]")
    pos = 0
    for i, b in enumerate(content):
        if b.get("type") == "shortcut" or (pos == 0 and b.get("type") == "header"):
            pos = i + 1
    content.insert(pos, {"id": "er17sc", "type": "shortcut", "data": {"shortcut_name": "Request Supplies", "col": 3}})
    links = [l.as_dict() for l in ws.links]
    at = None
    for i, l in enumerate(links):
        if l.type == "Card Break":
            at = i + 1 if (at is None or "request" in (l.label or "").lower()) else at
    card = [l for l in links if l.type == "Card Break" and "request" in (l.label or "").lower()]
    ws.append("shortcuts", {"type": "DocType", "link_to": DT, "label": "Request Supplies", "doc_view": "List", "color": "Blue"})
    new_links = []
    for l in links:
        new_links.append({k: l.get(k) for k in ["type", "label", "link_type", "link_to", "is_query_report", "link_count", "onboard", "only_for", "dependencies", "hidden", "icon", "description", "report_ref_doctype"]})
    entry = {"type": "Link", "link_type": "DocType", "link_to": DT, "label": "Request Supplies", "onboard": 0, "link_count": 0, "is_query_report": 0}
    if card:
        new_links[at - 1]["link_count"] = (new_links[at - 1].get("link_count") or 0) + 1
        new_links.insert(at, entry)
    else:
        new_links.append({"type": "Card Break", "label": "Requests", "link_type": "DocType", "link_count": 1})
        new_links.append(entry)
        content.append({"id": "er17card", "type": "card", "data": {"card_name": "Requests", "col": 4}})
    ws.content = json.dumps(content, ensure_ascii=False)
    ws.set("links", new_links)
    ws.save(ignore_permissions=True)

    # one page for the storekeepers, one for the office managers
    def flt(state):
        return json.dumps({"workflow_state": state})
    pages = [[STORE_WS, STORE_ROLE, 0.6, [["To Issue", DT, flt(S_STORE), "Orange", "{} waiting"], ["Waiting for Goods", DT, flt(S_PROC), "Blue", "{} ordered"],
                                          ["All Requests", DT, "", "Grey", ""], ["Short List of Items", LIST, "", "Grey", ""]]],
             [OFFICE_WS, OFFICE_ROLE, 0.7, [["Waiting for Office Manager", DT, flt(S_OFFICE), "Orange", "{} waiting"], ["Sent to Stores", DT, flt(S_STORE), "Blue", "{} at Stores"],
                                            ["Being Ordered", DT, flt(S_PROC), "Blue", "{} ordered"], ["All Office Requests", DT, "", "Grey", ""]]]]
    for p in pages:
        cuts = []
        blocks = [{"id": "er17h", "type": "header", "data": {"text": '<span class="h4"><b>Employee Requests</b></span>', "col": 12}}]
        for c in p[3]:
            cuts.append({"type": "DocType", "link_to": c[1], "label": c[0], "doc_view": "List", "stats_filter": c[2], "color": c[3], "format": c[4]})
            blocks.append({"id": "er17s" + str(len(blocks)), "type": "shortcut", "data": {"shortcut_name": c[0], "col": 3}})
        frappe.get_doc({"doctype": "Workspace", "name": p[0], "label": p[0], "title": p[0], "module": "Self Service" if frappe.db.exists("Module Def", "Self Service") else MODULE,
            "public": 1, "icon": "stock", "sequence_id": p[2], "roles": [{"role": p[1]}], "shortcuts": cuts, "content": json.dumps(blocks)}).insert(ignore_permissions=True)
    print("DONE. Everyone: refresh the browser (Ctrl+Shift+R).")
