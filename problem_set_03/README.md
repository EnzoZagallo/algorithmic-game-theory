# Problem Set 03 — Mixed Nash Equilibria: Support Enumeration Algorithm & Limits

**Module:** Spieltheorie (WS 26/27) — Goethe University Frankfurt  
**Core Solver:** [`core_solvers/mixed_nash.py`](../core_solvers/mixed_nash.py) | **Demo & Boundary Tests:** [`mixed_nash_demo.py`](mixed_nash_demo.py)

---

## 1. Why I Built One Modular Algorithm Instead of Separate Scripts

In Problem Set 1 and Problem Set 2, each exercise had its own standalone script because the game structures changed from problem to problem (Nim vs. Chomp, Cournot vs. 3-player coordination). In **Problem Set 3**, the recurring core theme is finding **Pure and Mixed Strategy Nash Equilibria (MSNE)** and understanding the math behind how to compute them.

Instead of hardcoding formulas for each individual $2 \times 2$ or $3 \times 3$ matrix, I wanted to turn the pen-and-paper method we use in class into one reusable, modular solver inside [`core_solvers/mixed_nash.py`](../core_solvers/mixed_nash.py), and then carefully document **the simplifications I had to make** and **the exact conditions where this algorithm works or breaks**.

---

## 2. The Core Idea: The Indifference Principle & Support Enumeration

When I solve a $2 \times 2$ Mixed Nash Equilibrium by hand, I always use the **Indifference Principle**: if Player 1 mixes between two actions (say `O` and `F` in Battle of the Sexes), Player 2's mixing probabilities must make `O` and `F` give Player 1 the **exact same expected payoff** $v_1$. If `O` paid even slightly more than `F`, Player 1 would put 100% weight on `O` and stop mixing.

Generalizing that exact intuition to any $m \times n$ 2-player game gives the **Support Enumeration Algorithm**:

1. **Pick a candidate support pair `(I, J)`:** Guess the subset of pure actions $I \subseteq S_1$ that Player 1 plays with strictly positive probability, and the subset $J \subseteq S_2$ that Player 2 plays with strictly positive probability.
2. **Turn indifference into a linear system `Ax = b`:**
   - Player 2's probabilities $\sigma_2(j)$ for $j \in J$ must make every action $i \in I$ yield the same expected payoff $v_1$, and must sum to $1$:

$$
\sum_{j \in J} u_1(i, j) \sigma_2(j) - v_1 = 0 \quad \forall i \in I, \qquad \sum_{j \in J} \sigma_2(j) = 1
$$

   - Symmetrically, Player 1's probabilities $\sigma_1(i)$ for $i \in I$ must make every action $j \in J$ yield the same expected payoff $v_2$, and must sum to $1$:

$$
\sum_{i \in I} u_2(i, j) \sigma_1(i) - v_2 = 0 \quad \forall j \in J, \qquad \sum_{i \in I} \sigma_1(i) = 1
$$

3. **Verify feasibility and best responses:** Solving the linear system alone is not enough! A candidate `(sigma_1, sigma_2)` is a valid Nash Equilibrium **if and only if**:
   - Every probability inside the chosen support is **strictly positive** ($\sigma_1(i) > 0$ for all $i \in I$, $\sigma_2(j) > 0$ for all $j \in J$).
   - Neither player can strictly improve by switching to an action **outside** their support ($u_1(r, \sigma_2) \le v_1$ for all $r \notin I$, and $u_2(\sigma_1, c) \le v_2$ for all $c \notin J$).

> **Nice bonus:** When support size is `k = 1` (single pure actions `I = (r,)`, `J = (c,)`), the linear system automatically solves to `prob = 1` and the outside-support check verifies mutual best responses—so **the exact same loop finds both Pure and Mixed Nash Equilibria** without special-case code!

---

## 3. Simplifications, Conditions & When This Algorithm Breaks

