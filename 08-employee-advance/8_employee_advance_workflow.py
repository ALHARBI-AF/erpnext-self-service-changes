# STEP 8 - Approval workflow for Employee Advance (السلف), following the Authority Matrix.
# Adds an "Advance Type" field with two options:
#   Personal   (matrix row "advances and personal loans", HR section):
#       Employee sends -> Direct Manager -> Pending HR Review (HR checks the 75% end-of-service cap) -> Pending CEO Approval -> Approved
#   Petty Cash (no matrix row, follows "OPEX in budget"):
#       Employee sends -> Direct Manager (always, even the CEO) -> Pending Finance Review (CFO or Accounts Manager, final) -> Approved
#       At or above PETTY_CASH_CEO_LIMIT the CEO approves after Finance, unless the CEO already approved as the direct manager.
# Personal only: when the direct manager IS the CEO, the manager step is skipped (same as Travel Request 6c).
# When the employee IS the CEO, the CEO step is skipped (his manager, the Board Chair, already approved).
# Approved = submitted, status "Unpaid". Finance then pays it as usual (Make > Payment Entry).
# The direct manager is read from the Employee record: "Reports To" -> that employee's "User ID".
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
HR_ROLE = "Travel HR Reviewer"     # HR reviewers for personal advances
CEO_ROLE = "CEO"                   # existing role (ceo@)
CFO_ROLE = "CFO"                   # created if it does not exist
FIN_ROLES = [CFO_ROLE, "Accounts Manager"]   # petty cash finance step: a holder of ANY of these roles can approve (same level)
FIN_SAME_COMPANY = True            # True: an Accounts Manager only approves petty cash of their own company (company on their Employee record).
                                   # The CFO role always covers every company.
CFO_USERS = []                     # CFO login(s), e.g. ["cfo@example.com"]. Gets the CFO role.
PETTY_CASH_CEO_LIMIT = 100000      # petty cash at or above this amount (SAR) also needs the CEO
PETTY_CASH_ACCOUNT = {}            # optional: {"Company name": "Petty Cash account name"} - filled in automatically on petty cash advances
WORKFLOW_NAME = "Employee Advance Approval"
DT = "Employee Advance"

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if frappe.db.exists("Workflow", WORKFLOW_NAME):
    frappe.throw(f"Workflow '{WORKFLOW_NAME}' already exists. Run the step 8 UNDO first if you want to rebuild it.")

S_DRAFT = "Draft"
S_MGR = "Pending Manager Approval"
S_HR = "Pending HR Review"
S_FIN = "Pending Finance Review"
S_CEO = "Pending CEO Approval"
S_OK = "Approved"
S_NO = "Rejected"
S_CANCEL = "Cancelled"
SCRIPT_BEFORE = "Employee Advance - Find Direct Manager"
SCRIPT_AFTER = "Employee Advance - Share With Next Approver"
SCRIPT_GUARD = "Employee Advance - Only Submit Through Workflow"
SCRIPT_SUBMIT = "Employee Advance - Notify On Approval"

undo = {"step": 8, "workflow": WORKFLOW_NAME, "deactivated_workflows": [], "server_scripts": [], "custom_fields": [],
        "states_created": [], "actions_created": [], "role_created": None, "cfo_role": CFO_ROLE, "roles_added": [],
        "perm_rows_created": [], "perm_rows_before": [], "workflow_state_before": {}}
problems = 0
print("PERSONAL:   Employee -> Direct Manager -> HR review -> CEO approval")
print(f"PETTY CASH: Employee -> Direct Manager -> Finance review and final approval ({' or '.join(FIN_ROLES)}) (+ CEO from {PETTY_CASH_CEO_LIMIT:,} unless the CEO approved as manager)")

