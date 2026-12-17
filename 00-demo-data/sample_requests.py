# OPTIONAL - sample requests in different approval states, made by the demo users themselves.
# Needs command-line (bench) access, because System Console cannot act as another user.
# Run AFTER demo_data.py and all the steps. From the frappe-bench/sites folder:
#   ../env/bin/python path/to/sample_requests.py <site-name>
# Creates: a leave that went all the way to Approved, a leave waiting for the manager, a travel request,
# two purchase requests (one waiting for the office manager), and a petty cash advance.
import sys
import frappe
from frappe.model.workflow import apply_workflow

frappe.init(site=sys.argv[1], sites_path=".")
frappe.connect()
C = "Example Real Estate Co."


def emp(u):
    return frappe.db.get_value("Employee", {"user_id": u})


def step(dt, name, user, action):
    frappe.set_user(user)
    d = apply_workflow(frappe.get_doc(dt, name), action)
    print(dt, name, action, "by", user, "->", d.workflow_state)


def new(user, doc):
    frappe.set_user(user)
    return frappe.get_doc(doc).insert()


try:
    year = frappe.utils.today()[:4]
    la = new("employee1@example.com", {"doctype": "Leave Application", "employee": emp("employee1@example.com"), "leave_type": "Annual Leave",
             "from_date": year + "-12-27", "to_date": year + "-12-28", "company": C, "description": "Personal errand (demo)"})
    step("Leave Application", la.name, "employee1@example.com", "Send for Approval")
    step("Leave Application", la.name, "manager@example.com", "Approve")
    step("Leave Application", la.name, "hr.user2@example.com", "Approve")
    la2 = new("employee2@example.com", {"doctype": "Leave Application", "employee": emp("employee2@example.com"), "leave_type": "Annual Leave",
              "from_date": year + "-12-29", "to_date": year + "-12-30", "company": C, "description": "Family visit (demo)"})
    step("Leave Application", la2.name, "employee2@example.com", "Send for Approval")
    tr = new("employee3@example.com", {"doctype": "Travel Request", "employee": emp("employee3@example.com"), "travel_type": "Domestic",
             "purpose_of_travel": "Site Visit", "company": C, "description": "Visit the Riyadh office (demo)"})
    step("Travel Request", tr.name, "employee3@example.com", "Send for Approval")
    pr = new("employee1@example.com", {"doctype": "Purchase Request", "employee": emp("employee1@example.com"), "company": C, "priority": "Normal",
             "reason": "Supplies for the new team member (demo)",
             "items": [{"item_code": "SUP-001", "description": "A4 Paper (ream)", "qty": 5}, {"item_code": "SUP-006", "description": "Printer Toner", "qty": 1}]})
    step("Purchase Request", pr.name, "employee1@example.com", "Send for Approval")
    step("Purchase Request", pr.name, "manager@example.com", "Approve")
    pr2 = new("employee2@example.com", {"doctype": "Purchase Request", "employee": emp("employee2@example.com"), "company": C, "priority": "Low",
              "reason": "Notebooks for training (demo)", "items": [{"item_code": "SUP-005", "description": "Notebook", "qty": 3}]})
    step("Purchase Request", pr2.name, "employee2@example.com", "Send for Approval")
    ea = new("employee1@example.com", {"doctype": "Employee Advance", "employee": emp("employee1@example.com"), "company": C,
             "purpose": "Petty cash for office errands (demo)", "advance_amount": 500, "advance_type": "Petty Cash",
             "posting_date": frappe.utils.today(), "exchange_rate": 1, "currency": "SAR",
             "advance_account": frappe.db.get_value("Company", C, "default_employee_advance_account")})
    step("Employee Advance", ea.name, "employee1@example.com", "Send for Approval")
    frappe.db.commit()
    print("DONE.")
finally:
    frappe.destroy()
