# UNDO STEP 10 - shows the hidden Contract fields again on customer contracts.
# Uses the newest "permission_undo_step10_....json" file (File list, private).
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
UNDO_FILE = ""      # leave empty for the newest one, or paste a File name like permission_undo_step10_20261212_101500.json

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not UNDO_FILE:
    names = [n for n in frappe.get_all("File", [["file_name", "like", "permission_undo_step10_%.json"]],
                                       pluck="file_name", order_by="creation desc") if n.startswith("permission_undo_step10_")][:1]
    if not names:
        frappe.throw("No undo file found for step 10")
    UNDO_FILE = names[0]
undo = json.loads(frappe.get_doc("File", {"file_name": UNDO_FILE}).get_content())
DT = undo["doctype"]
print(f"Undo step 10 from {UNDO_FILE}")
for p in undo["property_setters"]:
    ps_name = frappe.db.get_value("Property Setter", {"doc_type": DT, "field_name": p["field_name"], "property": "depends_on"})
    if p["existed"]:
        print(f"SET  {p['field_name']} show-rule back to '{p['old_value']}'")
        if not DRY_RUN and ps_name:
            ps = frappe.get_doc("Property Setter", ps_name)
            ps.value = p["old_value"]
            ps.save(ignore_permissions=True)
    elif ps_name:
        print(f"DEL  {p['field_name']} show-rule added by step 10 (standard rule comes back)")
        if not DRY_RUN:
            frappe.delete_doc("Property Setter", ps_name, ignore_permissions=True)
if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    print("DONE. Refresh the browser (Ctrl+Shift+R).")
