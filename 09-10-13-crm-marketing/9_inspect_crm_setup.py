# STEP 9 - INSPECT CRM SETUP (READ-ONLY)
# Paste into Desk > System Console, language Python. Leave "Commit" UNTICKED.
# It changes nothing. Copy the whole output and send it back.

def safe(fn, default=None):
    try:
        return fn()
    except Exception as e:
        return "ERR: %s" % e

print("=== 1. INSTALLED APPS ===")
apps = safe(lambda: frappe.get_all("Installed Application", pluck="app_name")) or []
print(apps)
print("Frappe CRM app installed:", "crm" in apps)

print("\n=== 2. DOCTYPES AND RECORD COUNTS ===")
for dt in ["Lead", "Opportunity", "Opportunity Type", "Customer", "Contact", "Address",
           "Contract", "Contract Template", "Territory", "Prospect",
           "CRM Lead", "CRM Deal", "CRM Organization"]:
    exists = frappe.db.exists("DocType", dt)
    print("%-20s exists=%-5s count=%s" % (dt, bool(exists), safe(lambda: frappe.db.count(dt)) if exists else "-"))

print("\n=== 3. CUSTOMER TYPE OPTIONS ===")
f = frappe.get_meta("Customer").get_field("customer_type")
print(repr(f.options) if f else "no customer_type field")
print("Customers per type:", safe(lambda: frappe.db.sql("select customer_type, count(*) from tabCustomer group by customer_type")))

print("\n=== 4. OPPORTUNITY TYPE ===")
print("Opportunity Type records:", safe(lambda: frappe.get_all("Opportunity Type", pluck="name")))
m = frappe.get_meta("Opportunity")
for fn in ["opportunity_type", "status", "territory", "city", "state", "country", "transaction_date", "opportunity_from", "party_name", "source", "sales_stage"]:
    ff = m.get_field(fn)
    if ff:
        print("  %-18s label=%-22s type=%-10s in_list=%s in_std_filter=%s hidden=%s options=%r" % (
            fn, ff.label, ff.fieldtype, ff.in_list_view, ff.in_standard_filter, ff.hidden, (ff.options or "")[:120]))
    else:
        print("  %-18s (not on Opportunity)" % fn)

def dump_fields(dt):
    print("\n=== FIELDS OF %s ===" % dt)
    for ff in frappe.get_meta(dt).fields:
        if ff.fieldtype in ("Column Break",):
            continue
        print("  %-28s %-14s label=%-30s reqd=%s hidden=%s custom=%s" % (
            ff.fieldname, ff.fieldtype, (ff.label or "")[:30], ff.reqd, ff.hidden,
            1 if ff.get("is_custom_field") else 0))

print("\n=== 5. FIELD LISTS ===")
for dt in ["Contract", "Contact", "Customer"]:
    dump_fields(dt)

print("\n=== 6. EXISTING CUSTOMIZATIONS (custom fields / property setters) ===")
for dt in ["Contract", "Contact", "Customer", "Opportunity", "Lead"]:
    cf = frappe.get_all("Custom Field", filters={"dt": dt}, fields=["fieldname", "label", "fieldtype"])
    ps = frappe.get_all("Property Setter", filters={"doc_type": dt}, fields=["field_name", "property", "value"])
    print("%s: %d custom fields, %d property setters" % (dt, len(cf), len(ps)))
    for c in cf:
        print("   CF %s | %s | %s" % (c.fieldname, c.label, c.fieldtype))
    for s in ps:
        print("   PS %s %s = %s" % (s.field_name, s.property, (s.value or "")[:60]))

print("\n=== 7. REPORTS ON CRM DOCTYPES ===")
for r in frappe.get_all("Report", filters={"ref_doctype": ["in", ["Lead", "Opportunity", "Customer", "Contact", "Contract", "Prospect"]]},
                        fields=["name", "ref_doctype", "report_type", "is_standard", "disabled", "module"], order_by="ref_doctype"):
    print("  %-40s %-12s %-14s standard=%s disabled=%s" % (r.name, r.ref_doctype, r.report_type, r.is_standard, r.disabled))

print("\n=== 8. PRINT FORMATS ON CRM DOCTYPES ===")
for pf in frappe.get_all("Print Format", filters={"doc_type": ["in", ["Lead", "Opportunity", "Customer", "Contact", "Contract", "Quotation"]]},
                         fields=["name", "doc_type", "standard", "disabled", "print_format_type", "custom_format"]):
    print("  %-35s %-12s standard=%s disabled=%s type=%s" % (pf.name, pf.doc_type, pf.standard, pf.disabled, pf.print_format_type))

print("\n=== 9. PRINT / LANGUAGE SETTINGS ===")
ps = frappe.get_doc("Print Settings")
print("pdf_generator=%s | pdf_page_size=%s | print_style=%s | font=%s" % (ps.get("pdf_generator"), ps.get("pdf_page_size"), ps.get("print_style"), ps.get("font")))
print("System language:", frappe.db.get_single_value("System Settings", "language"))
print("Letter Heads:", frappe.get_all("Letter Head", fields=["name", "is_default", "disabled"]))

print("\n=== 10. ROLES THAT MARKETING USERS MIGHT HAVE ===")
print("Roles (Sales/Marketing/CRM):", frappe.get_all("Role", filters=[["name", "like", "%Sales%"]], pluck="name") + frappe.get_all("Role", filters=[["name", "like", "%Market%"]], pluck="name") + frappe.get_all("Role", filters=[["name", "like", "%CRM%"]], pluck="name"))

print("\nDONE - nothing was changed.")
