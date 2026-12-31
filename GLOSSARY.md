# Scope

Scope's financial management domain distinguishes actual cash, attributed ownership, and virtual planning allocations.

## Language

**Member Deposit** — A recorded movement of existing funds from outside tracked workspaces into a workspace account after opening. It increases cash and the credited member's ownership balance. If the source is another tracked workspace and both sides are authorized, record an **Inter-workspace Transfer**.

**Past-due Goal** — A goal whose optional target date has passed in the workspace timezone. It remains eligible for allocation under the normal rules.

**Export Permission** — A grant to download authorized workspace data. Permission to view a report does not by itself grant download access.

**Activity** (Bahasa Indonesia **Aktivitas**) is the second mobile tab and page title. It groups transaction history, corrections, refunds and Debts. **Transactions** is the technical module name. A **Transaction** remains an individual domain record.

**Workspace**: A private or shared financial space representing exactly one real account or cash container in V1.

**Closed Workspace**: A workspace soft-deleted by its Owner after settling all balances, debts and pending claims and releasing allocations. It is hidden from active lists and inaccessible through normal application routes; all workspace records and history are retained. _Avoid_: Permanent deletion of transactions.

**Workspace Cash Balance**: The amount recorded as held in the real account represented by a **Workspace**. _Avoid_: Total wealth.

**Member Balance**: A member's attributed share of the **Workspace Cash Balance**, which can be negative without creating a formal debt. _Avoid_: Personal bank balance.

**Membership**: The relationship between a user and a **Workspace**, distinct from the user's private financial records.

**Saving Goal**: A personal or shared savings target with funds virtually reserved within a **Workspace**, not a separate physical account. A personal goal identifies its financial owner, not a private visibility setting.

**Goal Allocation**: An amount of workspace funds reserved for a **Saving Goal**, attributable to the contributing member. A personal goal draws only on its owner's **Member Balance**.

**Debt**: A recorded financial obligation from one member to another, distinct from a negative **Member Balance**.

**Debt Payment**: A record of a payment toward a **Debt**, made outside Scope and submitted for creditor confirmation. Only confirmed payments reduce the outstanding debt.

**Reconciliation**: The comparison between the recorded **Workspace Cash Balance** and the actual balance of the represented account.

**Correction Transaction**: An auditable transaction that adjusts a recorded financial position without overwriting the original record.

**Agent**: An optional interface through which a user requests Scope actions; it acts under that user's authority, not as a separate financial actor.

**Unallocated Balance**: The portion of a **Member Balance** or **Workspace Cash Balance** not reserved by a **Goal Allocation**. _Avoid_: Free money.

**Ownership Transfer**: A voluntary reassignment of the sending member's own funds to another member within one **Workspace**, without a change to its cash balance.

**Refund**: Money returned against an original expense, attributed to the members entitled to the return and distinct from ordinary income.

**Opening Balance**: The amount held in a workspace's account at the start of its recording history, attributed to its members and distinct from income.

**Privately Funded Shared Expense**: An expense incurred for a shared purpose and paid from a member's private funds rather than the shared workspace's cash. The expense belongs to shared expenditure reporting, and amounts owed by other members are represented by **Debt**.

**Cash Flow**: Money entering or leaving the real account represented by a **Workspace**, distinct from expense attribution and debt settlement made using private funds.

**Expense Share**: The portion of a recorded expense attributed to a member, independent of the identity of its creator or payer.

**Transaction Dispute**: An objection raised by a member to a recorded transaction that affects their finances. A dispute is distinct from a **Correction Transaction** and does not itself change any balance.

**Workspace Budget**: A spending limit for a category and period across all members of a **Workspace**.

**Member Budget**: A spending limit for a category and period based on the **Expense Share** of an individual member.

**Workspace Owner**: The member responsible for administering a **Workspace** and setting its editors' permissions. Ownership of the workspace does not grant ownership of other members' money.

**Editor**: A member permitted by the **Workspace Owner** to use specifically authorized workspace functions.

**Viewer**: A member with read-only access to the workspace data they are authorized to see.

**Inter-workspace Transfer**: The recorded movement of actual funds between the accounts represented by two workspaces, which may use different base currencies. It is distinct from an **Ownership Transfer**.

**Archived Category**: A category no longer available for new transactions but retained in historical records.

**Scope Instance**: An independently self-hosted Scope deployment with its own users, workspaces, and financial records. _Avoid_: Workspace.

**Instance Administrator**: The person responsible for access to a **Scope Instance**, including authorization of account registration, distinct from a **Workspace Owner**.

**Actual Exchange Rate**: The realized rate calculated from the actual amounts exchanged in a cross-currency **Inter-workspace Transfer**, distinct from a market reference rate. _Avoid_: Live market rate.
