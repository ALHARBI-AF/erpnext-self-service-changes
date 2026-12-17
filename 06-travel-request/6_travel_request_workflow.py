# STEP 6 - Approval workflow for Travel Request (طلب انتداب / سفر).
#   FLOW = "B" (recommended, follows the Authority Matrix):
#       Employee sends  ->  Direct Manager approves  ->  HR reviews  ->  CEO gives final approval
#   FLOW = "A" (shorter):
#       Employee sends  ->  Direct Manager approves  ->  HR gives final approval
# The direct manager is read from the Employee record: "Reports To" -> that employee's "User ID".
# The request is shared with the manager (and later the CEO) automatically, so they can open it
# even though they only see their own records. They also get a bell notification.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
FLOW = "B"                 # "B" = Manager > HR review > CEO approval.   "A" = Manager > HR approval.
CEO_USERS = ["ceo@example.com"]   # FLOW "B": CEO login(s). Gets the CEO role only if he does not have it yet.
HR_ROLE = "HR Manager"     # role whose holders do the HR step (they also get Travel Request access)
CEO_ROLE = "CEO"           # your existing CEO role is used; it is only created if it does not exist
WORKFLOW_NAME = "Travel Request Approval"
DT = "Travel Request"

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if FLOW not in ("A", "B"):
    frappe.throw('FLOW must be "A" or "B"')
if frappe.db.exists("Workflow", WORKFLOW_NAME):
    frappe.throw(f"Workflow '{WORKFLOW_NAME}' already exists. Run the step 6 UNDO first if you want to rebuild it.")

S_DRAFT = "Draft"
S_MGR = "Pending Manager Approval"
S_HR = "Pending HR Review" if FLOW == "B" else "Pending HR Approval"
S_CEO = "Pending CEO Approval"
S_OK = "Approved"
S_NO = "Rejected"
S_CANCEL = "Cancelled"
SCRIPT_BEFORE = "Travel Request - Find Direct Manager"
SCRIPT_AFTER = "Travel Request - Share With Next Approver"
SCRIPT_SUBMIT = "Travel Request - Notify Employee On Approval"
SCRIPT_GUARD = "Travel Request - Only Submit Through Workflow"
S_LAST = S_CEO if FLOW == "B" else S_HR

undo = {"step": 6, "workflow": WORKFLOW_NAME, "deactivated_workflows": [], "server_scripts": [],
        "custom_fields": [], "states_created": [], "actions_created": [], "role_created": None,
        "ceo_roles_added": [], "hr_perm_before": None, "hr_perm_row": None, "seeded_custom_perms": []}
problems = 0
print(f"FLOW {FLOW}: Employee -> Direct Manager -> " + ("HR review -> CEO approval" if FLOW == "B" else "HR approval"))

# ---------- 1. Checks ----------
for w in frappe.get_all("Workflow", {"document_type": DT, "is_active": 1}, pluck="name"):
    print(f"NOTE active workflow '{w}' on {DT} will be switched off (undo switches it back on)")
    undo["deactivated_workflows"].append(w)
if not frappe.db.exists("Role", HR_ROLE):
    frappe.throw(f"Role '{HR_ROLE}' not found. Fix HR_ROLE.")
hr_users = [u for u in frappe.get_all("Has Role", {"role": HR_ROLE, "parenttype": "User"}, pluck="parent")
            if frappe.db.get_value("User", u, "enabled") and u not in ("Administrator", "Guest")]
print(f"HR step: {len(hr_users)} user(s) with role {HR_ROLE}: {', '.join(sorted(set(hr_users)))}")
for u in sorted(set(hr_users)):
    if frappe.db.exists("User Permission", {"user": u, "allow": "Employee"}):
        print(f"WARN {u} has an Employee User Permission, so they can only act on their own team's requests. Delete it if they must handle everyone's.")
