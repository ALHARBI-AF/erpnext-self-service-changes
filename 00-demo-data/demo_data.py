# DEMO DATA - fills an EMPTY test site with fake people and records, so every script in this repo can be
# tried end to end. All names, logins and companies are invented. NEVER run this on a real company site.
#
# Before you run it: finish the ERPNext setup wizard with company "Example Real Estate Co." (abbreviation ERE),
# country Saudi Arabia, currency SAR. ERPNext v15 + HRMS v15 must be installed.
# Paste into: Desk > System Console (type Python).
#   PREVIEW : DRY_RUN = True,  Commit UNTICKED  (lists what would be created)
#   REAL RUN: DRY_RUN = False, Commit TICKED
# Running it again only adds what is missing.
DRY_RUN = True
DEMO_PASSWORD = "Demo-Pass-2026!"     # every demo login gets this password. Change it if the site is reachable by others.

MAIN = "Example Real Estate Co."      # made by the setup wizard
MAIN_ABBR = "ERE"
SECOND = "Example Petroleum Co."      # created here, so the accounting scripts have a second company
SECOND_ABBR = "EPC"
OFFICES = ["Riyadh", "Tabuk", "Hafr Al-Batin"]   # Branch = office

# login, first name, company abbr, office, department, designation, reports to (login), roles
PEOPLE = [
    ["board.chair@example.com", "Majid", "ERE", "Riyadh", "Management", "Chairman", "", ["MD", "Leave Approver", "Expense Approver"]],
    ["ceo@example.com", "Sami", "ERE", "Riyadh", "Management", "Chief Executive Officer", "board.chair@example.com", ["CEO", "Leave Approver", "Expense Approver"]],
    ["cfo@example.com", "Rami", "ERE", "Riyadh", "Accounts", "Chief Financial Officer", "ceo@example.com", ["Accounts Manager", "Leave Approver", "Expense Approver"]],
    ["hr.user1@example.com", "Huda", "ERE", "Riyadh", "Human Resources", "HR Manager", "ceo@example.com", ["HR Manager", "HR User", "Travel HR Reviewer"]],
    ["hr.user2@example.com", "Lina", "ERE", "Riyadh", "Human Resources", "HR Officer", "hr.user1@example.com", ["HR User", "Travel HR Reviewer"]],
    ["accountant1@example.com", "Adel", "ERE", "Riyadh", "Accounts", "Accountant", "cfo@example.com", ["Accounts Manager", "Group Accountant"]],
    ["accountant2@example.com", "Basel", "ERE", "Riyadh", "Accounts", "Accountant", "cfo@example.com", ["Accounts User", "Group Accountant"]],
    ["accountant3@example.com", "Tariq", "EPC", "Riyadh", "Accounts", "Accountant", "cfo@example.com", ["Accounts User", "Group Project Accountant"]],
    ["finance@example.org", "Hamad", "EPC", "Riyadh", "Accounts", "Accountant", "cfo@example.com", ["Accounts User"]],
    ["marketing.lead@example.com", "Dana", "ERE", "Riyadh", "Marketing", "Marketing Lead", "ceo@example.com", ["Sales Manager", "Leave Approver", "Expense Approver"]],
    ["marketing.user1@example.com", "Yousef", "ERE", "Riyadh", "Marketing", "Marketing Officer", "marketing.lead@example.com", ["Sales User"]],
    ["marketing.user2@example.com", "Maha", "ERE", "Riyadh", "Marketing", "Marketing Officer", "marketing.lead@example.com", ["Sales User"]],
    ["marketing.user3@example.com", "Nawaf", "ERE", "Riyadh", "Marketing", "Marketing Officer", "marketing.lead@example.com", ["Sales User", "Company GL Report"]],
    ["marketing.user4@example.com", "Rana", "ERE", "Tabuk", "Marketing", "Marketing Officer", "marketing.lead@example.com", ["Sales User"]],
    ["manager@example.com", "Sara", "ERE", "Riyadh", "Operations", "Operations Manager", "ceo@example.com", ["Leave Approver", "Expense Approver"]],
    ["office.manager@example.com", "Faisal", "ERE", "Riyadh", "Administration", "Office Manager", "ceo@example.com", ["Leave Approver", "Expense Approver"]],
    ["office.tabuk@example.com", "Nora", "ERE", "Tabuk", "Administration", "Office Manager", "manager@example.com", []],
    ["purchasing@example.com", "Hassan", "ERE", "Riyadh", "Purchasing", "Purchasing Officer", "cfo@example.com", ["Purchase User", "Purchase Manager"]],
    ["store@example.com", "Saeed", "ERE", "Riyadh", "Purchasing", "Storekeeper", "purchasing@example.com", ["Stock User"]],
    ["employee1@example.com", "Ahmed", "ERE", "Riyadh", "Operations", "Officer", "manager@example.com", []],
    ["employee2@example.com", "Noor", "ERE", "Tabuk", "Operations", "Officer", "manager@example.com", []],
    ["employee3@example.com", "Khalid", "ERE", "Hafr Al-Batin", "Operations", "Officer", "manager@example.com", []],
    ["ess.only@example.com", "Laila", "ERE", "Riyadh", "Operations", "Officer", "manager@example.com", ["ONLY:Employee Self Service"]],
]
LAST_NAME = "Sample"
EXTRA_ROLES = ["CEO", "MD", "Travel HR Reviewer", "Company GL Report", "Group Accountant", "Group Project Accountant"]
DESK_ROLES_FOR_ALL = ["Employee"]     # every demo login gets these (except ONLY: users)

