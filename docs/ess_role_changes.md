# "Employee Self Service" role — changes to copy to live

Tested on the local test site (Frappe v15.102.1 / ERPNext v15.101.0 / HRMS v15.58.3) with a user
whose only role is Employee Self Service. "Own records only" comes from each employee's
User Permission on Employee, which HRMS creates when a user is linked to an Employee.

In Role Permissions Manager, set the role to exactly this (level 0, "Only If Creator" off).
Everything not listed: delete the row.

## Self-service documents
| Doctype | Read | Write | Create | Print | Email | Delete / Submit / Cancel / Amend / Report / Import / Export / Share |
|---|---|---|---|---|---|---|
| Leave Application | ✓ | ✓ | ✓ | ✓ | ✓ | off |
| Compensatory Leave Request | ✓ | ✓ | ✓ | ✓ | ✓ | off |
| Attendance Request | ✓ | ✓ | ✓ | ✓ | ✓ | off |
| Shift Request | ✓ | ✓ | ✓ | ✓ | ✓ | off (was Submit/Cancel/Amend) |
| Expense Claim | ✓ | ✓ | ✓ | ✓ | ✓ | off |
| Employee Advance | ✓ | ✓ | ✓ | ✓ | ✓ | off |
| Travel Request | ✓ | ✓ | ✓ | ✓ | ✓ | off |
| Employee Grievance | ✓ | ✓ | ✓ | ✓ | ✓ | off |
| Salary Slip | ✓ |  |  | ✓ |  | off |
| Attendance | ✓ |  |  | ✓ |  | off (was Select only) |
| Employee Checkin | ✓ |  | ✓ | ✓ |  | off (Create needed for Check In in /hrms) |
| Shift Assignment | ✓ |  |  | ✓ |  | off ("My shifts" in /hrms) |
| Employee | ✓ |  |  | ✓ |  | off (was Write) |

## Masters used on those forms
- Read + Print: Leave Type, Holiday List, Expense Claim Type, Company, Payroll Period (the /hrms Salary page needs Read, not just Select)
- Read + Write + Create: File (attachments)
- Select only: Shift Type, Purpose of Travel, Grievance Type, Identification Document Type, Currency,
  Department, Designation, Branch, Cost Center, Project, Mode of Payment, Employment Type,
  Employee Grade, Gender, Salutation, Country, DocType (grievance form), **Account** (keep it: Expense Claim
  and Employee Advance auto-fill the payable/advance account and show a permission error without it;
  Select does not let them open an account, but they can list account names through the API)

## Removed entirely
Activity Type, Additional Salary, Contact, Customer, Delivery Trip, Employee Benefit Application,
Employee Health Insurance, Employee Referral, Employee Tax Exemption Category / Declaration /
Proof Submission / Sub Category, Finance Book, Job Applicant, Journal Entry, Leave Allocation,
Letter Head, Payment Terms Template, Payroll Entry, Role, Salary Component,
Salary Structure, Salary Withholding, Sales Invoice, Supplier, Task, Terms and Conditions,
Timesheet, Training Event, Training Feedback, Training Program, User, Vehicle Log, Warehouse.
Export was removed from every row. Re-add Timesheet, Training Feedback or Employee Referral if your
staff actually use them.

## Sidebar: show only the Employee Dashboard
1. Module Def "Self Service" (custom) holds the Employee Dashboard workspace and a small
   "Employee Notice" doctype (HR posts notices; employees read). Frappe only shows a module
   to users who can read at least one doctype in it.
2. Module Profile "Self Service Only" blocks every other module.
3. Users whose only roles are Employee / Employee Self Service get that module profile and
   Employee Dashboard as default workspace. HR staff are not touched.
Blocking modules only hides the sidebar; it does not change document access.

## Scripts (dry run by default; paste into `bench --site <site> console` on live)
1. `scripts/tighten_ess_role.py` — the role changes above; saves an undo file, set RESTORE_FILE to roll back
2. `scripts/self_service_module_profile.py` — module, notice doctype, module profile, user assignment
3. `scripts/create_employee_dashboard.py` — the workspace
Take `bench --site <site> backup` before running them on live.
