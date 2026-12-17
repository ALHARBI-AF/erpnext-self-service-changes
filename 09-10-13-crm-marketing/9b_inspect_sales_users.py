# STEP 9b - INSPECT SALES USERS, COMPANIES AND CONTACT LINKS (READ-ONLY)
# Paste into Desk > System Console, language Python. Leave "Commit" UNTICKED.
# It changes nothing. Copy the whole output and send it back.

print("=== 1. COMPANIES ===")
for c in frappe.get_all("Company", fields=["name", "abbr"]):
    print("  %s (%s)" % (c.name, c.abbr))

print("\n=== 2. USERS WITH SALES ROLES ===")
rows = frappe.db.sql("""
    select hr.role, u.name, u.full_name, u.enabled
    from `tabHas Role` hr join `tabUser` u on u.name = hr.parent
    where hr.parenttype = 'User' and hr.role in ('Sales User', 'Sales Manager', 'Sales Master Manager')
    order by hr.role, u.name""", as_dict=True)
for r in rows:
    others = frappe.get_all("Has Role", filters={"parent": r.name, "parenttype": "User"}, pluck="role")
    big = [x for x in others if x in ("System Manager", "HR Manager", "Accounts Manager", "Purchase Manager", "Purchase User")]
    comp = frappe.db.get_value("DefaultValue", {"parent": r.name, "defkey": "company"}, "defvalue")
    print("  %-20s %-35s %-25s enabled=%s default_company=%s also=%s" % (r.role, r.name, (r.full_name or "")[:25], r.enabled, comp, big))

print("\n=== 3. CONTACTS BY WHAT THEY ARE LINKED TO ===")
for r in frappe.db.sql("""select link_doctype, count(distinct parent) from `tabDynamic Link`
        where parenttype = 'Contact' group by link_doctype"""):
    print("  linked to %-15s %s" % (r[0], r[1]))
print("  no link at all       ", frappe.db.sql("""select count(*) from tabContact c where not exists
        (select 1 from `tabDynamic Link` d where d.parent = c.name and d.parenttype = 'Contact')""")[0][0])
print("  tied to a user login ", frappe.db.sql("select count(*) from tabContact where ifnull(user,'') != ''")[0][0])

print("\n=== 4. CONTRACTS BY PARTY TYPE ===")
for r in frappe.db.sql("select party_type, count(*) from tabContract group by party_type"):
    print("  %-10s %s" % (r[0], r[1]))

print("\n=== 5. CUSTOMERS BY ALLOWED COMPANY (Allowed To Transact With) ===")
for r in frappe.db.sql("""select company, count(distinct parent) from `tabAllowed To Transact With`
        where parenttype = 'Customer' group by company"""):
    print("  %-40s %s" % (r[0], r[1]))

print("\nDONE - nothing was changed.")
