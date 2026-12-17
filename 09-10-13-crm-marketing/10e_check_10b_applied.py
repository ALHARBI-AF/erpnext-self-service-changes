# STEP 10e - CHECK (read-only): is step 10b fully applied on this site? Changes nothing. Leave Commit UNTICKED.
ok = True
def line(good, text):
    print(("OK   " if good else "MISS ") + text)
    return good

print("Undo files:", frappe.get_all("File", [["file_name", "like", "permission_undo_step10%"]], pluck="file_name", order_by="creation"))
for r in ["Marketing User", "Marketing Full Access"]:
    ok = line(frappe.db.exists("Role", r), f"role '{r}'") and ok
for u in ["marketing.user1@example.com", "marketing.user2@example.com", "marketing.lead@example.com",
          "marketing.user3@example.com", "accountant1@example.com"]:
    ok = line(frappe.db.exists("Has Role", {"parent": u, "parenttype": "User", "role": "Marketing User"}), f"{u} has Marketing User") and ok
ok = line(frappe.db.exists("Has Role", {"parent": "marketing.lead@example.com", "parenttype": "User", "role": "Marketing Full Access"}), "Marketing lead has Marketing Full Access") and ok
print("INFO accountant 2 has Marketing User:", bool(frappe.db.exists("Has Role", {"parent": "accountant2@example.com", "parenttype": "User", "role": "Marketing User"})), "(should be False)")
ok = line(frappe.db.exists("Custom DocPerm", {"parent": "Contract", "role": "Marketing User"}), "Marketing User access to Contract") and ok
for cf in ["Contact-company", "Contract-company"]:
    ok = line(frappe.db.exists("Custom Field", cf), f"field {cf} (Our Company)") and ok
for s in ["Marketing - Contacts They Can See", "Marketing - Contracts They Can See"]:
    if frappe.db.exists("Server Script", s):
        code = frappe.db.get_value("Server Script", s, "script") or ""
        dis = frappe.db.get_value("Server Script", s, "disabled")
        ok = line(not dis and "Marketing Full Access" in code, f"restriction '{s}' (enabled={not dis}, skips Full Access={'Marketing Full Access' in code})") and ok
    else:
        ok = line(False, f"restriction '{s}'") and ok
if frappe.get_meta("Contract").get_field("company"):
    for c in frappe.get_all("Contract", {"party_type": "Customer"}, ["name", "company"]):
        ok = line(c.company == "Example Real Estate Co.", f"customer contract {c.name}: Our Company = {c.company}") and ok
for u in ["marketing.user1@example.com", "marketing.lead@example.com"]:
    print(f"INFO {u} can see {len(frappe.get_list('Contact', user=u, pluck='name', limit_page_length=0))} contacts, "
          f"{len(frappe.get_list('Contract', user=u, pluck='name', limit_page_length=0))} contracts")
print("\nRESULT: step 10b is FULLY applied." if ok else "\nRESULT: something is MISSING - send me this output.")
