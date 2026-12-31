# Scope: Product Requirements Document (PRD)

**Date:** 26 December 2026 (updated 31 December 2026)\
**Product:** Scope - Financial Management App\
**Status:** Approved product requirements for private Android and iOS use. [S01–S03](REVIEW-5ABC.md) and [S04–S08](REVIEW-5DEFGH.md) are in review.\
**Repository:** `scope-financial-app`

## 1. Product summary

Scope is a standalone, mobile-first financial management application for personal use and small groups. It records income, expenses, ownership balances, budgets, savings goals, transfers, debts, and repayments in a private or shared workspace. Android is the first implementation target; iOS remains supported in scope.

**Vision:** Help users understand where their money goes, what they have planned, and how much remains available without having to maintain a spreadsheet.

Scope is open source under the MIT License. Anyone may inspect, modify, and self-host the code under the license; each deployment has its own accounts and database. The original instance is intended for private use only, not as a public SaaS service. Financial data and credentials remain outside the public repository.

## 2. Problems to solve

- Recording daily transactions in spreadsheets takes too many steps.

- Shared funds require consistent ownership and transaction allocations; manual formulas are easy to break or miscalculate.

- Budgets, balances, savings goals, and reports are often disconnected, making the overall financial position hard to understand.

- Personal finances must remain private while group members have a consistent, up-to-date view of their shared finances.

## 3. Goals, users, and scope

**Primary users:** Individuals, couples, families, friends, and small groups managing personal or shared funds. The original private instance is used by its administrator and authorized users; third parties can independently self-host and extend their own instances.

**V1 goal:** A usable application with real accounts, persistent data and online synchronization between supported mobile devices: transactions, cash and ownership balances, budgets, savings goals and allocations, monthly and annual reports, collaboration, inter-member debts and repayments, reminders, refunds, recorded transfers, and reconciliation. Optional AI assistance is implemented and tested last, after all manual core functions work. Android is prioritized; iOS compatibility is maintained and private installation is evaluated at build time. This is a working application, not merely a prototype.

**Out of scope:** Public application-store distribution and public SaaS hosting; web, Windows and macOS applications; automatic bank/e-wallet integration; executing real money transfers or bill payments; investment management or recommendations; external loan management; receipt OCR; scaling infrastructure; automatic import from or integration with spreadsheets. Multi-currency within one workspace is deferred until a genuine need exists. Anyone may adapt the open-source project independently.

## 4. Product structure and navigation

### Home

Overview of workspace cash, each member's ownership balance, income, expenses, net cash flow, remaining budgets, upcoming goals, balance trends, and major expense categories. Period selection and workspace switching are easy to find. Distinguish expense attribution from cash movement.

### Transactions

Searchable and filterable transaction history with an accessible add button. The main flow is direction, amount, category, relevant member(s) or split, then save; date defaults to today and notes are optional. Provide explicit funding source for shared expenses, linked corrections/refunds, recorded transfers, and dispute status. A Debts subtab shows outstanding debts, repayment records, confirmations, and reminders.

### Agents

The central bottom-navigation tab provides optional AI chat for finding and understanding the financial data available to the signed-in user in the selected workspace. Users may request permitted application actions, such as creating a MacBook savings goal; Agents collects the necessary details, previews changes for confirmation, and shows the resulting goal in Planning. Setup of the user's own API key must not block manual functions.

### Planning

Planning groups two financial planning tools under Goals and Budget.

#### Goals

Personal and shared savings goals, target amounts, per-member contributions, allocated funds, ownership, progress, and unallocated balances. A personal goal in a shared workspace is visible to the members of that workspace; it is personal in ownership, not private visibility.

#### Budget

Monthly category budgets at workspace and member level, actual expense shares, remaining budget, usage percentage, and clear overspending indicators.

### Reports

Monthly and annual summaries by member and category, income, expense, cash-flow and balance trends, filters, drill-down, reconciliation with actual account balances, and authorized exports. Report shared expenditure, privately funded shared expenses, transfers, and cash flow distinctly.

### Settings & Workspace

User profile, account recovery, workspace switching, membership and configurable permissions, categories, base currency, reporting period and timezone, exports, notifications, privacy, and optional model API key settings.

