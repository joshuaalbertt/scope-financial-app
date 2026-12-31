from fractions import Fraction
from typing import Annotated, Literal

from pydantic import Field

from ..common import Body, check
from ..workspaces import minor

MAX = 2**63 - 1
Id = Annotated[int, Field(strict=True, gt=0, le=MAX)]
Value = Annotated[str, Field(pattern=r"^[0-9]{1,17}(\.[0-9]{1,12})?$", max_length=30)]
Signed = Annotated[str, Field(pattern=r"^-?[0-9]{1,17}(\.[0-9]{1,2})?$", max_length=21)]


def bounded(n):
    check(type(n) is int and -MAX <= n <= MAX, 422, "amount_out_of_range")
    return n


def signed(s):
    return (-1 if s.startswith("-") else 1) * minor(s.removeprefix("-"))


def positive(s):
    n = minor(s)
    check(n > 0, 422, "positive_amount_required")
    return n


def distribute(amount, weights):
    total = sum(weights.values())
    check(total > 0 and all(v >= 0 for v in weights.values()), 422, "invalid_weights")
    parts = {i: divmod(amount * v, total) for i, v in weights.items()}
    shares = {i: int(q) for i, (q, _) in parts.items()}
    order = sorted(parts, key=lambda i: (-parts[i][1], i))
    for i in order[: amount - sum(shares.values())]:
        shares[i] += 1
    return shares


class Split(Body):
    method: Literal["equal", "percentage", "fixed"]
    membership_ids: list[Id] = Field(min_length=1)
    values: list[Value] | None = None

    def calculate(self, n):
        ids = self.membership_ids
        check(len(set(ids)) == len(ids), 422, "duplicate_member")
        if self.method == "equal":
            check(self.values is None, 422, "unexpected_weights")
            return distribute(n, dict.fromkeys(ids, 1))
        check(self.values and len(ids) == len(self.values), 422, "missing_weights")
        if self.method == "fixed":
            check(all(len(x.partition(".")[2]) <= 2 for x in self.values), 422, "invalid_precision")
            parts = dict(zip(ids, map(minor, self.values), strict=True))
            check(sum(parts.values()) == n, 422, "split_mismatch")
            return parts
        weights = dict(zip(ids, map(Fraction, self.values), strict=True))
        check(
            sum(weights.values()) == 100 and all(v > 0 for v in weights.values()),
            422,
            "percentage_mismatch",
        )
        return distribute(n, weights)


def usage(n, limit):
    if not limit:
        return None
    basis = abs(n) * 10000
    rounded = (basis + limit // 2) // limit
    return f"{'-' if n < 0 and rounded else ''}{rounded // 100}.{rounded % 100:02d}"
