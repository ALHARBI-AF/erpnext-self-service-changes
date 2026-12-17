# STEP 18 (read-only check) - What controls Expense Claim approvals right now? Changes NOTHING.
# Paste into: Desk > System Console (type Python). Leave "Commit" UNTICKED. Send the whole output.
DT = "Expense Claim"
print("=== Workflows on Expense Claim ===")
wfs = frappe.get_all("Workflow", {"document_type": DT}, ["name", "is_active", "workflow_state_field", "override_status", "modified"])
if not wfs:
    print("none")
for w in wfs:
    print(f"WORKFLOW '{w.name}'  active={w.is_active}  state field={w.workflow_state_field}  last changed={w.modified}")
    d = frappe.get_doc("Workflow", w.name)
    for s in d.states:
        print(f"   STATE {s.state:28} docstatus={s.doc_status} edit by={s.allow_edit} " + (f"sets {s.update_field}={s.update_value}" if s.update_field else ""))
    for t in d.transitions:
        print(f"   STEP  {t.state:28} --{t.action}--> {t.next_state:28} by {t.allowed}" + (f"  if {t.condition}" if t.condition else ""))
print("=== Server scripts / notifications on Expense Claim ===")
for s in frappe.get_all("Server Script", {"reference_doctype": DT}, ["name", "doctype_event", "disabled"]):
    print(f"SCRIPT '{s.name}' ({s.doctype_event}) disabled={s.disabled}")
for n in frappe.get_all("Notification", {"document_type": DT}, ["name", "event", "enabled"]):
    print(f"NOTIFICATION '{n.name}' ({n.event}) enabled={n.enabled}")
print("=== Expense Claims by state ===")
wsf = "workflow_state" if frappe.get_meta(DT).has_field("workflow_state") else "'(no workflow field)'"
for r in frappe.db.sql(f"select {wsf}, docstatus, approval_status, status, count(*) from `tabExpense Claim` group by 1,2,3,4"):
    print(f"   workflow_state={r[0]}  docstatus={r[1]}  approval={r[2]}  status={r[3]}  count={r[4]}")
print("=== Settings ===")
print("HR Settings > Expense Approver mandatory:", frappe.db.get_single_value("HR Settings", "expense_approver_mandatory_in_expense_claim"))
emps = frappe.get_all("Employee", {"status": "Active", "user_id": ["is", "set"]}, ["expense_approver", "reports_to"])
print(f"Active employees with a login: {len(emps)}, with an Expense Approver set: {len([e for e in emps if e.expense_approver])}")
cnt = {}
for e in emps:
    if e.expense_approver:
        cnt[e.expense_approver] = cnt.get(e.expense_approver, 0) + 1
for k in sorted(cnt, key=lambda x: -cnt[x]):
    print(f"   Expense Approver {k}: {cnt[k]} employee(s)")
print("Done. Nothing was changed.")
