# Scope: Product Requirements Document (PRD)

**Date:** December 26, 2026  
**Product:** Scope - Financial Management App  
**Status:** PRD for Android and iOS application development.  
**Repository:** `scope-financial-app`

## 1. Product overview

Scope is a standalone personal and shared financial management app designed for Android and iOS. Users can record income and expenses, manage budgets, set savings goals, and understand the financial position and contributions of each member within a workspace. Scope is intended to be built on a structured, tested foundation.

**Vision:** Help people understand where their money goes, what they have planned, and how much remains available, without having to open and edit a spreadsheet.

Scope is open source under the MIT License. Its source code can be inspected, extended, and self-hosted under the terms of the license. This version will be ready to deploy to a hosting service for private use. Developers may also adapt it for general use. Users' financial data is not part of the public source code.

## 2. Problems to solve

- Recording transactions in a spreadsheet requires too many steps, especially when spending money in everyday situations.
- Managing shared funds requires consistent ownership and transaction allocation calculations. Manual formulas are prone to errors or breakage.
- Budgets, balances, savings goals, and reports are often scattered, making it difficult to monitor finances in one place.
- Personal and group finances need to remain separate, while group members need access to the same up-to-date information.

## 3. Goals, target users, and scope

**Target users:** Individuals who manage personal finances, as well as couples, families, friends, and small groups who manage shared funds. The first release is intended for the owner and invited users; others may self-host the app and develop their own features.

**Initial release goals:** Support daily transaction recording, automatic balance calculations, budgets, savings goals, fund allocations, monthly and annual reports, multi-user collaboration, and tracking debts and repayments between members with reminders. AI model integration is included in the application scope to help users find financial information and act on requests related to savings goals, such as creating a savings wallet for a MacBook purchase. AI integration will be developed last; fine-tuning has not yet been decided and is not a prerequisite. The only target platforms are Android and iOS, with online synchronization between them. The intended outcome is a usable app with real accounts and persistent data, not merely a mockup or prototype.

**Outside the initial release scope:** A web app, automatic bank and e-wallet integrations, actual money transfers, bill payments, investments, loan management, investment recommendations, and receipt OCR. This project will not offer Windows or macOS app versions; other developers may build them independently from the source code. Support for multiple currencies within a single workspace may be evaluated once the need has been established. There is no commitment to a web release at this stage.

## 4. Product structure and navigation

### Home

An overview of the total balance and each member's contribution, income, expenses, net cash flow, remaining budget, nearest savings goal, balance trends, and largest expense categories. Period and workspace selectors must be easy to find.

### Transactions

A transaction list with search, filters, and an easily accessible add button. The primary flow is: choose income or expense → amount → category → owner or allocation → save. The date defaults to today; a description is optional. The Debt subtab displays debts between members, outstanding balances, repayment records, and reminders.

### Agents

Agents occupies the middle tab in the bottom navigation. Users can access the AI chatbot through this tab to search and understand financial data in the selected workspace. Users can also request the creation of a savings wallet, for example to purchase a MacBook. The chatbot asks for the necessary details and displays the result in Goals. Data access is subject to workspace permissions, and the user reviews and confirms the details before the wallet is created. If AI has not been enabled, users can configure their API key without losing access to manual financial features.

### Planning

Planning groups two financial planning features into one tab, with Goals and Budget subtabs.

#### Goals

A list of savings goals showing the target amount, allocated funds, goal owner, percentage achieved, and unallocated balance.

#### Budget

Budget limits by category and period, actual expenses, remaining budget, percentage used, and visual warnings when a budget is exceeded.

### Reports

Monthly, annual, member-level, and category-level summaries; balance and cash flow charts; filters and exports. Users can reconcile their recorded balance against the actual bank account balance.

### Settings & Workspace

User account, personal and shared workspaces, members, access permissions, categories, currency, reporting periods, data exports, and privacy settings.

## 5. Functional requirements

**FR-01 • Accounts and synchronization (P0).** Users can register, sign in, sign out, and regain access to their account data from another device. Failed save attempts must be made clear; a transaction must not appear saved before the server confirms success.

**FR-02 • Workspaces (P0).** Each account may have one or more personal or shared workspaces. Members may only view workspaces they own or belong to. Owners can invite members, manage roles, revoke access, and transfer ownership. Users can switch workspaces without mixing data.

