# STEP 10 - Contract form: hide fields Marketing doesn't use, ONLY on customer contracts.
# When "Party Type" = Customer (Marketing's leasing contracts) these are hidden:
#   - Party User
#   - Signee Details section  (Signee, Signed On, IP Address)
#   - Fulfilment Details section (Requires Fulfilment, Fulfilment Deadline, Fulfilment Terms)
#   - References section (Document Type, Document Name)
# Supplier and Employee contracts (Buying, HR) still show every field. No field or data is deleted.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: run 10_undo_contract_form.py
DRY_RUN = True

DT = "Contract"
HIDE_FOR_CUSTOMER = ["party_user", "sb_signee", "sb_fulfilment", "sb_references"]
RULE = "doc.party_type != 'Customer'"

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

meta = frappe.get_meta(DT)
undo = {"step": 10, "doctype": DT, "property_setters": []}
problems = 0
for fn in HIDE_FOR_CUSTOMER:
    df = meta.get_field(fn)
    if not df:
        print(f"STOP field {fn} not found on {DT}")
        problems += 1
        continue
    old = (df.depends_on or "").strip()
    if RULE in old:
        print(f"KEEP {fn} ({df.label}) already hidden on customer contracts")
        continue
    if not old:
        new = "eval:" + RULE
    elif old.startswith("eval:"):
        new = "eval:" + RULE + " && (" + old[5:] + ")"
    else:
        new = "eval:" + RULE + " && doc." + old
    print(f"HIDE {fn} ({df.label}) on customer contracts.  show-rule: '{old}' -> '{new}'")
    ps_name = frappe.db.get_value("Property Setter", {"doc_type": DT, "field_name": fn, "property": "depends_on"})
    undo["property_setters"].append({"field_name": fn, "existed": ps_name or "", "old_value": old if ps_name else ""})
    if not DRY_RUN:
        if ps_name:
            ps = frappe.get_doc("Property Setter", ps_name)
            ps.value = new
            ps.save(ignore_permissions=True)
        else:
            frappe.get_doc({"doctype": "Property Setter", "doctype_or_field": "DocField", "doc_type": DT,
                            "field_name": fn, "property": "depends_on", "property_type": "Code",
                            "value": new}).insert(ignore_permissions=True)

if problems and not DRY_RUN:
    frappe.throw(f"{problems} problem(s) marked STOP. Nothing was changed.")
if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
elif undo["property_setters"]:
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step10_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("Refresh the browser (Ctrl+Shift+R), then open a customer contract and a supplier contract to compare.")
else:
    print("NOTHING TO DO.")
