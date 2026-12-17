# STEP 3 of 4 - "Employee Dashboard": ADD the self-service sections to the existing workspace.
# Everything already on the page (links, shortcuts, labels, blocks) is kept exactly as it is.
# Only missing items are added; a doctype or report already linked anywhere on the page is not added again.
# Paste into: Desk > System Console (type Python). Run as Administrator.
# PREVIEW: DRY_RUN = True and "Commit" UNTICKED.   REAL RUN: DRY_RUN = False and "Commit" TICKED.
DRY_RUN = True

# Safety: a real run must have "Commit" ticked (otherwise parts could be half-saved).
if not DRY_RUN and frappe.form_dict.get("doc") and not json.loads(frappe.form_dict.get("doc")).get("commit"):
    frappe.throw("DRY_RUN is False but Commit is not ticked. Tick Commit and run again.")
NAME = "Employee Dashboard"
LB_REPORT = "Employee Leave Balance"     # leave balance
LB_LABEL = "رصيد الاجازات"
# Section -> items. ("Report", name, label) for reports, plain names for doctypes.
SECTIONS = {
    "Leave & Attendance": [("Report", LB_REPORT, LB_LABEL), "Leave Application", "Compensatory Leave Request",
                           "Attendance Request", "Attendance", "Holiday List"],
    "Shifts & Check-in": ["Shift Request", "Employee Checkin"],
    "Expenses & Travel": ["Expense Claim", "Employee Advance", "Travel Request"],
    "My Pay": ["Salary Slip"],
    "My Profile & Requests": ["Employee", "Employee Grievance"],
}
QUICK = ["Leave Application", "Attendance Request", "Expense Claim", "Employee Advance", "Shift Request"]
ROLES = ["Employee", "Employee Self Service"]
LINK_FIELDS = ["type", "label", "link_type", "link_to", "is_query_report", "link_count", "onboard", "only_for",
               "dependencies", "hidden", "icon", "description", "report_ref_doctype"]
SC_FIELDS = ["type", "link_to", "url", "doc_view", "kanban_board", "label", "icon", "restrict_to_domain",
             "report_ref_doctype", "stats_filter", "color", "format"]

def item_key(it):
    return ("Report", it[1]) if isinstance(it, tuple) else ("DocType", it)

def installed(it):
    k = item_key(it)
    return frappe.db.exists(k[0], k[1])

exists = frappe.db.exists("Workspace", NAME)
if exists:
    ws = frappe.get_doc("Workspace", NAME)
    links = [{k: l.get(k) for k in LINK_FIELDS} for l in ws.links]
    shortcuts = [{k: s.get(k) for k in SC_FIELDS} for s in ws.shortcuts]
    content = json.loads(ws.content or "[]")
    ws_roles = [r.role for r in ws.roles]
    print(f"KEEP workspace {NAME}: {len([l for l in links if l['type'] == 'Card Break'])} cards, "
          f"{len([l for l in links if l['type'] == 'Link'])} links, {len(shortcuts)} shortcuts (all kept as they are)")
else:
    links = []
    shortcuts = []
    ws_roles = []
    content = [{"id": "hq", "type": "header", "data": {"text": '<span class="h4"><b>Quick Actions</b></span>', "col": 12}},
               {"id": "hs", "type": "header", "data": {"text": '<span class="h4"><b>My HR</b></span>', "col": 12}}]
    print(f"ADD  workspace {NAME} (did not exist)")

# what the page already points to (links and shortcuts)
have = set()
for l in links:
    if l["type"] == "Link":
        have.add((l["link_type"], l["link_to"]))
for s in shortcuts:
    have.add((s["type"], s["link_to"]))
for l in links:
    if l["type"] == "Link" and (l["link_type"], l["link_to"]) in [("Report", LB_REPORT)]:
        print(f"KEEP {l['label']} -> report {l['link_to']}")
for l in links:
    if l["type"] == "Link" and l["link_type"] == "Report" and l["link_to"] != LB_REPORT:
        print(f"NOTE {l['label']} -> report {l['link_to']} (kept; this script only opens {LB_REPORT} to employees)")

def card_ranges():
    # [(label, start index of Card Break, index after its last link)]
    out = []
    for i, l in enumerate(links):
        if l["type"] == "Card Break":
            out.append([l["label"], i, i + 1])
        elif out:
            out[-1][2] = i + 1
    return out