ITEMS = [["SUP-001", "A4 Paper (ream)", 18.0], ["SUP-002", "Blue Pen", 1.5], ["SUP-003", "Whiteboard Marker", 4.0],
         ["SUP-004", "Stapler", 12.0], ["SUP-005", "Notebook", 6.0], ["SUP-006", "Printer Toner", 240.0], ["SUP-007", "Folder", 2.0]]
OFFICE_STOCK = {"Riyadh": [["SUP-001", 20], ["SUP-002", 100], ["SUP-003", 5], ["SUP-005", 30]],
                "Tabuk": [["SUP-001", 5], ["SUP-002", 40]]}      # Hafr Al-Batin office starts empty
CUSTOMERS = [["Demo Tenant LLC", "Commercial", "tenant.contact@example.net", "Waleed Tenant"],
             ["Sample Trading Est.", "Commercial", "buyer@example.net", "Huda Buyer"],
             ["Test Family Residence", "Individual", "family@example.net", "Saleh Family"]]
SUPPLIER = "Demo Office Supplies Co."

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not frappe.db.exists("Company", MAIN):
    frappe.throw("Company '" + MAIN + "' not found. Finish the setup wizard with that company name first, or change MAIN.")
if frappe.db.get_value("Company", MAIN, "abbr") != MAIN_ABBR:
    frappe.throw("Company '" + MAIN + "' has abbreviation " + str(frappe.db.get_value("Company", MAIN, "abbr")) + ". Set MAIN_ABBR to it.")
n_emp = frappe.db.count("Employee")
if n_emp > 0 and not frappe.db.exists("Employee", {"user_id": "ceo@example.com"}):
    frappe.throw("This site already has " + str(n_emp) + " employees that are not demo data. This script is for an empty test site only.")

added = []
def add(kind, name, doc):
    # doc: dict for frappe.get_doc. Inserts it unless DRY_RUN. Returns the doc (or None in preview).
    added.append(kind + ": " + name)
    print("ADD  " + kind + ": " + name)
    if DRY_RUN:
        return None
    d = frappe.get_doc(doc)
    d.insert(ignore_permissions=True)
    return d

today = frappe.utils.today()
year_start = today[:4] + "-01-01"
year_end = today[:4] + "-12-31"
company_of = {"ERE": MAIN, "EPC": SECOND}

# ---------- 1. second company and next fiscal year ----------
if not frappe.db.exists("Company", SECOND):
    add("Company", SECOND, {"doctype": "Company", "company_name": SECOND, "abbr": SECOND_ABBR, "default_currency": "SAR",
                            "country": "Saudi Arabia", "create_chart_of_accounts_based_on": "Standard Template",
                            "chart_of_accounts": "Standard"})
next_start = str(int(today[:4]) + 1) + "-01-01"
next_end = next_start[:4] + "-12-31"
if not frappe.db.exists("Fiscal Year", {"year_start_date": next_start}):
    add("Fiscal Year", next_start[:4], {"doctype": "Fiscal Year", "year": next_start[:4], "year_start_date": next_start,
                                        "year_end_date": next_end})

# ---------- 2. roles, offices, departments, designations ----------
for r in EXTRA_ROLES:
    if not frappe.db.exists("Role", r):
        add("Role", r, {"doctype": "Role", "role_name": r, "desk_access": 1})
for b in OFFICES:
    if not frappe.db.exists("Branch", b):
        add("Branch", b, {"doctype": "Branch", "branch": b})
