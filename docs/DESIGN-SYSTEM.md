# Scope mobile design system

Phase 4A · Android and iOS · Final design decisions

Use this guide to translate the approved [Scope design](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q) into shared Flutter components. The first task for a reader is to identify the screen, its workspace and the financial state it represents. Then select the component, typography and semantic colors below.

| Evidence | How to read it |
| --- | --- |
| Measured | Values read from the Figma file at review time. Samples cover both mobile pages, each with 188 top-level children. Measurements describe specific layers. They are not universal constraints. |
| Required | Product and domain behavior from the [PRD](PRD.md), [TDD](TDD.md), [Glossary](../GLOSSARY.md) and [alignment register](UI-ALIGNMENT.md) based on `24ccfa8` with the Phase 4A naming and accessibility updates. These govern permissions, arithmetic, state and terminology. |
| Proposed | Flutter mappings, accessibility targets and test cases for engineering review. No Flutter build or native test is implied. |

## 1. Screen index

Measured. Follow the links to inspect the source frames. For overlays, enter through their parent flow to initialize the workspace and selection. Prototype values, example periods and slot counts are fixtures.

| Surface | Android | iOS | Inspect |
| --- | --- | --- | --- |
| Home | [17:2](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=17-2) | [18:28](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=18-28) | Cash, period, Budget left and navigation |
| Dark Home | [20:3411](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-3411) | [20:2885](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-2885) | Inverted surfaces and hierarchy |
| Activity | [20:360](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-360) | [20:22](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-22) | List, search, filters and Debts |
| New transaction | [20:757](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-757) | [20:1141](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-1141) | Amount, keypad and review |
| Failed save | [187:133](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=187-133) | [187:358](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=187-358) | Retained input and retry |
| Debts | [227:104](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=227-104) | [227:343](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=227-343) | Direction and person totals |
| Agents | [20:455](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-455) | [20:117](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-117) | Chat and Works |
| Planning | [20:523](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-523) | [20:185](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-185) | Goals and allocation |
| Goal form | [240:231](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=240-231) | [240:559](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=240-559) | Target and initial allocation |
| Budget form | [240:84](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=240-84) | [240:440](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=240-440) | Limit, category and period |
| Reports | [20:601](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-601) | [20:263](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-263) | Category and cash flow charts |
| Report period | [109:474](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=109-474) | [109:162](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=109-162) | Bottom sheet and period controls |
| Settings | [20:3332](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-3332) | [20:2806](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=20-2806) | Personal settings and preferences |
| Privacy | [285:84](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=285-84) | [285:224](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=285-224) | Lock screen preview |
| Login | [231:82](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=231-82) | [231:484](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=231-484) | Fields and scrollable actions |
| Welcome | [176:83](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=176-83) | [176:206](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=176-206) | Split lockup, headline and CTA |
| Opening balance | [302:87](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=302-87) | [302:262](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=302-262) | Manual opening entry |
| Category removal | [80:358](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=80-358) | [80:162](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=80-162) | Archive or confirm deletion |
| Workspace closure | [89:285](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=89-285) | [89:162](https://www.figma.com/design/tFj93MN8epBb026ThaJc3q?node-id=89-162) | Eligibility and blocked state |

## 2. Visual foundations

### Color roles

Measured. These are opaque sRGB values from Figma variables. Prefix each path with `Scope/`. Use the role even when two light values happen to match.

| Variable | Light | Dark | Proposed use |
| --- | --- | --- | --- |
| UI/Canvas | #FFFFFF | #101010 | Screen and reversed text on Ink |
| UI/Ink | #0A0A0A | #FDFDFD | Primary text, selected controls, primary action surface |
| UI/Graphite | #515151 | #D5D5D5 | Supporting copy and field labels |
| UI/Fog | #F5F5F5 | #202020 | Neutral input and group surfaces |
| UI/Tint | #EDEDED | #303030 | Subtle emphasis within a group |
| UI/Border Strong | #858585 | #858585 | Essential input boundaries at rest |
| UI/Focus | #0A0A0A | #FDFDFD | Focused input outline |
| UI/Line | #E5E5E5 | #5C5C5C | Decorative separation |
| UI/Track | #D7D7D7 | #757575 | Neutral control tracks |
| UI/Alert | #B3261E | #FF9289 | Destructive action or problem with a text label |
| Charts/Income | #007967 | #51D9BB | Inflow series and legend |
| Charts/Expenses | #BD510C | #FFAA65 | Outflow series and legend |
| Indicators/Track | #E5E5E5 | #3D3D3D | Background for category progress |

Measured category indicator pairs, under `Scope/Indicators/`. The variable suffix identifies the original color family. Read the actual mode value, especially for orange.

| Suffix | Light | Dark |
| --- | --- | --- |
| 136-88-232 | #8858E8 | #A079ED |
| 24-127-205 | #187FCD | #4095D6 |
| 9-135-94 | #09875E | #3A9F7E |
| 205-93-24 | #C85B17 | #D5753B |
| 87-101-111 | #57656F | #858F97 |
| 189-66-107 | #BD426B | #CD7190 |

Required. Keep the interface predominantly monochrome. A custom Goal or Budget accent belongs to that item. Preserve the global category and make overspending and shortfalls explicit regardless of accent. Use direction, signs and labels alongside color. An expense is ordinary activity and does not imply failure.

Proposed. Map Canvas and Ink to surface and on-surface roles. Put financial colors and category pairs in a typed ThemeExtension with separate light and dark values. Keep category-to-color associations stable across list, chart and drilldown.

### Type and icons

Measured. Inter, with sizes and line heights in Figma pixels. Tracking is a percentage of the font size. Role names below are proposed aliases. The last row is sampled on Android.

| Role and sample | Weight | Size / line | Tracking |
| --- | --- | --- | --- |
| Welcome headline, Android | Medium 500 | 42 / 46 | −4% |
| Welcome headline, iOS | Medium 500 | 46 / 49 | −4% |
| Home cash amount | Semi Bold 600 | 35 / 46 | −3% |
| Login welcome heading | Semi Bold 600 | 26 / 35 | −3% |
| Home section heading | Semi Bold 600 | 17 / 23 | −2% |
| New transaction app bar | Medium 500 | 17 / 23 | −1% |
| Welcome description | Regular 400 | 16 / 23 | −1% |
| Home cash label | Medium 500 | 15 / 20 | −2% |
| Period and login field label | Medium 500 | 13 / 17 | −1% |
| Bottom navigation label | Medium 500 | 12 / 16 | −1.5% |

Measured. The Android navigation uses Material Icons Round at 21–22 px. Planning uses Material Symbols Rounded, including a 19 px item glyph. Welcome uses the approved Split mark with the Scope wordmark.

Proposed. Bundle approved Inter weights and check font licensing before distribution. Map font size to logical pixels at base scale, line height to line ÷ size, and tracking to size × percentage ÷ 100. For the cash amount this gives 35, 46/35 and −1.05. Respect user text scaling. Test actual glyph bounds in both languages. Use semantic icon identifiers and a verified vector mapping for both icon families. Keep the approved logo geometry, including the split. Do not ship prototype font codepoints as readable labels.

### Space, shape and elevation

Measured examples. Login uses 20 side padding and 12 between content items. Welcome uses 24 side padding. The keypad uses 8 between keys. The Planning details group has four 52-high rows in 208, with 1 px dividers. The sampled login fields, main navigation, Goal card, Planning actions and report sheet have no visible layer effects.

| Surface | Height | Corner radius |
| --- | --- | --- |
| Numpad key | 51 | 16 |
| Login input | 72 | 17 |
| Planning detail group | 208 in sample | 20 |
| Goal card | 137 in sample | 22 |
| Standard primary action | 50 | 25 |
| Welcome CTA | 54 | 27 |
| Navigation container | 62 | 31 |
| Report period sheet | 492 Android, 506 iOS | 26 top, 0 bottom |

Proposed. Use local spacing roles for key gaps (8), field gaps (12), content gutters (20) and welcome gutters (24). Start flat at elevation 0. Separate surfaces with fill and spacing. Use a modal barrier for sheets, retain visible focus, and avoid implicit elevation tints that change the measured colors. Let text and error messages grow the container.

## 3. Layout and behavior

Measured Home frame geometry. Values below are reference coordinates at default scale.

| Measurement | Android | iOS |
| --- | --- | --- |
| Frame | 360 × 800 | 402 × 874 |
| Status region / header | 32 / 56 | 54 / 56 |
| Scroll area, top / height | 88 / 626 | 110 / 664 |
| Navigation, top / width | 720 / 320 | 780 / 362 |
| Space below navigation | 18 | 32 |
| Welcome action width | 312 | 354 |

Required. Keep Home, Activity, Agents, Planning and Reports in that order. Use **Activity** (English) or **Aktivitas** (Bahasa Indonesia) for the second tab and destination title. Both labels target the same **Transactions** module. Preserve transaction-specific labels for individual records and exports. Keep Budget left on Home when reordering. Put Goals and Budget under Planning, and Debts under Activity. Preserve the active tab when switching workspace and refresh its scoped data. Keep Profile, Account and Privacy separate in Settings.

Proposed Flutter translation

- Use SafeArea, LayoutBuilder and the available width after insets. Measure system bars once. Exclude the illustrated status and gesture bars from app content. At reference width, navigation width equals available width minus 40.
- Maintain independent tab history. On workspace change, invalidate stale detail routes and previous workspace data. Restore only authorized state. Back dismisses keyboard or transient UI before returning to the parent with its selection and scroll position.
- Use an inset-aware scroll view for forms. Keep the primary action near the thumb when space permits. On short screens, allow the last field, error and CTA to scroll above the keyboard. Autofocus only when typing is the main task. Avoid placing an overlay across a button.
- Use English by default and offer Bahasa Indonesia under Settings → Preferences → Language. Apply language across workspaces. Preserve user-entered names, currency, amounts and dates. Format business dates with the workspace timezone. Never parse a decorated display string as a ledger amount.

## 4. Component and state contracts

Proposed component boundaries. The behavior column applies the PRD and TDD. This is a rendering contract for future implementation. Some states have no dedicated prototype frame.

| Component family | Variants and states | Behavior to preserve |
| --- | --- | --- |
| Navigation and context | Selected, inactive, switching, load failed, access revoked | Keep a visible selected label and programmatic selected state. Show the active workspace. Never leave another workspace’s totals visible while switching. |
| Button and icon action | Primary, secondary, destructive, enabled, pressed, focused, disabled, busy | One activation per gesture. Use a single action handler. Prevent duplicate submissions. Keep a stable hit area and explain a blocked action. |
| Input and credentials | Empty, focused, filled, invalid, inactive, submitting | Labels stay visible. Associate errors with the relevant input. Mask secrets. Registration invitation, workspace invite and recovery code serve different purposes. Demo tap-to-fill is a prototype aid only. |
| Amount editor | Expense, income, manual opening balance, invalid, review | For new transactions use the keypad and single-digit backspace. Clear explicitly resets input. Preserve grouping while editing. Validate positive transaction amounts. Allow zero opening balance. |
| Financial summary | Cash, ownership, available, allocated, budget left, shortfall | Show the amount’s owner, period and unit where needed. Goal allocation reserves funds virtually. Cash stays unchanged. Opening cash belongs to the sole owner at creation or must equal the sum of authorized initial shares. Exclude it from income. |
| List row and card | Default, selected, archived, overflow, permission denied | Tap a card to inspect it. Use plus to create and the overflow menu for editing or removal. Name icon actions explicitly. Preserve historical links and restrict actions by permission. |
| Planning form | Create, prefilled edit, cancel, invalid, saving, saved | Lead with the amount. Use a tappable icon preview and grouped details. Keep Budget title separate from category, scope and period. Show source, destination and remaining funds for allocations. Cancel discards draft edits. |
| Debt and payment | You owe, you’re owed, pending, confirmed, rejected, settled | Group by person and retain item-level direction. Payer records a partial or full payment. Only creditor confirmation reduces outstanding amounts. Show rejection reason. Private repayment leaves shared cash unchanged. |
| Sheet and confirmation | Choice, date, review, blocked, cancel, confirm | Restore focus on dismissal. Archive a linked category. Confirm permanent deletion only for unused, unreferenced categories. Owner-only workspace closure requires zero cash and ownership balances, resolved debts and claims, and released allocations. Revoke invites, deny normal access and retain all history. |
| Reports and export | Monthly, annual, previous year, empty, unavailable, preview | Provide categories and transactions for Top Spending. Pair chart segments with a readable list. Distinguish no records from a failed fetch or denied access. Check export permission independently of report access. |
| Account and privacy | Profile edit, recovery, sign-out, confirmation, lock-screen preview | Return to Settings or Home without repeating the completed security flow. Keep amounts and sensitive details off lock screens by default. Keep account deletion separate from workspace closure. |
| Agents | Not configured, unavailable, Chat, Works, history, review, rejected, confirmed | Preserve manual paths. Limit context to authorized workspace data. Ask for missing inputs, preview every proposed mutation and wait for explicit confirmation. Keep provider keys out of previews, history and logs. |

### Field focus

Required and measured. Editable fields in login, registration, recovery code entry, password reset and profile editing use a 1 px inside Border Strong outline at rest. The focused field has a 2 px inside Focus outline without resizing. Keep Line for decorative separators. Preserve field labels and pair validation errors with text.

Proposed Flutter mapping. Use a shared input decoration with enabled and focused outline borders. Keep padding and corner geometry stable. Only the current input shows the focus ring. Clear it on blur, submit or exit. The prototype models selection by tap. Test hardware keyboard traversal, native blur and error announcements on devices.

### Transaction save and recovery

Required. Expose server outcomes without guessing. Keep exact amounts in the domain representation defined by the TDD. The ViewModel supplies state and permitted actions. Widgets format values and send user intents.

| State | Visible response | Next action |
| --- | --- | --- |
| Draft / review | Show category, date, workspace, amount and parties | Edit or submit once |
| Saving | Keep the review readable and announce progress | Block repeat activation |
| Confirmed | Show success only after server confirmation | Refresh affected totals and history once |
| Definite rejection | Keep entries and show a specific, actionable error | Correct the draft or return safely |
| Outcome unknown | State that saving could not be confirmed. Preserve the original payload and idempotency key | Resolve status or retry the same request. Do not create a second transaction |
| Conflict / lost access | Explain the conflict without exposing inaccessible records | Refresh authorized state before proceeding |

The failed-save prototype demonstrates a retry path. It cannot establish persistence, authorization or idempotency. Test those separately. Corrections, cancellations and refunds retain the original history.

## 5. Motion and accessibility

Measured Android interaction examples, rounded to milliseconds. These are samples, not global defaults.

| Interaction | Figma behavior | Node |
| --- | --- | --- |
| Split logo assembly | 80 ms delay, 360 ms Smart Animate, 360 ms hold, then 220 ms dissolve to Welcome | 176:82 → 233:168 → 176:83 |
| Home to Transactions | 220 ms transition | 17:2 → 20:360 |
| Review date picker | 140 ms dissolve | 20:808 |
| Budget appearance picker | 250 ms dissolve | 240:84 |
| Save warning | 250 ms Smart Animate | 187:82 → 187:133 |
| Confirmed save and successful retry | 350 ms Smart Animate | 20:808 → 20:858 and 187:133 → 187:181 |

Proposed. Bind animations to state changes. Respect reduced motion by replacing movement with immediate changes or a brief fade. Keep feedback independent of network timing. Never delay navigation to complete a press effect. Use platform feedback only when appropriate and never as the only confirmation.

Calculated color checks against Canvas, using opaque sRGB relative luminance. Ratios are rounded. These checks cover the listed pairs only.

| Pair | Light | Dark |
| --- | --- | --- |
| Income / Canvas | 5.34:1 | 10.87:1 |
| Expenses / Canvas | 4.83:1 | 10.14:1 |
| Alert / Canvas | 6.54:1 | 8.81:1 |
| Border Strong / Canvas | 3.69:1 | 5.16:1 |
| Border Strong / Fog | 3.38:1 | 4.42:1 |
| Focus / Fog | 18.16:1 | 16.02:1 |
| Line / Canvas | 1.26:1 | 2.85:1 |

Proposed accessibility targets

- Aim for at least 4.5:1 for normal text and 3:1 for large text and essential non-text indicators. Line is decorative. Add a stronger outline, label or check for a required boundary or selection. Recheck composited surfaces, disabled states and custom accents.
- Provide hit regions of at least 48 logical pixels on Android and 44 points on iOS. Expand small glyph targets without overlap. Ensure a visible keyboard focus indicator and logical reading order.
- Give TalkBack and VoiceOver the amount, currency, direction, owner and state in a meaningful order. Describe progress with a value and denominator. Announce errors and completed saves once. Avoid duplicate announcements from icons.
- Test increased text scale, long names, large amounts, dark mode, reduced motion and both languages. Wrap supporting text and grow rows before truncating. Retain full monetary values and primary actions.

## 6. Review checklist and boundaries

Proposed verification for future implementation. No check below is marked as passed by the design audit.

- [ ] Compare reference-size captures on both platforms, then exercise compact widths, short heights, large text, open keyboard and bottom gesture insets. Check both language and theme combinations.
- [ ] Enter via Welcome. Complete login, recovery and account return. Verify back and cancel with screen readers and a keyboard. Test a single tap on every primary action.
- [ ] Switch workspace from each tab. Verify selection, scope, permission changes and stale data removal. Compare a true empty state with offline, loading and denied states.
- [ ] Record an expense, backspace one digit, review and simulate an interrupted response. Verify retained input, one confirmed record and correct totals. Repeat with income and a manual zero opening balance.
- [ ] Compare cash before and after Goal allocation, confirm partial debt payment and reject another. Check overspend with a custom icon color, archived categories and blocked workspace closure.
- [ ] Check month/year changes, redacted export, private reminders and the complete manual flow without an AI provider.

Keep [the alignment register](UI-ALIGNMENT.md) authoritative for unresolved work. A-04 through A-06 cover shared Budget scope, attributable reconciliation and missing financial flows. A-07 through A-09 cover profile data, export access and Agents history. A-10 and A-11 cover target dates, demo limits, real periods and zero/shortfall behavior. A-12 concerns project setup. This guide does not settle those decisions. Record future visual changes against both platform nodes and update measured values separately from proposals.
