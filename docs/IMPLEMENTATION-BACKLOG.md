# Scope implementation backlog

S01–S03 are [ready for review](REVIEW-5ABC.md). [S04–S08](REVIEW-5DEFGH.md) are implemented for API review. [S09](REVIEW-5I.md) has automated contract checks and local restore evidence. S10–S12 remain open. IDs are planning references, independent of GitHub issue numbers. Follow [TDD §9](TDD.md) and the [PRD](PRD.md). Dependencies describe the proposed implementation order. Mark a row complete only with linked evidence. Keep unverified cases visible.

| ID | Deliverable | Requires | Acceptance evidence |
| --- | --- | --- | --- |
| S01 | Project foundation · TDD §§1–2, 8 | None | Flutter Android/iOS shell, FastAPI skeleton, initial SQLite migration, synthetic fixtures, setup instructions and CI running backend and Flutter smoke tests. Verify a clean checkout using the [handoff](DEVELOPER-HANDOFF.md). |
| S02 | Private accounts · FR-01, FR-09 | S01 | Test administrator-authorized registration, login, session expiry and revocation, single-use recovery and case-insensitive username uniqueness. Reject reused codes. Verify account removal preserves shared history. |
| S03 | Workspace access and opening · FR-02, FR-05 | S02 | Exercise Owner, restricted Editor, Viewer, outsider and revoked accounts. Test invitation expiry and reuse, exact initial shares, zero on join, currency lock and timezone changes. Block unsettled closure. Preserve history after valid soft deletion. |
| S04 | Ledger and corrections · FR-03–05 | S03 | Test exact equal, percent and fixed splits, personal and shared funding, creator-only corrections, disputes, archived categories and reconciliation. Check member totals equal cash after each write. |
| S05 | Workspace transfers · FR-04 | S04 | Test both principal legs, optional fee, rollback, replay, access redaction, invalid destination and mismatched currencies using case B below. |
| S06 | Debt and refund lifecycle · FR-03, FR-12 | S04 | Confirm partial and full claims, reject with reason, preserve repayment history and verify case C. Test scheduled and immediate reminders, dispatch permission, settlement suppression and restart deduplication. |
| S07 | Goals and budgets · FR-06, FR-07 | S04 | Test available funds, over-allocation rejection, allocation release by contributor, optional and past-due dates, editable budget names, category uniqueness per scope and period, and zero limits. |
| S08 | Reports, settings and export · FR-08, FR-09 | S05, S06, S07 | Reconcile totals across periods. Distinguish empty, denied and failed states. Verify separate export grants, preview period, file contents and private transfer redaction. |
| S09 | API integration and operations · TDD §§4–8 | S08 | [API responses](../backend/tests/test_contract.py), [audit, contention and retry](../backend/tests/test_operations.py), [upgrades](../backend/tests/test_upgrade.py) and [encrypted backup with isolated restore](../backend/tests/test_backup.py). Repeat on the selected storage host before real use. |
| S10 | Manual mobile workflows · FR-01–09, FR-12 | S09 | Bind Flutter views to the API. Verify five tabs, workspace switching, amount entry, failed saves, settings and the [retest matrix](DEVELOPER-HANDOFF.md) on physical Android with AI disabled. |
| S11 | Private installation and synchronization · FR-01 | S10 | Document private install and persistent storage. Test Android and iOS independently, stale state after revocation and cross-device refresh. Record unresolved signing or hosting choices. |
| S12 | Optional Agents and final acceptance · FR-11 | S11 | Test absent key and provider failure, minimal authorized context, preview and explicit confirmation, denial after permission change, private Chat and Works deletion and independent audit retention. Rerun manual regression and release checks. |

FR-10 remains P1. Debt reminders belong to FR-12. Keep Budget left, the current Budget selector and reconciliation navigation as recorded in [UI alignment](UI-ALIGNMENT.md).

## Reusable synthetic cases

**A · Opening and split.** Open a shared workspace with Rp500,000 assigned to the sole Owner. Joining gives the new member zero. In a separate three-member split of Rp100,000, expect Rp33,333.34, Rp33,333.33 and Rp33,333.33 in stable tie order. Verify the sum exactly.

**B · Transfer.** Personal and Together both use IDR. Record Rp300,000 principal and a Rp2,500 source fee. Assert source cash falls by Rp302,500, destination rises by Rp300,000, income is unchanged and expense rises by Rp2,500. Fail after writing the first leg and assert zero committed changes. Lose a successful response, replay with the same key and verify one pair and one fee. Repeat with access revoked between review and confirmation and expect no write.

**C · Refund after settlement.** Joshua pays Rp200,000 privately for two equal shares. Alex repays Rp100,000 and Joshua confirms. A later Rp50,000 refund to Joshua gives each member Rp25,000. Preserve the repayment and record Joshua owing Alex Rp25,000. Shared cash remains unchanged.