**FR-03 • Transactions (P0).** Create, view, edit, and cancel transactions with a date, type (income or expense), positive amount, category, description, and relevant parties. Validate amounts and categories in both the app and the server. A transaction must be recorded only once, including when a request is retried. Only the transaction creator, who must have editing permission, may edit or cancel that transaction; this rule also applies when another member is the Owner. Record the creator and change history for auditing. The backend must reject requests to modify another user's transactions.

**FR-04 • Transaction allocation (P0).** Select one or more members. Support equal splits, percentages, and specific amounts. For splits that produce repeating decimals, calculate each share to two decimal places and automatically allocate rounding differences in descending order of fractional remainders, using a stable member order to resolve equal remainders, so that the total exactly matches the transaction amount. The backend validates the sum of all shares, and the final allocation is displayed to users. A 50/50 split is one option, not a fixed rule. Transactions in a personal workspace are always attributed to its owner. For expenses paid with personal funds, support recording members' shares as debts between members in addition to the shared-fund model.

**FR-12 • Debts, repayments, and reminders (P0).** When a member pays a shared expense with personal funds, Scope can record the other members' shares as debts owed to that member. Scope records the expense and related debts separately from shared cash. A repayment made from personal funds is not a new expense and does not reduce the shared bank account balance; reports distinguish shared expenses paid with personal funds from the shared account's cash flow. Payments take place outside Scope. The debtor records a full or partial repayment, and the creditor confirms each repayment. The outstanding debt decreases after confirmation, and the debt is settled once the entire amount has been confirmed. Members can send manual reminders; automatic reminders may follow a due date or a user-selected schedule. The reminder mechanism and delivery channel will be determined during design.

**FR-05 • Balances and reconciliation (P0).** The system calculates the total balance and each member's ownership balance from opening balances and valid transactions. Users can enter an observed bank account balance to identify discrepancies. Corrections are recorded as auditable transactions rather than overwriting balances without a history.

**FR-06 • Savings goals (P0).** Create personal or shared goals, specify a target amount and allocated funds, and display progress and available unallocated funds. Allocations can be moved or released without changing the cash balance. The system warns users when allocations exceed available funds. Through Agents, users can find and understand data and ask the AI to perform available functions throughout the app, including managing transactions, allocations, balances, savings goals, budgets, reports, workspaces, and settings. For example, the AI can create a savings wallet and display it in Goals. The AI requests any necessary details, and the user reviews and confirms them before the wallet is created. Access and actions are subject to the user's workspace permissions and each feature's rules and validation.

**FR-07 • Budgets (P0).** Set monthly budgets by category. Compare them with actual spending and display the remaining amount, percentage used, and whether a budget has been exceeded. Calculations can be filtered by member or workspace.

**FR-08 • Reports (P0).** Monthly and annual dashboards display income, expenses, net cash flow, closing balance, trends, leading expense categories, and member-level details. Users can open the transactions that make up each figure. Figures in the dashboard, reports, and transaction list must be consistent when the same filters are applied.

**FR-09 • Settings and data portability (P0).** Manage categories, workspace names, period preferences, and the base currency. Export transactions, budgets, savings goals, allocations, and settings in readable formats (CSV/JSON, with summary reports in CSV). Users start with a new workspace and enter their own opening balance. The first version provides no automatic import, synchronization, or integration with Google Sheets.

**FR-10 • Additional convenience features (P1).** Recurring transactions, goal or budget reminders, receipt attachments, optional file imports, and offline mode with a synchronization queue. These are backlogged until the core features are stable. Debt reminders are part of the core functionality and are covered by the requirements for debts between members.

**FR-11 • Agents and AI integration (P0).** Users can ask natural-language questions to search and understand financial data within workspaces they are authorized to access, including transactions, balances, budgets, savings goals, and reports. Agents can execute user requests through available app functions, including transactions, allocations, balances, savings goals, budgets, reports, workspaces, and settings, subject to access permissions and feature-specific validation. If required details are missing, the AI asks the user for them. Before creating a savings wallet, present the details for the user to review and confirm; once creation succeeds, display the wallet in Goals. For example, a request to save for a MacBook may result in a savings wallet after the details have been provided and confirmed. Clearly display the result of an action or an error message. Do not claim an action succeeded before the app confirms it. Every AI action that modifies data must be reviewed and confirmed by the user before execution. AI integration is implemented last, and the need for fine-tuning will be determined after technical evaluation. Agents is optional: each user may provide their own API key for a supported model provider. All core non-AI features must remain usable without an API key, when AI is disabled, or when the AI service is unavailable. API keys must be stored securely, must not be visible to other users, and must never be logged or included in the public source code.

