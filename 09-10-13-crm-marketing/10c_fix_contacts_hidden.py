# STEP 10c - FIX: Marketing users see no contacts after step 10b.
# Cause: the new "Our Company" field links to Company. Users who have a Company User Permission, with
# "Apply Strict User Permissions" on, can no longer see records where that field is empty (most contacts).
# Fix: tell the two "Our Company" fields to ignore Company user permissions. It stays a normal filter.
# The first part only reads and prints, so you can see the cause before anything changes.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: set UNDO = True (puts the fields back as they were).
DRY_RUN = True
UNDO = False
CHECK_USER = "marketing.user1@example.com"   # marketing user 1

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

print("=== DIAGNOSIS (read-only) ===")
print("Apply Strict User Permissions:", frappe.db.get_single_value("System Settings", "apply_strict_user_permissions"))
for p in frappe.get_all("User Permission", {"user": CHECK_USER}, ["allow", "for_value", "apply_to_all_doctypes", "applicable_for"]):
    print(f"User Permission of {CHECK_USER}: {p.allow} = {p.for_value} (all doctypes={p.apply_to_all_doctypes}, only for={p.applicable_for or '-'})")
print("Contacts with 'Our Company' empty:", frappe.db.count("Contact", {"company": ["is", "not set"]}), "of", frappe.db.count("Contact"))
print(f"Contacts {CHECK_USER} can see now:", len(frappe.get_list("Contact", user=CHECK_USER, pluck="name", limit_page_length=0)))
print(f"Contracts {CHECK_USER} can see now:", len(frappe.get_list("Contract", user=CHECK_USER, pluck="name", limit_page_length=0)))

print("\n=== FIX ===")
want = 0 if UNDO else 1
for cf in ["Contact-company", "Contract-company"]:
    if not frappe.db.exists("Custom Field", cf):
        print(f"SKIP {cf} not found (step 10b not run?)")
        continue
    now = frappe.db.get_value("Custom Field", cf, "ignore_user_permissions")
    if now == want:
        print(f"KEEP {cf} ignore_user_permissions already {want}")
        continue
    print(f"SET  {cf} ignore_user_permissions {now} -> {want}")
    if not DRY_RUN:
        d = frappe.get_doc("Custom Field", cf)
        d.ignore_user_permissions = want
        d.save(ignore_permissions=True)

if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    print(f"Contacts {CHECK_USER} can see after the fix:", len(frappe.get_list("Contact", user=CHECK_USER, pluck="name", limit_page_length=0)))
    print("DONE. Marketing user 1: refresh the browser (Ctrl+Shift+R).")
