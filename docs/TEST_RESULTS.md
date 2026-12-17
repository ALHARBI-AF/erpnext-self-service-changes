# Purchase Request: test results

12 December 2026, on a separate local copy with dummy people. **103 of 103 checks passed, 0 failed.** The office manager's login had a Role Profile, as a copy of the problem suspected on live.

Dummy people: Ahmed, Noor, Khalid = employees. Sara = direct manager. Faisal = office manager Riyadh. Nora = office manager Tabuk. Where a check says somebody cannot do something, the text in brackets is the message they got.

| Group | Checks | Passed |
|---|---|---|
| Full path: employee, direct manager, office manager, delivered | 26 | 26 |
| Option 1: issue now, buy the rest | 7 | 7 |
| Option 2: buy the rest, deliver together | 5 | 5 |
| Option 3: buy everything | 2 | 2 |
| Items without an Item Code, and the same item on several lines | 4 | 4 |
| Office whose stock is not counted in ERPNext (as on live) | 10 | 10 |
| Office without an office manager, and one added later | 8 | 8 |
| Special approvers (no direct manager, direct manager is the office manager, nobody) | 5 | 5 |
| Reject and withdraw at each step | 6 | 6 |
| Merge several requests | 8 | 8 |
| Material Request approval workflow active (as on live) | 2 | 2 |
| Old requests moved by the update | 12 | 12 |
| Who can see what | 7 | 7 |
| Starting data | 1 | 1 |

## Full path: employee, direct manager, office manager, delivered

- PASS: PR-2026-00001: first approver is the direct manager
- PASS: nobody else sees the draft
- PASS: waits for Sara only
- PASS: employee1@example.com cannot approve as direct manager [WorkflowTransitionError: Not a valid Workflow Action]
- PASS: office.riyadh@example.com cannot approve as direct manager [PermissionError: ]
- PASS: office.tabuk@example.com cannot approve as direct manager [PermissionError: ]
- PASS: store@example.com cannot approve as direct manager [PermissionError: ]
- PASS: procurement@example.com cannot approve as direct manager [WorkflowTransitionError: Not a valid Workflow Action]
- PASS: direct manager cannot issue [WorkflowTransitionError: Not a valid Workflow Action]
- PASS: manager reject needs a reason [ValidationError: Please write the reason in 'Manager Note' and save, then press Reject.]
- PASS: Ahmed cannot set Pending Office Manager by hand [WorkflowPermissionError: Workflow State transition not allowed from <strong>Pending Manager Approval</strong> to <strong>Pending Office]
- PASS: Ahmed cannot set Sent to Purchasing by hand [WorkflowPermissionError: Workflow State transition not allowed from <strong>Pending Manager Approval</strong> to <strong>Sent to Purcha]
- PASS: Ahmed cannot set Delivered by hand [WorkflowPermissionError: Workflow State transition not allowed from <strong>Pending Manager Approval</strong> to <strong>Delivered</str]
- PASS: Sara cannot set Delivered by hand [WorkflowPermissionError: Workflow State transition not allowed from <strong>Pending Manager Approval</strong> to <strong>Delivered</str]
- PASS: Ahmed cannot change it after sending [ValidationError: This request was already sent, so it can no longer be changed.]
- PASS: Sara approves, Faisal gets it
- PASS: other offices, colleagues and the old Stores role do not see it
- PASS: Sara cannot do the office step [WorkflowTransitionError: Not a valid Workflow Action]
- PASS: office reject needs a reason [ValidationError: Please write the reason in 'Office Manager Note' and save, then press Reject.]
- PASS: Faisal sees the office stock
- PASS: Ahmed cannot query stock [ValidationError: Only the office manager of this request can see this.]
- PASS: storekeeper neither [ValidationError: Only the office manager of this request can see this.]
- PASS: nothing to buy: told to issue [ValidationError: The office has everything, so there is nothing to buy. Press 'Issue from Office', or choose 'Buy everything'.]
- PASS: issued from the office, stock -2, Ahmed told
- PASS: Ahmed cannot read stock fields
- PASS: Faisal has no general stock or purchasing access

## Option 1: issue now, buy the rest

- PASS: option 1: 3 issued now, 7 ordered, Ahmed and Purchasing told
- PASS: Faisal can open this Material Request, read only
- PASS: Ahmed cannot
- PASS: not before the goods arrive [ValidationError: The goods are not in stock yet:<br>Marker: need 7, in Riyadh Office Storage - TC 0<br><br>They must be receive]
- PASS: Ahmed cannot mark it [WorkflowTransitionError: Not a valid Workflow Action]
- PASS: goods arrived, Faisal told
- PASS: delivered, stock back to 0

## Option 2: buy the rest, deliver together

- PASS: option 2: nothing issued, 3 kept, 7 ordered
- PASS: Sara has no direct manager: straight to Faisal
- PASS: the 3 kept markers do not show as free
- PASS: and cannot be given to somebody else [ValidationError: Not enough in the office:<br>Marker: need 2, in Riyadh Office Storage - TC 0<br><br>Press 'Send to Purchasing']
- PASS: all 10 issued together when the 7 arrived

