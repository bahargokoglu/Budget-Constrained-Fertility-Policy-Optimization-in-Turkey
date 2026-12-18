# Budget-Constrained Fertility Policy Optimization in Türkiye

**An AHP–BILP framework for multi-criteria resource allocation**

IE491 Graduation Project · Department of Industrial Engineering, Ankara Yıldırım Beyazıt University · 2025–2026

**Team:** Miray Çetin, Hilal Ebru Öcal, Bahar Gökoğlu
**Supervisor:** Assoc. Prof. Dr. Gerçek Budak

---

## Overview

Türkiye's total fertility rate fell from 2.17 in 2014 to 1.51 in 2023, well below the replacement level of 2.10. Public debate focuses on cash incentives, but the evidence points to several interacting barriers: housing costs, childcare access, job security, the division of care work, social norms and perinatal mental health.

This project treats fertility policy as an industrial engineering resource allocation problem:

> Given a limited public budget and 42 candidate policy strategies across seven criteria, which combination of strategies gives the highest weighted impact, and what is the cheapest combination that reaches a target impact?

The framework has two stages:

1. **AHP prioritization.** Seven policy criteria are weighted through an Analytic Hierarchy Process survey.
2. **BILP optimization.** Two binary integer linear programming models, built in Pyomo and solved with Gurobi, select policy portfolios under budget, coverage, capacity and logical constraints.

---

## 1. Decision criteria and AHP weights

| Code | Criterion | Weight $w_i$ | Rank |
| --- | --- | --- | --- |
| B | Housing and Living Capital | 0.2954 | 1 |
| G | Psychological Resilience | 0.1982 | 2 |
| E | Gender-Based Role Distribution | 0.1425 | 3 |
| F | Structural Norm and Role Distribution | 0.1382 | 4 |
| D | Sectoral Security Balance | 0.0887 | 5 |
| C | Care Ecosystem Capacity | 0.0841 | 6 |
| A | Direct Incentive Efficiency | 0.0529 | 7 |

**AHP procedure**

- 31 respondents compared the seven criteria pairwise (21 comparisons each) on Saaty's 1–9 scale.
- Each respondent's consistency ratio was checked against the 0.10 threshold. 30 of 31 matrices passed; the remaining one was excluded.
- Accepted judgments were aggregated with the geometric mean, and the principal eigenvector of the aggregated matrix gave the weights.

Housing and psychological resilience together carry almost half of the total weight (49.36%). Direct cash incentives rank last, about 5.6 times below housing.

> **Data note:** Individual survey responses are not included in this repository. Only the aggregated weights are shared.

---

## 2. Policy strategies

Each criterion has six candidate strategies (`A1`–`G6`), giving **42 binary decision variables**. For each strategy $j$ under criterion $i$:

- $c_{ij}$: estimated annual cost (billion TL)
- $r_{ij} \in [0,1]$: impact ratio calibrated from peer-reviewed studies, OECD meta-analyses and country-level evaluations
- $s_{ij} = w_i \cdot r_{ij}$: weighted impact score, the objective coefficient

Examples of high-impact strategies:

| Code | Strategy | $r_{ij}$ | $s_{ij}$ |
| --- | --- | --- | --- |
| C1 | Legal nursery right from age 1 | 0.85 | 0.0715 |
| B1 | Rent assistance for families with children | 0.72 | 0.2127 |
| G2 | Free psychological counseling (6 sessions) | 0.76 | 0.1506 |
| G1 | Postpartum depression screening (EPDS) | 0.71 | 0.1407 |
| D3 | Maternity allowance for informal workers | 0.76 | 0.0674 |

The sum of all 42 scores, $T_{max} = 3.4994$, is the impact reached if every strategy were selected with no constraints.

---

## 3. Optimization models

Decision variable: $x_{ij} \in \{0,1\}$, equal to 1 if strategy $j$ under criterion $i$ is selected. Partial implementation is not allowed, because a policy is either enacted or not.

### Model 1: Minimum budget

$$\min Z_1 = \sum_i \sum_j c_{ij}\, x_{ij}$$

