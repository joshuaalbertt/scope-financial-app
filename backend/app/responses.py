"""Public API response shapes. Optional keys distinguish redacted data from explicit nulls."""

from typing import Annotated, Literal

from pydantic import StringConstraints, with_config
from typing_extensions import NotRequired, TypedDict

Amount = Annotated[str, StringConstraints(pattern=r"^-?[0-9]+\.[0-9]{2}$")]


@with_config(extra="forbid")
class Record(TypedDict):
    """An extra field is a contract violation, including for downloaded reports."""


class Error(Record):
    code: str
    request_id: str
    fields: NotRequired[list[str]]


class Health(Record):
    status: Literal["ok"]
    revision: str


class Identified(Record):
    id: int


class Registration(Identified):
    invitation_token: str
    expires_at: int


class Revoked(Record):
    revoked: Literal[True]


class SessionToken(Record):
    access_token: str
    token_type: Literal["bearer"]
    expires_at: int


class Recovery(Record):
    recovery_code: str


class Registered(SessionToken, Recovery, Identified):
    pass


class LoginRequired(Record):
    login_required: Literal[True]


class SessionInfo(Identified):
    created_at: int
    last_seen_at: int
    expires_at: int
    current_session: Literal[0, 1]


class Profile(Identified):
    email: str
    username: str
    display_name: str
    bio: str | None
    admin: Literal[0, 1]


class Deleted(Record):
    deleted: Literal[True]


class Saved(Record):
    saved: Literal[True]


class WorkspaceInfo(Record):
    name: str
    currency: str
    kind: str
    timezone: str


class Workspace(Identified, WorkspaceInfo):
    role: str
    membership_id: int
    version: int
    permissions: list[str]
    opening_balance: Amount
    opening_date: str
    balance: Amount
    my_balance: Amount


class Member(Identified):
    display_name: str
    role: str
    status: str
    balance: Amount
    permissions: list[str] | None


class Granted(Record):
    version: int
    permissions: list[str]


class Invitation(Identified):
    role: str
    expires_at: int


class NewInvitation(Invitation):
    code: str
    workspace_id: int


class Ended(Record):
    status: str
    version: int


class OwnerChange(Record):
    version: int
    owner_id: int


class Closed(Record):
    closed: Literal[True]


class MemberFunds(Record):
    membership_id: int
    balance: Amount
    allocated: Amount
    unallocated: Amount
    shortfall: Amount


class Funds(Record):
    balance: Amount
    allocated: Amount
    unallocated: Amount
    members: list[MemberFunds]
    shortfalls: list[MemberFunds]


class Balance(Funds):
    currency: str


class CategoryName(Identified):
    name: str
    direction: str


class Category(CategoryName):
    version: int


class ExportCategory(CategoryName):
    archived_at: int | None


class CategoryInfo(Category):
    archived_at: int | None


class Renamed(Identified):
    name: str
    version: int


class Archived(Identified):
    archived: Literal[True]


class Removed(Identified, Deleted):
    pass


class Status(Identified):
    status: str


class Share(Record):
    membership_id: int
    amount: Amount
    ownership: Amount


class PreviewShare(Share):
    owed: Amount


class Allocation(Share):
    expense: Amount
    income: Amount


class EntryTotals(Record):
    amount: Amount
    currency: str
    cash_delta: Amount


class Preview(EntryTotals):
    allocations: list[PreviewShare]


class Entry(EntryTotals, Identified):
    kind: str
    category_id: int | None
    business_date: str
    creator_membership_id: int
    payer: int | None
    description: str | None
    related_transaction_id: int | None
    version: int
    status: str


class Transaction(Entry):
    allocations: list[Allocation]


class Posted(Transaction):
    shortfalls: list[MemberFunds]


class Revision(Transaction):
    actor: int
    reason: str | None
    created_at: int


class Dispute(Status):
    workspace_id: int
    transaction_id: int
    raised_by: int
    reason: str
    resolution: str | None
    resolved_by: int | None
    created_at: int
    resolved_at: int | None


class Detail(Transaction):
    revisions: list[Revision]
    disputes: list[Dispute]
    linked_ids: list[int]


class History(Record):
    items: list[Transaction]
    next_cursor: str | None


class Reconciliation(Identified):
    recorded: Amount
    observed: Amount
    difference: Amount
    currency: str


class Destination(Identified):
    name: str
    currency: str


class TransferPreview(Record):
    source: str
    destination: str
    currency: str
    business_date: str
    principal: Amount
    fee: Amount
    total_outflow: Amount


class Transfer(Identified):
    source: Posted
    destination: Posted
    fee: Posted | None
    total_outflow: Amount


class VisibleTransfer(Record):
    transaction_id: int
    business_date: str
    kind: str
    principal: Amount
    currency: str
    other_workspace: NotRequired[int]
    other_name: NotRequired[str]
    other_transaction: NotRequired[int]
    fee_transaction: NotRequired[int]


class Obligation(Record):
    transaction_id: int
    creditor: int
    debtor: int
    original: Amount
    adjusted: Amount
    confirmed: Amount
    pending: Amount
    outstanding: Amount
    reversed_from: int | None
    status: str


