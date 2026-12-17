# STEP 5 - Give every employee login a default Company (their own Employee.company).
# Fixes "get_leave_period() missing 1 required positional argument: 'company'" when an employee opens
# رصيد الاجازات (Employee Leave Balance): the report fills Company and the dates from this default.
# It is only a default (pre-filled value). It does NOT limit which companies anyone can see.
# Users who already have a default Company are left alone.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

undo = {"step": 5, "defaults_added": {}}
added = 0
kept = 0
for e in frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"], "company": ["is", "set"]},
                        ["name", "user_id", "company"], order_by="user_id"):
    if not frappe.db.exists("User", e.user_id):
        continue
    has_default = frappe.db.exists("DefaultValue", {"parent": e.user_id, "defkey": ["in", ["company", "Company"]]}) \
        or frappe.db.exists("User Permission", {"user": e.user_id, "allow": "Company", "is_default": 1})
    if has_default:
        kept += 1
        continue
    added += 1
    print(f"SET  {e.user_id:42} default company -> {e.company}")
    if not DRY_RUN:
        d = frappe.get_doc({"doctype": "DefaultValue", "parent": e.user_id, "parenttype": "__default",
                            "parentfield": "system_defaults", "defkey": "company", "defvalue": e.company})
        d.set_new_name()
        d.db_insert()
        undo["defaults_added"][e.user_id] = d.name
        frappe.get_doc("User", e.user_id).save(ignore_permissions=True)   # refreshes the user's cached defaults

# The report also needs a Leave Period covering today for the company, to fill From/To dates.
for c in sorted(set(frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, pluck="company"))):
    if not c:
        continue
    t = frappe.utils.today()
    if not frappe.db.exists("Leave Period", {"company": c, "is_active": 1, "from_date": ["<=", t], "to_date": [">=", t]}):
        print(f"WARN company {c}: no active Leave Period covering today. Create one (HR > Leave Period) or the report dates stay empty.")

print(f"Users to set: {added}, already had a default company: {kept}")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step5_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Employees who are logged in: refresh the page (or log out and in) to pick up the default.")