## 5. Functional requirements

**FR-01 • Accounts and synchronization (P0).** Each self-hosted instance controls its own registration; an instance administrator authorizes account creation rather than permitting open public signup. Users can sign in and out using email and password and access the same account from another device. Email confirmation is not required in V1. A recovery code is shown to its account holder to store securely; it is not emailed or shared and is single-use. Provide secure password recovery using that code, and session revocation. Show failed saves clearly; never mark a transaction saved before server confirmation. Repeated or conflicting requests must not silently duplicate or lose data.

**FR-02 • Workspace and permissions (P0).** A user may belong to one or more private or shared workspaces; each represents one real account or cash container. Only authorized memberships can access a workspace. The Workspace Owner controls membership, invitations, permission assignment, revocation, transfer of the Owner role, and settings, and may grant Editors specific functional permissions (for example, transaction creation, personal transaction editing, goal/budget/category management, reconciliation, reports, and export). Viewers have read access with the personal debt exception in FR-12. Permission grants never override the financial ownership and transaction-authorship rules. Normal membership closure requires outstanding ownership balances and debts to be settled; emergency access revocation is immediate even if balances or debts remain, preserving their history. The Workspace Owner may delete (close) a workspace only after its cash and each ownership balance are settled, all debts and pending repayment claims are resolved, and goal allocations are released. Require explicit confirmation. Delete workspace is a soft deletion: preserve all workspace records and history, revoke invitations, remove the workspace from active lists, and deny normal workspace access and mutations to all former members. Do not physically delete its financial history or break related records in other workspaces.

**FR-03 • Transactions, corrections, refunds and disputes (P0).** Authorized users create, view, edit and cancel transactions with date, type, positive amount, category, notes and parties. Past dates are allowed; future transactions cannot be recorded as actual. Validate amounts and categories on client and server. An idempotent request must not create duplicates. Only a transaction's creator with edit permission may edit or cancel it, including when another member is Owner. Preserve creator and change history. After linked debt repayments are confirmed, prohibit direct changes to the original expense; use linked, auditable corrections. Owners may record corrections for former members' erroneous records without changing the original. Affected members receive a notification and may dispute a transaction; the dispute does not itself change balances. The requester or Workspace Owner may resolve a dispute with a required resolution note. Resolution never posts financial effects. Record refunds against the original expense rather than as ordinary income. Partial refunds default to the original split, with an explicit override for the members entitled to the refund. Record refunds on the actual refund date; cumulative refunds must not exceed the original expense.

**FR-04 • Allocation of transactions and recorded transfers (P0).** Support one or more members, equal, percentage and fixed-amount splits. A private workspace assigns transactions to its owner. For repeating decimal results, calculate two decimal places and distribute the residual by largest fractional remainder, using stable member order to break ties. Validate exact totals on the server and show the final allocation. A split is recorded immediately without other members' prior approval; notify affected members and allow disputes. Scope records completed transfers only between distinct active workspaces with the same base currency. Require authorization on both sides and preserve private-workspace confidentiality. Scope never moves funds. Link equal principal amounts and exclude both from ordinary income and expenses. Record any disclosed fee as a separate linked expense. V1 excludes voluntary reassignment of balances between members, standalone member deposits and currency conversion.

**FR-12 • Debts, repayments and reminders (P0).** For a privately funded shared expense, record the expense and the parts other members owe to the payer independently of shared cash. Repayments made privately outside Scope are not new expenses and do not affect the shared cash or ownership balances. These party-specific actions also apply to Viewers on their own debts. A creditor may send, schedule or cancel reminders to their debtor. The debtor records full or partial payment; the creditor confirms or rejects each payment with a reason. Only confirmed payments reduce outstanding debt; fully confirmed repayment settles it. Preserve original obligations and confirmed payments when correcting an expense. Members can send manual reminders or schedule reminders by due date or chosen schedule. Notify through in-app messages and optional push notifications; hide amounts and sensitive details on lock screens by default. A refund of a privately funded shared expense reduces the relevant outstanding debt without rewriting confirmed payments; any excess already repaid creates a linked reverse obligation to the entitled member.