class Debt(Obligation, Identified):
    created_by_transaction_id: int


class Direction(Record):
    membership_id: int
    you_owe: Amount
    you_are_owed: Amount


class Debts(Record):
    currency: str
    items: list[Debt]
    by_member: list[Direction]


class Payment(Status):
    debt_id: int
    amount: Amount
    submitted_by: int
    payment_date: str
    decided_by: int | None
    decided_at: int | None
    rejection_reason: str | None


class Adjustment(Record):
    delta: Amount
    transaction_id: int
    reason: str


class DebtDetail(Debt):
    currency: str
    payments: list[Payment]
    adjustments: list[Adjustment]


class Claim(Identified):
    debt: Debt


class Decision(Claim):
    status: str


class Reminder(Status):
    due_at: int


class Scheduled(Reminder):
    processed_at: int | None


class Notification(Identified):
    workspace_id: int
    type: str
    related_id: int
    created_at: int
    read_at: int | None
    lock_screen: str


class Seen(Identified):
    read: Literal[True]


class RefundPreview(EntryTotals):
    allocations: list[Allocation]
    debts: NotRequired[list[Obligation]]


class Adjusted(Posted):
    debts: NotRequired[list[Debt]]


class Contribution(Record):
    membership_id: int
    allocated: Amount


class GoalSummary(Identified):
    title: str
    scope: str
    owner: int | None
    status: str
    version: int
    currency: str
    icon_key: str | None
    color_key: str | None
    target: Amount
    target_date: str | None
    allocated: Amount
    progress_percent: Amount | None
    past_due: bool


class Goal(GoalSummary):
    my_allocation: Amount
    contributions: list[Contribution]


class Movement(Record):
    membership_id: int
    delta: Amount
    created_at: int
    reason: str


class GoalAction(Movement):
    actor: int


class GoalDetail(Goal):
    history: list[GoalAction]


class GoalResult(Goal):
    balances: Funds


class GoalPreview(Record):
    goal: str
    membership_id: int
    currency: str
    cash: Amount
    before: Amount
    after: Amount
    allocation_before: Amount
    allocation_after: Amount


class Reallocated(Record):
    source: GoalResult
    destination: GoalResult


class Usage(Record):
    spent: Amount
    limit: Amount | None
    remaining: Amount | None
    usage_percent: Amount | None
    exceeded: bool


class Budget(Identified, Usage):
    title: str
    currency: str
    category_id: int
    membership_id: int | None
    scope: str
    version: int
    status: str
    year: int
    month: int
    icon_key: str | None
    color_key: str | None


class Periods(Record):
    current: str
    months: list[str]
    years: list[int]


class Flow(Record):
    income: Amount
    expense: Amount
    movement: Amount


class Trend(Flow):
    period: str


class ReportEntry(Identified, Flow):
    kind: str
    business_date: str
    category_id: int | None
    category: str | None
    description: str | None


class ReportMember(Flow):
    membership_id: int
    starting: Amount
    opening: Amount
    ending: Amount


class ReportCategory(Usage):
    category_id: int | None
    category: str


class Window(Record):
    currency: str
    member: int | None
    start: str
    end: str


class Home(Window):
    empty: bool
    income: Amount
    expense: Amount
    net_cash_flow: Amount
    ending_balance: Amount
    budget_left: Amount | None


class ReportSummary(Home):
    workspace_id: int
    starting_balance: Amount
    opening: Amount
    transfer_in: Amount
    transfer_out: Amount
    refunds: Amount
    confirmed_private_payments: Amount
    reconciliation: Amount


class Report(ReportSummary):
    members: list[ReportMember]
    trends: list[Trend]
    top_categories: list[ReportCategory]
    categories: list[ReportCategory]
    top_transactions: list[ReportEntry]


class Breakdown(Record):
    currency: str
    items: list[ReportEntry]


class ExportAllocation(Allocation):
    transaction_id: int


class ExportMovement(Movement):
    goal_id: int


class ExportAdjustment(Adjustment):
    debt_id: int


class ExportData(Record):
    transactions: NotRequired[list[Entry]]
    allocations: NotRequired[list[ExportAllocation]]
    budgets: NotRequired[list[Budget]]
    contributions: NotRequired[list[ExportMovement]]
    goals: NotRequired[list[GoalSummary]]
    debts: NotRequired[list[Debt]]
    payments: NotRequired[list[Payment]]
    adjustments: NotRequired[list[ExportAdjustment]]
    settings: NotRequired[list[WorkspaceInfo]]
    categories: NotRequired[list[ExportCategory]]
    transfers: NotRequired[list[VisibleTransfer]]
    reports: NotRequired[list[ReportSummary]]
    report_members: NotRequired[list[ReportMember]]
    report_categories: NotRequired[list[ReportCategory]]
    trends: NotRequired[list[Trend]]


class ExportScope(Window):
    workspace_id: int
    format: str
    dataset: str


class ExportPreview(ExportScope):
    counts: dict[str, int]
    sample: ExportData


class Export(ExportScope):
    data: ExportData