Before trusting any solver on a new game, I had to be honest about the **simplifications** baked into [`find_nash_equilibria_2p`](../core_solvers/mixed_nash.py) and where the math stops working:

| Factor | Condition Required for Our Solver | What Happens When Violated |
| :--- | :--- | :--- |
| **Number of Players (`N`)** | **Exactly `N = 2` players** | With `N >= 3` players, expected payoffs multiply opponent probabilities (e.g., $\sigma_2 \cdot \sigma_3$), turning `Ax = b` into **nonlinear polynomial equations**. Even with integer payoffs, 3-player games can have **irrational** Nash probabilities (like $\sqrt{2}$), so exact rational Gaussian elimination cannot solve them. |
| **Game Degeneracy & Support Sizes** | **Non-degenerate game** (every mixed strategy of support size `k` has at most `k` best responses), which guarantees **equal support sizes `|I| = |J| = k`** and invertible linear matrices | In a **degenerate** game (duplicate rows/columns, constant payoff rows, or exact ties outside the support), equilibria can have **unequal support sizes (`|I| != |J|`)** or form an **infinite continuum** (a line segment of equilibria). Our solver detects both singular matrices and outside best-response ties and prints a warning rather than pretending the list is complete. |
| **Number of Actions (`m x n`)** | **Small to moderate action counts** (typically `m, n <= 8`) | The number of equal-sized support pairs `(I, J)` grows exponentially as $\binom{m + n}{m} - 1$. For large games, brute-forcing all supports becomes computationally impossible. |
| **Action Space & Information** | **Finite, discrete, complete-information static game** | Continuous action games (like continuous Cournot) require calculus/best-response functions instead of matrix enumeration; incomplete-information games require Bayesian Nash Equilibrium over player types. |

### Scaling Check: How Fast Does Support Enumeration Explode?

Even with the equal-support simplification (`|I| = |J| = k`), the total number of support pairs to check in an $m \times n$ game is:

$$
\sum_{k=1}^{\min(m, n)} \binom{m}{k}\binom{n}{k} = \binom{m + n}{m} - 1
$$

| Game Size (`m x n`) | Equal-Support Pairs Checked | Practical Verdict |
| :---: | :---: | :--- |
| `2 x 2` | `5` | Instant (microseconds) |
| `3 x 3` | `19` | Instant |
| `4 x 4` | `69` | Instant |
| `5 x 5` | `251` | Instant |
| `8 x 8` | `12,869` | Still fast (~seconds in pure Python) |
| `10 x 10` | `184,755` | Slow in pure Python |
| `20 x 20` | `137,846,528,819` | Completely infeasible (exponential blow-up) |

This is why **pre-processing with IEDS** (from Problem Set 2!) is so useful here: since a strictly dominated action can never appear in any Nash Equilibrium support, shrinking a `3 x 3` game down to `2 x 2` cuts the search from `19` pairs down to `5` (and shrinking a `10 x 10` game to `5 x 5` cuts it by over 700x!). For genuinely huge non-reducible bimatrix games, finding even *one* Nash Equilibrium is famously **PPAD-complete** and requires pivoting algorithms like **Lemke-Howson** rather than support enumeration.

---

## 4. How I Structured the Modular Solver ([`core_solvers/mixed_nash.py`](../core_solvers/mixed_nash.py))

I kept the entire solver in pure Python (standard library only: `fractions.Fraction`, `itertools.combinations`, `dataclasses`) and split it into clean, single-purpose functions:

1. **`to_fraction_matrix(matrix, rows, cols)`:**  
   Validates that every `(r, c)` cell exists and converts all payoffs to exact `Fraction` objects.
   - **Catch #1 — No floating-point drift:** Using `Fraction` instead of `float` means Rock-Paper-Scissors returns exact `1/3` instead of `0.3333333333333333`, and zero-checks during Gaussian elimination (`aug[r][col] != 0`) never suffer from rounding errors like `1e-16 != 0`.