if FLOW == "B":
    ceo_now = []
    if frappe.db.exists("Role", CEO_ROLE):
        ceo_now = sorted(set(u for u in frappe.get_all("Has Role", {"role": CEO_ROLE, "parenttype": "User"}, pluck="parent")
                             if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")))
        print(f"CEO step: existing role '{CEO_ROLE}' is used (not created again). Users who have it now: {', '.join(ceo_now) or 'nobody'}")
    if not CEO_USERS and not ceo_now:
        print("STOP nobody has the CEO role and CEO_USERS is empty. Put the CEO login email in CEO_USERS = [...] at the top.")
        problems += 1
    for u in CEO_USERS:
        if not frappe.db.exists("User", u):
            print(f"STOP CEO user {u} not found")
            problems += 1

for name in [SCRIPT_BEFORE, SCRIPT_AFTER, SCRIPT_GUARD, SCRIPT_SUBMIT]:
    if frappe.db.exists("Server Script", name):
        print(f"STOP server script '{name}' already exists. Run the step 6 UNDO first.")
        problems += 1
if problems and not DRY_RUN:
    frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed. Fix them and run again.")

emps = frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, ["name", "employee_name", "user_id", "reports_to"], order_by="name")
no_mgr = 0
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
        print(f"WARN {e.name} {e.employee_name}: {why}. Their travel requests cannot be sent until this is fixed.")
print(f"Employees with a login: {len(emps)}, missing a usable direct manager: {no_mgr}")

# ---------- 2. Role for the CEO ----------
if FLOW == "B":
    if not frappe.db.exists("Role", CEO_ROLE):
        print(f"ADD  role {CEO_ROLE}")
        if not DRY_RUN:
            frappe.get_doc({"doctype": "Role", "role_name": CEO_ROLE, "desk_access": 1}).insert(ignore_permissions=True)
            undo["role_created"] = CEO_ROLE
    for u in CEO_USERS:
        if frappe.db.exists("User", u) and not frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": CEO_ROLE}):
            print(f"ADD  role {CEO_ROLE} to {u}")
            if not DRY_RUN:
                ud = frappe.get_doc("User", u)
                ud.append("roles", {"role": CEO_ROLE})
                ud.save(ignore_permissions=True)
                undo["ceo_roles_added"].append(u)

# ---------- 3. HR role access to Travel Request ----------
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
HR_FLAGS = {"select": 1, "read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1,
            "report": 1, "export": 1, "print": 1, "email": 1}
if not frappe.db.exists("Custom DocPerm", {"parent": DT}):
    # First custom row replaces the standard ones, so copy the standard ones in first.
    for r in frappe.get_all("DocPerm", {"parent": DT}, PERM_FIELDS):
        print(f"COPY standard permission row for {r.role} (needed before adding custom rows)")
        if not DRY_RUN:
            d = {"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions"}
            d.update(r)
            undo["seeded_custom_perms"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
row = frappe.get_all("Custom DocPerm", {"parent": DT, "role": HR_ROLE, "permlevel": 0, "if_owner": 0}, ["name"] + PERM_FIELDS)
missing = [k for k, v in HR_FLAGS.items() if not (row and row[0].get(k))]
if missing:
    print(f"SET  {HR_ROLE} on {DT}: add {', '.join(missing)}")
    if not DRY_RUN:
        if row:
            undo["hr_perm_before"] = row[0]
            p = frappe.get_doc("Custom DocPerm", row[0].name)
        else:
            p = frappe.get_doc({"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType",
                                "parentfield": "permissions", "role": HR_ROLE, "permlevel": 0})
        p.update(HR_FLAGS)
        p.save(ignore_permissions=True)
        undo["hr_perm_row"] = p.name
else:
    print(f"KEEP {HR_ROLE} already has full access to {DT}")

# ---------- 4. Field that shows the direct manager on the form ----------
if not frappe.db.exists("Custom Field", {"dt": DT, "fieldname": "direct_manager_user"}):
    print(f"ADD  field 'Direct Manager' (direct_manager_user) on {DT}")
    if not DRY_RUN:
        cf = frappe.get_doc({"doctype": "Custom Field", "dt": DT, "fieldname": "direct_manager_user",
                             "label": "Direct Manager", "fieldtype": "Link", "options": "User",
                             "insert_after": "employee_name", "read_only": 1, "no_copy": 1,
                             "in_standard_filter": 1}).insert(ignore_permissions=True)
        undo["custom_fields"].append(cf.name)
had_state_field = frappe.db.exists("Custom Field", {"dt": DT, "fieldname": "workflow_state"})

# ---------- 5. Workflow states and actions (shared lists, only missing ones are added) ----------
state_styles = {S_DRAFT: "", S_MGR: "Warning", S_HR: "Warning", S_CEO: "Warning", S_OK: "Success",
                S_NO: "Danger", S_CANCEL: "Inverse"}
if FLOW == "A":
    state_styles.pop(S_CEO)
for s, style in state_styles.items():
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
IS_MGR = "doc.direct_manager_user == frappe.session.user"
states = [
    {"state": S_DRAFT, "doc_status": "0", "allow_edit": "All"},
    {"state": S_MGR, "doc_status": "0", "allow_edit": HR_ROLE},
    {"state": S_HR, "doc_status": "0", "allow_edit": HR_ROLE},
]
transitions = [
    {"state": S_DRAFT, "action": "Send for Approval", "next_state": S_MGR, "allowed": "All", "allow_self_approval": 1},
    {"state": S_MGR, "action": "Approve", "next_state": S_HR, "allowed": "All", "condition": IS_MGR, "allow_self_approval": 1},
    {"state": S_MGR, "action": "Reject", "next_state": S_NO, "allowed": "All", "condition": IS_MGR, "allow_self_approval": 1},
]
if FLOW == "B":
    states.append({"state": S_CEO, "doc_status": "0", "allow_edit": CEO_ROLE})
    transitions += [
        {"state": S_HR, "action": "Approve", "next_state": S_CEO, "allowed": HR_ROLE, "allow_self_approval": 0},
        {"state": S_HR, "action": "Reject", "next_state": S_NO, "allowed": HR_ROLE, "allow_self_approval": 0},
        {"state": S_CEO, "action": "Approve", "next_state": S_OK, "allowed": CEO_ROLE, "allow_self_approval": 0},
        {"state": S_CEO, "action": "Reject", "next_state": S_NO, "allowed": CEO_ROLE, "allow_self_approval": 0},
    ]
else:
    transitions += [
        {"state": S_HR, "action": "Approve", "next_state": S_OK, "allowed": HR_ROLE, "allow_self_approval": 0},
        {"state": S_HR, "action": "Reject", "next_state": S_NO, "allowed": HR_ROLE, "allow_self_approval": 0},
    ]
states += [
    {"state": S_NO, "doc_status": "0", "allow_edit": HR_ROLE},
    {"state": S_OK, "doc_status": "1", "allow_edit": HR_ROLE},
    {"state": S_CANCEL, "doc_status": "2", "allow_edit": HR_ROLE},
]
transitions.append({"state": S_OK, "action": "Cancel", "next_state": S_CANCEL, "allowed": HR_ROLE, "allow_self_approval": 1})
for t in transitions:
    print(f"FLOW {t['state']:26} --{t['action']:>17}--> {t['next_state']:26} by " + ("the direct manager" if t.get("condition") else ("the employee (or HR on their behalf)" if t["allowed"] == "All" else t["allowed"])))
counts = {}
for r in frappe.get_all(DT, fields=["docstatus"]):
    counts[r.docstatus] = counts.get(r.docstatus, 0) + 1
print(f"Existing {DT} records: {counts.get(0, 0)} draft -> '{S_DRAFT}', {counts.get(1, 0)} submitted -> '{S_OK}', {counts.get(2, 0)} cancelled -> '{S_CANCEL}'")
if not DRY_RUN:
    frappe.get_doc({"doctype": "Workflow", "workflow_name": WORKFLOW_NAME, "document_type": DT, "is_active": 1,
                    "workflow_state_field": "workflow_state", "send_email_alert": 0, "override_status": 0,
                    "states": states, "transitions": transitions}).insert(ignore_permissions=True)
    if not had_state_field:
        n = frappe.db.get_value("Custom Field", {"dt": DT, "fieldname": "workflow_state"})
        if n:
            undo["custom_fields"].append(n)

# ---------- 7. Server scripts: find manager, share with the next approver, notify ----------
before_save = """# Made by step 6. Fills 'Direct Manager' from Employee > Reports To > User ID while the request is a draft.
if doc.docstatus == 0 and doc.get("workflow_state") in (None, "", "S_DRAFT", "S_MGR"):
    emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
    mgr_emp = frappe.db.get_value("Employee", doc.employee, "reports_to") if doc.employee else None
    mgr_user = frappe.db.get_value("Employee", mgr_emp, "user_id") if mgr_emp else None
    if mgr_user and (mgr_user == emp_user or not frappe.db.get_value("User", mgr_user, "enabled")):
        mgr_user = None
    doc.direct_manager_user = mgr_user
    if doc.get("workflow_state") == "S_MGR" and not mgr_user:
        frappe.throw("This employee has no direct manager with an active login (Employee > Reports To). Please ask HR to set it, then send again.")
""".replace("S_DRAFT", S_DRAFT).replace("S_MGR", S_MGR)

after_save = """# Made by step 6. When the request moves to a new step, give the next approver access and a notification.
before = doc.get_doc_before_save()
old_state = before.get("workflow_state") if before else None
state = doc.get("workflow_state")
if state and state != old_state:
    emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
    share_with = []
    notify = []
    if state == "S_MGR" and doc.direct_manager_user:
        share_with = [[doc.direct_manager_user, 1, 0]]
        notify = [doc.direct_manager_user]
        msg = "Travel Request " + doc.name + " (" + (doc.employee_name or "") + ") is waiting for your approval as direct manager"
    elif state == "S_HR":
        notify = [u for u in frappe.get_all("Has Role", {"role": "HR_ROLE", "parenttype": "User"}, pluck="parent")
                  if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
        msg = "Travel Request " + doc.name + " (" + (doc.employee_name or "") + ") is waiting for HR"
    elif state == "S_CEO":
        ceo = [u for u in frappe.get_all("Has Role", {"role": "CEO_ROLE", "parenttype": "User"}, pluck="parent")
               if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
        share_with = [[u, 1, 1] for u in ceo]
        notify = ceo
        msg = "Travel Request " + doc.name + " (" + (doc.employee_name or "") + ") is waiting for CEO approval"
    elif state == "S_NO" and emp_user:
        notify = [emp_user]
        msg = "Your Travel Request " + doc.name + " was rejected by " + frappe.session.user
    for s in share_with:
        existing = frappe.db.get_value("DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "user": s[0]})
        sh = frappe.get_doc("DocShare", existing) if existing else frappe.new_doc("DocShare")
        sh.update({"user": s[0], "share_doctype": doc.doctype, "share_name": doc.name, "everyone": 0,
                   "read": 1, "write": s[1], "submit": s[2]})
        sh.flags.ignore_share_permission = True
        sh.save(ignore_permissions=True)
    for u in set(notify):
        if u != frappe.session.user:
            frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert", "subject": msg,
                            "document_type": doc.doctype, "document_name": doc.name,
                            "from_user": frappe.session.user}).insert(ignore_permissions=True)
""".replace("S_MGR", S_MGR).replace("S_HR", S_HR).replace("S_CEO", S_CEO).replace("S_NO", S_NO).replace("HR_ROLE", HR_ROLE).replace("CEO_ROLE", CEO_ROLE)

after_submit = """# Made by step 6. Tells the employee the travel request is fully approved.
emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
if emp_user and emp_user != frappe.session.user:
    frappe.get_doc({"doctype": "Notification Log", "for_user": emp_user, "type": "Alert",
                    "subject": "Your Travel Request " + doc.name + " is approved",
                    "document_type": doc.doctype, "document_name": doc.name,
                    "from_user": frappe.session.user}).insert(ignore_permissions=True)
"""
before_submit = """# Made by step 6. Stops anyone submitting a travel request directly (API, list view) and skipping approvals.
before = doc.get_doc_before_save()
if not before or before.get("workflow_state") != "S_LAST":
    frappe.throw("Travel Requests are approved through the workflow buttons (Send for Approval / Approve). Direct submit is not allowed.")
""".replace("S_LAST", S_LAST)
for name, event, code in [(SCRIPT_BEFORE, "Before Save", before_save), (SCRIPT_AFTER, "After Save", after_save),
                          (SCRIPT_GUARD, "Before Submit", before_submit), (SCRIPT_SUBMIT, "After Submit", after_submit)]:
    print(f"ADD  server script '{name}' ({event})")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Server Script", "name": name, "__newname": name, "script_type": "DocType Event",
                        "reference_doctype": DT, "doctype_event": event, "script": code,
                        "disabled": 0}).insert(ignore_permissions=True)
        undo["server_scripts"].append(name)

if DRY_RUN:
    print("STOP lines must be fixed before the real run." if problems else "No blocking problems.")
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step6_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Everyone: refresh the browser (Ctrl+Shift+R) to see the workflow buttons.")
