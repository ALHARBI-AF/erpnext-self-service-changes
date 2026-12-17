# Demo environment with sample data

A test ERPNext you can run on your own computer. All the changes in this repo are already applied
to fake people, so you can log in as an employee, a manager, HR, an office manager or an accountant
and see how each one works. Everything in it is invented: no real people, logins or companies.

**For local testing only.** The database and Administrator passwords are `admin`.

## What you need

- Docker Desktop (or Docker Engine with the compose plugin), about 4 GB of free memory.

## Option A: ready-made demo (about 10 minutes)

Starts ERPNext v15 + HRMS v15 and loads a database that already has the sample data and every step applied.

```bash
# 1. start ERPNext + HRMS (first start downloads about 1.5 GB and takes a few minutes)
docker compose -p erp-demo -f demo-env/compose.yml up -d
docker compose -p erp-demo -f demo-env/compose.yml logs -f create-site   # wait for "Current Site set to frontend", then Ctrl+C

# 2. load the demo database
docker compose -p erp-demo -f demo-env/compose.yml cp 00-demo-data/backup/demo-site-database.sql.gz backend:/tmp/demo.sql.gz
docker compose -p erp-demo -f demo-env/compose.yml exec backend bench --site frontend --force restore /tmp/demo.sql.gz --db-root-username root --db-root-password admin
docker compose -p erp-demo -f demo-env/compose.yml exec backend bench --site frontend migrate
docker compose -p erp-demo -f demo-env/compose.yml restart backend frontend
```

Open http://localhost:8080. If port 8080 is busy, start with `HTTP_PORT=8090 docker compose ...` and use that port.

## Option B: build it yourself, step by step

Use this to see what every script does, or to try your own changes.

1. Start the containers as in step 1 above. Open http://localhost:8080 and log in as `Administrator` / `admin`.
2. Finish the setup wizard: country **Saudi Arabia**, currency **SAR**, company **Example Real Estate Co.**,
   abbreviation **ERE**, fiscal year = the current calendar year.
3. Open **System Console** (search for it in the awesome bar), set Type = **Python**.
4. Paste `00-demo-data/demo_data.py`. Run it once with `DRY_RUN = True` (Commit unticked) to preview,
   then with `DRY_RUN = False` and **Commit ticked**. It creates 2 companies, 3 offices, 23 employees with
   logins, leave balances, office supplies with stock, customers, contacts and contracts.
5. Run the steps below in this order, each one: preview first, then real run with Commit ticked.
   The settings at the top of each script already point to the demo logins, so nothing needs editing.

| Order | Script | Note |
|---|---|---|
| 1 | `01-self-service/1_employee_permissions.py` | |
| 2 | `01-self-service/2_tighten_ess_role.py` | |
| 3 | `01-self-service/3_create_employee_dashboard.py` | |
| 4 | `01-self-service/4_self_service_module_profile.py` | |
| 5 | `01-self-service/5_default_company.py` | |
| 6 | `01-self-service/5b_keep_default_company.py` | then run step 5 once more |
| 7 | `06-travel-request/6_travel_request_workflow.py` | |
| 8 | `06-travel-request/6c_ceo_manager_skip.py` | |
| 9 | `07-leave-approval/7_leave_approval_workflow.py` | |
| 10 | `07-leave-approval/7b_hide_hr_announcement.py` | |
| 11 | `08-employee-advance/8_employee_advance_workflow.py` | already includes 8b, so skip 8b |
| 12 | `08-employee-advance/8a_show_workflow_state_badge.py` | |
| 13 | `08-employee-advance/8c_rename_finance_review.py` | |
| 14 | `09-10-13-crm-marketing/10_contract_form_for_customers.py` | |
| 15 | `09-10-13-crm-marketing/10b_marketing_role_and_restriction.py` | |
| 16 | `09-10-13-crm-marketing/10d_marketing_full_access_role.py` | |
| 17 | `09-10-13-crm-marketing/10g_backfill_contact_company.py` | |
| 18 | `09-10-13-crm-marketing/10h_customer_group_access.py` | |
| 19 | `09-10-13-crm-marketing/13_opportunity_filters.py` | |
| 20 | `17-purchase-request/17_employee_request.py` | |
| 21 | `17-purchase-request/17b_purchase_request.py` | |
| 22 | `18-expense-claim/18_expense_claim_workflow.py` | |
| 23 | `19-21-accounting-access/19_one_user_see_all_employees.py` | MODE = "APPLY" |
| 24 | `19-21-accounting-access/21_restore_accountants_access.py` | MODE = "APPLY" |