for abbr in ["ERE", "EPC"]:
    for dep in sorted(set([p[4] for p in PEOPLE])):
        if not frappe.db.exists("Department", dep + " - " + abbr) and (not DRY_RUN or frappe.db.exists("Company", company_of[abbr])):
            add("Department", dep + " - " + abbr, {"doctype": "Department", "department_name": dep, "company": company_of[abbr],
                                                   "parent_department": "All Departments"})
for des in sorted(set([p[5] for p in PEOPLE])):
    if not frappe.db.exists("Designation", des):
        add("Designation", des, {"doctype": "Designation", "designation_name": des})
for g in ["Male", "Female"]:
    if not frappe.db.exists("Gender", g):
        add("Gender", g, {"doctype": "Gender", "gender": g})

# ---------- 3. holiday list, leave types, leave periods ----------
HL = "Demo Weekends " + year_start[:4]
if not frappe.db.exists("Holiday List", HL):
    hl = {"doctype": "Holiday List", "holiday_list_name": HL, "from_date": year_start, "to_date": next_end,
          "holidays": []}
    d = frappe.utils.getdate(year_start)
    end = frappe.utils.getdate(hl["to_date"])
    while d <= end:
        if d.weekday() in (4, 5):        # Friday, Saturday
            hl["holidays"].append({"holiday_date": str(d), "description": "Weekend", "weekly_off": 1})
        d = frappe.utils.add_days(d, 1)
    add("Holiday List", HL, hl)
for c in [MAIN, SECOND]:
    if not DRY_RUN and frappe.db.exists("Company", c) and not frappe.db.get_value("Company", c, "default_holiday_list"):
        frappe.db.set_value("Company", c, "default_holiday_list", HL)
LEAVE_TYPES = [["Annual Leave", 30, 0], ["Sick Leave", 30, 0], ["Unpaid Leave", 365, 1]]
for lt in LEAVE_TYPES:
    if not frappe.db.exists("Leave Type", lt[0]):
        add("Leave Type", lt[0], {"doctype": "Leave Type", "leave_type_name": lt[0], "max_leaves_allowed": lt[1], "is_lwp": lt[2],
                                  "allow_negative": 0, "include_holiday": 0})
for c in [MAIN, SECOND]:
    if not frappe.db.exists("Leave Period", {"company": c, "from_date": year_start}):
        add("Leave Period", c + " " + year_start[:4], {"doctype": "Leave Period", "company": c, "from_date": year_start,
                                                       "to_date": year_end, "is_active": 1})

# ---------- 4. accounts used by expense claims and advances ----------
def ensure_account(name, parent_like, abbr, account_type):
    full = name + " - " + abbr
    if frappe.db.exists("Account", full):
        if account_type and frappe.db.get_value("Account", full, "account_type") != account_type:
            print("SET  Account " + full + ": type " + account_type)
            if not DRY_RUN:
                frappe.db.set_value("Account", full, "account_type", account_type)
        return full
    parent = frappe.db.get_value("Account", {"company": company_of[abbr], "is_group": 1, "account_name": ["like", parent_like]})
    if not parent and not DRY_RUN:
        frappe.throw("No group account like '" + parent_like + "' in " + company_of[abbr])
    add("Account", full, {"doctype": "Account", "account_name": name, "parent_account": parent, "company": company_of[abbr],
                          "account_type": account_type, "is_group": 0})
    return full
for abbr in ["ERE", "EPC"]:
    if DRY_RUN and not frappe.db.exists("Company", company_of[abbr]):
        continue
    adv = ensure_account("Employee Advances", "Loans and Advances%", abbr, "Receivable")
    petty = ensure_account("Petty Cash", "Cash In Hand%", abbr, "Cash")
    if not DRY_RUN:
        c = company_of[abbr]
        payable = frappe.db.get_value("Company", c, "default_payable_account")
        frappe.db.set_value("Company", c, {"default_employee_advance_account": adv,
                                           "default_expense_claim_payable_account": payable})
        misc = frappe.db.get_value("Account", {"company": c, "account_name": "Miscellaneous Expenses", "is_group": 0})
        for t in frappe.get_all("Expense Claim Type", pluck="name"):
            ect = frappe.get_doc("Expense Claim Type", t)
            if misc and not [a for a in ect.accounts if a.company == c]:
                ect.append("accounts", {"company": c, "default_account": misc})
                ect.save(ignore_permissions=True)
for p in ["Business Meeting", "Training", "Site Visit"]:
    if not frappe.db.exists("Purpose of Travel", p):
        add("Purpose of Travel", p, {"doctype": "Purpose of Travel", "purpose_of_travel": p})

