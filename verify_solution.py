import pandas as pd
import sys

def verify_model_1(df_summary, df_all, df_input_crit):
    print("\n--- Verifying Model 1 (Min Budget) ---")
    status = df_summary.set_index('Metric').loc['Status', 'Value']
    print(f"  Solver Status: {status}")
    if status != 'Optimal':
        print("  Error: Model 1 did not solve to optimality!")
        return False
        
    x = {(str(row['Criterion']), str(row['Strategy'])): int(row['Selected']) for _, row in df_all.iterrows()}
    
    # 1. Preconditions
    preconds = [
        (('C', '2'), ('C', '1')),
        (('D', '5'), ('D', '1')),
        (('G', '4'), ('G', '1')),
        (('E', '2'), ('E', '1'))
    ]
    for child, parent in preconds:
        c_val = x.get(child, 0)
        p_val = x.get(parent, 0)
        print(f"  Precondition: x_{child[0]}{child[1]} ({c_val}) <= x_{parent[0]}{parent[1]} ({p_val})")
        assert c_val <= p_val, f"Precondition violated: x_{child[0]}{child[1]} > x_{parent[0]}{parent[1]}"
        
    # 2. Mutual Exclusions
    exclusions = [
        (('C', '4'), ('C', '1')),
        (('E', '1'), ('D', '1'))
    ]
    for sA, sB in exclusions:
        valA = x.get(sA, 0)
        valB = x.get(sB, 0)
        print(f"  Mutual Exclusion: x_{sA[0]}{sA[1]} ({valA}) + x_{sB[0]}{sB[1]} ({valB}) <= 1")
        assert valA + valB <= 1, f"Mutual exclusion violated for {sA} and {sB}"
        
    # 3. Minimum Strategy per Criterion (m)
    for crit, grp in df_all.groupby('Criterion'):
        sel_count = grp['Selected'].sum()
        m_i = int(df_input_crit.set_index('Criterion').loc[crit, 'MinStrategy'])
        print(f"  Criterion {crit}: Selected {sel_count} >= m_i ({m_i})")
        assert sel_count >= m_i, f"Min strategy violated for Criterion {crit}!"
        
    # 4. Budget Cap per Criterion (B)
    for crit, grp in df_all.groupby('Criterion'):
        cost = (grp['Cost'] * grp['Selected']).sum()
        B_i = float(df_input_crit.set_index('Criterion').loc[crit, 'BudgetCap'])
        print(f"  Criterion {crit}: Cost {cost:.2f} <= Budget Cap B_i ({B_i:.2f})")
        assert cost <= B_i, f"Budget cap violated for Criterion {crit}!"
        
    # 5. Objective target TFR Target (T)
    target_t = float(df_summary.set_index('Metric').loc['Target Impact (T)', 'Value'])
    achieved_t = float(df_summary.set_index('Metric').loc['Total Impact Achieved', 'Value'])
    print(f"  Target Impact Check: Achieved {achieved_t:.6f} >= Target T ({target_t:.6f})")
    assert achieved_t >= target_t, f"TFR Target violated: Achieved {achieved_t} < Target {target_t}"
    
    print("Model 1 constraints verified successfully!")
    return True