subject to:

- **Impact target:** $\sum_i \sum_j s_{ij}\, x_{ij} \ge T$
- **Minimum coverage:** $\sum_j x_{ij} \ge m_i$ for every criterion
- **Per-criterion budget ceiling:** $\sum_j c_{ij}\, x_{ij} \le B_i$ for every criterion
- **Precedence:** $x_{C2} \le x_{C1}$, $x_{D5} \le x_{D1}$, $x_{E2} \le x_{E1}$, $x_{G4} \le x_{G1}$
- **Mutual exclusion:** $x_{C1} + x_{C4} \le 1$, $x_{D1} + x_{E1} \le 1$

### Model 2: Maximum impact

$$\max Z_2 = \sum_i \sum_j w_i\, r_{ij}\, x_{ij}$$

subject to:

- **Total budget:** $\sum_i \sum_j c_{ij}\, x_{ij} \le B_{total}$
- **Minimum budget share:** $\sum_j c_{ij}\, x_{ij} \ge \alpha_i \, B_{total}$ for every criterion
- **Implementation capacity:** $\sum_j x_{ij} \le M_i$ for every criterion
- **Mandatory high-impact strategies:** $x_{A3} = x_{B1} = x_{D3} = x_{E1} = 1$ and $x_{C1} + x_{C2} \ge 1$
- Same precedence and mutual exclusion constraints as Model 1

The code labels Model 2 "Max Fertility Rate". Its objective is the total weighted impact score $Z_2$, not a fertility rate.

### Criterion parameters

| Criterion | $m_i$ (Model 1) | $B_i$, bn TL (Model 1) | $\alpha_i$ (Model 2) | $M_i$ (Model 2) |
| --- | --- | --- | --- | --- |
| A | 2 | 60 | 0.04 | 4 |
| B | 3 | 70 | 0.20 | 4 |
| C | 2 | 80 | 0.09 | 4 |
| D | 2 | 45 | 0.08 | 4 |
| E | 2 | 22 | 0.07 | 4 |
| F | 2 | 18 | 0.06 | 4 |
| G | 2 | 26 | 0.08 | 4 |

**Why BILP rather than MINLP:** Modelling synergies between strategies would require coefficients for all 861 strategy pairs, which cannot be estimated reliably for Türkiye. The linear binary model keeps a global optimality guarantee and maps directly onto all-or-nothing policy decisions.

---

## 4. Results

Every run solves both models: Model 1 with the impact target $T$, and Model 2 with the budget ceiling $B_{total}$. All runs ended with status *Optimal*.

### Model 1: Minimum budget to reach an impact target

| Target $T$ | Minimum annual cost | Impact achieved | Strategies selected |
| --- | --- | --- | --- |
| 1.50 | 59 bn TL | 1.5011 | 18 |
| 2.00 | 83 bn TL | 2.0300 | 23 |
| 2.50 | 143 bn TL | 2.5081 | 29 |

### Model 2: Maximum impact under a budget ceiling

| Scenario | Budget ceiling | Budget used | $Z_2$ | $Z_2 / T_{max}$ | Strategies |
| --- | --- | --- | --- | --- | --- |
| Constrained | 200 bn TL (~1.4% of GDP) | 200 bn TL | 2.0388 | 58% | 20 |
| Medium | 250 bn TL (~1.7% of GDP) | 250 bn TL | 2.3909 | 68% | 26 |
| Target | 342 bn TL (~2.35% of GDP) | 334 bn TL | 2.5209 | 72% | 28 |

Strategies selected per criterion in Model 2:

| Scenario | A | B | C | D | E | F | G |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 200 bn TL | 1 | 4 | 1 | 2 | 4 | 4 | 4 |
| 250 bn TL | 3 | 4 | 3 | 4 | 4 | 4 | 4 |
| 342 bn TL | 4 | 4 | 4 | 4 | 4 | 4 | 4 |

### Key findings

