# STEP 10d - "Marketing Full Access" role: Marketing users who also do maintenance / property management.
# Anyone with this role keeps the Marketing screens but is NOT limited by the step 10b restriction:
# they see ALL contacts (incl. supplier / maintenance contacts) and ALL contracts (incl. supplier contracts).
# This run gives it to the marketing lead. LATER (e.g. another marketing user): just open his User, add the roles "Marketing User" and
# "Marketing Full Access", save. No script needed.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: set UNDO = True (removes the role from the users below, puts the restriction scripts back, deletes the role).
DRY_RUN = True
UNDO = False

FULL_ROLE = "Marketing Full Access"
FULL_USERS = ["marketing.lead@example.com"]     # Marketing Lead
SCRIPTS = ["Marketing - Contacts They Can See", "Marketing - Contracts They Can See"]
OLD_EXEMPT = '["System Manager", "Accounts Manager"]'
NEW_EXEMPT = '["System Manager", "Accounts Manager", "Marketing Full Access"]'

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

problems = 0
for s in SCRIPTS:
    if not frappe.db.exists("Server Script", s):
        print(f"STOP server script '{s}' not found. Run step 10b first.")
        problems += 1
if problems and not DRY_RUN:
    frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed.")

if not UNDO:
    # 1. role
    if frappe.db.exists("Role", FULL_ROLE):
        print(f"KEEP role '{FULL_ROLE}' already exists")
    else:
        print(f"ADD  role '{FULL_ROLE}'")
        if not DRY_RUN:
            frappe.get_doc({"doctype": "Role", "role_name": FULL_ROLE, "desk_access": 1}).insert(ignore_permissions=True)
    # 2. users
    for u in FULL_USERS:
        if not frappe.db.exists("User", u):
            print(f"STOP user {u} not found")
            continue
        if frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": FULL_ROLE}):
            print(f"KEEP {u} already has {FULL_ROLE}")
            continue
        print(f"ADD  {FULL_ROLE} to {u} (sees all contacts and contracts again)")
        if not DRY_RUN:
            ud = frappe.get_doc("User", u)
            ud.append("roles", {"role": FULL_ROLE})
            ud.save(ignore_permissions=True)
    # 3. restriction scripts skip this role
    for s in SCRIPTS:
        if not frappe.db.exists("Server Script", s):
            continue
        code = frappe.db.get_value("Server Script", s, "script")
        if NEW_EXEMPT in code:
            print(f"KEEP '{s}' already skips {FULL_ROLE}")
        elif OLD_EXEMPT in code:
            print(f"SET  '{s}': users with {FULL_ROLE} are not restricted")
            if not DRY_RUN:
                d = frappe.get_doc("Server Script", s)
                d.script = code.replace(OLD_EXEMPT, NEW_EXEMPT)
                d.save(ignore_permissions=True)
        else:
            print(f"STOP '{s}' was changed by hand; exempt list not found. Send me its code.")
else:
    for s in SCRIPTS:
        if frappe.db.exists("Server Script", s):
            code = frappe.db.get_value("Server Script", s, "script")
            if NEW_EXEMPT in code:
                print(f"SET  '{s}': {FULL_ROLE} no longer skips the restriction")
                if not DRY_RUN:
                    d = frappe.get_doc("Server Script", s)
                    d.script = code.replace(NEW_EXEMPT, OLD_EXEMPT)
                    d.save(ignore_permissions=True)
    for u in frappe.get_all("Has Role", {"role": FULL_ROLE, "parenttype": "User"}, pluck="parent"):
        print(f"DEL  {FULL_ROLE} from {u}")
        if not DRY_RUN:
            ud = frappe.get_doc("User", u)
            ud.set("roles", [r for r in ud.roles if r.role != FULL_ROLE])
            ud.save(ignore_permissions=True)
    if frappe.db.exists("Role", FULL_ROLE):
        print(f"DEL  role '{FULL_ROLE}'")
        if not DRY_RUN:
            frappe.delete_doc("Role", FULL_ROLE, ignore_permissions=True, force=True)

for u in FULL_USERS:
    if frappe.db.exists("User", u):
        print(f"INFO {u} can see now: {len(frappe.get_list('Contact', user=u, pluck='name', limit_page_length=0))} contacts, "
              f"{len(frappe.get_list('Contract', user=u, pluck='name', limit_page_length=0))} contracts")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    print("DONE. Marketing lead: refresh the browser (Ctrl+Shift+R).")
