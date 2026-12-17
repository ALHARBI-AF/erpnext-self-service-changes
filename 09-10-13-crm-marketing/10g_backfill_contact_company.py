# STEP 10g - Fill "Our Company" on existing customer / lead contacts (only where it is empty).
# For each contact it looks at what the contact is linked to and which of our companies that party deals with:
#   Customer : companies on its submitted Sales Invoices, Quotations, Sales Orders and Contracts
#   Lead / Opportunity / Prospect : the company on that record
# Exactly one company found -> that company.  Several found -> left empty (you decide).
# None found -> Example Real Estate Co. if UNKNOWN_TO_REAL_ESTATE = True, else left empty.
# Staff and supplier contacts are never touched.
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
# UNDO: set UNDO = True (empties "Our Company" again on exactly the contacts this step filled).
DRY_RUN = True
UNDO = False
UNKNOWN_TO_REAL_ESTATE = True
REAL_ESTATE = "Example Real Estate Co."

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
if not frappe.get_meta("Contact").get_field("company"):
    frappe.throw("Contact has no 'Our Company' field. Run step 10b first.")

if UNDO:
    names = [n for n in frappe.get_all("File", [["file_name", "like", "permission_undo_step10g_%.json"]],
                                       pluck="file_name", order_by="creation desc") if n.startswith("permission_undo_step10g_")][:1]
    if not names:
        frappe.throw("No undo file found for step 10g")
    filled = json.loads(frappe.get_doc("File", {"file_name": names[0]}).get_content())["filled"]
    n = 0
    for c, comp in filled.items():
        if frappe.db.get_value("Contact", c, "company") == comp:
            n += 1
            if not DRY_RUN:
                frappe.db.set_value("Contact", c, "company", None, update_modified=False)
    print(f"EMPTY 'Our Company' again on {n} contact(s) (from {names[0]})")
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again." if DRY_RUN else "UNDONE.")
else:
    cache = {}
    def companies_for(dt, name):
        key = dt + "|" + name
        if key in cache:
            return cache[key]
        found = set()
        if dt == "Customer":
            for d, f in [("Sales Invoice", "customer"), ("Sales Order", "customer"), ("Quotation", "party_name")]:
                for c in frappe.get_all(d, {f: name, "docstatus": 1}, pluck="company", distinct=True):
                    if c:
                        found.add(c)
            for c in frappe.get_all("Contract", {"party_type": "Customer", "party_name": name}, pluck="company"):
                if c:
                    found.add(c)
        elif dt in ("Lead", "Opportunity", "Prospect"):
            c = frappe.db.get_value(dt, name, "company")
            if c:
                found.add(c)
        cache[key] = found
        return found

    rows = frappe.db.sql("""select dl.parent, dl.link_doctype, dl.link_name from `tabDynamic Link` dl
        join tabContact c on c.name = dl.parent
        where dl.parenttype = 'Contact' and dl.link_doctype in ('Customer', 'Lead', 'Prospect', 'Opportunity')
          and ifnull(c.company, '') = ''""", as_dict=True)
    per_contact = {}
    for r in rows:
        cur = per_contact.get(r.parent) or set()
        per_contact[r.parent] = cur.union(companies_for(r.link_doctype, r.link_name))

    plan = {}
    several = []
    unknown = []
    for c, comps in per_contact.items():
        if len(comps) == 1:
            plan[c] = list(comps)[0]
        elif len(comps) > 1:
            several.append(c)
        else:
            unknown.append(c)
            if UNKNOWN_TO_REAL_ESTATE:
                plan[c] = REAL_ESTATE
    counts = {}
    for comp in plan.values():
        counts[comp] = counts.get(comp, 0) + 1
    print(f"Customer/lead contacts with 'Our Company' empty: {len(per_contact)}")
    for comp, n in counts.items():
        print(f"SET  {n} contact(s) -> {comp}")
    print(f"INFO {len(unknown)} of them had no sales record; " + ("they go to Real Estate (included above)." if UNKNOWN_TO_REAL_ESTATE else "left empty."))
    if several:
        print(f"KEEP {len(several)} contact(s) empty: their party deals with more than one of our companies: {', '.join(several[:20])}")
    if not DRY_RUN:
        for c, comp in plan.items():
            frappe.db.set_value("Contact", c, "company", comp, update_modified=False)
        f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step10g_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                            "is_private": 1, "content": json.dumps({"step": "10g", "filled": plan})}).insert(ignore_permissions=True)
        print(f"DONE. Undo data saved as File: {f.file_name}")
    else:
        print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
