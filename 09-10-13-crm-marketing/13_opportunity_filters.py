# STEP 13 - Opportunity: Opportunity Type, Territory (region) and City as filters and list columns.
# Adds filter boxes at the top of the Opportunity list and shows the columns. Nothing else changes.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: set UNDO = True and run again (preview, then real run).
DRY_RUN = True
UNDO = False
STEP = "13"
CHANGES = [
    ("Opportunity", "opportunity_type", "in_standard_filter", 1, "(filter by project / site)"),
    ("Opportunity", "territory", "in_standard_filter", 1, "(filter by region)"),
    ("Opportunity", "territory", "in_list_view", 1, "(region column)"),
    ("Opportunity", "city", "in_standard_filter", 1, "(filter by city)"),
    ("Opportunity", "city", "in_list_view", 1, "(city column)"),
]
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

if UNDO:
    names = [n for n in frappe.get_all("File", [["file_name", "like", "permission_undo_step" + STEP + "_%.json"]],
                                       pluck="file_name", order_by="creation desc") if n.startswith("permission_undo_step" + STEP + "_")][:1]
    if not names:
        frappe.throw("No undo file found for step " + STEP)
    undo = json.loads(frappe.get_doc("File", {"file_name": names[0]}).get_content())
    print(f"Undo step {STEP} from {names[0]}")
    for u in undo["changes"]:
        ps = frappe.db.get_value("Property Setter", {"doc_type": u["dt"], "field_name": u["field"], "property": u["prop"]})
        if u["existed"]:
            print(f"SET  {u['dt']}.{u['field']} {u['prop']} back to '{u['old']}'")
            if not DRY_RUN and ps:
                d = frappe.get_doc("Property Setter", ps)
                d.value = u["old"]
                d.save(ignore_permissions=True)
        elif ps:
            print(f"DEL  {u['dt']}.{u['field']} {u['prop']} (standard value comes back)")
            if not DRY_RUN:
                frappe.delete_doc("Property Setter", ps, ignore_permissions=True)
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again." if DRY_RUN else "UNDONE. Refresh the browser (Ctrl+Shift+R).")
else:
    undo = {"step": STEP, "changes": []}
    problems = 0
    for c in CHANGES:
        dt = c[0]
        field = c[1]
        prop = c[2]
        value = c[3]
        why = c[4]
        df = frappe.get_meta(dt).get_field(field)
        if not df:
            print(f"STOP field {field} not found on {dt}")
            problems += 1
            continue
        old = df.get(prop)
        if str(old or "") == str(value):
            print(f"KEEP {dt}.{field} ({df.label}) {prop} already '{value}'")
            continue
        print(f"SET  {dt}.{field} ({df.label}) {prop}: '{old or ''}' -> '{value}'   {why}")
        ps = frappe.db.get_value("Property Setter", {"doc_type": dt, "field_name": field, "property": prop})
        undo["changes"].append({"dt": dt, "field": field, "prop": prop, "existed": ps or "", "old": str(old or "") if ps else ""})
        if not DRY_RUN:
            if ps:
                d = frappe.get_doc("Property Setter", ps)
                d.value = str(value)
                d.save(ignore_permissions=True)
            else:
                ptype = "Check" if prop in ("in_list_view", "in_standard_filter", "reqd", "bold") else "Code"
                frappe.get_doc({"doctype": "Property Setter", "doctype_or_field": "DocField", "doc_type": dt, "field_name": field,
                                "property": prop, "property_type": ptype, "value": str(value)}).insert(ignore_permissions=True)
    if problems and not DRY_RUN:
        frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed.")
    if DRY_RUN:
        print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
    elif undo["changes"]:
        f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step{STEP}_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                            "is_private": 1, "content": json.dumps(undo)}).insert(ignore_permissions=True)
        print(f"DONE. Undo data saved as File: {f.file_name}")
        print("Refresh the browser (Ctrl+Shift+R).")
    else:
        print("NOTHING TO DO.")