**FR-05 • Balances, opening and reconciliation (P0).** When creating a workspace, users manually enter the opening cash balance (zero is permitted) and establish initial member ownership amounts, with exact equality of their sum to opening cash. When the Owner is the sole initial member, their opening ownership equals opening cash. The opening balance is not period income. Derive current cash and member ownership balances from opening balances and valid records. Members may have negative ownership balances; do not automatically create a formal debt. Users may enter an observed real-account balance to detect discrepancies. Before an auditable correction is recorded, determine the responsible member(s) and explicit allocations; do not automatically spread the difference across members or overwrite history.

**FR-06 • Savings goals (P0).** Create personal or shared savings goals with positive target amounts, virtual contributions, progress and unallocated balances. Each contribution is attributable to its contributing member. Personal goals draw only from the goal owner's available funds; shared contributions retain individual ownership. Releasing or reallocating funds does not change actual cash. Reject new allocations that exceed the contributor's available funds; still record real expenses that make existing allocations insufficient and warn clearly. When a shared goal is cancelled, release each contribution back to its original contributor's unallocated balance. Agents may perform authorized goal actions subject to FR-11.

**FR-07 • Budgets (P0).** Define monthly category limits at the workspace and member level independently. Compare actual expenses (including privately funded shared expenses and linked refund adjustments) against each relevant limit; show remaining budget, percentage used, and exceeded status. Member budgets use the individual's Expense Share, not who created or paid the transaction. A member's and workspace's budgets are separate views, not additive totals. Budgets do not automatically carry unused amounts into subsequent months.

**FR-08 • Reports (P0).** Monthly and annual reports present income, expense, net cash flow, ending balance, trends, top categories, and member-level details. Use workspace and member filters and drill down to the underlying records. Separate actual cash movement, expenditure attribution, refunds, transfers, opening balances, and private debt repayments to avoid double-counting. Home, Reports, transaction history, and Planning reconcile for the same filters. Report each workspace in its own base currency; never sum unlike currencies into an unqualified total.

**FR-09 • Settings and data portability (P0).** Manage categories, workspace name, reporting period/timezone, and base currency. Archive categories already used rather than deleting historical records. Users enter opening balances when establishing a new workspace. Authorized users can export transactions, allocations, budgets, goals, debts, repayment history and settings in readable CSV/JSON formats, including report summaries in CSV. No automated import, synchronization or integration with Google Sheets in V1.

**FR-10 • Advanced convenience (P1).** Recurring transactions, goal/budget reminders, attachments, optional file import, and offline changes with a synchronization queue are backlog items after the core flows stabilize. Debt reminders remain P0 under FR-12. In V1, network failures must be reported clearly without presenting unconfirmed writes as saved.

**FR-11 • Agents and AI integration (P0; implemented last).** Agents is optional and provider-agnostic with one supported provider initially. Users bring their own API key. AI can query only data available to the authenticated user through the same authorized application interfaces used for manual views, within the chosen workspace and relevant to the request. It never accesses SQLite directly, receives the whole database, bypasses permissions, or acts as a separate financial actor. Inform users that relevant data may be sent to the selected provider. Agents may invoke available application functions covering transactions, allocations, balances, goals, budgets, reports, workspace and settings, subject to the same server-side permissions, business rules and validation as manual actions. Ask for missing details, preview all data-changing actions for explicit user confirmation, execute only after confirmation, and report success only after the server confirms; otherwise explain the failure. For example, a MacBook savings request may produce a goal after user review and confirmation. Store user API keys in secure device storage and transmit only when needed over HTTPS; do not persist them in the backend database or expose them to other users, logs or public source. Configuration is per device. Manual functionality works without an API key, when AI is disabled, or if the provider fails. Fine-tuning is not required unless evaluation demonstrates a genuine need. Implement and test Agents only after the non-AI core is complete.

## 6. Financial rules and invariants

Each workspace represents exactly one real account or cash container in V1, with ownership amounts attributed to its members. Savings goals are virtual allocations within that account. Privately funded shared expenses and their privately paid debt settlements do not affect the shared workspace's cash or ownership balances, although the expense contributes to shared expense and budget reporting. The workspace's cash balance and attributed ownership are not measurements of users' total personal wealth.

