# Phase 4C • Figma flow coverage and acceptance checks

Reference baseline [Phase 4B](https://github.com/joshuaalbertt/scope-financial-app/commit/e2e9246), [PRD](PRD.md), [TDD](TDD.md), [UI Alignment](UI-ALIGNMENT.md) and [Design System](DESIGN-SYSTEM.md).

Step 2 supersedes the initial inventory at e2e9246. The revised design contains 215 top-level items per platform. Evidence below comes from Figma structure and sampled renders. Demo values are fixtures. Live presentation clicks, physical device behavior, authorization and persistence remain unverified.

| Flow | Coverage | Android | iOS | Existing evidence | Gap for handoff |
| --- | --- | --- | --- | --- | --- |
| Ownership balances | Reference | [20:1520](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-1520) | [20:1824](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-1824) | Member shares remain visible. Owner succession stays separate (94:434 / 94:165). | Check role changes preserve financial history and balances. |
| Inter-workspace transfer | Demo | [20:1466](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-1466) | [20:1770](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-1770) | Workspaces opens a same-currency transfer, review and receipt. | Test eligible account selection, amount entry and denial paths in implementation. |
| Dispute | Demo | [64:302](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=64-302) | [64:400](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=64-400) | Sample reasons and Open status. | Verify affected-member eligibility, saved reason and unchanged balances. |
| Refund | Demo | [64:307](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=64-307) | [64:405](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=64-405) | Separate shared example shows Rp50,000 refunded against a settled Rp200,000 bill. | Recalculate shares and verify Rp25,000 reverse debt without changing repayments. |
| Debt reminders | Partial | [227:116](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=227-116) | [227:354](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=227-354) | Send now and schedule are wired. The demo lacks a settled-balance guard. | Block settled debts at selection and dispatch. Check privacy and deduplication. |
| Opening cash | Demo | [82:346](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=82-346) | [82:162](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=82-162) | Manual IDR amount and a separate USD zero-balance example. | Verify currency lock, timezone and exact initial ownership. Joining grants zero. |
| Export | Preview | [109:485](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=109-485) | [109:173](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=109-173) | Preview binds the report period and displays a permission warning. | Check report-only denial and redaction of linked private records. |
| Agents history | Demo | [137:537](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=137-537) | [137:162](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=137-162) | Confirmation targets the active workspace’s Chat and Works flags. | Test cancel, isolation, revoked access and audit retention. |
| Goal date and capacity | Demo | [240:231](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=240-231) | [240:559](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=240-559) | No date and past-due allocation example. Four slots are a demo limit. | Check local dates, editing expired goals and more than four goals. |
| Reports | Demo | [109:474](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=109-474) | [109:162](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=109-162) | Prior year, empty, failure, zero and unset examples. | Test actual history, access denial and percentages only for positive limits. |

## Scope for handoff

- Open Home → Workspaces → Transfer between workspaces. Android 20:1466 → 318:572 → 318:599 → 318:622. iOS 20:1770 → 318:776 → 318:797 → 318:818. Check Back, Cancel and Done, then repeat from another tab. Confirm Activity → + still offers only Expense and Income.
- In the example, Personal pays Rp302,500 including a Rp2,500 fee and Together receives Rp300,000. Check the separate expense and redacted view. Reject different currencies, same workspace and access revoked after review. Verify rollback and replay per TDD §3.4.
- Keep the approved Budget selector and reconciliation deferrals recorded in the alignment register. The zero-limit rendering acceptance check remains valid under the existing Budget scope.
- Profile, Account and Privacy routes already exist. Username uniqueness, profile data handling, session revocation and shared-history preservation need implementation tests.
- Treat error, denied, cancellation and uncertain-save paths as acceptance cases alongside success. Confirm all financially relevant outcomes through the server during development.
