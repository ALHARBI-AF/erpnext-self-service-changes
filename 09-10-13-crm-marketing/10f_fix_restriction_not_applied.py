# STEP 10f - Marketing user 1 still sees ALL contacts/contracts on live after 10b. Find out why, then refresh the restriction.
# Part 1 only reads. Part 2 (real run) re-saves the 2 restriction scripts WITHOUT changing them:
# saving makes ERPNext reload its list of active restriction scripts (it can keep an old copy in its cache).
# Nothing else changes, so there is nothing to undo.
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
CHECK_USER = "marketing.user1@example.com"   # marketing user 1
SCRIPTS = ["Marketing - Contacts They Can See", "Marketing - Contracts They Can See"]
EXEMPT = ["System Manager", "Accounts Manager", "Marketing Full Access"]

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

print("=== 1. DIAGNOSIS (read-only) ===")
roles = frappe.get_all("Has Role", {"parent": CHECK_USER, "parenttype": "User"}, pluck="role")
print(f"{CHECK_USER} roles: {sorted(roles)}")
hit = [r for r in roles if r in EXEMPT]
print("Has Marketing User:", "Marketing User" in roles, "| exempt roles she has:", hit or "none")
for s in SCRIPTS:
    d = frappe.db.get_value("Server Script", s, ["script_type", "reference_doctype", "disabled"], as_dict=True)
    print(f"Script '{s}': {d}")
print("Contacts she can see now:", len(frappe.get_list("Contact", user=CHECK_USER, pluck="name", limit_page_length=0)), "of", frappe.db.count("Contact"))

print("\n=== 2. FIX ===")
if hit:
    print(f"STOP {CHECK_USER} has {', '.join(hit)}, so she is exempt on purpose. Tell me if that role is wrong; no re-save needed.")
else:
    for s in SCRIPTS:
        print(f"RESAVE '{s}' (no change, reloads the restriction)")
        if not DRY_RUN:
            frappe.get_doc("Server Script", s).save(ignore_permissions=True)
    if DRY_RUN:
        print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
    else:
        print("Contacts she can see after the fix:", len(frappe.get_list("Contact", user=CHECK_USER, pluck="name", limit_page_length=0)),
              "| contracts:", len(frappe.get_list("Contract", user=CHECK_USER, pluck="name", limit_page_length=0)))
        print("DONE. Marketing user 1: Ctrl+Shift+R.")