**Workspace Cash Balance** = opening cash + cash inflows − cash outflows. Cash inflows and outflows include actual account movements such as recorded transfers, cash refunds, and valid reconciliation corrections. Opening cash is a starting position, not period income; transfers are not ordinary income or expenses.

**Member Balance** = opening ownership + attributed cash inflows − attributed cash outflows + explicitly attributed ownership-only corrections (not already included in cash flows). The sum of all member balances, including former members with outstanding balances, must always equal the Workspace Cash Balance. Ownership-only corrections sum to zero at workspace level. Negative ownership is permitted and is not, by itself, a formal debt. Disputes alone do not alter balances.

**Unallocated Balance** = workspace cash balance − total goal allocations, or member balance − that member's total goal contributions when calculated per member. Allocation is not an expense. Goal progress = allocated amount ÷ positive target amount × 100%; avoid division by zero. Never allocate new funds beyond available ownership, but allow real recorded expenditure to reveal an allocation shortfall.

**Budget usage** = net attributable category expenses for the period ÷ the applicable budget limit. Subtract linked refunds from expense amounts, exclude transfers, opening amounts and debt repayments from expense totals, and calculate member budgets from members' shares. Display remaining budget and handle zero or unset limits without division by zero.

Example (synthetic IDR): A owns Rp300,000 and B Rp200,000. A shared cash expense of Rp80,000 split equally leaves A with Rp260,000, B Rp160,000, and total cash Rp420,000. Reserving Rp100,000 for a goal leaves total cash unchanged and unallocated balance Rp320,000. Splitting Rp100,000 equally among three members produces Rp33,333.34, Rp33,333.33 and Rp33,333.33; the largest-remainder adjustment preserves the exact total.

## 7. Data, permissions, and security

**Core domain entities:** User, Workspace, Membership, MembershipPermission, Invitation, Category, Transaction, TransactionAllocation, Budget, SavingGoal, GoalAllocation, Reconciliation, Debt, DebtPayment, DebtReminder, TransactionDispute, Transfer, Refund/Correction references, Notification, and AuditEvent. Workspace-scoped financial records carry a workspace identifier. Check membership and permissions on the server for every relevant operation; the exact physical schema is determined during technical design.

- The Workspace Owner is the permission control center. Editors receive explicitly granted feature permissions; Viewers retain only the party-specific debt actions in FR-12 alongside read access. Only the Owner controls permission assignment and transfer of Owner authority. Even Owners cannot edit/cancel other creators' transactions or move other members’ funds. Workspace invitation codes contain exactly six digits, are scoped to the intended workspace, single-use, revocable, expire after 10 minutes, and have server-side rate limits against guessing.

- Private workspaces are accessible only to their owner. Members of a shared workspace see its shared records, ownership balances and goals, including personal goals within it, subject to authorized access. Privately funded shared expenses expose relevant shared transaction and debt information, not the member's private-account records. Inter-workspace links must not expose inaccessible data.

- Enforce least privilege, secure password storage and session management, encrypted network connections, isolated workspace access, durable transactions and audit history. Immediate revocation invalidates server access and is reflected in subsequent synchronization. Perform automated cross-workspace access tests and tested backups. Back up SQLite daily using an encrypted, separate destination; verify restoration before real usage.

- Accept valid monetary amounts with at most two decimal places; reject greater precision rather than silently rounding. Use exact decimals or scaled integers, never binary floating point for money. Apply the stated largest-remainder splitting rule. Keep transaction dates and workspace reporting timezone explicit; changes to the selected period must not rewrite history. Reject transfers between different currencies. A workspace's base currency cannot be changed after financial records exist.

- Keep real financial data, real emails, credentials, tokens, API keys, account numbers and source spreadsheets out of public source, commit history and test fixtures. Use synthetic demo accounts and transactions. Document self-hosting and authorized data export. Account deletion removes private data and preserves necessary shared financial history with identity anonymized where possible; no deletion or anonymization may silently destroy shared balances or audit integrity.

## Phase 4B decisions with Phase 4C revisions