## Option 3: buy everything

- PASS: option 3: all 10 ordered, the office keeps its 3
- PASS: delivered, office still has 3

## Items without an Item Code, and the same item on several lines

- PASS: default = issue now; lines without Item Code go as Office Supplies
- PASS: delivered
- PASS: same item on several lines, allow_multiple_items=0
- PASS: same item on several lines, allow_multiple_items=1

## Office whose stock is not counted in ERPNext (as on live)

- PASS: no counted storage
- PASS: option 1: he types 3: 3 given, 7 ordered, no stock counted
- PASS: the 7 bought ones go in and out of the store
- PASS: option 2: 3 kept, 7 ordered
- PASS: all 10 delivered, only the 7 leave the store
- PASS: option 3: 10 ordered
- PASS: he has everything: told to issue [ValidationError: The office has everything, so there is nothing to buy. Press 'Issue from Office', or choose 'Buy everything'.]
- PASS: issue closes it
- PASS: free text: bought and marked delivered
- PASS: the employee cannot set the office fields

## Office without an office manager, and one added later

- PASS: Hafr: waits for Sara
- PASS: Sara approves: straight to Purchasing [('SUP-001', 4.0, 'Hafr Al-Batin Stores - TC'), ('Office Supplies', 1.0, 'Hafr Al-Batin Stores - TC')]
- PASS: Sara told the goods arrived
- PASS: Sara marks it delivered
- PASS: new office manager gets the requests on the way
- PASS: next approval goes to the new office manager
- PASS: office manager removed again: the direct manager decides
- PASS: and can send it to Purchasing

## Special approvers (no direct manager, direct manager is the office manager, nobody)

- PASS: direct manager is the office manager: approves once
- PASS: office manager without a direct manager: own request
- PASS: with a direct manager: that one approves first
- PASS: then himself
- PASS: no manager at all: clear message [ValidationError: No direct manager is set for you, and your office has no office manager yet. Please ask HR.]

## Reject and withdraw at each step

- PASS: rejected by Sara
- PASS: rejected by Faisal
- PASS: reject while buying needs a reason [ValidationError: Please write the reason in 'Office Manager Note' and save, then press Reject.]
- PASS: rejected while buying
- PASS: withdrawn
- PASS: withdrawn at the office step

## Merge several requests

- PASS: Sara cannot merge at the office step [ValidationError: PR-2026-00028: you are not the approver of this request.]
- PASS: Faisal merged two
- PASS: both delivered
- PASS: Sara merged as direct manager: goes to Faisal
- PASS: delivered
- PASS: no office manager: merged order goes to Purchasing
- PASS: delivered
- PASS: different offices are refused [ValidationError: These requests are for different offices. Merge them per office.]

## Material Request approval workflow active (as on live)

- PASS: Material Request stays Draft for its own approval (Draft)
- PASS: Faisal can open it

## Old requests moved by the update

- PASS: ER-2026-00005 visible to office.tabuk@example.com
- PASS: ER-2026-00005 sent to Purchasing [(1.0, 0.0, 1.0, 0.0), (1.0, 1.0, 0.0, 0.0)] [('SUP-003', 1.0, 'Tabuk Office Storage - TC')]
- PASS: ER-2026-00016 visible to office.riyadh@example.com
- PASS: ER-2026-00016 sent to Purchasing [(3.0, 0.0, 3.0, 0.0)] [('SUP-003', 3.0, 'Riyadh Office Storage - TC')]
- PASS: ER-2026-00017 visible to office.riyadh@example.com
- PASS: ER-2026-00017 sent to Purchasing [(1.0, 0.0, 1.0, 0.0)] [('SUP-007', 1.0, 'Riyadh Office Storage - TC')]
- PASS: ER-2026-00019 visible to office.tabuk@example.com
- PASS: ER-2026-00019 sent to Purchasing [(2.0, 0.0, 2.0, 0.0)] [('Office Supplies', 2.0, 'Tabuk Office Storage - TC')]
- PASS: ER-2026-00018
- PASS: ER-2026-00022 goods had arrived: delivered
- PASS: ER-2026-00020
- PASS: old draft goes to the direct manager

## Who can see what

- PASS: employee1@example.com sees only own and shared requests
- PASS: employee2@example.com sees only own and shared requests
- PASS: ess.only@example.com sees only own and shared requests
- PASS: office.tabuk@example.com sees only own and shared requests
- PASS: office.riyadh@example.com sees only own and shared requests
- PASS: employee3@example.com sees only own and shared requests
- PASS: Purchasing sees all 68 requests

## Starting data

- PASS: office has 3.0 markers

## Not tested

- The live server itself, and your custom apps (they are not on the local copy).
- Outgoing emails: only the notifications inside ERPNext were tested.
