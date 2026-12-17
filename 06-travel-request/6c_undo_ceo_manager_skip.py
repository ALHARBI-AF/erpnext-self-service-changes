# UNDO STEP 6c - puts the CEO back on the manager step for employees who report to the CEO.
# Requests already at "Pending HR Review" stay there and carry on normally.
# Paste into: Desk > System Console (type Python).
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL UNDO: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True
UNDO_FILE = ""      # leave empty for the newest one

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")

if not UNDO_FILE:
    names = frappe.get_all("File", [["file_name", "like", "permission_undo_step6c_%.json"], ["file_name", "not like", "%.done.json"]],
                           pluck="file_name", order_by="creation desc", limit=1)
    if not names:
        frappe.throw("No undo file found for step 6c")
    UNDO_FILE = names[0]
fdoc = frappe.get_doc("File", {"file_name": UNDO_FILE})
undo = json.loads(fdoc.get_content())
print(f"Undo step 6c from {UNDO_FILE}")

wf = frappe.get_doc("Workflow", undo["workflow"])
a = undo["added"]
keep = []
for t in wf.transitions:
    if t.state == a["state"] and t.action == a["action"] and t.next_state == a["next_state"]:
        print(f"DEL  {t.state} --{t.action}--> {t.next_state}")
        continue
    if t.state == "Draft" and t.action == "Send for Approval" and t.next_state == "Pending Manager Approval":
        print(f"SET  Draft --Send for Approval--> Pending Manager Approval: condition back to '{undo['old_condition'] or '(none)'}'")
        if not DRY_RUN:
            t.condition = undo["old_condition"]
    keep.append(t)
if DRY_RUN:
    print("PREVIEW ONLY. To undo: set DRY_RUN = False, tick Commit, run again.")
else:
    wf.set("transitions", keep)
    wf.save(ignore_permissions=True)
    fdoc.file_name = UNDO_FILE.replace(".json", ".done.json")
    fdoc.save(ignore_permissions=True)
    print(f"UNDONE. Undo file renamed to {fdoc.file_name} so it is not used twice.")