- **Transfers (FR-04).** Open Workspaces → Transfer between workspaces. Select an authorized source and destination in the same currency. Review both workspaces, principal, currency, date, fee and total outflow. Confirm once. Cancel and Done return to Workspaces and preserve the active tab. Activity → + offers Expense and Income only. Ownership balances shows member shares. Transferring the Owner role changes administration only.
- **Disputes, refunds and reminders (FR-03, FR-12).** An affected member can dispute from Transaction details with a reason and see the dispute status. The dispute leaves balances unchanged. Record a linked refund from Transaction details. In Review refund, show its date, shares and any reduction or reversal of debt. From Debt details, send a reminder now or schedule it. Lock-screen previews stay generic or show the app name only.
- **Account succession (FR-01).** Block deletion while the account owns any active shared workspace. The Owner must first transfer the role or close the workspace after settlement. The last instance administrator must appoint a successor before deletion.
- **Membership continuity (FR-02).** Transferring the Owner role leaves the former Owner as a Viewer. They can leave after settlement. Authority changes preserve balances, debts and history. When a former member rejoins, keep the original membership and financial history. Apply the new invitation role and clear previous permissions.
- **Profile and account (FR-01).** Keep Profile, Account and Privacy separate. Username is unique per instance, ignoring letter case. Photo and bio are optional. Account deletion revokes access, removes private profile data and preserves necessary shared financial history with identity anonymized where possible.
- **Exports (FR-09).** Report view and export are separate permissions. Preview the workspace, period, data and format. Export only data the requesting user can see, including for transfers linked to private workspaces.
- **Agents history (FR-11).** Chat and Works history is private to its user and workspace. Users can delete their history. Revoking workspace access removes normal access to that workspace's history. Confirmed financial records keep their own audit history. Exclude provider keys from history, export and logs.
- **Goals (FR-06).** Target date is optional. When assigning a date, accept today or a future date in the workspace timezone. Keep elapsed targets visible as past due and permit allocations under normal rules. Use a scrollable list without the prototype slot cap.
- **Reports and limit states (FR-07, FR-08).** Derive month and year choices from workspace history and timezone, including prior years. Distinguish an empty period from a failed or denied request. Distinguish an unset budget from a zero limit. Zero limit with zero spending shows zero remaining. Positive spending against zero shows the excess. Omit percentage for zero or unset limits.
- **Workspace setup (FR-04, FR-05).** Confirm base currency and reporting timezone at creation, with editable IDR and Asia/Jakarta defaults for Indonesian setup. Lock base currency after financial records exist and preserve historical business dates when timezone changes. Record opening cash once and allow zero. Assign it to the sole initial Owner or split it among authorized initial members with exact equality to cash. Joining creates no opening share.

## 8. UX and technical architecture

**Design principles:** Clean, mobile-first, one-handed access, readable text, sufficient contrast, and traceable amounts. Design for Android and iOS phone screens, safe areas, keyboard behavior, system navigation and accessibility. The bottom navigation has Home, Activity, Agents, Planning and Reports in that order. Agents is central; Goals and Budget are inside Planning; Debts is inside Activity. Use Activity in English and Aktivitas in Bahasa Indonesia for both the second tab and its page title. Transactions remains the technical module name. Provide an accessible workspace switcher and profile settings.

**Visual direction:** Use the supplied finance UI inspiration as guidance for clear balance hierarchy, rounded cards grouping related information, generous spacing, simple icons, scannable transaction lists and visible active navigation. Place major actions within reach. Brand colors, accents, typography and light/dark variants follow the approved Scope design. Use Border Strong for essential control outlines and Focus for active input outlines as specified in the [design system](DESIGN-SYSTEM.md). Pair status colors with visible labels or icons, maintain contrast and legibility, and keep the design original without copying third-party assets or logos.

### Approved UX refinements (Phase 3C)