- **Housing, mental health, gender roles and norms come first.** Criteria B, E, F and G reach the 4-strategy capacity even in the constrained scenario.
- **Strong returns up to the medium budget.** Going from 200 to 250 bn TL brings in the under-covered criteria A, C and D. Marginal efficiency is 7.04 × 10⁻³ impact units per billion TL.
- **Above the medium budget, capacity binds, not money.** In the target scenario every criterion hits the 4-strategy limit (7 × 4 = 28), and 8 bn TL stays unused. Marginal efficiency falls by 78%, to 1.55 × 10⁻³. Beyond this point, more impact requires more institutional capacity, not more budget.

The full report also includes a 20-year cost-benefit analysis (2026–2046) and a three-phase implementation roadmap derived from the solver's selection patterns.

---

## 5. Limitations and future work

- **Impact ratios:** $r_{ij}$ values come from international evidence and may not transfer exactly to Türkiye.
- **No synergies:** The additive model ignores interactions between strategies.
- **Fixed weights:** The AHP weights come from a small non-probability sample and were not varied in the optimization.
- **Few budget levels:** Running the models at three budget levels shows only a few points of the cost–impact trade-off.

Natural extensions:

- sensitivity analysis of the AHP weights (e.g. Monte Carlo perturbation)
- a full multi-objective treatment of cost and impact
- a multi-period model $x_{ijt}$ for year-by-year rollout
- synergy terms for the most plausible strategy pairs

---

## Repository structure

```
.
├── model.py               # Loads the data, builds Model 1 and Model 2 in Pyomo, solves with Gurobi, exports results
├── verify_solution.py     # Re-checks every constraint of both models on the solver output
├── run_optimization.py    # Convenience wrapper that runs model.py
├── input_template.xlsx    # Input data (sheets: Parameters, Criteria, Strategies)
├── Overall.xlsx           # Summary of the scenario runs reported above
└── requirements.txt
```

**Input workbook (`input_template.xlsx`)**

- `Parameters`: `TFR Target (T)`, the impact threshold for Model 1, and `Total Budget (B_total)`, the budget ceiling for Model 2. Despite its name, $T$ is a weighted impact score, not a fertility rate.
- `Criteria`: `MinStrategy` ($m_i$), `BudgetCap` ($B_i$), `Alpha` ($\alpha_i$), `Capacity` ($M_i$)
- `Strategies`: `w_i`, `r_ij`, `Cost` ($c_{ij}$, bn TL per year) and `Impact` ($w_i \cdot r_{ij}$)

**Files created by a run**

- `solution_output.xlsx`: summary and model comparison sheets, plus selected and all strategies for each model
- `solver_log_model_1.txt`, `solver_log_model_2.txt`: Gurobi logs
- `debug_info_model_1.txt`, `debug_info_model_2.txt`: sets, parameters and decision variable values

## How to run

Requirements: Python 3.10+ and the packages in `requirements.txt` (Pyomo, gurobipy, pandas, openpyxl). The model has only 42 binary variables, so the size-limited license that comes with the `gurobipy` pip package should be enough. Otherwise, Gurobi offers free academic licenses.

```bash
pip install -r requirements.txt

# 1. Set T and B_total in the Parameters sheet of input_template.xlsx
# 2. Solve both models
python model.py --input input_template.xlsx --output solution_output.xlsx

# 3. Check every constraint on the solution
python verify_solution.py
```

To reproduce the tables above, run with T = 1.5, 2.0, 2.5 and B_total = 200, 250, 342.

---

## Publication

The AHP prioritization and international benchmarking stages of this work were published as:

> Budak, G., Çetin, M., Öcal, H. E., & Gökoğlu, B. (2026). Prioritizing the criteria affecting fertility in Türkiye through AHP and policy evaluation based on international benchmarking. In *Proceedings of the 8th International Harran Congress on Innovative Approaches in Scientific Research* (pp. 153–159).

---

## Acknowledgements

This project was completed as the IE491 Graduation Project at Ankara Yıldırım Beyazıt University under the supervision of Assoc. Prof. Dr. Gerçek Budak. All three team members contributed to every stage of the work.