def holders(role):
    if not frappe.db.exists("Role", role):
        return []
    return sorted(set(u for u in frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent")
                      if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")))

# ---------- 1. Checks ----------
for w in frappe.get_all("Workflow", {"document_type": DT, "is_active": 1}, pluck="name"):
    print(f"NOTE active workflow '{w}' on {DT} will be switched off (undo switches it back on)")
    undo["deactivated_workflows"].append(w)
if not frappe.db.exists("Role", HR_ROLE):
    frappe.throw(f"Role '{HR_ROLE}' not found. Fix HR_ROLE.")
if not frappe.db.exists("Role", CEO_ROLE):
    frappe.throw(f"Role '{CEO_ROLE}' not found. Fix CEO_ROLE.")
hr_users = holders(HR_ROLE)
ceo_users = holders(CEO_ROLE)
print(f"HR review: role {HR_ROLE}: {', '.join(hr_users) or 'nobody'}")
print(f"CEO approval: role {CEO_ROLE}: {', '.join(ceo_users) or 'nobody'}")
if not hr_users:
    print(f"STOP nobody has role {HR_ROLE}"); problems += 1
if not ceo_users:
    print(f"STOP nobody has role {CEO_ROLE}"); problems += 1
cfo_now = holders(CFO_ROLE)
print(f"Finance review (petty cash): role {CFO_ROLE}: " + (', '.join(cfo_now) if cfo_now else "does not exist yet / nobody") +
      (f"; will add {', '.join(CFO_USERS)}" if CFO_USERS else ""))
for u in CFO_USERS:
    if not frappe.db.exists("User", u):
        print(f"STOP CFO user {u} not found"); problems += 1
for r in FIN_ROLES[1:]:
    if not frappe.db.exists("Role", r):
        print(f"STOP role '{r}' not found. Fix FIN_ROLES."); problems += 1
    else:
        h = holders(r)
        print(f"Finance review (petty cash): role {r}: {len(h)} user(s)" + (", each only for their own company:" if FIN_SAME_COMPANY else ", for every company:"))
        for u in h:
            co = frappe.db.get_value("Employee", {"user_id": u, "status": "Active"}, "company")
            print(f"     {u}: " + (co or ("no active Employee record, so they cannot approve" if FIN_SAME_COMPANY else "no Employee record")))
if not cfo_now and not CFO_USERS and not any(holders(r) for r in FIN_ROLES[1:]):
    print(f"WARN nobody can approve petty cash, so it will wait at '{S_FIN}'. Put the CFO login in CFO_USERS.")
for comp, acc in PETTY_CASH_ACCOUNT.items():
    if not frappe.db.exists("Company", comp):
        print(f"STOP PETTY_CASH_ACCOUNT: company '{comp}' not found"); problems += 1
    elif frappe.db.get_value("Account", acc, "company") != comp:
        print(f"STOP PETTY_CASH_ACCOUNT: account '{acc}' not found in company '{comp}'"); problems += 1
    elif frappe.db.get_value("Account", acc, "account_type") != "Receivable" or frappe.db.get_value("Account", acc, "is_group"):
        print(f"STOP PETTY_CASH_ACCOUNT: '{acc}' must be a ledger (not group) of Account Type 'Receivable', like the Employee Advances account"); problems += 1
    else:
        print(f"PETTY CASH account for {comp}: {acc}")
if not PETTY_CASH_ACCOUNT:
    found = frappe.get_all("Account", {"is_group": 0, "disabled": 0, "root_type": "Asset"}, ["name", "company", "account_type"])
    found = [a for a in found if any(k in a.name.lower() for k in ("petty", "عهد", "نثري", "imprest"))]
    print("Possible petty cash accounts (fill PETTY_CASH_ACCOUNT later if you want them set automatically): " +
          (", ".join(f"{a.name} [{a.company}, type {a.account_type or 'none'}]" for a in found) or "none found") +
          ". It must be of Account Type 'Receivable'.")
for name in [SCRIPT_BEFORE, SCRIPT_AFTER, SCRIPT_GUARD, SCRIPT_SUBMIT]:
    if frappe.db.exists("Server Script", name):
        print(f"STOP server script '{name}' already exists. Run the step 8 UNDO first."); problems += 1
if problems and not DRY_RUN:
    frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed. Fix them and run again.")

emps = frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, ["name", "employee_name", "user_id", "reports_to"], order_by="name")
no_mgr = 0
skip = 0
for e in emps:
    mu = frappe.db.get_value("Employee", e.reports_to, "user_id") if e.reports_to else None
    why = None
    if not e.reports_to:
        why = "no 'Reports To' on the Employee record"
    elif not mu:
        why = f"manager {e.reports_to} has no User ID (login)"
    elif not frappe.db.get_value("User", mu, "enabled"):
        why = f"manager login {mu} is disabled"
    if why:
        no_mgr += 1
        print(f"WARN {e.name} {e.employee_name}: {why}. Their advances cannot be sent until this is fixed.")
    elif mu in ceo_users:
        skip += 1
print(f"Employees with a login: {len(emps)}, missing a usable direct manager: {no_mgr}, reporting to the CEO (manager step skipped for Personal only): {skip}")
counts = {}
for r in frappe.get_all(DT, fields=["docstatus", "status"], limit_page_length=0):
    k = ["Draft", "Submitted", "Cancelled"][r.docstatus] + (f" ({r.status})" if r.docstatus == 1 else "")
    counts[k] = counts.get(k, 0) + 1
print(f"Existing {DT} records: " + (", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "none"))

# ---------- 2. CFO role ----------
if not frappe.db.exists("Role", CFO_ROLE):
    print(f"ADD  role {CFO_ROLE}")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Role", "role_name": CFO_ROLE, "desk_access": 1}).insert(ignore_permissions=True)
        undo["role_created"] = CFO_ROLE
for u in CFO_USERS:
    if frappe.db.exists("User", u) and not frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": CFO_ROLE}):
        print(f"ADD  role {CFO_ROLE} to {u}")
        if not DRY_RUN:
            ud = frappe.get_doc("User", u)
            ud.append("roles", {"role": CFO_ROLE})
            ud.save(ignore_permissions=True)
            undo["roles_added"].append(u)

# ---------- 3. Permissions on Employee Advance for HR and CFO ----------
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
FULL = {"select": 1, "read": 1, "write": 1, "submit": 1, "cancel": 1, "report": 1, "export": 1, "print": 1, "email": 1}
if not frappe.db.exists("Custom DocPerm", {"parent": DT}):
    for r in frappe.get_all("DocPerm", {"parent": DT}, PERM_FIELDS):
        print(f"COPY standard permission row for {r.role} level {r.permlevel} (needed before adding custom rows)")
        if not DRY_RUN:
            d = {"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions"}
            d.update(r)
            undo["perm_rows_created"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
for role in [HR_ROLE] + FIN_ROLES:
    row = frappe.get_all("Custom DocPerm", {"parent": DT, "role": role, "permlevel": 0, "if_owner": 0}, ["name"] + PERM_FIELDS)
    missing = [k for k in FULL if not (row and row[0].get(k))]
    if not missing:
        print(f"KEEP {role} already has access to {DT}")
        continue
    print(f"SET  {role} on {DT}: add {', '.join(missing)}")
    if not DRY_RUN:
        if row:
            undo["perm_rows_before"].append(row[0])
            p = frappe.get_doc("Custom DocPerm", row[0].name)
        else:
            p = frappe.get_doc({"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType",
                                "parentfield": "permissions", "role": role, "permlevel": 0})
        p.update(FULL)
        p.save(ignore_permissions=True)
        if not row:
            undo["perm_rows_created"].append(p.name)

# ---------- 4. Fields on the form ----------
fields = [
    {"fieldname": "advance_type", "label": "Advance Type", "fieldtype": "Select", "options": "Personal\nPetty Cash",
     "default": "Personal", "reqd": 1, "insert_after": "employee_name", "in_list_view": 1, "in_standard_filter": 1,
     "allow_on_submit": 0, "translatable": 0,
     "description": "Personal = advance/loan to the employee (HR + CEO). Petty Cash = company cash float for expenses (Finance)."},
    {"fieldname": "direct_manager_user", "label": "Direct Manager", "fieldtype": "Link", "options": "User",
     "insert_after": "advance_type", "read_only": 1, "no_copy": 1, "in_standard_filter": 1},
    {"fieldname": "other_open_advances", "label": "Other Open Personal Advances", "fieldtype": "Currency",
     "insert_after": "direct_manager_user", "read_only": 1, "no_copy": 1, "depends_on": 'eval:doc.advance_type!="Petty Cash"',
     "description": "Approved personal advances of this employee not yet settled (for HR's 75% end-of-service check)."},
]
for f in fields:
    if frappe.db.exists("Custom Field", {"dt": DT, "fieldname": f["fieldname"]}) or frappe.get_meta(DT).has_field(f["fieldname"]):
        print(f"KEEP field {f['fieldname']} already exists")
        continue
    print(f"ADD  field '{f['label']}' ({f['fieldname']}) on {DT}")
    if not DRY_RUN:
        d = {"doctype": "Custom Field", "dt": DT}
        d.update(f)
        undo["custom_fields"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
had_state_field = frappe.db.exists("Custom Field", {"dt": DT, "fieldname": "workflow_state"})
if not DRY_RUN:
    for n in frappe.get_all(DT, {"advance_type": ["in", ["", None]]}, pluck="name", limit_page_length=0):
        frappe.db.set_value(DT, n, "advance_type", "Personal", update_modified=False)

# ---------- 5. Workflow states and actions (shared lists, only missing ones are added) ----------
for s, style in {S_DRAFT: "", S_MGR: "Warning", S_HR: "Warning", S_FIN: "Warning", S_CEO: "Warning",
                 S_OK: "Success", S_NO: "Danger", S_CANCEL: "Inverse"}.items():
    if not frappe.db.exists("Workflow State", s):
        print(f"ADD  workflow state '{s}'")
        if not DRY_RUN:
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": s, "style": style}).insert(ignore_permissions=True)
            undo["states_created"].append(s)
for a in ["Send for Approval", "Approve", "Reject", "Cancel"]:
    if not frappe.db.exists("Workflow Action Master", a):
        print(f"ADD  workflow action '{a}'")
        if not DRY_RUN:
            frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": a}).insert(ignore_permissions=True)
            undo["actions_created"].append(a)

# ---------- 6. The workflow ----------
def has_role(user_expr, role):
    return f'frappe.db.get_value("Has Role", {{"parent": {user_expr}, "parenttype": "User", "role": "{role}"}}, "name")'
MGR_IS_CEO = has_role('doc.direct_manager_user or "-"', CEO_ROLE) + " is not None"
MGR_NOT_CEO = has_role('doc.direct_manager_user or "-"', CEO_ROLE) + " is None"
EMP_USER = 'frappe.db.get_value("Employee", doc.employee, "user_id") or "-"'
EMP_IS_CEO = has_role(EMP_USER, CEO_ROLE) + " is not None"
EMP_NOT_CEO = has_role(EMP_USER, CEO_ROLE) + " is None"
PETTY = 'doc.advance_type == "Petty Cash"'
PERSONAL = 'doc.advance_type != "Petty Cash"'
AMOUNT = "(doc.advance_amount or 0) * (doc.exchange_rate or 1)"
IS_MGR = "doc.direct_manager_user == frappe.session.user"
LIMIT = str(PETTY_CASH_CEO_LIMIT)
states = [
    {"state": S_DRAFT, "doc_status": "0", "allow_edit": "All"},
    {"state": S_MGR, "doc_status": "0", "allow_edit": HR_ROLE},
    {"state": S_HR, "doc_status": "0", "allow_edit": HR_ROLE},
    {"state": S_FIN, "doc_status": "0", "allow_edit": CFO_ROLE},
    {"state": S_CEO, "doc_status": "0", "allow_edit": CEO_ROLE},
    {"state": S_NO, "doc_status": "0", "allow_edit": HR_ROLE},
    {"state": S_OK, "doc_status": "1", "allow_edit": CFO_ROLE},
    {"state": S_CANCEL, "doc_status": "2", "allow_edit": CFO_ROLE},
]
T = lambda s, a, n, who, cond=None, selfok=0: {"state": s, "action": a, "next_state": n, "allowed": who,
                                                "condition": cond, "allow_self_approval": selfok}
transitions = [
    T(S_DRAFT, "Send for Approval", S_MGR, "All", f"({MGR_NOT_CEO}) or {PETTY}", 1),
    T(S_DRAFT, "Send for Approval", S_HR, "All", f"{MGR_IS_CEO} and {PERSONAL}", 1),
    T(S_MGR, "Approve", S_HR, "All", f"{IS_MGR} and {PERSONAL}", 1),
    T(S_MGR, "Approve", S_FIN, "All", f"{IS_MGR} and {PETTY}", 1),
    T(S_MGR, "Reject", S_NO, "All", IS_MGR, 1),
    T(S_HR, "Approve", S_CEO, HR_ROLE, EMP_NOT_CEO),
    T(S_HR, "Approve", S_OK, HR_ROLE, EMP_IS_CEO),
    T(S_HR, "Reject", S_NO, HR_ROLE),
    T(S_CEO, "Approve", S_OK, CEO_ROLE),
    T(S_CEO, "Reject", S_NO, CEO_ROLE),
    T(S_OK, "Cancel", S_CANCEL, HR_ROLE, None, 1),
]
SAME_CO = ' and frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "company") == doc.company'
fin_steps = []
for r in FIN_ROLES:
    sc = SAME_CO if (FIN_SAME_COMPANY and r != CFO_ROLE) else ""
    fin_steps += [T(S_FIN, "Approve", S_OK, r, f"({AMOUNT} < {LIMIT} or {EMP_IS_CEO} or {MGR_IS_CEO})" + sc),
                  T(S_FIN, "Approve", S_CEO, r, f"{AMOUNT} >= {LIMIT} and {EMP_NOT_CEO} and {MGR_NOT_CEO}" + sc),
                  T(S_FIN, "Reject", S_NO, r, sc[5:] if sc else None)]
transitions = transitions[:8] + fin_steps + transitions[8:] + [T(S_OK, "Cancel", S_CANCEL, r, None, 1) for r in FIN_ROLES]
NICE = {f"({MGR_NOT_CEO}) or {PETTY}": "Petty Cash always; Personal when manager is not the CEO", f"{MGR_IS_CEO} and {PERSONAL}": "manager is the CEO, Personal", f"{IS_MGR} and {PERSONAL}": "Personal",
        f"{IS_MGR} and {PETTY}": "Petty Cash", IS_MGR: "", EMP_NOT_CEO: "", EMP_IS_CEO: "employee is the CEO",
        f"({AMOUNT} < {LIMIT} or {EMP_IS_CEO} or {MGR_IS_CEO})": f"under {PETTY_CASH_CEO_LIMIT:,}, or the CEO already approved as manager",
        f"{AMOUNT} >= {LIMIT} and {EMP_NOT_CEO} and {MGR_NOT_CEO}": f"{PETTY_CASH_CEO_LIMIT:,} or more, manager not the CEO"}
for t in transitions:
    who = "the direct manager" if (t["condition"] or "").startswith(IS_MGR) else ("the employee (or HR on their behalf)" if t["allowed"] == "All" else t["allowed"])
    c = (t["condition"] or "").replace(SAME_CO, "").replace(SAME_CO[5:], "")
    when = ", ".join(x for x in [NICE.get(c, ""), "own company only" if c != (t["condition"] or "") else ""] if x)
    print(f"FLOW {t['state']:25} --{t['action']:>17}--> {t['next_state']:25} by {who}" + (f"  [{when}]" if when else ""))

known = [s["state"] for s in states]
remap = {}
for r in frappe.get_all(DT, fields=["name", "docstatus", "workflow_state"] if frappe.get_meta(DT).has_field("workflow_state") else ["name", "docstatus"], limit_page_length=0):
    old = r.get("workflow_state")
    if old in known:
        continue
    remap[r.name] = [old, [S_DRAFT, S_OK, S_CANCEL][r.docstatus]]
summary = {}
for k, v in remap.items():
    key = f"'{v[0] or '(empty)'}' -> '{v[1]}'"
    summary[key] = summary.get(key, 0) + 1
for k, n in sorted(summary.items()):
    print(f"SET  existing advances {k}: {n}")
if not DRY_RUN:
    frappe.get_doc({"doctype": "Workflow", "workflow_name": WORKFLOW_NAME, "document_type": DT, "is_active": 1,
                    "workflow_state_field": "workflow_state", "send_email_alert": 0, "override_status": 0,
                    "states": states, "transitions": transitions}).insert(ignore_permissions=True)
    if not had_state_field:
        n = frappe.db.get_value("Custom Field", {"dt": DT, "fieldname": "workflow_state"})
        if n:
            undo["custom_fields"].append(n)
    for name, v in remap.items():
        frappe.db.set_value(DT, name, "workflow_state", v[1], update_modified=False)
        undo["workflow_state_before"][name] = v[0]

# ---------- 7. Server scripts ----------
before_save = """# Made by step 8. Fills 'Direct Manager' (Employee > Reports To > User ID) while the advance is a draft,
# shows HR the employee's other open personal advances, and sets the petty cash account if configured.
if doc.docstatus == 0 and doc.get("workflow_state") in (None, "", "S_DRAFT", "S_MGR"):
    emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
    mgr_emp = frappe.db.get_value("Employee", doc.employee, "reports_to") if doc.employee else None
    mgr_user = frappe.db.get_value("Employee", mgr_emp, "user_id") if mgr_emp else None
    if mgr_user and (mgr_user == emp_user or not frappe.db.get_value("User", mgr_user, "enabled")):
        mgr_user = None
    doc.direct_manager_user = mgr_user
    if doc.get("workflow_state") == "S_MGR" and not mgr_user:
        frappe.throw("This employee has no direct manager with an active login (Employee > Reports To). Please ask HR to set it, then send again.")
if not doc.advance_type:
    doc.advance_type = "Personal"
if doc.docstatus == 0 and doc.employee:
    total = 0
    for a in frappe.get_all("Employee Advance", {"employee": doc.employee, "docstatus": 1, "name": ["!=", doc.name or "-"]},
                            ["advance_type", "advance_amount", "claimed_amount", "return_amount"]):
        if a.advance_type != "Petty Cash":
            rest = (a.advance_amount or 0) - (a.claimed_amount or 0) - (a.return_amount or 0)
            if rest > 0:
                total += rest
    doc.other_open_advances = total
PETTY_ACC = PETTY_CASH_ACCOUNT
if doc.docstatus == 0 and doc.advance_type == "Petty Cash" and PETTY_ACC.get(doc.company):
    doc.advance_account = PETTY_ACC.get(doc.company)
""".replace("S_DRAFT", S_DRAFT).replace("S_MGR", S_MGR).replace("PETTY_CASH_ACCOUNT", repr(PETTY_CASH_ACCOUNT))

after_save = """# Made by step 8. When the advance moves to a new step, give the next approver access and a bell notification.
before = doc.get_doc_before_save()
old_state = before.get("workflow_state") if before else None
state = doc.get("workflow_state")
def holders(role):
    return [u for u in frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent")
            if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
if state and state != old_state:
    emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
    label = "Employee Advance " + doc.name + " (" + (doc.advance_type or "Personal") + ", " + (doc.employee_name or "") + ", " + str(doc.advance_amount) + ")"
    share_with = []
    notify = []
    msg = ""
    if state == "S_MGR" and doc.direct_manager_user:
        share_with = [[doc.direct_manager_user, 0]]
        notify = [doc.direct_manager_user]
        msg = label + " is waiting for your approval as direct manager"
    elif state == "S_HR":
        notify = holders("HR_ROLE")
        share_with = [[u, 1] for u in notify]
        msg = label + " is waiting for HR review"
    elif state == "S_FIN":
        notify = holders(FIN_ROLES[0])
        for r in FIN_ROLES[1:]:
            for u in holders(r):
                if not SAME_CO or frappe.db.get_value("Employee", {"user_id": u, "status": "Active"}, "company") == doc.company:
                    notify.append(u)
        share_with = [[u, 1] for u in notify]
        msg = label + " is waiting for Finance review"
    elif state == "S_CEO":
        notify = holders("CEO_ROLE")
        share_with = [[u, 1] for u in notify]
        msg = label + " is waiting for CEO approval"
    elif state == "S_NO" and emp_user:
        notify = [emp_user]
        msg = "Your Employee Advance " + doc.name + " was rejected by " + frappe.session.user
    for s in share_with:
        existing = frappe.db.get_value("DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "user": s[0]})
        sh = frappe.get_doc("DocShare", existing) if existing else frappe.new_doc("DocShare")
        sh.update({"user": s[0], "share_doctype": doc.doctype, "share_name": doc.name, "everyone": 0,
                   "read": 1, "write": 1, "submit": s[1]})
        sh.flags.ignore_share_permission = True
        sh.save(ignore_permissions=True)
    for u in set(notify):
        if u != frappe.session.user:
            frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "subject": msg,
                            "document_type": doc.doctype, "document_name": doc.name,
                            "from_user": frappe.session.user}).insert(ignore_permissions=True)
""".replace("S_MGR", S_MGR).replace("S_HR", S_HR).replace("S_FIN", S_FIN).replace("S_CEO", S_CEO).replace("S_NO", S_NO) \
   .replace("HR_ROLE", HR_ROLE).replace("FIN_ROLES", repr(FIN_ROLES)).replace("CEO_ROLE", CEO_ROLE).replace("SAME_CO", repr(FIN_SAME_COMPANY))

before_submit = """# Made by step 8. Stops anyone submitting an advance directly (form, API, list view) and skipping approvals.
before = doc.get_doc_before_save()
was = before.get("workflow_state") if before else None
user = frappe.session.user
roles = frappe.get_all("Has Role", {"parent": user, "parenttype": "User"}, pluck="role")
ok = user == "Administrator"
if doc.get("workflow_state") == "S_OK":
    if was == "S_CEO" and "CEO_ROLE" in roles:
        ok = True
    fin_other = False
    for r in FIN_ROLES[1:]:
        if r in roles:
            fin_other = True
    if fin_other and SAME_CO and frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "company") != doc.company:
        fin_other = False
    if was == "S_FIN" and (FIN_ROLES[0] in roles or fin_other):
        ok = True
    if was == "S_HR" and "HR_ROLE" in roles:
        ok = True
if not ok:
    frappe.throw("Employee Advances are approved through the workflow buttons (Send for Approval / Approve). Direct submit is not allowed.")
""".replace("S_OK", S_OK).replace("S_CEO", S_CEO).replace("S_FIN", S_FIN).replace("S_HR", S_HR) \
   .replace("HR_ROLE", HR_ROLE).replace("FIN_ROLES", repr(FIN_ROLES)).replace("CEO_ROLE", CEO_ROLE).replace("SAME_CO", repr(FIN_SAME_COMPANY))

after_submit = """# Made by step 8. Tells the employee the advance is approved, and Finance that it is ready to pay.
emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
notify = []
if emp_user:
    notify.append([emp_user, "Your Employee Advance " + doc.name + " is approved. Finance will pay it."])
for u in frappe.get_all("Has Role", {"role": ["in", FIN_ROLES], "parenttype": "User"}, pluck="parent"):
    if SAME_CO and not frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": FIN_ROLES[0]}) \
            and frappe.db.get_value("Employee", {"user_id": u, "status": "Active"}, "company") != doc.company:
        continue
    if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled"):
        notify.append([u, "Employee Advance " + doc.name + " (" + (doc.advance_type or "Personal") + ", " + (doc.employee_name or "") + ", " + str(doc.advance_amount) + ") is approved and ready for payment"])
sent = []
for n in notify:
    if n[0] != frappe.session.user and n[0] not in sent:
        sent.append(n[0])
        if n[0] != emp_user and not frappe.db.exists("DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "user": n[0]}):
            sh = frappe.new_doc("DocShare")
            sh.update({"user": n[0], "share_doctype": doc.doctype, "share_name": doc.name, "everyone": 0, "read": 1})
            sh.flags.ignore_share_permission = True
            sh.save(ignore_permissions=True)
        frappe.get_doc({"doctype": "Notification Log", "for_user": n[0], "type": "Alert", "subject": n[1],
                        "document_type": doc.doctype, "document_name": doc.name,
                        "from_user": frappe.session.user}).insert(ignore_permissions=True)
""".replace("FIN_ROLES", repr(FIN_ROLES)).replace("SAME_CO", repr(FIN_SAME_COMPANY))
for name, event, code in [(SCRIPT_BEFORE, "Before Save", before_save), (SCRIPT_AFTER, "After Save", after_save),
                          (SCRIPT_GUARD, "Before Submit", before_submit), (SCRIPT_SUBMIT, "After Submit", after_submit)]:
    print(f"ADD  server script '{name}' ({event})")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Server Script", "name": name, "__newname": name, "script_type": "DocType Event",
                        "reference_doctype": DT, "doctype_event": event, "script": code,
                        "disabled": 0}).insert(ignore_permissions=True)
        undo["server_scripts"].append(name)

# ---------- 8. Switch off the old workflow(s) ----------
for w in undo["deactivated_workflows"]:
    print(f"OFF  workflow '{w}'")
    if not DRY_RUN:
        frappe.db.set_value("Workflow", w, "is_active", 0)
if not DRY_RUN:
    frappe.db.set_value("Workflow", WORKFLOW_NAME, "is_active", 1)

if DRY_RUN:
    print("STOP lines must be fixed before the real run." if problems else "No blocking problems.")
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step8_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Everyone: refresh the browser (Ctrl+Shift+R) to see the workflow buttons.")