- **Brand and accessibility:** Approved Split identity, Inter typography, restrained monochrome palette with meaningful semantic colors, rounded groups, light/dark modes, responsive layouts, safe areas and reachable actions. English is the default; Bahasa Indonesia is selectable across workspaces without translating user-entered names or changing monetary values.
- **Onboarding and account:** Explain personal/shared money management; administrator-authorized registration, login and single-use recovery code. Personal settings groups the separate Profile (display name, username, photo, bio), Account (password, recovery, logout, controlled deletion) and Privacy routes. Lock-screen previews are generic reminders or app name only; neither exposes financial details.
- **Home and navigation:** Preserve Budget left, customizable Home ordering, Manage budgets shortcut, active tab where practical when switching workspace, and monthly/annual periods based on history including prior years/empty states.
- **Transactions and debts:** Provide single-digit keypad backspace, reviewed changes, saving, confirmed success, definite rejection and safe retry with retained input. For uncertain responses use identical idempotent retry or verify status. Show You owe and You're owed separately by counterparty with individual originating records; only creditor-confirmed partial/full repayments reduce debt; include rejection reason.
- **Planning:** Consistent create/edit forms with amount, name, workspace and applicable category/scope/period or target date. Both budgets and goals allow editable per-item icon and presentation color, independent of financial identity and warning semantics. Budget title is independent of category; scope/category/period uniqueness applies. Goals start at zero allocated; reviewed allocation/release explains source, destination, available funds and unchanged real cash.
- **Reports:** Top spending by category and transaction; previous periods and drilldown; export preview shows scope, data, period, format and privacy. Report-view permission does not grant export permission.
- **Agents:** Optional user-supplied key enables Chat, Works (previous analysis results) and workspace-scoped history. Same authorization, provider disclosure and explicit confirmation before writes; manual workflow stays independent.

See [Phase 3C alignment](UI-ALIGNMENT.md) for unresolved decisions and coverage gaps. The approved UX refinements do not override existing accounting and permission invariants.

**Technical architecture:** Flutter provides one mobile UI codebase; Python with FastAPI provides the shared backend API. Use a modular monolith with a single authoritative SQLite database on persistent storage for each Scope instance. Separate financial logic, persistence, API, authentication/authorization, and UI so they can be independently tested. SQLite is the deliberate long-term database for personal and small-group use; there is no required migration path to PostgreSQL or large-scale architecture. Document ordinary SQLite schema migrations, integrity checks, and backups. Android and iOS synchronize only through the backend API. AI also uses authorized application APIs, never direct database access. Scope has no Google Sheets dependency; its data, authentication, API and deployment are self-contained. Hosting provider and deployment configuration are deferred, with free or inexpensive hosting preferred if it satisfies persistent storage, security and availability needs.

**Publication and distribution:** Maintain the public `scope-financial-app` source repository under MIT, with English README, setup, SQLite schema migration, testing and contribution documentation. Audit code and history for secrets before publication; real data and deployments stay private. No Google Play or App Store publishing is planned. Android is built first for manual installation from an APK or source. Keep iOS compatibility; verify private signing, provisioning, installation and ongoing usability at the iOS build stage before declaring iOS ready for private use. Self-hosters may build and distribute their own copies under the license independently.

## 9. Acceptance criteria and evaluation metrics

**Private-use readiness criteria:**

- An authorized user registers on a private instance, signs in, creates a private workspace with an opening balance, and records income and expenses on a phone. Open registration is blocked, email confirmation is not required, and single-use recovery works without mail.

- Three synthetic accounts create/join a shared workspace through scoped, expiring, single-use six-digit codes; invalid, expired, reused and repeatedly guessed codes fail. Equal, percentage and fixed-amount splits match the exact transaction total. For Rp100,000 divided equally between three members, verify two shares of Rp33,333.33 and one of Rp33,333.34. Verify opening allocations sum to cash and joining grants zero. Check negative member balances. For a Rp300,000 transfer from Personal to Together with a Rp2,500 source fee, verify Personal decreases by Rp302,500 and Together increases by Rp300,000. Only Rp2,500 counts as expense. Reject currency mismatch and denied access without partial posting. Retrying the same confirmed request must leave a single transfer.

- Supported Android and iOS builds synchronize the same account with consistent data after each platform is validated; failed network calls, retries and conflicts do not introduce duplicate transactions or silently overwrite changes. Android physical-device testing comes first. iOS is not considered ready until a feasible private installation and physical-device test are verified.

