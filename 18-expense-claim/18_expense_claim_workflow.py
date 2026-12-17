# STEP 18 - Approval workflow for Expense Claim, same path as Employee Advance "Petty Cash" (step 8).
#   Employee sends -> Direct Manager (always, even the CEO) -> Pending Finance Review (CFO, or Accounts Manager of the same company) -> Approved
#   At or above CEO_LIMIT the CEO approves after Finance, unless the CEO already approved as the direct manager.
# The direct manager is Employee > Reports To > User ID. It is written into the claim's "Expense Approver" field
# (ERPNext requires that field), so whatever the employee picks there is replaced by their direct manager.
# Replaces the old "Expense Claim Workflow" (copied from leave, used the Leave Approver). It is switched off; undo switches it back on.
# Approved = submitted with Approval Status "Approved" (status Unpaid). Finance then pays it as usual.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
CEO_ROLE = "CEO"
CFO_ROLE = "CFO"
FIN_ROLES = [CFO_ROLE, "Accounts Manager"]   # Finance step: a holder of ANY of these roles can approve (same level)
FIN_SAME_COMPANY = True            # True: an Accounts Manager only approves claims of their own company. The CFO covers every company.
CEO_LIMIT = 100000                 # claims at or above this amount (SAR) also need the CEO after Finance
WORKFLOW_NAME = "Expense Claim Approval"
DT = "Expense Claim"

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if frappe.db.exists("Workflow", WORKFLOW_NAME):
    frappe.throw(f"Workflow '{WORKFLOW_NAME}' already exists. Run the step 18 UNDO first if you want to rebuild it.")

S_DRAFT = "Draft"
S_MGR = "Pending Manager Approval"
S_FIN = "Pending Finance Review"
S_CEO = "Pending CEO Approval"
S_OK = "Approved"
S_NO = "Rejected"
S_CANCEL = "Cancelled"
SCRIPT_BEFORE = "Expense Claim - Find Direct Manager"
SCRIPT_AFTER = "Expense Claim - Share With Next Approver"
SCRIPT_GUARD = "Expense Claim - Only Submit Through Workflow"
SCRIPT_SUBMIT = "Expense Claim - Notify On Approval"

undo = {"step": 18, "workflow": WORKFLOW_NAME, "deactivated_workflows": [], "server_scripts": [], "custom_fields": [],
        "states_created": [], "actions_created": [], "perm_rows_created": [], "perm_rows_before": [], "workflow_state_before": {}}
problems = 0
print(f"EXPENSE CLAIM: Employee -> Direct Manager -> Finance review and final approval ({' or '.join(FIN_ROLES)}) (+ CEO from {CEO_LIMIT:,} unless the CEO approved as manager)")