2. **`eliminate_strictly_dominated_2p(matrix, rows, cols)`:**  
   Optional IEDS pre-processing (`use_ieds=True`) that removes strictly dominated pure strategies before support enumeration begins.
3. **`solve_linear_system(a_matrix, b_vec)`:**  
   Exact Gauss-Jordan elimination (Reduced Row Echelon Form) over `Fraction`.
   - **Catch #2 — Telling "no solution" apart from "infinitely many solutions":** Instead of crashing with a `ZeroDivisionError` when a pivot is missing, it returns one of three explicit statuses: `("unique", solution)`, `("inconsistent", None)`, or `("degenerate", None)`.
4. **`solve_indifference(matrix, own_support, opp_support, indifferent_player)`:**  
   Builds the $(k + 1) \times (k + 1)$ linear system for unknowns `(opp_prob_0, ..., opp_prob_{k-1}, v_i)` and delegates to `solve_linear_system`.
5. **`check_best_response(matrix, own_actions, own_support, opp_strategy, expected_v, player)`:**  
   - **Catch #3 — Solving indifference is NOT enough:** Even if `probs > 0`, an action *outside* the support could yield a strictly higher payoff than `v_i`. This function checks every non-support action against `expected_v`—rejecting the candidate if any outside action strictly beats `v_i`, and recording a degeneracy warning if any outside action *ties* `v_i`.
6. **`find_nash_equilibria_2p(matrix, rows, cols, use_ieds=True)`:**  
   The main modular entry point. Runs optional IEDS, loops `k = 1 .. min(m, n)` over `combinations(active_rows, k)` and `combinations(active_cols, k)`, enforces strict positivity (`p > 0` on the support so smaller supports aren't double-counted), verifies best responses, and returns a `SolverReport` containing exact `NashEquilibrium` objects plus any degeneracy warnings.

---

## 5. Demo & Stress-Test Results ([`mixed_nash_demo.py`](mixed_nash_demo.py))

Running `python -m problem_set_03.mixed_nash_demo` tests the solver across five games designed to verify normal behavior, IEDS speedup, exact rational fractions, and the degeneracy boundary:

| Case | Game Tested | Support Pairs Checked | Exact Equilibria Found | What It Verifies |
| :--- | :--- | :---: | :--- | :--- |
| **Case 1** | Matching Pennies (`2 x 2`) | `5` | 1 Mixed (`k = 2`): `sigma_1 = {H: 1/2, T: 1/2}`, `sigma_2 = {H: 1/2, T: 1/2}` | Handles games with zero pure Nash Equilibria |
| **Case 2** | Battle of the Sexes (`2 x 2`) | `5` | 2 Pure (`(O, O)`, `(F, F)`) + 1 Mixed (`{O: 3/5, F: 2/5}` vs. `{O: 2/5, F: 3/5}`) | Finds **all** pure (`k = 1`) and mixed (`k = 2`) equilibria in one pass |
| **Case 3** | Asymmetric `3 x 3` with dominated row `C` and col `r` | `5` (IEDS on) vs. `19` (IEDS off) | 1 Mixed (`k = 2`): `{A: 1/2, B: 1/2, C: 0}` vs. `{l: 2/3, m: 1/3, r: 0}` | IEDS shrinks `19 -> 5` support pairs while finding the exact same partial-support MSNE |
| **Case 4** | Rock-Paper-Scissors (`3 x 3`) | `19` | 1 Mixed (`k = 3`): `{R: 1/3, P: 1/3, S: 1/3}` for both players | Exact `Fraction(1, 3)` output with zero floating-point error |
| **Case 5** | Degenerate `2 x 2` (`(U, L) = (U, R) = (2, 1)`) | `2` | Pure endpoints `(U, L)` and `(U, R)` + **`[WARNING]`** flagging tied outside best responses | Correctly flags the continuum `(U, q*L + (1-q)*R)` where the non-degeneracy assumption breaks |
