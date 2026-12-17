# STEP 5b - Keep the default Company from step 5 after people log out.
# Why: ERPNext has a list "Session Default Settings" (Company is in it by default). When a user logs out, ERPNext deletes
# their value for everything on that list, so the company set by step 5 is lost after the first logout and
# رصيد الاجازات (Employee Leave Balance) fails again for them.
# This takes Company off that list. Side effect: "Company" no longer shows in the user menu > Session Defaults.
# AFTER this, run step 5 again: it gives the default back to everyone who lost it.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: set UNDO = True (puts Company back on the list).
DRY_RUN = True
UNDO = False

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
d = frappe.get_doc("Session Default Settings")
now = [r.ref_doctype for r in d.session_defaults]
print("Cleared at logout today:", ", ".join(now) or "nothing")
if UNDO and "Company" not in now:
    print("ADD  Company back to the list")
    d.append("session_defaults", {"ref_doctype": "Company"})
elif not UNDO and "Company" in now:
    print("DEL  Company from the list, so logging out no longer clears it")
    d.set("session_defaults", [r for r in d.session_defaults if r.ref_doctype != "Company"])
else:
    print("Nothing to change.")
emps = frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"], "company": ["is", "set"]}, pluck="user_id")
have = frappe.get_all("DefaultValue", {"parent": ["in", emps or ["-"]], "defkey": ["in", ["company", "Company"]]}, pluck="parent")
print(f"Employee logins: {len(emps)}, with a default company right now: {len(set(have))}. Run step 5 again for the rest.")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    d.save(ignore_permissions=True)
    print("DONE. Now run step 5 again.")