Scripts not in the list are read-only checks (7, 7a, 7d, 9, 9b, 10e, 18 inspect), one-off fixes for the
original site (7c, 8b, 10c, 10f) or optional (20, 21b).

6. Optional: sample requests in different approval states. This needs the command line, because
   System Console cannot act as another user:

```bash
docker compose -p erp-demo -f demo-env/compose.yml cp 00-demo-data/sample_requests.py backend:/tmp/sample_requests.py
docker compose -p erp-demo -f demo-env/compose.yml exec backend bash -c "cd sites && ../env/bin/python /tmp/sample_requests.py frontend"
```

All steps and the sample requests were run in this order on a fresh ERPNext v15.101 / HRMS v15.58.3 site
without errors. The ready-made database in Option A is that site.

## Demo logins

Password for every demo login: `Demo-Pass-2026!` (set in `demo_data.py`). Administrator: `admin`.

| Login | Who | What to try |
|---|---|---|
| `employee1@example.com` | Ahmed, employee, Riyadh office | Employee Dashboard; leave, expense claim, advance, purchase request; sees only his own records |
| `employee2@example.com` / `employee3@example.com` | Noor (Tabuk) / Khalid (Hafr Al-Batin), employees | Same as Ahmed, other offices |
| `ess.only@example.com` | Laila, self-service only user | Sidebar shows only the Employee Dashboard |
| `manager@example.com` | Sara, direct manager of the three employees | Approves her team's leave, travel, advances and purchase requests |
| `office.manager@example.com` | Faisal, office manager, Riyadh | Purchase requests: issue from office storage or send to purchasing |
| `hr.user1@example.com` / `hr.user2@example.com` | Huda (HR Manager) / Lina (HR User) | HR review step; see all employees |
| `ceo@example.com` | Sami, CEO | CEO approval steps |
| `board.chair@example.com` | Majid, Board Chair (role MD) | Approves leave for people who report to the board |
| `cfo@example.com` | Rami, CFO (Accounts Manager) | Finance step for petty cash advances and expense claims |
| `accountant1@example.com` … `accountant3@example.com`, `finance@example.org` | Accountants | See all companies and employees, but not other people's HR records |
| `marketing.lead@example.com` | Dana, marketing lead (Marketing Full Access) | Sees all contacts and contracts |
| `marketing.user1@example.com` … `marketing.user4@example.com` | Marketing users | See only their company's contacts and customer contracts |
| `purchasing@example.com` | Hassan, purchasing | Gets purchase requests sent to purchasing |
| `store@example.com` | Saeed, storekeeper | Stock user |

Sample requests already in the ready-made database: an approved leave (Ahmed), a leave waiting for Sara
(Noor), a travel request waiting for Sara (Khalid), a purchase request waiting for the office manager
(Ahmed), a purchase request waiting for Sara (Noor), and a petty cash advance waiting for Sara (Ahmed).

## Stop, start, remove

```bash
docker compose -p erp-demo -f demo-env/compose.yml stop        # stop, keeps the data
docker compose -p erp-demo -f demo-env/compose.yml start       # start again
docker compose -p erp-demo -f demo-env/compose.yml down -v     # remove everything, including the data
```
