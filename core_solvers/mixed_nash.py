"""Reusable 2-player Mixed (and Pure) Nash Equilibrium solver via Support Enumeration.

Expected Data Structures:
- `rows`: `tuple[str, ...]` of Player 1's pure actions.
- `cols`: `tuple[str, ...]` of Player 2's pure actions.
- `matrix`: `dict[tuple[str, str], tuple[int | float | Fraction, int | float | Fraction]]`
  mapping `(r, c) -> (u1, u2)`.

Simplifications & Required Conditions:
- Finite 2-player strategic-form game (linear indifference equations; N >= 3 is nonlinear).
- Non-degenerate game with equal support sizes `|I| == |J| == k` and invertible linear
  systems (degenerate continua / unequal supports are flagged in `warnings`).
- Small to moderate action counts `(m, n)`, since checking all equal-sized support pairs
  scales as `C(m + n, m) - 1`. Optional IEDS pre-processing shrinks the game first.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from typing import Sequence

PayoffNumber = int | float | Fraction
Bimatrix = dict[tuple[str, str], tuple[PayoffNumber, PayoffNumber]]
FractionMatrix = dict[tuple[str, str], tuple[Fraction, Fraction]]


@dataclass(frozen=True)
class NashEquilibrium:
    """Exact Nash equilibrium for a 2-player finite game."""

    support_1: tuple[str, ...]
    support_2: tuple[str, ...]
    sigma_1: dict[str, Fraction]
    sigma_2: dict[str, Fraction]
    payoff_1: Fraction
    payoff_2: Fraction
    is_pure: bool


@dataclass(frozen=True)
class SolverReport:
    """Structured output from `find_nash_equilibria_2p`, including diagnostics."""

    equilibria: list[NashEquilibrium]
    surviving_rows: tuple[str, ...]
    surviving_cols: tuple[str, ...]
    support_pairs_checked: int
    degenerate_supports: list[tuple[tuple[str, ...], tuple[str, ...], str]]
    warnings: list[str]


def _to_fraction(value: PayoffNumber) -> Fraction:
    """Convert int, float, or Fraction into an exact Fraction without float drift."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    return Fraction(str(value))


def to_fraction_matrix(
    matrix: Bimatrix,
    rows: Sequence[str],
    cols: Sequence[str],
) -> FractionMatrix:
    """Validate completeness of `matrix` and convert all payoffs to exact Fractions."""
    frac_matrix: FractionMatrix = {}
    for r in rows:
        for c in cols:
            if (r, c) not in matrix:
                raise KeyError(f"Missing payoff entry for action profile ({r!r}, {c!r}).")
            u1, u2 = matrix[(r, c)]
            frac_matrix[(r, c)] = (_to_fraction(u1), _to_fraction(u2))
    return frac_matrix


