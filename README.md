# ERPNext / HRMS self-service and approval changes

Python scripts that set up employee self-service, approval workflows and access rules on
**Frappe v15 / ERPNext v15 / HRMS v15**. Each script is pasted into **Desk > System Console**
(type Python) and runs inside Frappe's `safe_exec` sandbox, so the scripts use no `import`
statements.

All real people, logins, employee IDs, company names and server addresses were replaced with
placeholders such as `office.manager@example.com`, `EMP-0000` and `Example Real Estate Co.`.
**Before running a script, replace the placeholders in its settings block (the lines at the top)
with your own logins and names.**

## How every script works

1. Open **System Console**, set **Type = Python**, paste the whole script.
2. **Preview:** leave `DRY_RUN = True` (or `MODE = "PREVIEW"`) and **Commit unticked**. Read the output.
3. **Real run:** set `DRY_RUN = False` (or `MODE = "APPLY"`) and **tick Commit**. A real run with
   Commit unticked is refused, so nothing is half-applied.
4. Each real run saves a private **undo file** (`/app/file`, name starts with `permission_undo_`
   or the name printed by the script). Keep it: the matching undo script uses it.
5. To undo, run the undo script (or the same script with `UNDO = True` / `MODE = "UNDO"`), preview
   first, then run with Commit ticked. Always paste the exact undo file name: a pattern like
   `step1_` also matches `step10_` files.

Try every step on a test copy first, then staging, then live.

## Try it with sample data

`docs/DEMO_ENVIRONMENT.md` starts ERPNext + HRMS in Docker and loads a ready-made demo database with
fake people, offices and requests, with every step below already applied. You can log in as an
employee, a manager, HR, an office manager or an accountant and see the changes. It also lists the
order to run the scripts yourself on a fresh site.

## What is in each folder

| Folder | Steps | What it does |
|---|---|---|
| `00-demo-data/` | | Fake sample data (`demo_data.py`), optional sample requests, and the ready-made demo database. |
| `demo-env/` | | Docker compose file for the local demo (ERPNext v15 + HRMS v15). |
| `01-self-service/` | 1 to 5b | Employees see only their own HR records, a single Employee Dashboard, a self-service-only sidebar, and a default company so the leave balance report works. `undo_steps_1_to_5.py` undoes them in reverse order. |
| `06-travel-request/` | 6, 6c | Travel Request approval workflow (direct manager, HR review, CEO), and skipping the manager step when the manager is the CEO. |
| `07-leave-approval/` | 7 to 7d | Leave Application approval workflow (leave approver, HR review), plus read-only inspection scripts and the HR Announcement box fix. |
| `08-employee-advance/` | 8 to 8c | Employee Advance workflow with Personal / Petty Cash types, workflow state badge, finance review naming. |
| `09-10-13-crm-marketing/` | 9 to 10h, 13 | CRM for Marketing: contract form for customers, Marketing User role and restrictions, Marketing Full Access role, contact company backfill, Customer Group access, Opportunity filters. Step 9 scripts are read-only. |
| `17-purchase-request/` | 17, 17b | Office supply requests: employee, direct manager, office manager (issue from office storage or send a Material Request to purchasing). Run 17 then 17b; 17b turns it into "Purchase Request". |
| `18-expense-claim/` | 18 | Expense Claim approval workflow on the same path as petty cash advances. |
| `19-21-accounting-access/` | 19 to 21b | Lets accounting users pick any employee and see all companies and master lists, while personal HR records stay private. Step 20 and 21b are optional. |
| `docs/` | | Change log and reversal key, go-live runbook, how to run, test results, local test environment notes. |

`live_run.sh` runs a script from the command line on a bench server, for those with server access.

## Notes

- Role names such as `Company GL Report`, `Group Accountant`, `Office Manager`, `CEO`, `MD` and
  `Travel HR Reviewer` are the names used on the original system. Change them in the settings
  block to match yours.
- The live System Console has no `import` and no tuple unpacking; the scripts are written for that.
- Arabic labels in a few scripts are the original on-screen labels (for example
  `رصيد الاجازات` = Leave Balance).
