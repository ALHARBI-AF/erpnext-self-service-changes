# STEP 8a - Show the approval step (Pending HR Review, Pending CEO Approval, ...) as the coloured badge on Employee Advance,
# instead of the document status (Draft / Unpaid). Only changes one setting on the "Employee Advance Approval" workflow.
# Paste into: Desk > System Console (type Python). Tick "Commit". To undo: set SHOW = False and run again.
SHOW = True
frappe.db.set_value("Workflow", "Employee Advance Approval", "override_status", 0 if SHOW else 1)
print("Badge now shows the " + ("workflow step" if SHOW else "document status") + ". Refresh the browser (Ctrl+Shift+R).")