def verify_model_2(df_summary, df_all, df_input_crit, df_input_params):
    print("\n--- Verifying Model 2 (Max Fertility Rate) ---")
    status = df_summary.set_index('Metric').loc['Status', 'Value']
    print(f"  Solver Status: {status}")
    if status != 'Optimal':
        print("  Error: Model 2 did not solve to optimality!")
        return False
        
    x = {(str(row['Criterion']), str(row['Strategy'])): int(row['Selected']) for _, row in df_all.iterrows()}
    
    # Get parameters
    b_total_row = df_input_params[df_input_params['Parameter'].astype(str).str.contains('B_total|Total Budget', case=False, na=False)]
    B_total = float(b_total_row.iloc[0]['Value'])
    
    # 1. Total Budget Upper Bound
    total_cost = (df_all['Cost'] * df_all['Selected']).sum()
    print(f"  Total Budget Cap Check: Cost {total_cost:.2f} <= B_total ({B_total:.2f})")
    assert total_cost <= B_total, f"Total Budget Limit violated: {total_cost} > {B_total}"
    
    # 2. Preconditions and Mutual Exclusions (same as Model 1)
    preconds = [
        (('C', '2'), ('C', '1')),
        (('D', '5'), ('D', '1')),
        (('G', '4'), ('G', '1')),
        (('E', '2'), ('E', '1'))
    ]
    for child, parent in preconds:
        c_val = x.get(child, 0)
        p_val = x.get(parent, 0)
        assert c_val <= p_val, f"Model 2 Precondition violated: x_{child[0]}{child[1]} > x_{parent[0]}{parent[1]}"
        
    exclusions = [
        (('C', '4'), ('C', '1')),
        (('E', '1'), ('D', '1'))
    ]
    for sA, sB in exclusions:
        valA = x.get(sA, 0)
        valB = x.get(sB, 0)
        assert valA + valB <= 1, f"Model 2 Mutual exclusion violated for {sA} and {sB}"
        
    # 3. Minimum Budget Share per Criterion: cost >= alpha * B_total
    for crit, grp in df_all.groupby('Criterion'):
        cost = (grp['Cost'] * grp['Selected']).sum()
        alpha = float(df_input_crit.set_index('Criterion').loc[crit, 'Alpha'])
        lower_bound = alpha * B_total
        print(f"  Criterion {crit}: Cost {cost:.2f} >= Min Budget Share ({lower_bound:.2f})")
        assert cost >= lower_bound, f"Budget share balance violated for {crit}: {cost} < {lower_bound}"
        
    # 4. Capacity Upper Bound per Criterion: Selected <= M_i
    for crit, grp in df_all.groupby('Criterion'):
        sel_count = grp['Selected'].sum()
        capacity = int(df_input_crit.set_index('Criterion').loc[crit, 'Capacity'])
        print(f"  Criterion {crit}: Selected {sel_count} <= Capacity M_i ({capacity})")
        assert sel_count <= capacity, f"Capacity bound violated for {crit}: {sel_count} > {capacity}"
        
    # 5. High-Impact Strategy Requirements
    high_impact = [
        ('A', '3'),
        ('B', '1'),
        ('D', '3'),
        ('E', '1')
    ]
    for key in high_impact:
        val = x.get(key, 0)
        print(f"  High impact selection: x_{key[0]}{key[1]} = {val} (Must be Selected)")
        assert val == 1, f"High impact constraint violated: Strategy {key} is not selected!"
        
    # x_C1 + x_C2 >= 1
    c1 = x.get(('C', '1'), 0)
    c2 = x.get(('C', '2'), 0)
    print(f"  High impact selection: x_C1 ({c1}) + x_C2 ({c2}) = {c1+c2} (Must be >= 1)")
    assert c1 + c2 >= 1, f"High impact constraint violated: Neither C1 nor C2 is selected!"
    
    print("Model 2 constraints verified successfully!")
    return True

def verify_all():
    output_file = 'solution_output.xlsx'
    input_file = 'input_template.xlsx'
    
    # Read sheets
    try:
        xl_in = pd.ExcelFile(input_file)
        df_input_crit = pd.read_excel(input_file, sheet_name='Criteria')
        df_input_params = pd.read_excel(input_file, sheet_name='Parameters')
        
        xl_out = pd.ExcelFile(output_file)
        df_m1_summary = pd.read_excel(output_file, sheet_name='M1_Summary')
        df_m1_all = pd.read_excel(output_file, sheet_name='M1_All_Strategies_Details')
        
        df_m2_summary = pd.read_excel(output_file, sheet_name='M2_Summary')
        df_m2_all = pd.read_excel(output_file, sheet_name='M2_All_Strategies_Details')
    except Exception as e:
        print(f"Error loading sheets: {e}")
        sys.exit(1)
        
    print("=" * 60)
    print("      Verification of Dual Model Constraints")
    print("=" * 60)
    
    v1 = verify_model_1(df_m1_summary, df_m1_all, df_input_crit)
    v2 = verify_model_2(df_m2_summary, df_m2_all, df_input_crit, df_input_params)
    
    if v1 and v2:
        print("\n" + "=" * 60)
        print("      ALL DUAL MODEL CONSTRAINTS PASSED SUCCESSFULLY!")
        print("=" * 60)
    else:
        sys.exit(1)

if __name__ == '__main__':
    verify_all()
