# READ ONLY. Changes nothing. Finds roles our earlier steps need, that are missing because the login has a Role Profile.
# Paste into: Desk > System Console (type Python). Leave "Commit" unticked and run.
EXPECT = {"ceo@example.com": ["CEO"], "board.chair@example.com": ["MD"], "office.manager@example.com": ["Office Manager"],
          "marketing.lead@example.com": ["Marketing User", "Marketing Full Access"], "marketing.user1@example.com": ["Marketing User"],
          "marketing.user2@example.com": ["Marketing User"], "marketing.user3@example.com": ["Marketing User"], "accountant1@example.com": ["Marketing User"]}
KEY_ROLES = ["CEO", "CFO", "MD", "Travel HR Reviewer", "Leave Approver", "Expense Approver", "Marketing User", "Marketing Full Access", "Office Manager"]

def roles_of(parent, kind):
    return frappe.get_all("Has Role", {"parent": parent, "parenttype": kind}, pluck="role")

need = {}
for u in EXPECT:
    need[u] = list(EXPECT[u])
for e in frappe.get_all("Employee", {"status": "Active", "leave_approver": ["is", "set"]}, ["leave_approver"], limit_page_length=0):
    if "Leave Approver" not in need.get(e.leave_approver, []):
        need.setdefault(e.leave_approver, []).append("Leave Approver")

bad = 0
for u in sorted(need):
    if not frappe.db.exists("User", u):
        print(f"SKIP {u}: no such login here")
        continue
    prof = frappe.db.get_value("User", u, "role_profile_name")
    have = roles_of(u, "User")
    for r in need[u]:
        if r not in have:
            bad += 1
            print(f"MISSING {u}: role '{r}'" + (f" (Role Profile '{prof}')" if prof else " (no Role Profile)"))
for u in frappe.get_all("User", {"role_profile_name": ["is", "set"], "enabled": 1}, ["name", "role_profile_name"], order_by="name", limit_page_length=0):
    keeps = roles_of(u.role_profile_name, "Role Profile")
    for r in roles_of(u.name, "User"):
        if r in KEY_ROLES and r not in keeps:
            bad += 1
            print(f"AT RISK {u.name}: has '{r}' now, but loses it the next time the User is saved (Role Profile '{u.role_profile_name}')")
for r in KEY_ROLES:
    who = frappe.get_all("Has Role", {"role": r, "parenttype": "User"}, pluck="parent")
    print(f"ROLE {r}: " + (", ".join(sorted([x for x in who if x != "Administrator"])) or "nobody"))
print(f"{bad} problem(s) found. Nothing was changed.")
