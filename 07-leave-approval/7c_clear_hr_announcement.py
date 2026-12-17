# STEP 7c - Clear the "HR Announcement" text on Leave Application.
# Empties the field's default text (so new leaves start empty) and the text saved on existing leaves.
# The field itself stays. An empty read-only box is not shown on the form.
# The old texts are saved first in a private File permission_undo_step7c_<time>.json.
# UNDO: set RESTORE = True and run again (uses the newest step 7c undo file).
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
RESTORE = False      # True = put the old texts back
DT = "Leave Application"
FIELD = "hr_announcement"

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
cf_name = frappe.db.get_value("Custom Field", {"dt": DT, "fieldname": FIELD})
if not cf_name:
    frappe.throw(f"Custom field {FIELD} not found on {DT}")
ps = frappe.get_all("Property Setter", {"doc_type": DT, "field_name": FIELD, "property": "default"}, ["name", "value"])

if not RESTORE:
    undo = {"step": "7c", "custom_field_default": frappe.db.get_value("Custom Field", cf_name, "default"),
            "property_setter_default": ps[0] if ps else None, "docs": {}}
    print(f"CLEAR default text: {(undo['custom_field_default'] or '(empty)')[:80]}")
    if ps:
        print(f"CLEAR default set by Property Setter {ps[0].name}: {(ps[0].value or '')[:80]}")
    for r in frappe.get_all(DT, {FIELD: ["is", "set"]}, ["name", FIELD], limit_page_length=0):
        undo["docs"][r.name] = r.get(FIELD)
    print(f"CLEAR text on {len(undo['docs'])} existing leave application(s)")
    if not DRY_RUN:
        frappe.db.set_value("Custom Field", cf_name, "default", None)
        if ps:
            frappe.db.set_value("Property Setter", ps[0].name, "value", "")
        for name in undo["docs"]:
            frappe.db.set_value(DT, name, FIELD, None, update_modified=False)
        frappe.get_doc("Custom Field", cf_name).save(ignore_permissions=True)   # refreshes the form layout cache
        f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step7c_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                            "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
        print(f"DONE. Undo data saved as File: {f.file_name}. Refresh the browser (Ctrl+Shift+R).")
else:
    names = frappe.get_all("File", [["file_name", "like", "permission_undo_step7c_%.json"], ["file_name", "not like", "%.done.json"]],
                           pluck="file_name", order_by="creation desc", limit=1)
    if not names:
        frappe.throw("No undo file found for step 7c")
    fdoc = frappe.get_doc("File", {"file_name": names[0]})
    undo = json.loads(fdoc.get_content())
    print(f"Restore from {names[0]}: default text and {len(undo['docs'])} leave application(s)")
    if not DRY_RUN:
        frappe.db.set_value("Custom Field", cf_name, "default", undo["custom_field_default"])
        if undo["property_setter_default"] and frappe.db.exists("Property Setter", undo["property_setter_default"]["name"]):
            frappe.db.set_value("Property Setter", undo["property_setter_default"]["name"], "value", undo["property_setter_default"]["value"])
        for name, val in undo["docs"].items():
            if frappe.db.exists(DT, name):
                frappe.db.set_value(DT, name, FIELD, val, update_modified=False)
        frappe.get_doc("Custom Field", cf_name).save(ignore_permissions=True)
        fdoc.file_name = names[0].replace(".json", ".done.json")
        fdoc.save(ignore_permissions=True)
        print("RESTORED. Refresh the browser (Ctrl+Shift+R).")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
