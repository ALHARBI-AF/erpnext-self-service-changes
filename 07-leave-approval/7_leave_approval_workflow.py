# STEP 7 - Approval workflow for Leave Application (الإجازات), following the Authority Matrix.
#   FLOW = "B" (chosen, same as Travel Request):
#       Employee sends  ->  Leave Approver (direct manager) approves  ->  Pending HR Review  ->  HR approves = FINAL
#   FLOW = "A" (shorter): Leave Approver approval is final, HR only gets a notification.
# The approver is the "Leave Approver" on the Employee record (HR already maintains it).
# CEO and departments under the Board: everyone whose Reports To is the Board Chair gets him (role MD) as Leave Approver.
# Replaces the current "Leave Application Workflow" (switched off, undo switches it back on).
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
FLOW = "B"                       # "B" = manager > HR review (final).   "A" = manager approval is final, HR informed.
HR_ROLE = "Travel HR Reviewer"   # the HR people. FLOW A: they are notified. FLOW B: they approve.
BOARD_ROLE = "MD"                # Board Chair role. A leave whose Leave Approver holds this role can be approved by any holder of it.
BOARD_CHAIR_USER = "board.chair@example.com"  # everyone whose Reports To is the Board Chair gets him as Leave Approver;
                                                 # his own Leave Approver is cleared (his leave is handled outside the system)
LEAVE_APPROVER_SET = {}          # optional extra changes: {"EMP-XXX": "user@example.com"}  sets Employee > Leave Approver
WORKFLOW_NAME = "Leave Approval"
DT = "Leave Application"

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if FLOW not in ("A", "B"):
    frappe.throw('FLOW must be "A" or "B"')
if frappe.db.exists("Workflow", WORKFLOW_NAME):
    frappe.throw(f"Workflow '{WORKFLOW_NAME}' already exists. Run the step 7 UNDO first if you want to rebuild it.")

S_DRAFT = "Draft"
S_MGR = "Pending Leave Approval"     # same names as your current workflow, so leaves already waiting carry on
S_HR = "Pending HR Review"        # same label as Travel Request
S_OK = "Approved"
S_NO = "Rejected"
S_CANCEL = "Cancelled"
SCRIPT_BEFORE = "Leave Application - Set Leave Approver"
SCRIPT_AFTER = "Leave Application - Share With Next Approver"
SCRIPT_GUARD = "Leave Application - Only Submit Through Workflow"
SCRIPT_SUBMIT = "Leave Application - Notify On Decision"

undo = {"step": 7, "workflow": WORKFLOW_NAME, "deactivated_workflows": [], "server_scripts": [],
        "states_created": [], "actions_created": [], "perm_rows_created": [], "perm_rows_before": [],
        "roles_added": [], "leave_approver_before": {}, "workflow_state_before": {}}
problems = 0
if BOARD_ROLE and not frappe.db.exists("Role", BOARD_ROLE):
    frappe.throw(f"Role '{BOARD_ROLE}' not found. Fix BOARD_ROLE.")
print(f"FLOW {FLOW}: Employee -> Leave Approver" + (" (final), HR informed" if FLOW == "A" else " -> HR final approval"))

# ---------- 1. Checks ----------
for w in frappe.get_all("Workflow", {"document_type": DT, "is_active": 1}, pluck="name"):
    print(f"NOTE active workflow '{w}' on {DT} will be switched off (undo switches it back on)")
    undo["deactivated_workflows"].append(w)
if not frappe.db.exists("Role", HR_ROLE):
    frappe.throw(f"Role '{HR_ROLE}' not found. Fix HR_ROLE.")
hr_users = sorted(set(u for u in frappe.get_all("Has Role", {"role": HR_ROLE, "parenttype": "User"}, pluck="parent")
                      if frappe.db.get_value("User", u, "enabled") and u not in ("Administrator", "Guest")))