## 6. Core calculation rules

The first version uses the balance ownership model from the original spreadsheet concept: one shared workspace represents one real bank account used jointly, with ownership balances attributed to individual members. Savings goals are virtual allocations within the same account, not transfers to another bank account. If a member pays with personal funds, Scope records the expense and the other members' shares as debts. The shared cash balance and each member's ownership balance remain unchanged both when the expense is recorded and when the debt is repaid using personal funds.

**Total balance** = opening balance + income deposited into the workspace's shared cash − expenses paid from the workspace's shared cash.

**Member balance** = the member's opening ownership balance + their share of income deposited into shared cash − their share of expenses paid from shared cash. The sum of member balances must always equal the total balance. If a member's balance is negative, show this as information; do not silently change the allocation.

**Unallocated funds** = total balance − total funds allocated to goals. A goal allocation is not an expense and must not be deducted twice. Goal progress = allocated funds ÷ target amount × 100%. Do not divide by zero if the target is zero.

**Budget utilization** = expenses in the category during the period ÷ budget limit. Display the remaining budget after expenses, and handle cases where the limit is zero or has not been set.

Illustrative example: Member A has IDR 300,000 and member B has IDR 200,000. An IDR 80,000 expense is split 50/50, leaving A with IDR 260,000, B with IDR 160,000, and a total balance of IDR 420,000. If IDR 100,000 is allocated to a goal, the total balance remains IDR 420,000 and unallocated funds become IDR 320,000. If IDR 100,000 is split equally among three members, Scope assigns IDR 33,333.34, IDR 33,333.33, and IDR 33,333.33. The IDR 0.01 rounding difference is automatically added to one member's share, so the total is exactly IDR 100,000.

## 7. Data, access permissions, and security

**Core entities:** User, Workspace, Membership, Invitation, Category, Transaction, TransactionAllocation, Budget, SavingGoal, GoalAllocation, Reconciliation, Debt, DebtPayment, DebtReminder, and AuditEvent. Every financial record has a workspace ID. Authorization is enforced on the server based on membership.

- The Owner manages members, settings, exports, and ownership transfers. Members with editing permission can add transactions, but can only edit or cancel transactions they created themselves. Owners are also subject to this transaction ownership rule. Viewers have read access when granted. To join a team, a user enters an invitation code consisting of exactly six digits. Invitations must be limited in purpose, time-bound, and revocable.
- Personal workspaces remain private. Members of a shared workspace can see shared information and ownership balances within that workspace; they cannot access other users' personal workspaces.
- Enforce least-privilege access, secure authentication, encrypted connections, cross-workspace access testing, transaction change auditing, and tested backups and restores. Access revocation takes effect on the server and on subsequent synchronization.
- Record valid user-entered amounts exactly, up to two decimal places. Reject inputs with greater precision with a clear message rather than silently rounding them. Monetary calculations and storage must use exact decimal arithmetic or scaled integer units, not binary floating-point numbers. The two-decimal-place rule also applies to splits that produce repeating decimals. Clearly define transaction dates and report time zones. Changing reporting periods must not alter historical records.
- Real data, email addresses, credentials, tokens, bank account numbers, and the source spreadsheet must not be included in the public repository or test data. Use synthetic demo accounts and transactions. Document self-hosted setup and provide a way to delete an account or export data.

## 8. UX and proposed architecture

**Design principles:** Clean, mobile-first, easy to operate with one hand, with legible text, good contrast, and traceable financial figures. The interface is designed specifically for Android and iOS phones, taking into account different screen sizes, safe areas, keyboards, native navigation, and accessibility. The bottom navigation has five tabs, in this order: Home, Transactions, Agents, Planning, and Reports. Agents occupies the center tab; Planning contains Goals and Budget, while Debt is located within Transactions. The workspace switcher and settings through the user profile are always available.

**Visual direction:** Draw inspiration from the provided financial UI references: a simple mobile interface with a clear balance hierarchy, rounded cards grouping related information, generous spacing, simple icons, scannable transaction lists, and compact bottom navigation with a clearly indicated active tab. Place primary actions within easy reach and adapt card content to Scope's functionality. Colors, accents, typography, and light and dark modes will be defined in the visual design stage in accordance with the brand guidelines. Status colors must be accompanied by labels or icons with readable contrast and text sizes. The design must remain original and must not copy assets or logos from the references.

