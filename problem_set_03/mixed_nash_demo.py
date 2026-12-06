"""Problem Set 3: Support Enumeration Solver Demo & Boundary Stress Tests.

Demonstrates the modular 2-player Mixed Nash Equilibrium solver from
`core_solvers.mixed_nash` across five scenarios:
1. Matching Pennies (2x2): Unique purely mixed equilibrium.
2. Battle of the Sexes (2x2): Two pure equilibria + one mixed equilibrium.
3. Asymmetric 3x3 with a strictly dominated action: Shows IEDS shrinking the search.
4. Rock-Paper-Scissors (3x3): Unique full-support (k=3) equilibrium with exact 1/3 fractions.
5. Degenerate 2x2 game: Demonstrates where the non-degeneracy assumption triggers a warning.
"""

from core_solvers.mixed_nash import Bimatrix, find_nash_equilibria_2p, format_strategy


def run_case(
    title: str,
    rows: tuple[str, ...],
    cols: tuple[str, ...],
    matrix: Bimatrix,
    use_ieds: bool = True,
) -> None:
    """Solve a game and print exact equilibria plus solver diagnostics."""
    print(f"=== {title} ===")
    report = find_nash_equilibria_2p(matrix, rows, cols, use_ieds=use_ieds)

    print(
        f"After IEDS ({'on' if use_ieds else 'off'}): "
        f"P1={list(report.surviving_rows)}, P2={list(report.surviving_cols)} "
        f"| Support pairs checked: {report.support_pairs_checked}"
    )

    if not report.equilibria:
        print("  No isolated equal-support Nash equilibrium found.")
    else:
        for idx, eq in enumerate(report.equilibria, start=1):
            kind = "Pure" if eq.is_pure else f"Mixed (k={len(eq.support_1)})"
            print(f"  NE #{idx} [{kind}]:")
            print(f"    sigma_1 = {format_strategy(eq.sigma_1)}")
            print(f"    sigma_2 = {format_strategy(eq.sigma_2)}")
            print(f"    Expected payoffs = ({eq.payoff_1}, {eq.payoff_2})")

    for msg in report.warnings:
        print(f"  [WARNING] {msg}")
    for supp_1, supp_2, detail in report.degenerate_supports:
        print(f"    - Support ({supp_1}, {supp_2}): {detail}")
    print()


def main() -> None:
    # 1. Matching Pennies (2x2): No pure NE, unique 50/50 mixed NE
    run_case(
        title="Case 1: Matching Pennies (2x2 - Unique Mixed NE)",
        rows=("H", "T"),
        cols=("H", "T"),
        matrix={
            ("H", "H"): (1, -1),
            ("H", "T"): (-1, 1),
            ("T", "H"): (-1, 1),
            ("T", "T"): (1, -1),
        },
    )

    # 2. Battle of the Sexes (2x2): 2 Pure NEs + 1 Mixed NE
    run_case(
        title="Case 2: Battle of the Sexes (2x2 - 2 Pure + 1 Mixed NE)",
        rows=("O", "F"),
        cols=("O", "F"),
        matrix={
            ("O", "O"): (3, 2),
            ("O", "F"): (0, 0),
            ("F", "O"): (0, 0),
            ("F", "F"): (2, 3),
        },
    )

    # 3. 3x3 Asymmetric Game with strictly dominated row 'C' and column 'r'
    # Row C is strictly dominated by B; once C is removed, col r is strictly dominated by m.
    # Surviving 2x2 subgame {A, B} x {l, m} has a unique mixed NE:
    # P1: (1/2 A, 1/2 B, 0 C), P2: (2/3 l, 1/3 m, 0 r), payoffs (3, 5/2).
    case_3_matrix: Bimatrix = {
        ("A", "l"): (4, 1),
        ("A", "m"): (1, 3),
        ("A", "r"): (5, 0),
        ("B", "l"): (2, 4),
        ("B", "m"): (5, 2),
        ("B", "r"): (3, 1),
        ("C", "l"): (0, 2),
        ("C", "m"): (1, 5),
        ("C", "r"): (0, 6),
    }
    run_case(
        title="Case 3: 3x3 Game with Dominated Actions (IEDS ON -> 5 support pairs)",
        rows=("A", "B", "C"),
        cols=("l", "m", "r"),
        matrix=case_3_matrix,
        use_ieds=True,
    )
    run_case(
        title="Case 3b: Same 3x3 Game (IEDS OFF -> 19 support pairs, identical NE)",
        rows=("A", "B", "C"),
        cols=("l", "m", "r"),
        matrix=case_3_matrix,
        use_ieds=False,
    )

    # 4. Rock-Paper-Scissors (3x3): Unique full-support (k=3) NE with exact 1/3
    run_case(
        title="Case 4: Rock-Paper-Scissors (3x3 - Full Support Exact Fractions)",
        rows=("R", "P", "S"),
        cols=("R", "P", "S"),
        matrix={
            ("R", "R"): (0, 0),
            ("R", "P"): (-1, 1),
            ("R", "S"): (1, -1),
            ("P", "R"): (1, -1),
            ("P", "P"): (0, 0),
            ("P", "S"): (-1, 1),
            ("S", "R"): (-1, 1),
            ("S", "P"): (1, -1),
            ("S", "S"): (0, 0),
        },
    )

    # 5. Degenerate 2x2 Game: Continuum of equilibria (U, q*L + (1-q)*R) for all q in [0, 1]
    run_case(
        title="Case 5: Degenerate 2x2 Game (Boundary Test - Continuum of Equilibria)",
        rows=("U", "D"),
        cols=("L", "R"),
        matrix={
            ("U", "L"): (2, 1),
            ("U", "R"): (2, 1),
            ("D", "L"): (0, 0),
            ("D", "R"): (0, 0),
        },
    )


if __name__ == "__main__":
    main()