new_blocks = []
n_added = 0
for section, items in SECTIONS.items():
    todo = [it for it in items if installed(it) and item_key(it) not in have]
    if not todo:
        continue
    # put missing items into the existing card that already holds one of this section's items
    target = None
    for label, start, end in card_ranges():
        keys = {(l["link_type"], l["link_to"]) for l in links[start + 1:end]}
        if keys & {item_key(it) for it in items}:
            target = (label, start, end)
            break
    if not target:
        for label, start, end in card_ranges():
            if label == section:
                target = (label, start, end)
                break
    rows = []
    for it in todo:
        k = item_key(it)
        t = k[0]
        n = k[1]
        rows.append({"type": "Link", "link_type": t, "link_to": n, "label": it[2] if isinstance(it, tuple) else n,
                     "is_query_report": 1 if t == "Report" else 0, "onboard": 0, "link_count": 0})
        have.add((t, n))
        n_added += 1
    if target:
        label = target[0]
        start = target[1]
        end = target[2]
        for r in rows:
            print(f"ADD  {r['label']:30} into existing card \"{label}\"")
        links[end:end] = rows
        links[start]["link_count"] = (links[start].get("link_count") or 0) + len(rows)
    else:
        print(f"ADD  card \"{section}\": " + ", ".join(r["label"] for r in rows))
        links.append({"type": "Card Break", "label": section, "link_count": len(rows), "link_type": "DocType"})
        links.extend(rows)
        new_blocks.append({"id": "nc" + str(len(new_blocks)), "type": "card", "data": {"card_name": section, "col": 4}})

new_sc = []
for d in QUICK:
    if frappe.db.exists("DocType", d) and not [s for s in shortcuts if s["type"] == "DocType" and s["link_to"] == d]:
        print(f"ADD  quick action {d}")
        shortcuts.append({"type": "DocType", "link_to": d, "label": d, "doc_view": "List", "color": "Blue"})
        new_sc.append({"id": "ns" + str(len(new_sc)), "type": "shortcut", "data": {"shortcut_name": d, "col": 3}})
if not new_sc and not n_added:
    print("Nothing to add: every item is already on the page.")

# new shortcut blocks go right after the last existing shortcut block (or after the first header)
pos = 0
for i, b in enumerate(content):
    if b.get("type") == "shortcut" or (pos == 0 and b.get("type") == "header"):
        pos = i + 1
content[pos:pos] = new_sc
content.extend(new_blocks)

add_roles = [r for r in ROLES if ws_roles and r not in ws_roles]
for r in add_roles:
    print(f"ADD  role {r} can see the workspace")
lb_roles = frappe.get_all("Has Role", {"parent": LB_REPORT, "parenttype": "Report"}, pluck="role") if frappe.db.exists("Report", LB_REPORT) else []
lb_add = [r for r in ROLES if frappe.db.exists("Report", LB_REPORT) and r not in lb_roles]
for r in lb_add:
    print(f"ADD  role {r} on report {LB_REPORT} (each employee sees only own balance)")

if DRY_RUN:
    print("PREVIEW ONLY. To apply: set DRY_RUN = False, tick Commit, run again.")
else:
    undo = {"step": 3, "old_workspace": None, "report_roles_added": []}
    for r in lb_add:
        hr = frappe.get_doc({"doctype": "Has Role", "parent": LB_REPORT, "parenttype": "Report", "parentfield": "roles",
                             "role": r, "idx": len(lb_roles) + 1})
        hr.set_new_name()
        hr.owner = hr.modified_by = frappe.session.user
        hr.creation = hr.modified = frappe.utils.now()
        hr.db_insert()
        lb_roles.append(r)
        undo["report_roles_added"].append(hr.name)
    if exists:
        undo["old_workspace"] = ws.as_dict()
        ws.content = json.dumps(content, ensure_ascii=False)
        ws.set("links", links)
        ws.set("shortcuts", shortcuts)
        for r in add_roles:
            ws.append("roles", {"role": r})
        ws.save(ignore_permissions=True)
    else:
        module = "Self Service" if frappe.db.exists("Module Def", "Self Service") else "HR"
        frappe.get_doc({"doctype": "Workspace", "name": NAME, "label": NAME, "title": NAME, "module": module,
                        "public": 1, "icon": "users", "sequence_id": 0.5, "content": json.dumps(content, ensure_ascii=False),
                        "roles": [{"role": r} for r in ROLES], "shortcuts": shortcuts, "links": links}).insert(ignore_permissions=True)
    f = frappe.get_doc({"doctype": "File", "file_name": f"permission_undo_step3_{frappe.utils.now()[:19].replace('-', '').replace(':', '').replace(' ', '_')}.json",
                        "is_private": 1, "content": json.dumps(undo, default=str)}).insert(ignore_permissions=True)
    print(f"DONE. Undo data saved as File: {f.file_name}")
    print("If Commit was not ticked, nothing was saved.")