# ---------- 5. users and employees ----------
for p in PEOPLE:
    login = p[0]
    roles = [r for r in p[7] if not r.startswith("ONLY:")]
    only = [r[5:] for r in p[7] if r.startswith("ONLY:")]
    want = only if only else DESK_ROLES_FOR_ALL + roles
    if not frappe.db.exists("User", login):
        add("User", login + " (" + ", ".join(want) + ")",
            {"doctype": "User", "email": login, "first_name": p[1], "last_name": LAST_NAME, "send_welcome_email": 0,
             "new_password": DEMO_PASSWORD, "user_type": "System User", "roles": [{"role": r} for r in want]})
for p in PEOPLE:
    login = p[0]
    if frappe.db.exists("Employee", {"user_id": login}):
        continue
    abbr = p[2]
    add("Employee", p[1] + " " + LAST_NAME + " <" + login + ">",
        {"doctype": "Employee", "first_name": p[1], "last_name": LAST_NAME, "gender": "Female" if p[1] in
         ["Huda", "Lina", "Dana", "Maha", "Rana", "Sara", "Nora", "Noor", "Laila"] else "Male",
         "date_of_birth": "1990-01-15", "date_of_joining": "2024-01-01", "status": "Active", "company": company_of[abbr],
         "user_id": login, "branch": p[3], "department": p[4] + " - " + abbr, "designation": p[5], "holiday_list": HL,
         "prefered_contact_email": "Company Email", "company_email": login,
         "create_user_permission": 0})     # like the original site: no automatic "own record" User Permission (step 1 adds it)
# reports to + approvers, after everyone exists
if not DRY_RUN:
    for p in PEOPLE:
        emp = frappe.db.get_value("Employee", {"user_id": p[0]})
        boss = frappe.db.get_value("Employee", {"user_id": p[6]}) if p[6] else None
        if emp and boss:
            frappe.db.set_value("Employee", emp, {"reports_to": boss, "leave_approver": p[6], "expense_approver": p[6]})

# ---------- 6. leave allocations ----------
for p in PEOPLE:
    emp = frappe.db.get_value("Employee", {"user_id": p[0]})
    for lt in [["Annual Leave", 21], ["Sick Leave", 10]]:
        if emp and frappe.db.exists("Leave Allocation", {"employee": emp, "leave_type": lt[0], "docstatus": 1, "from_date": year_start}):
            continue
        a = add("Leave Allocation", p[1] + " " + lt[0] + " " + str(lt[1]) + " days",
                {"doctype": "Leave Allocation", "employee": emp, "leave_type": lt[0], "from_date": year_start, "to_date": year_end,
                 "new_leaves_allocated": lt[1]})
        if a:
            a.submit()

# ---------- 7. office supplies, warehouses and stock ----------
if not frappe.db.exists("Item Group", "Office Supplies"):
    add("Item Group", "Office Supplies", {"doctype": "Item Group", "item_group_name": "Office Supplies", "parent_item_group": "All Item Groups"})
for it in ITEMS:
    if not frappe.db.exists("Item", it[0]):
        add("Item", it[0] + " " + it[1], {"doctype": "Item", "item_code": it[0], "item_name": it[1], "item_group": "Office Supplies",
                                         "stock_uom": "Nos", "is_stock_item": 1, "valuation_rate": it[2], "standard_rate": it[2]})
for o in OFFICES:
    for kind in ["Office Storage", "Stores"]:
        wh = o + " " + kind + " - " + MAIN_ABBR
        if not frappe.db.exists("Warehouse", wh):
            add("Warehouse", wh, {"doctype": "Warehouse", "warehouse_name": o + " " + kind, "company": MAIN,
                                  "parent_warehouse": "All Warehouses - " + MAIN_ABBR})
rate = {}
for it in ITEMS:
    rate[it[0]] = it[2]
for o in OFFICE_STOCK:
    wh = o + " Office Storage - " + MAIN_ABBR
    if frappe.db.exists("Bin", {"warehouse": wh}):
        continue
    se = add("Stock Entry", "opening stock in " + wh,
             {"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "company": MAIN,
              "items": [{"item_code": x[0], "qty": x[1], "t_warehouse": wh, "basic_rate": rate[x[0]],
                         "expense_account": frappe.db.get_value("Company", MAIN, "stock_adjustment_account")} for x in OFFICE_STOCK[o]]})
    if se:
        se.submit()
if not frappe.db.exists("Supplier", SUPPLIER):
    add("Supplier", SUPPLIER, {"doctype": "Supplier", "supplier_name": SUPPLIER, "supplier_group": "All Supplier Groups"})