print(f"HR ({'informed' if FLOW == 'A' else 'final approval'}): {len(hr_users)} user(s) with role {HR_ROLE}: {', '.join(hr_users)}")
for u in hr_users:
    if frappe.db.exists("User Permission", {"user": u, "allow": "Employee"}):
        print(f"WARN {u} has an Employee User Permission, so they only see their own team's leaves (they can still open the ones they are notified about).")
if BOARD_ROLE:
    board = sorted(u for u in frappe.get_all("Has Role", {"role": BOARD_ROLE, "parenttype": "User"}, pluck="parent") if u not in ("Administrator", "Guest"))
    print(f"Board Chair step: role {BOARD_ROLE} held by {', '.join(board) or 'nobody'}")
if BOARD_CHAIR_USER:
    chair_emp = frappe.db.get_value("Employee", {"user_id": BOARD_CHAIR_USER, "status": "Active"}, "name")
    if not chair_emp:
        print(f"STOP no active Employee record has User ID {BOARD_CHAIR_USER}"); problems += 1
    else:
        print(f"Board Chair: {BOARD_CHAIR_USER} = {chair_emp}")
        for e in frappe.get_all("Employee", {"reports_to": chair_emp, "status": "Active"}, ["name", "leave_approver"]):
            if e.leave_approver != BOARD_CHAIR_USER and e.name not in LEAVE_APPROVER_SET:
                LEAVE_APPROVER_SET[e.name] = BOARD_CHAIR_USER
        if frappe.db.get_value("Employee", chair_emp, "leave_approver"):
            LEAVE_APPROVER_SET[chair_emp] = None
for emp, u in LEAVE_APPROVER_SET.items():
    if not frappe.db.exists("Employee", emp):
        print(f"STOP LEAVE_APPROVER_SET: employee {emp} not found"); problems += 1
    elif u and not frappe.db.exists("User", u):
        print(f"STOP LEAVE_APPROVER_SET: user {u} not found"); problems += 1
    else:
        old = frappe.db.get_value("Employee", emp, "leave_approver")
        print(f"SET  {emp} {frappe.db.get_value('Employee', emp, 'employee_name')}: Leave Approver {old or '(empty)'} -> {u or '(empty)'}")
for name in [SCRIPT_BEFORE, SCRIPT_AFTER, SCRIPT_GUARD, SCRIPT_SUBMIT]:
    if frappe.db.exists("Server Script", name):
        print(f"STOP server script '{name}' already exists. Run the step 7 UNDO first."); problems += 1
if problems and not DRY_RUN:
    frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed. Fix them and run again.")

emps = frappe.get_all("Employee", {"status": "Active"}, ["name", "employee_name", "user_id", "leave_approver"], order_by="name")
no_la = 0
approvers = set()
for e in emps:
    la = LEAVE_APPROVER_SET[e.name] if e.name in LEAVE_APPROVER_SET else e.leave_approver
    why = None
    if not la:
        why = "no Leave Approver on the Employee record"
    elif la == e.user_id:
        why = "Leave Approver is the employee themselves"
    elif not frappe.db.get_value("User", la, "enabled"):
        why = f"Leave Approver {la} is disabled or missing"
    if why:
        no_la += 1
        if e.user_id and e.user_id == BOARD_CHAIR_USER:
            print(f"NOTE {e.name} {e.employee_name} is the Board Chair: no Leave Approver, his leave is handled outside the system.")
        elif e.user_id:
            print(f"WARN {e.name} {e.employee_name} ({e.user_id}): {why}. Their leave cannot be sent until HR fixes it.")
    else:
        approvers.add(la)
print(f"Active employees: {len(emps)}, without a usable Leave Approver: {no_la} (only those with a login are listed above)")
if BOARD_ROLE:
    approvers.update(board)
