# STEP 10b - "Marketing User" role, "Our Company" field, and what Marketing can see.
# 1. Creates the role "Marketing User" and gives it to the people in MARKETING_USERS.
# 2. Gives that role access to Contracts (read, create, edit, report, export, print). It cannot delete.
# 3. Adds an "Our Company" field (which of our companies it belongs to) to Contact and Contract,
#    as a list column and filter. New records fill it from the user's default company.
# 4. Sets "Our Company" = Example Real Estate Co. on existing CUSTOMER contracts. Supplier contracts stay blank.
# 5. Restriction for users with "Marketing User" (not for System Manager / Accounts Manager / "Marketing Full Access",
#    so accountant 1 and the marketing lead see everything):
#      Contacts : only contacts linked to a Customer, Lead, Prospect or Opportunity, plus new contacts with no link
#                 that are not a staff login. Staff and supplier contacts are hidden.
#      Contracts: only contracts with Party Type = Customer.
#    Applies to lists, search boxes, link fields and report view. Other users see everything as before.
#    Purchase Orders are not touched. accountant 2 is NOT in Marketing, so nothing changes for him.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: run 10b_undo_marketing_role_and_restriction.py
DRY_RUN = True

ROLE = "Marketing User"
MARKETING_USERS = [
    "marketing.user1@example.com",            # marketing user 1
    "marketing.user2@example.com",             # marketing user 2
    "marketing.lead@example.com",                  # Marketing Lead
    "marketing.user3@example.com",              # marketing user 3
    "accountant1@example.com",  # accountant 1 (sees everything: has Accounts Manager)
]
FULL_ROLE = "Marketing Full Access"         # Marketing users who also do maintenance / property management
FULL_USERS = ["marketing.lead@example.com"]   # marketing lead. Later (e.g. another marketing user): add both roles on his User form, no script.
EXEMPT_ROLES = ["System Manager", "Accounts Manager", FULL_ROLE]
REAL_ESTATE = "Example Real Estate Co."
SCRIPT_CONTACT = "Marketing - Contacts They Can See"
SCRIPT_CONTRACT = "Marketing - Contracts They Can See"
CONTRACT_FLAGS = {"select": 1, "read": 1, "write": 1, "create": 1, "report": 1, "export": 1, "print": 1, "email": 1, "share": 1}

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

undo = {"step": "10b", "role_created": "", "roles_added": [], "full_role_created": "", "full_roles_added": [], "custom_fields": [], "seeded_custom_perms": [],
        "perm_rows_created": [], "server_scripts": [], "contracts_company_set": []}
problems = 0

# ---------- checks ----------
if not frappe.db.exists("Company", REAL_ESTATE):
    print(f"STOP company '{REAL_ESTATE}' not found. Companies: {frappe.get_all('Company', pluck='name')}")
    problems += 1
for u in MARKETING_USERS:
    if not frappe.db.exists("User", u):
        print(f"STOP user {u} not found")
        problems += 1
    elif not frappe.db.get_value("User", u, "enabled"):
        print(f"WARN user {u} is disabled (role is still added)")
for s in [SCRIPT_CONTACT, SCRIPT_CONTRACT]:
    if frappe.db.exists("Server Script", s):
        print(f"STOP server script '{s}' already exists. Run the step 10b UNDO first.")
        problems += 1
if problems and not DRY_RUN:
    frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed.")

# ---------- 1. role and users ----------
if not frappe.db.exists("Role", ROLE):
    print(f"ADD  role '{ROLE}'")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)
        undo["role_created"] = ROLE
else:
    print(f"KEEP role '{ROLE}' already exists")
for u in MARKETING_USERS:
    if not frappe.db.exists("User", u):
        continue
    roles = frappe.get_all("Has Role", {"parent": u, "parenttype": "User"}, pluck="role")
    exempt = [r for r in roles if r in EXEMPT_ROLES]
    note = f"  (not restricted: has {', '.join(exempt)})" if exempt else "  (restricted)"
    if ROLE in roles:
        print(f"KEEP {u} already has {ROLE}{note}")
        continue
    print(f"ADD  {ROLE} to {u}{note}")
    if not DRY_RUN:
        ud = frappe.get_doc("User", u)
        ud.append("roles", {"role": ROLE})
        ud.save(ignore_permissions=True)
        undo["roles_added"].append(u)

# ---------- 1b. "Marketing Full Access" (not restricted) ----------
if not frappe.db.exists("Role", FULL_ROLE):
    print(f"ADD  role '{FULL_ROLE}'")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Role", "role_name": FULL_ROLE, "desk_access": 1}).insert(ignore_permissions=True)
        undo["full_role_created"] = FULL_ROLE
for u in FULL_USERS:
    if frappe.db.exists("User", u) and not frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": FULL_ROLE}):
        print(f"ADD  {FULL_ROLE} to {u} (not restricted: sees all contacts and contracts)")
        if not DRY_RUN:
            ud = frappe.get_doc("User", u)
            ud.append("roles", {"role": FULL_ROLE})
            ud.save(ignore_permissions=True)
            undo["full_roles_added"].append(u)