# ---------- 8. CRM: customers, contacts, contracts, opportunity ----------
for c in CUSTOMERS:
    if not frappe.db.exists("Customer Group", c[1]):
        add("Customer Group", c[1], {"doctype": "Customer Group", "customer_group_name": c[1], "parent_customer_group": "All Customer Groups"})
    if not frappe.db.exists("Customer", c[0]):
        add("Customer", c[0], {"doctype": "Customer", "customer_name": c[0], "customer_group": c[1],
                               "customer_type": "Individual" if c[1] == "Individual" else "Company", "territory": "All Territories"})
    if not frappe.db.exists("Contact", {"email_id": c[2]}):
        nm = c[3].split(" ")
        add("Contact", c[3], {"doctype": "Contact", "first_name": nm[0], "last_name": nm[1] if len(nm) > 1 else "",
                              "email_ids": [{"email_id": c[2], "is_primary": 1}], "links": [{"link_doctype": "Customer", "link_name": c[0]}]})
for t in ["Leasing", "Property Management"]:
    if not frappe.db.exists("Opportunity Type", t):
        add("Opportunity Type", t, {"doctype": "Opportunity Type", "name": t})
if not frappe.db.count("Contract"):
    for c in CUSTOMERS[:2]:
        add("Contract", "lease with " + c[0], {"doctype": "Contract", "party_type": "Customer", "party_name": c[0],
                                               "start_date": year_start, "end_date": year_end,
                                               "contract_terms": "Demo lease contract. Fake data for testing."})
    add("Contract", "supply contract with " + SUPPLIER, {"doctype": "Contract", "party_type": "Supplier", "party_name": SUPPLIER,
                                                         "start_date": year_start, "end_date": year_end,
                                                         "contract_terms": "Demo supply contract. Fake data for testing."})
if not frappe.db.count("Opportunity"):
    add("Opportunity", "Leasing for " + CUSTOMERS[0][0], {"doctype": "Opportunity", "opportunity_from": "Customer", "party_name": CUSTOMERS[0][0],
                                                          "opportunity_type": "Leasing", "company": MAIN, "city": "Riyadh",
                                                          "territory": "All Territories"})

# ---------- 9. what the original system already had before step 7 ----------
# The original site already ran a simple "Leave Application Workflow". Step 7 switches it off and replaces it,
# and expects its workflow_state column, so the demo site gets the same simple workflow.
OLD_LEAVE_WF = "Leave Application Workflow"
if not frappe.db.exists("Workflow", OLD_LEAVE_WF) and not frappe.db.exists("Workflow", "Leave Approval"):
    for s in [["Draft", "Warning"], ["Pending Leave Approval", "Warning"], ["Approved", "Success"], ["Rejected", "Danger"]]:
        if not frappe.db.exists("Workflow State", s[0]):
            add("Workflow State", s[0], {"doctype": "Workflow State", "workflow_state_name": s[0], "style": s[1]})
    for a in ["Send for Approval", "Approve", "Reject"]:
        if not frappe.db.exists("Workflow Action Master", a):
            add("Workflow Action Master", a, {"doctype": "Workflow Action Master", "workflow_action_name": a})
    add("Workflow", OLD_LEAVE_WF, {"doctype": "Workflow", "workflow_name": OLD_LEAVE_WF, "document_type": "Leave Application",
        "is_active": 1, "workflow_state_field": "workflow_state", "send_email_alert": 0,
        "states": [{"state": "Draft", "doc_status": "0", "allow_edit": "Employee"},
                   {"state": "Pending Leave Approval", "doc_status": "0", "allow_edit": "Leave Approver"},
                   {"state": "Approved", "doc_status": "1", "allow_edit": "Leave Approver", "update_field": "status", "update_value": "Approved"},
                   {"state": "Rejected", "doc_status": "1", "allow_edit": "Leave Approver", "update_field": "status", "update_value": "Rejected"}],
        "transitions": [{"state": "Draft", "action": "Send for Approval", "next_state": "Pending Leave Approval", "allowed": "Employee", "allow_self_approval": 1},
                        {"state": "Pending Leave Approval", "action": "Approve", "next_state": "Approved", "allowed": "Leave Approver", "allow_self_approval": 0},
                        {"state": "Pending Leave Approval", "action": "Reject", "next_state": "Rejected", "allowed": "Leave Approver", "allow_self_approval": 0}]})

print("")
print(str(len(added)) + " records " + ("would be created" if DRY_RUN else "created") + ".")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    print("DONE. Every demo login uses the password set in DEMO_PASSWORD. Next: run the steps in the order of docs/DEMO_ENVIRONMENT.md.")