def eliminate_strictly_dominated_2p(
    matrix: FractionMatrix,
    rows: Sequence[str],
    cols: Sequence[str],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Run pure-strategy IEDS to shrink the game before enumerating supports.

    A strictly dominated pure action can never receive positive probability in any
    Nash equilibrium, so removing it preserves the exact set of Nash equilibria.
    """
    active_rows = list(rows)
    active_cols = list(cols)

    while True:
        changed = False

        # Check Player 1 rows
        remove_rows = []
        for r in active_rows:
            for alt_r in active_rows:
                if r == alt_r:
                    continue
                if all(matrix[(alt_r, c)][0] > matrix[(r, c)][0] for c in active_cols):
                    remove_rows.append(r)
                    break
        for r in remove_rows:
            active_rows.remove(r)
            changed = True

        # Check Player 2 columns
        remove_cols = []
        for c in active_cols:
            for alt_c in active_cols:
                if c == alt_c:
                    continue
                if all(matrix[(r, alt_c)][1] > matrix[(r, c)][1] for r in active_rows):
                    remove_cols.append(c)
                    break
        for c in remove_cols:
            active_cols.remove(c)
            changed = True

        if not changed:
            break

    return tuple(active_rows), tuple(active_cols)


def solve_linear_system(
    a_matrix: list[list[Fraction]],
    b_vec: list[Fraction],
) -> tuple[str, list[Fraction] | None]:
    """Solve `A x = b` exactly via Gauss-Jordan elimination over `Fraction`.

    Returns:
        - `("unique", solution)` if a single exact solution exists.
        - `("inconsistent", None)` if no solution exists.
        - `("degenerate", None)` if infinitely many solutions exist (rank < n).
    """
    n = len(b_vec)
    aug = [row[:] + [b_vec[idx]] for idx, row in enumerate(a_matrix)]

    pivot_row = 0
    for col in range(n):
        pivot = None
        for r in range(pivot_row, n):
            if aug[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            continue

        aug[pivot_row], aug[pivot] = aug[pivot], aug[pivot_row]
        pivot_val = aug[pivot_row][col]
        aug[pivot_row] = [val / pivot_val for val in aug[pivot_row]]

        for r in range(n):
            if r != pivot_row and aug[r][col] != 0:
                factor = aug[r][col]
                aug[r] = [
                    aug[r][c] - factor * aug[pivot_row][c] for c in range(n + 1)
                ]

        pivot_row += 1

    # Any row of all zeros in A with a non-zero RHS means no solution exists
    for r in range(pivot_row, n):
        if aug[r][n] != 0:
            return "inconsistent", None

    # Consistent but fewer pivots than unknowns -> infinitely many solutions (degenerate)
    if pivot_row < n:
        return "degenerate", None

    solution = [aug[r][n] for r in range(n)]
    return "unique", solution


def solve_indifference(
    matrix: FractionMatrix,
    own_support: tuple[str, ...],
    opp_support: tuple[str, ...],
    indifferent_player: int,
) -> tuple[str, dict[str, Fraction] | None, Fraction | None]:
    """Find the opponent's mixed strategy on `opp_support` making `indifferent_player` indifferent.

    Unknowns: `[opp_prob_0, ..., opp_prob_{k-1}, v_i]` where `k = len(own_support) == len(opp_support)`.
    Equations:
      - For each `own_act` in `own_support`: `sum(u_i * opp_prob) - v_i = 0`
      - Probability normalization: `sum(opp_prob) = 1`
    """
    k = len(own_support)
    idx = indifferent_player - 1

    a_matrix: list[list[Fraction]] = []
    b_vec: list[Fraction] = []

    for own_act in own_support:
        row: list[Fraction] = []
        for opp_act in opp_support:
            cell = (own_act, opp_act) if indifferent_player == 1 else (opp_act, own_act)
            row.append(matrix[cell][idx])
        row.append(Fraction(-1))  # coefficient for -v_i
        a_matrix.append(row)
        b_vec.append(Fraction(0))

    # Normalization equation: sum of opponent probabilities = 1
    a_matrix.append([Fraction(1)] * k + [Fraction(0)])
    b_vec.append(Fraction(1))

    status, sol = solve_linear_system(a_matrix, b_vec)
    if status != "unique" or sol is None:
        return status, None, None

    opp_probs = {opp_act: sol[pos] for pos, opp_act in enumerate(opp_support)}
    expected_v = sol[k]
    return "unique", opp_probs, expected_v


def check_best_response(
    matrix: FractionMatrix,
    own_actions: Sequence[str],
    own_support: tuple[str, ...],
    opp_strategy: dict[str, Fraction],
    expected_v: Fraction,
    player: int,
) -> tuple[bool, list[str]]:
    """Verify no action outside `own_support` strictly beats `expected_v`.

    Also returns any actions *outside* the support that tie `expected_v`, which
    signals potential game degeneracy (extra best responses outside the support).
    """
    idx = player - 1
    support_set = set(own_support)
    tied_outside: list[str] = []

    for act in own_actions:
        if act in support_set:
            continue
        payoff = Fraction(0)
        for opp_act, prob in opp_strategy.items():
            cell = (act, opp_act) if player == 1 else (opp_act, act)
            payoff += prob * matrix[cell][idx]

        if payoff > expected_v:
            return False, []
        if payoff == expected_v:
            tied_outside.append(act)

    return True, tied_outside


def _expand_full_strategy(
    all_actions: Sequence[str],
    support_probs: dict[str, Fraction],
) -> dict[str, Fraction]:
    """Fill in `Fraction(0)` for actions outside the active support."""
    return {act: support_probs.get(act, Fraction(0)) for act in all_actions}


def find_nash_equilibria_2p(
    matrix: Bimatrix,
    rows: Sequence[str],
    cols: Sequence[str],
    use_ieds: bool = True,
) -> SolverReport:
    """Find all isolated equal-support Pure and Mixed Nash Equilibria of a 2-player game.

    Args:
        matrix: Dict mapping `(row_action, col_action) -> (u1, u2)`.
        rows: Ordered sequence of Player 1's pure actions.
        cols: Ordered sequence of Player 2's pure actions.
        use_ieds: If True, eliminates strictly dominated pure actions first to
            reduce the number of support combinations.

    Returns:
        `SolverReport` with exact `NashEquilibrium` objects and degeneracy diagnostics.
    """
    if not rows or not cols:
        raise ValueError("Both players must have at least one available action.")

    full_rows = tuple(rows)
    full_cols = tuple(cols)
    frac_matrix = to_fraction_matrix(matrix, full_rows, full_cols)

    if use_ieds:
        active_rows, active_cols = eliminate_strictly_dominated_2p(
            frac_matrix, full_rows, full_cols
        )
    else:
        active_rows, active_cols = full_rows, full_cols

    equilibria: list[NashEquilibrium] = []
    degenerate_supports: list[tuple[tuple[str, ...], tuple[str, ...], str]] = []
    warnings: list[str] = []
    support_pairs_checked = 0

    max_k = min(len(active_rows), len(active_cols))

    for k in range(1, max_k + 1):
        for supp_1 in combinations(active_rows, k):
            for supp_2 in combinations(active_cols, k):
                support_pairs_checked += 1

                # 1. Solve for Player 2's mix making Player 1 indifferent on supp_1
                status_2, probs_2, v1 = solve_indifference(
                    frac_matrix, supp_1, supp_2, indifferent_player=1
                )
                if status_2 == "degenerate":
                    degenerate_supports.append(
                        (supp_1, supp_2, "Underdetermined indifference system for Player 1")
                    )
                    continue
                if status_2 != "unique" or probs_2 is None or v1 is None:
                    continue

                # Require strict interior positivity on the chosen support
                if any(p <= 0 for p in probs_2.values()):
                    continue

                # 2. Solve for Player 1's mix making Player 2 indifferent on supp_2
                status_1, probs_1, v2 = solve_indifference(
                    frac_matrix, supp_2, supp_1, indifferent_player=2
                )
                if status_1 == "degenerate":
                    degenerate_supports.append(
                        (supp_1, supp_2, "Underdetermined indifference system for Player 2")
                    )
                    continue
                if status_1 != "unique" or probs_1 is None or v2 is None:
                    continue

                if any(p <= 0 for p in probs_1.values()):
                    continue

                # 3. Verify neither player has a profitable deviation outside their support
                ok_1, tied_1 = check_best_response(
                    frac_matrix, full_rows, supp_1, probs_2, v1, player=1
                )
                if not ok_1:
                    continue

                ok_2, tied_2 = check_best_response(
                    frac_matrix, full_cols, supp_2, probs_1, v2, player=2
                )
                if not ok_2:
                    continue

                if tied_1 or tied_2:
                    detail = (
                        f"Tied outside best response(s): P1={tied_1}, P2={tied_2} "
                        "(game may be degenerate with a continuum of equilibria)"
                    )
                    degenerate_supports.append((supp_1, supp_2, detail))

                equilibria.append(
                    NashEquilibrium(
                        support_1=supp_1,
                        support_2=supp_2,
                        sigma_1=_expand_full_strategy(full_rows, probs_1),
                        sigma_2=_expand_full_strategy(full_cols, probs_2),
                        payoff_1=v1,
                        payoff_2=v2,
                        is_pure=(k == 1),
                    )
                )

    if degenerate_supports:
        warnings.append(
            "Degeneracy detected: this simplified equal-support solver only returns "
            "isolated solutions and may omit continua or unequal-support equilibria."
        )

    return SolverReport(
        equilibria=equilibria,
        surviving_rows=active_rows,
        surviving_cols=active_cols,
        support_pairs_checked=support_pairs_checked,
        degenerate_supports=degenerate_supports,
        warnings=warnings,
    )


def format_strategy(strategy: dict[str, Fraction]) -> str:
    """Format a strategy dict cleanly with exact rational fractions."""
    parts = [f"{act}: {prob}" for act, prob in strategy.items()]
    return "{" + ", ".join(parts) + "}"