def holders(role):
    if not frappe.db.exists("Role", role):
        return []
    return sorted(set(u for u in frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent")
                      if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")))

# ---------- 1. Checks ----------
for w in frappe.get_all("Workflow", {"document_type": DT, "is_active": 1}, pluck="name"):
    print(f"NOTE active workflow '{w}' on {DT} will be switched off (undo switches it back on)")
    undo["deactivated_workflows"].append(w)
for r in [CEO_ROLE] + FIN_ROLES:
    if not frappe.db.exists("Role", r):
        print(f"STOP role '{r}' not found"); problems += 1
print(f"CEO approval: role {CEO_ROLE}: {', '.join(holders(CEO_ROLE)) or 'nobody'}")
print(f"Finance review: role {CFO_ROLE} (every company): {', '.join(holders(CFO_ROLE)) or 'nobody'}")
for r in FIN_ROLES[1:]:
    h = holders(r)
    print(f"Finance review: role {r}: {len(h)} user(s)" + (", each only for their own company:" if FIN_SAME_COMPANY else ", for every company:"))
    for u in h:
        co = frappe.db.get_value("Employee", {"user_id": u, "status": "Active"}, "company")
        print(f"     {u}: " + (co or ("no active Employee record, so they cannot approve" if FIN_SAME_COMPANY else "no Employee record")))
for name in [SCRIPT_BEFORE, SCRIPT_AFTER, SCRIPT_GUARD, SCRIPT_SUBMIT]:
    if frappe.db.exists("Server Script", name):
        print(f"STOP server script '{name}' already exists. Run the step 18 UNDO first."); problems += 1
if problems and not DRY_RUN:
    frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed. Fix them and run again.")

ceo_users = holders(CEO_ROLE)
emps = frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, ["name", "employee_name", "user_id", "reports_to", "expense_approver"], order_by="name")
no_mgr = 0
differs = 0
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
        print(f"WARN {e.name} {e.employee_name}: {why}. Their expense claims cannot be sent until this is fixed.")
    elif e.expense_approver and e.expense_approver != mu:
        differs += 1
print(f"Employees with a login: {len(emps)}, missing a usable direct manager: {no_mgr}")
print(f"NOTE {differs} employee(s) have an Expense Approver on their Employee record that is not their direct manager. Claims will go to the direct manager (Reports To) instead.")

# ---------- 2. Permissions on Expense Claim ----------
# Approval Status is a level-1 field: Finance and the CEO must be able to write level 1, otherwise ERPNext resets it and refuses the submit.
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
FULL = {"select": 1, "read": 1, "write": 1, "submit": 1, "cancel": 1, "report": 1, "export": 1, "print": 1, "email": 1}
want = [(r, 0, FULL) for r in FIN_ROLES] + [(r, 1, {"read": 1, "write": 1}) for r in FIN_ROLES + [CEO_ROLE]]
if not frappe.db.exists("Custom DocPerm", {"parent": DT}):
    for r in frappe.get_all("DocPerm", {"parent": DT}, PERM_FIELDS):
        print(f"COPY standard permission row for {r.role} level {r.permlevel} (needed before adding custom rows)")
        if not DRY_RUN:
            d = {"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions"}
            d.update(r)
            undo["perm_rows_created"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
for w in want:
    role = w[0]
    lvl = w[1]
    flags = w[2]
    row = frappe.get_all("Custom DocPerm", {"parent": DT, "role": role, "permlevel": lvl, "if_owner": 0}, ["name"] + PERM_FIELDS)
    missing = [k for k in flags if not (row and row[0].get(k))]
    if not missing:
        print(f"KEEP {role} level {lvl} already has {', '.join(flags)}")
        continue
    print(f"SET  {role} level {lvl} on {DT}: add {', '.join(missing)}")
    if not DRY_RUN:
        if row:
            undo["perm_rows_before"].append(row[0])
            p = frappe.get_doc("Custom DocPerm", row[0].name)
        else:
            p = frappe.get_doc({"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType",
                                "parentfield": "permissions", "role": role, "permlevel": lvl})
        p.update(flags)
        p.save(ignore_permissions=True)
        if not row:
            undo["perm_rows_created"].append(p.name)
had_state_field = frappe.db.exists("Custom Field", {"dt": DT, "fieldname": "workflow_state"}) or frappe.get_meta(DT).has_field("workflow_state")

# ---------- 3. Workflow states and actions (shared lists, only missing ones are added) ----------
for s in [[S_DRAFT, ""], [S_MGR, "Warning"], [S_FIN, "Warning"], [S_CEO, "Warning"], [S_OK, "Success"], [S_NO, "Danger"], [S_CANCEL, "Inverse"]]:
    if not frappe.db.exists("Workflow State", s[0]):
        print(f"ADD  workflow state '{s[0]}'")
        if not DRY_RUN:
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": s[0], "style": s[1]}).insert(ignore_permissions=True)
            undo["states_created"].append(s[0])
for a in ["Send for Approval", "Approve", "Reject", "Cancel"]:
    if not frappe.db.exists("Workflow Action Master", a):
        print(f"ADD  workflow action '{a}'")
        if not DRY_RUN:
            frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": a}).insert(ignore_permissions=True)
            undo["actions_created"].append(a)

# ---------- 4. The workflow ----------
MGR_IS_CEO = f'frappe.db.get_value("Has Role", {{"parent": doc.expense_approver or "-", "parenttype": "User", "role": "{CEO_ROLE}"}}, "name") is not None'
MGR_NOT_CEO = MGR_IS_CEO.replace("is not None", "is None")
EMP_IS_CEO = f'frappe.db.get_value("Has Role", {{"parent": frappe.db.get_value("Employee", doc.employee, "user_id") or "-", "parenttype": "User", "role": "{CEO_ROLE}"}}, "name") is not None'
EMP_NOT_CEO = EMP_IS_CEO.replace("is not None", "is None")
AMOUNT = "(doc.total_claimed_amount or 0)"
LIMIT = str(CEO_LIMIT)
IS_MGR = 'doc.expense_approver == frappe.session.user and frappe.db.get_value("Employee", doc.employee, "user_id") != frappe.session.user'
SAME_CO = ' and frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "company") == doc.company'
FINAL = f"({AMOUNT} < {LIMIT} or {EMP_IS_CEO} or {MGR_IS_CEO})"
TO_CEO = f"{AMOUNT} >= {LIMIT} and {EMP_NOT_CEO} and {MGR_NOT_CEO}"
states = [
    {"state": S_DRAFT, "doc_status": "0", "allow_edit": "All"},
    {"state": S_MGR, "doc_status": "0", "allow_edit": CFO_ROLE},
    {"state": S_FIN, "doc_status": "0", "allow_edit": CFO_ROLE},
    {"state": S_CEO, "doc_status": "0", "allow_edit": CEO_ROLE},
    {"state": S_NO, "doc_status": "0", "allow_edit": CFO_ROLE},
    {"state": S_OK, "doc_status": "1", "allow_edit": CFO_ROLE, "update_field": "approval_status", "update_value": "Approved"},
    {"state": S_CANCEL, "doc_status": "2", "allow_edit": CFO_ROLE},
]
T = lambda s, a, n, who, cond=None, selfok=0: {"state": s, "action": a, "next_state": n, "allowed": who,
                                                "condition": cond, "allow_self_approval": selfok}
transitions = [
    T(S_DRAFT, "Send for Approval", S_MGR, "All", None, 1),
    T(S_MGR, "Approve", S_FIN, "All", IS_MGR, 1),
    T(S_MGR, "Reject", S_NO, "All", IS_MGR, 1),
]
for r in FIN_ROLES:
    sc = SAME_CO if (FIN_SAME_COMPANY and r != CFO_ROLE) else ""
    transitions += [T(S_FIN, "Approve", S_OK, r, FINAL + sc),
                    T(S_FIN, "Approve", S_CEO, r, TO_CEO + sc),
                    T(S_FIN, "Reject", S_NO, r, sc[5:] if sc else None)]
transitions += [T(S_CEO, "Approve", S_OK, CEO_ROLE), T(S_CEO, "Reject", S_NO, CEO_ROLE)]
transitions += [T(S_OK, "Cancel", S_CANCEL, r, None, 1) for r in FIN_ROLES]
for t in transitions:
    c = t["condition"] or ""
    when = []
    if c.startswith(FINAL):
        when.append(f"under {CEO_LIMIT:,}, or the CEO already approved as manager")
    if c.startswith(TO_CEO):
        when.append(f"{CEO_LIMIT:,} or more, manager not the CEO")
    if SAME_CO[5:] in c:
        when.append("own company only")
    who = "the direct manager" if c == IS_MGR else ("the employee (or HR on their behalf)" if t["allowed"] == "All" else t["allowed"])
    print(f"FLOW {t['state']:25} --{t['action']:>17}--> {t['next_state']:25} by {who}" + (f"  [{', '.join(when)}]" if when else ""))

# Existing claims whose state is not in the new workflow: waiting ones go back to Draft (employee sends again), others by docstatus.
known = [s["state"] for s in states]
remap = {}
rows = frappe.get_all(DT, fields=["name", "docstatus", "workflow_state", "approval_status", "employee_name"] if had_state_field else ["name", "docstatus", "approval_status", "employee_name"], limit_page_length=0)
for r in rows:
    old = r.get("workflow_state")
    if old in known and not (r.docstatus == 1 and old != S_OK) and not (r.docstatus == 2 and old != S_CANCEL):
        continue
    new = [S_DRAFT, S_OK, S_CANCEL][r.docstatus]
    if r.docstatus == 1 and r.approval_status == "Rejected":
        print(f"WARN {r.name} is a submitted REJECTED claim. It is shown as '{S_OK}' in the workflow badge, but its status stays Rejected.")
    remap[r.name] = [old, new]
    if r.docstatus == 0 and old and old != S_DRAFT:
        print(f"SET  {r.name} ({r.employee_name}) was '{old}' -> '{S_DRAFT}'. The employee must press Send for Approval again.")
summary = {}
for k in remap:
    key = f"'{remap[k][0] or '(empty)'}' -> '{remap[k][1]}'"
    summary[key] = summary.get(key, 0) + 1
for k in sorted(summary):
    print(f"SET  existing claims {k}: {summary[k]}")
if not DRY_RUN:
    frappe.get_doc({"doctype": "Workflow", "workflow_name": WORKFLOW_NAME, "document_type": DT, "is_active": 1,
                    "workflow_state_field": "workflow_state", "send_email_alert": 0, "override_status": 0,
                    "states": states, "transitions": transitions}).insert(ignore_permissions=True)
    if not had_state_field:
        n = frappe.db.get_value("Custom Field", {"dt": DT, "fieldname": "workflow_state"})
        if n:
            undo["custom_fields"].append(n)
    for name in remap:
        frappe.db.set_value(DT, name, "workflow_state", remap[name][1], update_modified=False)
        undo["workflow_state_before"][name] = remap[name][0]

# ---------- 5. Server scripts ----------
before_save = """# Made by step 18. Puts the direct manager (Employee > Reports To > User ID) in 'Expense Approver' while the claim is a draft.
if doc.docstatus == 0 and doc.get("workflow_state") in (None, "", "S_DRAFT", "S_MGR"):
    emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
    mgr_emp = frappe.db.get_value("Employee", doc.employee, "reports_to") if doc.employee else None
    mgr_user = frappe.db.get_value("Employee", mgr_emp, "user_id") if mgr_emp else None
    if mgr_user and (mgr_user == emp_user or not frappe.db.get_value("User", mgr_user, "enabled")):
        mgr_user = None
    if mgr_user:
        old_appr = frappe.db.get_value("Expense Claim", doc.name, "expense_approver") if not doc.is_new() else None
        if old_appr and old_appr != mgr_user:
            # ERPNext removes the old approver's share itself, which fails for employees; do it here instead.
            for sh in frappe.get_all("DocShare", {"share_doctype": "Expense Claim", "share_name": doc.name, "user": old_appr}, pluck="name"):
                frappe.delete_doc("DocShare", sh, ignore_permissions=True)
        doc.expense_approver = mgr_user
    elif doc.get("workflow_state") == "S_MGR":
        frappe.throw("This employee has no direct manager with an active login (Employee > Reports To). Please ask HR to set it, then send again.")
""".replace("S_DRAFT", S_DRAFT).replace("S_MGR", S_MGR)

after_save = """# Made by step 18. When the claim moves to a new step, give the next approver access and a bell notification.
before = doc.get_doc_before_save()
old_state = before.get("workflow_state") if before else None
state = doc.get("workflow_state")
def holders(role):
    return [u for u in frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent")
            if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
if state and state != old_state:
    emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
    label = "Expense Claim " + doc.name + " (" + (doc.employee_name or "") + ", " + str(doc.total_claimed_amount) + ")"
    notify = []
    share = []
    msg = ""
    if state == "S_MGR" and doc.expense_approver:
        notify = [doc.expense_approver]
        share = [doc.expense_approver]
        msg = label + " is waiting for your approval as direct manager"
    elif state == "S_FIN":
        notify = holders(FIN_ROLES[0])
        for r in FIN_ROLES[1:]:
            for u in holders(r):
                if not SAME_CO or frappe.db.get_value("Employee", {"user_id": u, "status": "Active"}, "company") == doc.company:
                    notify.append(u)
        share = notify
        msg = label + " is waiting for Finance review"
    elif state == "S_CEO":
        notify = holders("CEO_ROLE")
        share = notify
        msg = label + " is waiting for CEO approval"
    elif state == "S_NO" and emp_user:
        notify = [emp_user]
        msg = "Your Expense Claim " + doc.name + " was rejected by " + frappe.session.user
    for u in set(share):
        existing = frappe.db.get_value("DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "user": u})
        sh = frappe.get_doc("DocShare", existing) if existing else frappe.new_doc("DocShare")
        sh.update({"user": u, "share_doctype": doc.doctype, "share_name": doc.name, "everyone": 0,
                   "read": 1, "write": 1, "submit": 1})
        sh.flags.ignore_share_permission = True
        sh.save(ignore_permissions=True)
    for u in set(notify):
        if u != frappe.session.user:
            frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "subject": msg,
                            "document_type": doc.doctype, "document_name": doc.name,
                            "from_user": frappe.session.user}).insert(ignore_permissions=True)
""".replace("S_MGR", S_MGR).replace("S_FIN", S_FIN).replace("S_CEO", S_CEO).replace("S_NO", S_NO) \
   .replace("FIN_ROLES", repr(FIN_ROLES)).replace("CEO_ROLE", CEO_ROLE).replace("SAME_CO", repr(FIN_SAME_COMPANY))

before_submit = """# Made by step 18. Stops anyone submitting a claim directly (form, API, list view) and skipping approvals.
before = doc.get_doc_before_save()
was = before.get("workflow_state") if before else None
user = frappe.session.user
roles = frappe.get_all("Has Role", {"parent": user, "parenttype": "User"}, pluck="role")
fin_other = False
for r in FIN_ROLES[1:]:
    if r in roles:
        fin_other = True
if fin_other and SAME_CO and frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "company") != doc.company:
    fin_other = False
ok = user == "Administrator"
if doc.get("workflow_state") == "S_OK":
    if was == "S_CEO" and "CEO_ROLE" in roles:
        ok = True
    if was == "S_FIN" and (FIN_ROLES[0] in roles or fin_other):
        ok = True
if not ok:
    frappe.throw("Expense Claims are approved through the workflow buttons (Send for Approval / Approve). Direct submit is not allowed.")
""".replace("S_OK", S_OK).replace("S_CEO", S_CEO).replace("S_FIN", S_FIN) \
   .replace("FIN_ROLES", repr(FIN_ROLES)).replace("CEO_ROLE", CEO_ROLE).replace("SAME_CO", repr(FIN_SAME_COMPANY))

after_submit = """# Made by step 18. Tells the employee the claim is approved, and Finance that it is ready to pay.
emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
notify = []
if emp_user:
    notify.append([emp_user, "Your Expense Claim " + doc.name + " is approved. Finance will pay it."])
for u in frappe.get_all("Has Role", {"role": ["in", FIN_ROLES], "parenttype": "User"}, pluck="parent"):
    if SAME_CO and not frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": FIN_ROLES[0]}) \\
            and frappe.db.get_value("Employee", {"user_id": u, "status": "Active"}, "company") != doc.company:
        continue
    if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled"):
        notify.append([u, "Expense Claim " + doc.name + " (" + (doc.employee_name or "") + ", " + str(doc.total_sanctioned_amount) + ") is approved and ready for payment"])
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
for sdef in [[SCRIPT_BEFORE, "Before Save", before_save], [SCRIPT_AFTER, "After Save", after_save],
             [SCRIPT_GUARD, "Before Submit", before_submit], [SCRIPT_SUBMIT, "After Submit", after_submit]]:
    print(f"ADD  server script '{sdef[0]}' ({sdef[1]})")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Server Script", "name": sdef[0], "__newname": sdef[0], "script_type": "DocType Event",
                        "reference_doctype": DT, "doctype_event": sdef[1], "script": sdef[2],
                        "disabled": 0}).insert(ignore_permissions=True)
        undo["server_scripts"].append(sdef[0])

# ---------- 6. Switch off the old workflow(s) ----------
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
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step18_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Everyone: refresh the browser (Ctrl+Shift+R) to see the workflow buttons.")