**Proposed architecture:** Flutter provides a single frontend codebase for Android and iOS. Both platforms use a shared Python-based backend API, with SQLite as the primary database, authentication, and workspace-scoped authorization. The backend must be self-hostable using documented components. Separate financial logic, persistence, the API, and the UI so they can be tested independently. The app is not connected to Google Sheets: it does not read from, write to, synchronize with, or depend on spreadsheets. Its database, authentication, API, hosting, and application storage are independent. The final Python backend framework and hosting provider will be selected after technical review.

**Publication:** Scope's source code is maintained in the public `scope-financial-app` repository under the MIT License. The README, setup guide, database migration documentation, testing documentation, and contribution guidelines are written in English. Ensure that the source code and commit history are free of personal data and credentials before publication. Testing and deployment with real data remain private. Android and iOS builds and signing are verified separately; public distribution through Google Play or the App Store will be decided after testing and assessing release readiness.

## 9. Acceptance criteria and evaluation metrics

**Release readiness criteria (release gate):**

- A user successfully creates a personal workspace and records income and expense transactions from a phone.
- Three demo accounts create or join a shared workspace. Transactions split equally, by percentage, and by specific amount produce exact totals. For IDR 100,000 split equally among three members, verify two shares of IDR 33,333.33 and one share of IDR 33,333.34. Their sum must be exactly IDR 100,000.
- Android and iOS devices can access the same account and display the same data after synchronization. Retries or conflicts do not create duplicate transactions or silently overwrite changes.
- Non-members, including former members, are denied access to workspace data, even through direct API calls. Members, including Owners, cannot edit or cancel transactions created by other members. Test this restriction through direct API calls as well.
- Budget, Goals, Dashboard, and Reports display consistent figures using the test data. Exports retain all values, and historical transactions remain traceable. If A pays IDR 100,000 from personal funds for A and B with a 50/50 split, record an expense of IDR 100,000 and a debt of IDR 50,000 owed by B to A. The shared cash balance remains unchanged after recording the expense and repaying the debt with personal funds, and the repayment is not counted as a new expense. Test debts, partial repayments, confirmation of each payment, outstanding balances, and manual and automatic reminders. Test the core features without an API key and when the AI service fails, as well as Agents with the user's own API key. AI actions must respect access permissions and require confirmation before changing data.
- Core user flows work on physical Android and iOS devices before each platform is declared ready for release. Test phone screen sizes, keyboards, safe areas, accessibility, and network failure or disconnection. The app must have a functioning online deployment with real accounts, persistent storage, tested data recovery, and verified installable builds and distribution paths for both platforms.

**Proposed initial pilot KPIs (targets, not achieved results):** At least 90% of transaction recording tasks completed without assistance; median time to add a simple transaction of no more than 15 seconds once users are familiar with the app; at least 80% of participants can locate the balance and remaining budget without assistance; 100% of core accounting-rule test cases pass; zero cross-workspace access leaks in security testing. Also track return usage after seven days and reasons users stop using the app.

## 10. Development stages and open decisions

1. Review and approve the PRD (Android and iOS), shared-fund model, and repository structure under the MIT License.
2. Create user flows, wireframes, a mobile design system, and interactive Android and iOS prototypes with synthetic data. Define the architecture, API contracts, and testing strategy before implementation.
3. Build authentication, workspaces, the database, transactions, and the calculation engine. Prioritize automated testing.
4. Implement the main interfaces, budgets, savings goals, reports and exports, as well as debts, repayments, and reminders.
5. Implement AI integration after the other app features. Conduct security testing, Android and iOS testing and cross-platform synchronization testing, a limited pilot using synthetic data, and improvements. Then deploy a fully functioning backend and app. Once the release readiness criteria are met, prepare distribution builds for each platform.

**Open decisions:** The Python backend framework and hosting provider; minimum Android and iOS versions; release order and distribution paths for both platforms; reminder mechanisms and channels; and onboarding for entering new opening balances. Do not copy historical financial data or publish sensitive data before verifying access controls, backups, licensing, and security. SQLite is the proposed primary database; AI fine-tuning has not yet been decided.