# ---------- 2. Contract access for the role ----------
DT = "Contract"
PERM_FIELDS = ["role", "permlevel", "if_owner", "select", "read", "write", "create", "delete", "submit",
               "cancel", "amend", "report", "export", "import", "share", "print", "email"]
if not frappe.db.exists("Custom DocPerm", {"parent": DT}):
    for r in frappe.get_all("DocPerm", {"parent": DT}, PERM_FIELDS):
        print(f"COPY standard {DT} permission row for {r.role} (needed before adding a custom row)")
        if not DRY_RUN:
            d = {"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions"}
            d.update(r)
            undo["seeded_custom_perms"].append(frappe.get_doc(d).insert(ignore_permissions=True).name)
if frappe.db.exists("Custom DocPerm", {"parent": DT, "role": ROLE, "permlevel": 0}):
    print(f"KEEP {ROLE} already has a permission row on {DT}")
else:
    print(f"ADD  {ROLE} access to {DT}: read, create, edit, report, export, print (no delete)")
    if not DRY_RUN:
        p = frappe.get_doc({"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType",
                            "parentfield": "permissions", "role": ROLE, "permlevel": 0})
        p.update(CONTRACT_FLAGS)
        p.insert(ignore_permissions=True)
        undo["perm_rows_created"].append(p.name)

# ---------- 3. "Our Company" field ----------
for dt, after in [("Contact", "company_name"), ("Contract", "party_name")]:
    if frappe.get_meta(dt).get_field("company"):
        print(f"KEEP {dt} already has a 'company' field")
        continue
    print(f"ADD  field 'Our Company' on {dt} (list column + filter, fills from the user's default company)")
    if not DRY_RUN:
        cf = frappe.get_doc({"doctype": "Custom Field", "dt": dt, "fieldname": "company", "label": "Our Company",
                             "fieldtype": "Link", "options": "Company", "insert_after": after,
                             "in_list_view": 1, "in_standard_filter": 1, "remember_last_selected_value": 1})
        cf.insert(ignore_permissions=True)
        undo["custom_fields"].append(cf.name)

# ---------- 4. existing customer contracts -> Real Estate ----------
cust_contracts = frappe.get_all("Contract", {"party_type": "Customer"}, pluck="name")
print(f"SET  'Our Company' = {REAL_ESTATE} on {len(cust_contracts)} customer contract(s): {', '.join(cust_contracts)}")
print(f"KEEP {frappe.db.count('Contract', {'party_type': ['!=', 'Customer']})} supplier/employee contract(s) blank")
if not DRY_RUN:
    for c in cust_contracts:
        if not frappe.db.get_value("Contract", c, "company"):
            frappe.db.set_value("Contract", c, "company", REAL_ESTATE, update_modified=False)
            undo["contracts_company_set"].append(c)

# ---------- 5. restriction (Permission Query server scripts) ----------
HEAD = """# Made by step 10b. Only for users with the "Marketing User" role who are not in the exempt roles below.
roles = frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role")
exempt = False
for r in EXEMPT:
    if r in roles:
        exempt = True
if "ROLE" in roles and not exempt:
""".replace("ROLE", ROLE).replace("EXEMPT", json.dumps(EXEMPT_ROLES))
contact_code = HEAD + """    conditions = \"\"\"(exists (select 1 from `tabDynamic Link` dl where dl.parent = `tabContact`.name
        and dl.parenttype = 'Contact' and dl.link_doctype in ('Customer', 'Lead', 'Prospect', 'Opportunity'))
      or (ifnull(`tabContact`.user, '') = '' and not exists (select 1 from `tabDynamic Link` dl2
        where dl2.parent = `tabContact`.name and dl2.parenttype = 'Contact')))\"\"\"
"""
contract_code = HEAD + """    conditions = "`tabContract`.party_type = 'Customer'"
"""
for name, dt, code in [(SCRIPT_CONTACT, "Contact", contact_code), (SCRIPT_CONTRACT, "Contract", contract_code)]:
    print(f"ADD  restriction '{name}' on {dt}")
    if not DRY_RUN:
        frappe.get_doc({"doctype": "Server Script", "name": name, "__newname": name, "script_type": "Permission Query",
                        "reference_doctype": dt, "script": code, "disabled": 0}).insert(ignore_permissions=True)
        undo["server_scripts"].append(name)

total = frappe.db.count("Contact")
visible = frappe.db.sql("""select count(*) from tabContact c where exists (select 1 from `tabDynamic Link` dl where dl.parent = c.name
    and dl.parenttype = 'Contact' and dl.link_doctype in ('Customer', 'Lead', 'Prospect', 'Opportunity'))
    or (ifnull(c.user, '') = '' and not exists (select 1 from `tabDynamic Link` dl2 where dl2.parent = c.name and dl2.parenttype = 'Contact'))""")[0][0]
print(f"INFO restricted Marketing users will see {visible} of {total} contacts")

if DRY_RUN:
    print("STOP lines must be fixed before the real run." if problems else "No blocking problems.")
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step10b_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Marketing users: log out and back in (or Ctrl+Shift+R) to pick up the new role.")