- Non-members and revoked members are denied workspace access, including direct API requests. Test Owner-configured Editor permissions and read-only Viewer permissions, effective revocation, creator-only edit/cancellation even against an Owner, and inability to move others' ownership funds. Normal departure requires settled balances and debt; emergency revocation succeeds without destroying historical balances. Verify Owner-only workspace closure rejects unsettled cash, individual balances, unpaid debt, pending claims and active goal allocations; a valid closure hides the workspace from normal access, revokes invitations, retains every historical record, and leaves linked records in other workspaces intact. Verify private-workspace confidentiality, disputes that leave balances unchanged, linked corrections, and account deletion/anonymization that preserves necessary shared records.

- Home, Budget, Goals and Reports reconcile with transaction history. Verify distinct member/workspace budgets, privately funded expense attribution, full and partial linked refunds, archived categories, backdated entries, no future actual transactions, member-attributed reconciliation, virtual allocations that preserve ownership, refusal of new over-allocation and warnings for existing shortfalls. Confirm cancelled shared goals return contributions to the original members. For a privately funded Rp100,000 expense split equally between A and B, report Rp100,000 shared expense and B's Rp50,000 debt to A; shared cash remains unchanged, and private repayment is not a new expense. Test partial repayments, confirmations, rejections, confirmed-only outstanding balances, linked correction after settlement, manual/automatic reminders, lock-screen privacy, and export accuracy. After manual functionality is stable, test optional Agents with no API key, provider failure, BYOK, only user-visible authorized data, preview/confirmation before all writes, and server rejection of unauthorized actions; no direct database access is permitted. For a privately funded Rp200,000 expense split equally and fully repaid, a Rp50,000 refund to the original payer creates a reverse Rp25,000 obligation without modifying the confirmed repayment. Verify refund recognition in the actual refund period and the cumulative refund limit.

- Core flows work on the physical Android device before private use, with screen sizes, accessibility, keyboard, safe areas, and network failures tested; verify the iOS build separately when private installation is chosen. Deploy a working private backend with real accounts and persistent SQLite storage; test daily encrypted backup and restoration from the separate destination. Verify Android APK installation and document self-host setup; verify iOS signing and install path before claiming platform readiness. No public app-store listing is required.

**Initial pilot targets (proposed, not achieved results):** At least 90% of transaction-entry tasks completed unaided; median simple transaction entry ≤15 seconds after familiarization; at least 80% of participants locate balances and remaining budget unaided; 100% of core accounting tests pass; zero cross-workspace leaks in security testing. Track seven-day repeat use and reasons for stopping.

## 10. Development phases and deferred decisions

1. Confirm the PRD, shared-funds model, permission boundaries, Flutter/Python FastAPI/SQLite modular-monolith stack, MIT licensing, and private-use scope.

2. Define user flows, mobile wireframes, design system and interactive prototypes with synthetic data; design the SQLite schema, API contract, onboarding, permission settings and test strategy before implementation.

3. Build self-hosted authentication and recovery, instance registration controls, workspace memberships and permissions, SQLite persistence, transaction and financial calculation engine; run automated domain, authorization and integrity tests first.

4. Implement core mobile interfaces, budgets, goals, reports and exports, transfers, refunds, disputes, debts, repayments and reminders. Stabilize and physically test Android before prioritizing iOS installation.

5. Implement and test optional Agents last, after the core manual product is stable. Run end-to-end security, synchronization, usability and synthetic-data pilot tests, fix issues, verify backups, and deploy the private backend and Android install build. Evaluate and verify iOS private installation independently. Open-source the code and documentation only after checking that no private data or secrets are included.

**Deferred decisions:** Exact hosting provider and deployment configuration (prefer free or inexpensive persistent, secure hosting); supported minimum Android and iOS versions and iOS private installation/signing method; implementation details for approved visual identity and accessibility; exact push-notification implementation; onboarding edge cases and final physical schema/API contracts; initial supported AI provider and fine-tuning only if evaluation warrants it. No public application-store distribution, public SaaS launch, database scaling, or migration to PostgreSQL is required. Do not copy old financial records or publish sensitive data before reviewing access, backups, licensing and security.
