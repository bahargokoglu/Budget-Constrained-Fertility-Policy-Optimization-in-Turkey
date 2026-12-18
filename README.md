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
2. **BILP optimization.** Two binary integer linear programming models select policy portfolios under budget, capacity and logical constraints. Both are solved to proven optimality with Gurobi.

---

## 1. Decision criteria and AHP weights

The criteria were derived from the family-policy literature, international policy practice and Türkiye's structural constraints.

| Code | Criterion | Weight | Rank |
| --- | --- | --- | --- |
| B | Housing and Living Capital | 29.54% | 1 |
| G | Psychological Resilience | 19.82% | 2 |
| E | Gender-Based Role Distribution | 14.25% | 3 |
| F | Structural Norm and Role Distribution | 13.82% | 4 |
| D | Sectoral Security Balance | 8.87% | 5 |
| C | Care Ecosystem Capacity | 8.41% | 6 |
| A | Direct Incentive Efficiency | 5.29% | 7 |

**AHP procedure**

- 31 respondents compared the seven criteria pairwise (21 comparisons each) on Saaty's 1–9 scale.
- Each respondent's consistency ratio was checked against the 0.10 threshold. 30 of 31 matrices passed; the remaining one was excluded.
- Accepted judgments were aggregated with the geometric mean, and the principal eigenvector of the aggregated matrix gave the final weights.

Housing and psychological resilience together carry almost half of the total weight (49.36%). Direct cash incentives rank last, about 5.6 times below housing.

> **Data note:** Individual survey responses are not included in this repository. Only the aggregated weights are shared.

---

## 2. Policy strategies

Each criterion has six candidate strategies, giving **42 binary decision variables**. For each strategy $j$ under criterion $i$:

- $c_{ij}$: estimated annual cost (billion TL)
- $r_{ij} \in [0,1]$: impact ratio calibrated from peer-reviewed studies, OECD meta-analyses and country-level evaluations
- $s_{ij} = w_i \cdot r_{ij}$: weighted impact score, combining criterion importance and strategy effectiveness

Examples of high-impact strategies:

| Strategy | $r_{ij}$ | $s_{ij}$ |
| --- | --- | --- |
| C-S1: Legal nursery right from age 1 | 0.85 | 0.0715 |
| B-S1: Rent assistance for families with children | 0.72 | 0.2127 |
| G-S2: Free psychological counseling (6 sessions) | 0.76 | 0.1507 |
| G-S1: Postpartum depression screening (EPDS) | 0.71 | 0.1407 |
| D-S3: Maternity allowance for informal workers | 0.76 | 0.0674 |

---

## 3. Optimization models

Decision variable: $x_{ij} \in \{0,1\}$, equal to 1 if strategy $j$ under criterion $i$ is selected. Partial implementation is not allowed, because a policy is either enacted or not.

### Model 1: Minimum budget

$$\min Z_1 = \sum_i \sum_j c_{ij}\, x_{ij}$$

subject to:

- **Impact target:** $\sum_i \sum_j s_{ij}\, x_{ij} \ge T$
- **Minimum coverage:** at least $m_i$ strategies per criterion ($m_B \ge 3$, others $\ge 1$)
- **Per-criterion budget ceiling:** $\sum_j c_{ij}\, x_{ij} \le B_i$
- **Precedence:** e.g. $x_{C2} \le x_{C1}$ (a nursery fee ceiling requires the legal nursery right)
- **Mutual exclusion:** e.g. $x_{E1} + x_{D1} \le 1$ (paternity leave is not counted twice)

### Model 2: Maximum impact

$$\max Z_2 = \sum_i \sum_j w_i\, r_{ij}\, x_{ij}$$

subject to:

- **Total budget:** $\sum_i \sum_j c_{ij}\, x_{ij} \le B_{total}$
- **Minimum budget share per criterion:** $\alpha_i$ = 0.04 (A), 0.20 (B), 0.09 (C), 0.08 (D), 0.07 (E), 0.06 (F), 0.08 (G)
- **Mandatory strategies:** $x_{B1} = 1$; $x_{C1} + x_{C2} \ge 1$; $x_{G1} + x_{G2} \ge 1$
- **Implementation capacity:** at most $M_i = 4$ strategies per criterion
- Same precedence and mutual exclusion constraints as Model 1

**Why BILP rather than MINLP:** Modelling synergies between strategies would require coefficients for all 861 strategy pairs, which cannot be estimated reliably for Türkiye. The linear binary model keeps a global optimality guarantee and maps directly onto all-or-nothing policy decisions.

**Implementation:** Python, Pyomo, Gurobi 11 (branch-and-bound). All runs reached a 0.00% optimality gap.

---

## 4. Results

The theoretical maximum impact, with every strategy selected and no constraints, is $T_{max} = 3.4994$.

### Model 1: Minimum budget to reach an impact target

| Target $T$ | Minimum annual cost | Strategies selected |
| --- | --- | --- |
| 1.50 | 59 bn TL | 18 |
| 2.00 | 83 bn TL | 23 |
| 2.50 | 143 bn TL | 29 |

### Model 2: Maximum impact under a budget ceiling

| Scenario | Budget ceiling | Budget used | $Z_2$ | $Z_2 / T_{max}$ | Strategies |
| --- | --- | --- | --- | --- | --- |
| Constrained | 200 bn TL (~1.4% of GDP) | 200 bn TL | 2.039 | 58% | 20 |
| Medium | 250 bn TL (~1.7% of GDP) | 250 bn TL | 2.391 | 68% | 26 |
| Target | 342 bn TL (~2.35% of GDP) | 334 bn TL | 2.521 | 72% | 28 |

### Key findings

- **Housing and mental health come first.** Criteria B and G reach full capacity (4 strategies each) even in the constrained scenario.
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

## Publication

The AHP prioritization and international benchmarking stages of this work were published as:

> Budak, G., Çetin, M., Öcal, H. E., & Gökoğlu, B. (2026). Prioritizing the criteria affecting fertility in Türkiye through AHP and policy evaluation based on international benchmarking. In *Proceedings of the 8th International Harran Congress on Innovative Approaches in Scientific Research* (pp. 153–159).

---

## Repository structure

<!-- Replace with the actual files in this repository -->

```
.
├── README.md
├── data/          # criteria weights, strategy costs (c_ij) and impact ratios (r_ij)
├── models/        # Pyomo formulations of Model 1 and Model 2
├── results/       # solver outputs per scenario
└── report/        # final project report
```

## How to run

<!-- Update the script names to match the repository -->

Requirements: Python 3.10+, Pyomo, and Gurobi with a valid license (free academic licenses are available from Gurobi).

```bash
pip install pyomo gurobipy
python models/model2_max_impact.py --budget 250
```

---

## Acknowledgements

This project was completed as the IE491 Graduation Project at Ankara Yıldırım Beyazıt University under the supervision of Assoc. Prof. Dr. Gerçek Budak. All three team members contributed to every stage of the work.