need_role = sorted(u for u in approvers if not frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": "Leave Approver"}))
for u in need_role:
    print(f"ADD  role Leave Approver to {u} (needed to set the leave Status when approving)")

# ---------- 2. Apply Leave Approver changes and roles ----------
if not DRY_RUN:
    for emp, u in LEAVE_APPROVER_SET.items():
        undo["leave_approver_before"][emp] = frappe.db.get_value("Employee", emp, "leave_approver")
        frappe.db.set_value("Employee", emp, "leave_approver", u)
    for u in need_role:
        ud = frappe.get_doc("User", u)
        ud.append("roles", {"role": "Leave Approver"})
        ud.save(ignore_permissions=True)
        undo["roles_added"].append(u)

# ---------- 3. Permissions on Leave Application ----------
# Status is a level-1 field: whoever approves must be able to write level 1, otherwise ERPNext resets Status and refuses the submit.
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
want = [("Leave Approver", 1, {"read": 1, "write": 1}),
        (HR_ROLE, 0, {"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1, "report": 1, "export": 1, "print": 1, "email": 1}),
        (HR_ROLE, 1, {"read": 1, "write": 1})]
if not frappe.db.exists("Custom DocPerm", {"parent": DT}):
    for r in frappe.get_all("DocPerm", {"parent": DT}, PERM_FIELDS):
        print(f"COPY standard permission row for {r.role} level {r.permlevel} (needed before adding custom rows)")
        if not DRY_RUN:
            d = {"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions"}
            d.update(r)
            undo["perm_rows_created"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
for role, lvl, flags in want:
    row = frappe.get_all("Custom DocPerm", {"parent": DT, "role": role, "permlevel": lvl, "if_owner": 0}, ["name"] + PERM_FIELDS)
    missing = [k for k, v in flags.items() if not (row and row[0].get(k))]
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

# ---------- 4. Workflow states and actions (shared lists, only missing ones are added) ----------
for s, style in {S_DRAFT: "", S_MGR: "Warning", S_HR: "Warning", S_OK: "Success", S_NO: "Danger", S_CANCEL: "Inverse"}.items():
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

# ---------- 5. The workflow ----------
IS_LA = ('frappe.db.get_value("Employee", doc.employee, "user_id") != frappe.session.user and ('
         'frappe.db.get_value("Employee", doc.employee, "leave_approver") == frappe.session.user')
if BOARD_ROLE:
    IS_LA += (' or (frappe.db.get_value("Has Role", {"parenttype": "User", "role": "' + BOARD_ROLE + '", "parent": frappe.db.get_value("Employee", doc.employee, "leave_approver")}, "name") is not None'
              ' and frappe.db.get_value("Has Role", {"parenttype": "User", "role": "' + BOARD_ROLE + '", "parent": frappe.session.user}, "name") is not None)')
IS_LA += ')'
states = [
    {"state": S_DRAFT, "doc_status": "0", "allow_edit": "All"},
    {"state": S_MGR, "doc_status": "0", "allow_edit": "Leave Approver"},
    {"state": S_HR, "doc_status": "0", "allow_edit": HR_ROLE},
    {"state": S_OK, "doc_status": "1", "allow_edit": HR_ROLE, "update_field": "status", "update_value": "Approved"},
    {"state": S_NO, "doc_status": "1", "allow_edit": HR_ROLE, "update_field": "status", "update_value": "Rejected"},
    {"state": S_CANCEL, "doc_status": "2", "allow_edit": HR_ROLE},
]
transitions = [
    {"state": S_DRAFT, "action": "Send for Approval", "next_state": S_MGR, "allowed": "All", "allow_self_approval": 1},
    {"state": S_MGR, "action": "Approve", "next_state": S_OK if FLOW == "A" else S_HR, "allowed": "All", "condition": IS_LA, "allow_self_approval": 1},
    {"state": S_MGR, "action": "Reject", "next_state": S_NO, "allowed": "All", "condition": IS_LA, "allow_self_approval": 1},
    # FLOW B: HR's step. FLOW A: only finishes leaves that were already waiting for HR under the old workflow.
    {"state": S_HR, "action": "Approve", "next_state": S_OK, "allowed": HR_ROLE, "allow_self_approval": 0},
    {"state": S_HR, "action": "Reject", "next_state": S_NO, "allowed": HR_ROLE, "allow_self_approval": 0},
    {"state": S_OK, "action": "Cancel", "next_state": S_CANCEL, "allowed": HR_ROLE, "allow_self_approval": 1},
]
for t in transitions:
    who = "the Leave Approver" if t.get("condition") else ("the employee (or HR on their behalf)" if t["allowed"] == "All" else t["allowed"])
    print(f"FLOW {t['state']:24} --{t['action']:>17}--> {t['next_state']:22} by {who}")

# Existing leaves whose state is not in the new workflow (e.g. 'Aprove By Manger') get a matching new state,
# otherwise ERPNext refuses to save or cancel them. Undo puts the old state back.
known = [s["state"] for s in states]
remap = {}
for r in frappe.get_all(DT, fields=["name", "docstatus", "status", "workflow_state"], limit_page_length=0):
    if r.workflow_state in known:
        continue
    if r.docstatus == 0 and r.workflow_state == "Pending HR Approval":
        remap[r.name] = [r.workflow_state, S_HR]       # leaves already waiting for HR stay with HR
        continue
    new = S_CANCEL if r.docstatus == 2 else (S_NO if r.docstatus == 1 and r.status == "Rejected" else (S_OK if r.docstatus == 1 else S_DRAFT))
    remap[r.name] = [r.workflow_state, new]
summary = {}
for k, v in remap.items():
    key = f"'{v[0]}' -> '{v[1]}'"
    summary[key] = summary.get(key, 0) + 1
for k, n in sorted(summary.items()):
    print(f"SET  existing leaves {k}: {n}")
if not DRY_RUN:
    frappe.get_doc({"doctype": "Workflow", "workflow_name": WORKFLOW_NAME, "document_type": DT, "is_active": 1,
                    "workflow_state_field": "workflow_state", "send_email_alert": 0, "override_status": 0,
                    "states": states, "transitions": transitions}).insert(ignore_permissions=True)
    for name, v in remap.items():
        frappe.db.set_value(DT, name, "workflow_state", v[1], update_modified=False)
        undo["workflow_state_before"][name] = v[0]

# ---------- 6. Server scripts ----------
before_save = """# Made by step 7. Keeps the Leave Approver equal to Employee > Leave Approver while the leave is not decided.
if doc.docstatus == 0 and doc.get("workflow_state") in (None, "", "S_DRAFT", "S_MGR"):
    la = frappe.db.get_value("Employee", doc.employee, "leave_approver") if doc.employee else None
    if la:
        doc.leave_approver = la
        doc.leave_approver_name = frappe.db.get_value("User", la, "full_name")
    elif doc.get("workflow_state") == "S_MGR":
        frappe.throw("This employee has no Leave Approver on the Employee record. Please ask HR to set it, then send again.")
""".replace("S_DRAFT", S_DRAFT).replace("S_MGR", S_MGR)

after_save = """# Made by step 7. When the leave moves to a new step, give the next approver access and a bell notification.
before = doc.get_doc_before_save()
old_state = before.get("workflow_state") if before else None
state = doc.get("workflow_state")
if state and state != old_state:
    notify = []
    msg = ""
    if state == "S_MGR" and doc.leave_approver:
        notify = [doc.leave_approver]
        if "BOARD_ROLE" and frappe.db.exists("Has Role", {"parent": doc.leave_approver, "parenttype": "User", "role": "BOARD_ROLE"}):
            notify += [u for u in frappe.get_all("Has Role", {"role": "BOARD_ROLE", "parenttype": "User"}, pluck="parent")
                       if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
        msg = "Leave Application " + doc.name + " (" + (doc.employee_name or "") + ") is waiting for your approval"
    elif state == "S_HR":
        notify = [u for u in frappe.get_all("Has Role", {"role": "HR_ROLE", "parenttype": "User"}, pluck="parent")
                  if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
        msg = "Leave Application " + doc.name + " (" + (doc.employee_name or "") + ") is waiting for HR review"
    for u in set(notify):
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
""".replace("S_MGR", S_MGR).replace("S_HR", S_HR).replace("HR_ROLE", HR_ROLE).replace("BOARD_ROLE", BOARD_ROLE)

after_submit = """# Made by step 7. Tells the employee the decision. With option A, HR is also informed of approved leaves.
emp_user = frappe.db.get_value("Employee", doc.employee, "user_id") if doc.employee else None
word = "approved" if doc.status == "Approved" else "rejected"
notify = [[emp_user, "Your Leave Application " + doc.name + " was " + word]] if emp_user else []
if "FLOW" == "A" and doc.status == "Approved":
    for u in frappe.get_all("Has Role", {"role": "HR_ROLE", "parenttype": "User"}, pluck="parent"):
        if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled"):
            notify.append([u, "For information: Leave Application " + doc.name + " (" + (doc.employee_name or "") + ") approved by " + frappe.session.user])
sent = []
for n in notify:
    if n[0] and n[0] != frappe.session.user and n[0] not in sent:
        sent.append(n[0])
        if n[0] != emp_user and not frappe.db.exists("DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "user": n[0]}):
            sh = frappe.new_doc("DocShare")
            sh.update({"user": n[0], "share_doctype": doc.doctype, "share_name": doc.name, "everyone": 0, "read": 1})
            sh.flags.ignore_share_permission = True
            sh.save(ignore_permissions=True)
        frappe.get_doc({"doctype": "Notification Log", "for_user": n[0], "type": "Alert", "subject": n[1],
                        "document_type": doc.doctype, "document_name": doc.name,
                        "from_user": frappe.session.user}).insert(ignore_permissions=True)
""".replace("FLOW", FLOW).replace("HR_ROLE", HR_ROLE)

before_submit = """# Made by step 7. Stops anyone submitting a leave directly (form, API, list view) and skipping approvals.
before = doc.get_doc_before_save()
was = before.get("workflow_state") if before else None
now = doc.get("workflow_state")
user = frappe.session.user
la = frappe.db.get_value("Employee", doc.employee, "leave_approver")
emp_user = frappe.db.get_value("Employee", doc.employee, "user_id")
ok = user == "Administrator"
is_la = user == la or ("BOARD_ROLE" != "" and frappe.db.exists("Has Role", {"parent": la, "parenttype": "User", "role": "BOARD_ROLE"})
                       and frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": "BOARD_ROLE"}))
if was == "S_MGR" and is_la and user != emp_user and (now == "S_NO" or (now == "S_OK" and "FLOW" == "A")):
    ok = True
if was == "S_HR" and now in ("S_OK", "S_NO") and frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": "HR_ROLE"}):
    ok = True
if not ok:
    frappe.throw("Leave Applications are approved through the workflow buttons (Send for Approval / Approve / Reject). Direct submit is not allowed.")
""".replace("S_MGR", S_MGR).replace("S_HR", S_HR).replace("S_OK", S_OK).replace("S_NO", S_NO).replace("FLOW", FLOW).replace("HR_ROLE", HR_ROLE).replace("BOARD_ROLE", BOARD_ROLE)
for name, event, code in [(SCRIPT_BEFORE, "Before Save", before_save), (SCRIPT_AFTER, "After Save", after_save),
                          (SCRIPT_GUARD, "Before Submit", before_submit), (SCRIPT_SUBMIT, "After Submit", after_submit)]:
    print(f"ADD  server script '{name}' ({event})")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Server Script", "name": name, "__newname": name, "script_type": "DocType Event",
                        "reference_doctype": DT, "doctype_event": event, "script": code,
                        "disabled": 0}).insert(ignore_permissions=True)
        undo["server_scripts"].append(name)

# ---------- 7. Switch off the old workflow(s) ----------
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
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step7_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Everyone: refresh the browser (Ctrl+Shift+R) to see the workflow buttons.")
