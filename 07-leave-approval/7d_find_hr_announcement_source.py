# STEP 7d (read only) - Where does the "HR Announcement" text come from? Changes NOTHING.
# Paste into: Desk > System Console (type Python). Commit UNTICKED. Click Execute, copy ALL the output back.
DT = "Leave Application"
F = "hr_announcement"
cf = frappe.get_all("Custom Field", {"dt": DT, "fieldname": F}, ["name", "label", "fieldtype", "options", "default", "fetch_from",
                    "fetch_if_empty", "read_only", "hidden", "depends_on", "insert_after", "description"])
print("== Custom field ==")
for c in cf:
    for k, v in c.items():
        print(f"  {k}: {v}")
print("== Property Setters on the field ==")
for p in frappe.get_all("Property Setter", {"doc_type": DT, "field_name": F}, ["property", "value"]):
    print(f"  {p.property} = {(p.value or '')[:200]}")
print("== Client / Server scripts and Notifications that mention it ==")
for dt, code_field, extra in [("Client Script", "script", ["dt", "enabled"]), ("Server Script", "script", ["reference_doctype", "disabled", "script_type"])]:
    for s in frappe.get_all(dt, filters=[[code_field, "like", "%" + F + "%"]], fields=["name"] + extra):
        print(f"  {dt} '{s.name}' {s}")
for n in frappe.get_all("Notification", filters=[["message", "like", "%" + F + "%"]], fields=["name", "document_type", "enabled"]):
    print(f"  Notification '{n.name}' {n}")
print("== Other doctypes with a field named hr_announcement ==")
for c in frappe.get_all("Custom Field", {"fieldname": F, "dt": ["!=", DT]}, ["dt", "fieldtype", "label"]):
    val = frappe.db.get_single_value(c.dt, F) if frappe.get_meta(c.dt).issingle else "(not a single doctype)"
    print(f"  {c.dt} {c.fieldtype} '{c.label}' value: {str(val)[:200]}")
print("== Texts saved on leave applications ==")
texts = {}
for r in frappe.get_all(DT, {F: ["is", "set"]}, ["name", F, "creation"], order_by="creation", limit_page_length=0):
    t = r.get(F)
    if t not in texts:
        texts[t] = [0, r.name, str(r.creation)[:10]]
    texts[t][0] = texts[t][0] + 1
for t, v in texts.items():
    print(f"  {v[0]} leave(s), first {v[1]} on {v[2]}: {t[:200]}")
print("\nDONE (nothing was changed)")
