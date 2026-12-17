# STEP 7b - Hide the "HR Announcement" box on the Leave Application form.
# Only hides the field (custom fields hr_announcement + its section). Nothing is deleted; the text is kept.
# To show it again: set HIDE = False and run again.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
HIDE = True          # True = hide the box.  False = show it again (undo).
DT = "Leave Application"
FIELDS = ["hr_announcement_section", "hr_announcement"]

if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
for f in FIELDS:
    name = frappe.db.get_value("Custom Field", {"dt": DT, "fieldname": f})
    if not name:
        print(f"SKIP custom field {f} not found on {DT}")
        continue
    cf = frappe.get_doc("Custom Field", name)
    if cf.hidden == (1 if HIDE else 0):
        print(f"KEEP {f} ({cf.label or 'section'}) already {'hidden' if HIDE else 'shown'}")
        continue
    print(f"{'HIDE' if HIDE else 'SHOW'} {f} ({cf.label or 'section'})")
    if not DRY_RUN:
        cf.hidden = 1 if HIDE else 0
        cf.save(ignore_permissions=True)
print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again." if DRY_RUN else "DONE. Refresh the browser (Ctrl+Shift+R).")
