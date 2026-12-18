import os
import sys
import argparse
import datetime
import pandas as pd
from pyomo.environ import ConcreteModel, Set, Var, Objective, Constraint, Binary, minimize, maximize, value
from pyomo.opt import SolverFactory, SolverStatus, TerminationCondition

def load_data(excel_path):
    """
    Loads data from the Excel workbook and validates the structure.
    """
    if not os.path.exists(excel_path):
        print(f"Error: File '{excel_path}' does not exist.")
        sys.exit(1)
        
    try:
        # Load sheets
        df_params = pd.read_excel(excel_path, sheet_name='Parameters')
        df_criteria = pd.read_excel(excel_path, sheet_name='Criteria')
        df_strategies = pd.read_excel(excel_path, sheet_name='Strategies')
    except Exception as e:
        print(f"Error reading Excel file: {e}")
        sys.exit(1)
        
    # Clean data (strip whitespaces and ensure proper types)
    # 1. Parameters
    df_params.columns = df_params.columns.str.strip()
    
    # Find TFR Target (T)
    tfr_row = df_params[df_params['Parameter'].astype(str).str.contains('TFR Target|Target|T', case=False, na=False)]
    if tfr_row.empty:
        print("Warning: Could not find parameter name matching 'TFR Target' or 'T'. Defaulting T to 0.0.")
        T = 0.0
    else:
        T = float(tfr_row.iloc[0]['Value'])
        
    # Find B_total (Total Budget Upper Bound)
    b_total_row = df_params[df_params['Parameter'].astype(str).str.contains('B_total|Total Budget', case=False, na=False)]
    if b_total_row.empty:
        print("Warning: Could not find parameter name matching 'Total Budget' or 'B_total'. Defaulting B_total to 200.0.")
        B_total = 200.0
    else:
        B_total = float(b_total_row.iloc[0]['Value'])
        
    # 2. Criteria
    df_criteria.columns = df_criteria.columns.str.strip()
    df_criteria['Criterion'] = df_criteria['Criterion'].astype(str).str.strip()
    df_criteria['MinStrategy'] = df_criteria['MinStrategy'].astype(int)
    df_criteria['BudgetCap'] = df_criteria['BudgetCap'].astype(float)
    
    # Handle Alpha and Capacity for Model 2
    if 'Alpha' in df_criteria.columns:
        df_criteria['Alpha'] = df_criteria['Alpha'].astype(float)
    else:
        df_criteria['Alpha'] = 0.05 # fallback
        
    if 'Capacity' in df_criteria.columns:
        df_criteria['Capacity'] = df_criteria['Capacity'].astype(int)
    else:
        df_criteria['Capacity'] = 4 # fallback
    
    # 3. Strategies
    df_strategies.columns = df_strategies.columns.str.strip()
    df_strategies['Criterion'] = df_strategies['Criterion'].astype(str).str.strip()
    df_strategies['Strategy'] = df_strategies['Strategy'].astype(str).str.strip()
    df_strategies['Cost'] = df_strategies['Cost'].astype(float)
    
    # Handle w_i (geometric AHP weight) and r_ij (strategy affect rate)
    if 'w_i' in df_strategies.columns:
        df_strategies['w_i'] = df_strategies['w_i'].astype(float)
    else:
        df_strategies['w_i'] = 1.0 # Default fallback
        
    if 'r_ij' in df_strategies.columns:
        df_strategies['r_ij'] = df_strategies['r_ij'].astype(float)
    else:
        df_strategies['r_ij'] = df_strategies['Impact'].astype(float) if 'Impact' in df_strategies.columns else 0.0
        
    # Compute s_ij = w_i * r_ij
    df_strategies['s_ij'] = df_strategies['w_i'] * df_strategies['r_ij']
    
    return T, B_total, df_criteria, df_strategies

def build_model_1(T, df_criteria, df_strategies):
    """
    Builds Pyomo ConcreteModel 1: Minimum Budget.
    """
    model = ConcreteModel("BILP_Model_1_Min_Budget")
    
    # Define Sets
    criteria_list = df_criteria['Criterion'].tolist()
    model.Criteria = Set(initialize=criteria_list)
    
    strategy_tuples = list(zip(df_strategies['Criterion'], df_strategies['Strategy']))
    model.Strategies = Set(initialize=strategy_tuples, dimen=2)
    
    # Define Parameters
    model.T = T
    
    cost_dict = df_strategies.set_index(['Criterion', 'Strategy'])['Cost'].to_dict()
    w_dict = df_strategies.set_index(['Criterion', 'Strategy'])['w_i'].to_dict()
    r_dict = df_strategies.set_index(['Criterion', 'Strategy'])['r_ij'].to_dict()
    s_dict = df_strategies.set_index(['Criterion', 'Strategy'])['s_ij'].to_dict()
    
    model.cost = cost_dict
    model.w = w_dict
    model.r = r_dict
    model.s = s_dict
    
    m_dict = df_criteria.set_index('Criterion')['MinStrategy'].to_dict()
    B_dict = df_criteria.set_index('Criterion')['BudgetCap'].to_dict()
    
    model.m = m_dict
    model.B = B_dict
    
    # Define Decision Variables
    model.x = Var(model.Strategies, domain=Binary)
    
    # Objective: Minimize total cost
    def obj_rule(model):
        return sum(model.cost[i, j] * model.x[i, j] for (i, j) in model.Strategies)
    model.obj = Objective(rule=obj_rule, sense=minimize)
    
    # Constraint 1: Minimum Impact (TFR Target)
    def min_impact_rule(model):
        return sum(model.s[i, j] * model.x[i, j] for (i, j) in model.Strategies) >= model.T
    model.min_impact_constraint = Constraint(rule=min_impact_rule)
    
    # Constraint 2: Minimum Strategy Constraint per Criterion (m)
    def min_strategy_rule(model, i):
        strats_under_i = [j for (c, j) in model.Strategies if c == i]
        if not strats_under_i:
            return Constraint.Skip
        return sum(model.x[i, j] for j in strats_under_i) >= model.m[i]
    model.min_strategy_constraint = Constraint(model.Criteria, rule=min_strategy_rule)
    
    # Constraint 3: Upper Budget Cap Constraint per Criterion (B)
    def budget_cap_rule(model, i):
        strats_under_i = [j for (c, j) in model.Strategies if c == i]
        if not strats_under_i:
            return Constraint.Skip
        return sum(model.cost[i, j] * model.x[i, j] for j in strats_under_i) <= model.B[i]
    model.budget_cap_constraint = Constraint(model.Criteria, rule=budget_cap_rule)
    
    # Hardcoded Precondition Constraints:
    if ('C', '2') in model.Strategies and ('C', '1') in model.Strategies:
        model.precond_C = Constraint(expr=model.x['C', '2'] <= model.x['C', '1'])
    if ('D', '5') in model.Strategies and ('D', '1') in model.Strategies:
        model.precond_D = Constraint(expr=model.x['D', '5'] <= model.x['D', '1'])
    if ('G', '4') in model.Strategies and ('G', '1') in model.Strategies:
        model.precond_G = Constraint(expr=model.x['G', '4'] <= model.x['G', '1'])
    if ('E', '2') in model.Strategies and ('E', '1') in model.Strategies:
        model.precond_E = Constraint(expr=model.x['E', '2'] <= model.x['E', '1'])
        
    # Hardcoded Mutual Exclusion Constraints:
    if ('C', '4') in model.Strategies and ('C', '1') in model.Strategies:
        model.exclusion_C = Constraint(expr=model.x['C', '4'] + model.x['C', '1'] <= 1)
    if ('E', '1') in model.Strategies and ('D', '1') in model.Strategies:
        model.exclusion_ED = Constraint(expr=model.x['E', '1'] + model.x['D', '1'] <= 1)
        
    return model

def build_model_2(B_total, df_criteria, df_strategies):
    """
    Builds Pyomo ConcreteModel 2: Maximum Fertility Rate.
    """
    model = ConcreteModel("BILP_Model_2_Max_Fertility")
    
    # Define Sets
    criteria_list = df_criteria['Criterion'].tolist()
    model.Criteria = Set(initialize=criteria_list)
    
    strategy_tuples = list(zip(df_strategies['Criterion'], df_strategies['Strategy']))
    model.Strategies = Set(initialize=strategy_tuples, dimen=2)
    
    # Define Parameters
    model.B_total = B_total
    
    cost_dict = df_strategies.set_index(['Criterion', 'Strategy'])['Cost'].to_dict()
    w_dict = df_strategies.set_index(['Criterion', 'Strategy'])['w_i'].to_dict()
    r_dict = df_strategies.set_index(['Criterion', 'Strategy'])['r_ij'].to_dict()
    s_dict = df_strategies.set_index(['Criterion', 'Strategy'])['s_ij'].to_dict()
    
    model.cost = cost_dict
    model.w = w_dict
    model.r = r_dict
    model.s = s_dict
    
    alpha_dict = df_criteria.set_index('Criterion')['Alpha'].to_dict()
    cap_dict = df_criteria.set_index('Criterion')['Capacity'].to_dict()
    
    model.alpha = alpha_dict
    model.capacity = cap_dict
    
    # Define Decision Variables
    model.x = Var(model.Strategies, domain=Binary)
    
    # Objective: Maximize total weighted impact score
    def obj_rule(model):
        return sum(model.s[i, j] * model.x[i, j] for (i, j) in model.Strategies)
    model.obj = Objective(rule=obj_rule, sense=maximize)
    
    # Constraint 1: Total Budget Upper Bound Constraint
    def total_budget_rule(model):
        return sum(model.cost[i, j] * model.x[i, j] for (i, j) in model.Strategies) <= model.B_total
    model.total_budget_constraint = Constraint(rule=total_budget_rule)
    
    # Constraint 2: Minimum Budget Share Constraint per Criterion
    def min_budget_share_rule(model, i):
        strats_under_i = [j for (c, j) in model.Strategies if c == i]
        if not strats_under_i:
            return Constraint.Skip
        return sum(model.cost[i, j] * model.x[i, j] for j in strats_under_i) >= model.alpha[i] * model.B_total
    model.min_budget_share_constraint = Constraint(model.Criteria, rule=min_budget_share_rule)
    
    # Constraint 3: Capacity Upper Bound per Criterion
    def capacity_rule(model, i):
        strats_under_i = [j for (c, j) in model.Strategies if c == i]
        if not strats_under_i:
            return Constraint.Skip
        return sum(model.x[i, j] for j in strats_under_i) <= model.capacity[i]
    model.capacity_constraint = Constraint(model.Criteria, rule=capacity_rule)
    
    # Constraint 4: High-Impact Strategy Requirements
    if ('A', '3') in model.Strategies:
        model.high_impact_A3 = Constraint(expr=model.x['A', '3'] >= 1)
    if ('B', '1') in model.Strategies:
        model.high_impact_B1 = Constraint(expr=model.x['B', '1'] >= 1)
    if ('C', '1') in model.Strategies and ('C', '2') in model.Strategies:
        model.high_impact_C = Constraint(expr=model.x['C', '1'] + model.x['C', '2'] >= 1)
    if ('D', '3') in model.Strategies:
        model.high_impact_D3 = Constraint(expr=model.x['D', '3'] >= 1)
    if ('E', '1') in model.Strategies:
        model.high_impact_E1 = Constraint(expr=model.x['E', '1'] >= 1)
        
    # Hardcoded Precondition Constraints (same as Model 1):
    if ('C', '2') in model.Strategies and ('C', '1') in model.Strategies:
        model.precond_C = Constraint(expr=model.x['C', '2'] <= model.x['C', '1'])
    if ('D', '5') in model.Strategies and ('D', '1') in model.Strategies:
        model.precond_D = Constraint(expr=model.x['D', '5'] <= model.x['D', '1'])
    if ('G', '4') in model.Strategies and ('G', '1') in model.Strategies:
        model.precond_G = Constraint(expr=model.x['G', '4'] <= model.x['G', '1'])
    if ('E', '2') in model.Strategies and ('E', '1') in model.Strategies:
        model.precond_E = Constraint(expr=model.x['E', '2'] <= model.x['E', '1'])
        
    # Hardcoded Mutual Exclusion Constraints (same as Model 1):
    if ('C', '4') in model.Strategies and ('C', '1') in model.Strategies:
        model.exclusion_C = Constraint(expr=model.x['C', '4'] + model.x['C', '1'] <= 1)
    if ('E', '1') in model.Strategies and ('D', '1') in model.Strategies:
        model.exclusion_ED = Constraint(expr=model.x['E', '1'] + model.x['D', '1'] <= 1)
        
    return model

class TeeIO:
    """
    A custom stream class that redirects writes to both a file and standard output.
    Used to capture solver logs in real-time.
    """
    def __init__(self, filename, mode='w'):
        self.file = open(filename, mode)
        self.stdout = sys.stdout
        
    def write(self, data):
        self.file.write(data)
        self.stdout.write(data)
        
    def flush(self):
        self.file.flush()
        self.stdout.flush()
        
    def close(self):
        self.file.close()

def solve_model(model, log_path):
    """
    Solves a Pyomo model using Gurobi and logs output to the specified log_path.
    """
    solver = SolverFactory('gurobi')
    
    print(f"\n--- Solving {model.name} with Gurobi (logging to {log_path}) ---")
    start_time = datetime.datetime.now()
    
    # Set up TeeIO to capture optimization logs in real-time
    tee = TeeIO(log_path, 'w')
    original_stdout = sys.stdout
    sys.stdout = tee
    
    try:
        results = solver.solve(model, tee=True)
        solve_time = (datetime.datetime.now() - start_time).total_seconds()
        solver_status = results.solver.status
        termination_cond = results.solver.termination_condition
    except Exception as e:
        sys.stdout = original_stdout
        tee.close()
        print(f"Solver execution failed: {e}")
        
        print("Attempting to use direct solver interface ('gurobi_direct')...")
        solver = SolverFactory('gurobi_direct')
        
        tee = TeeIO(log_path, 'w')
        sys.stdout = tee
        try:
            results = solver.solve(model, tee=True)
            solve_time = (datetime.datetime.now() - start_time).total_seconds()
            solver_status = results.solver.status
            termination_cond = results.solver.termination_condition
        except Exception as e_inner:
            sys.stdout = original_stdout
            tee.close()
            print(f"Direct solver interface also failed: {e_inner}")
            return None, "Error", "Failed to launch solver", 0.0
            
    sys.stdout = original_stdout
    tee.close()
    
    print(f"Solver completed in {solve_time:.4f} seconds.")
    print(f"Solver Status: {solver_status}")
    print(f"Termination Condition: {termination_cond}")
    return results, solver_status, termination_cond, solve_time

def write_debug_info(model, solver_status, termination_cond, solve_time, model_type, debug_path):
    """
    Writes model sets, parameters, decision variables, and solver metadata
    to a readable text report. Handles both Model 1 and Model 2 parameters.
    """
    is_optimal = (termination_cond == TerminationCondition.optimal or 
                  solver_status == SolverStatus.ok)
                  
    with open(debug_path, 'w') as f:
        f.write("=" * 80 + "\n")
        f.write(f"                 BILP MODEL {model_type} DEBUG INFORMATION\n")
        f.write("=" * 80 + "\n\n")
        
        # 1. Solution Metadata
        f.write("--- SOLUTION METADATA ---\n")
        f.write(f"Timestamp:             {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Model Objective:       {'Minimize Budget (Model 1)' if model_type == 1 else 'Maximize Fertility Rate (Model 2)'}\n")
        f.write(f"Solver:                Gurobi\n")
        f.write(f"Solver Status:         {solver_status}\n")
        f.write(f"Termination Condition: {termination_cond}\n")
        f.write(f"Solve Time (Seconds):  {solve_time:.4f}\n")
        if is_optimal:
            if model_type == 1:
                f.write(f"Objective (Total Cost): {value(model.obj):.2f}\n")
                total_impact = sum(model.s[i, j] * value(model.x[i, j]) for (i, j) in model.Strategies)
                f.write(f"Total Impact Achieved:  {total_impact:.6f}\n")
            else:
                total_cost = sum(model.cost[i, j] * value(model.x[i, j]) for (i, j) in model.Strategies)
                f.write(f"Total Cost (Calculated):{total_cost:.2f}\n")
                f.write(f"Objective (Total Impact): {value(model.obj):.6f}\n")
        else:
            f.write("Objective/Cost/Impact:  N/A (Not solved to optimality)\n")
        f.write("\n")
        
        # 2. Sets
        f.write("--- SETS ---\n")
        f.write(f"Criteria Set (size={len(model.Criteria)}):\n")
        f.write(f"  {list(model.Criteria)}\n\n")
        
        f.write(f"Strategies Set (size={len(model.Strategies)}):\n")
        for i, j in sorted(model.Strategies):
            f.write(f"  ({i}, {j})\n")
        f.write("\n")
        
        # 3. Parameters
        f.write("--- PARAMETERS ---\n")
        if model_type == 1:
            f.write(f"TFR Target (T): {model.T}\n\n")
            f.write("Criteria Parameters:\n")
            f.write(f"  {'Criterion':<10} | {'m (MinStrategy)':<16} | {'B (BudgetCap)':<16}\n")
            f.write("  " + "-" * 50 + "\n")
            for i in sorted(model.Criteria):
                f.write(f"  {i:<10} | {model.m[i]:<16} | {model.B[i]:<16.2f}\n")
        else:
            f.write(f"Total Budget (B_total): {model.B_total}\n\n")
            f.write("Criteria Parameters:\n")
            f.write(f"  {'Criterion':<10} | {'Alpha (MinShare)':<16} | {'Capacity (M_i)':<16}\n")
            f.write("  " + "-" * 50 + "\n")
            for i in sorted(model.Criteria):
                f.write(f"  {i:<10} | {model.alpha[i]:<16.4f} | {model.capacity[i]:<16}\n")
        f.write("\n")
        
        f.write("Strategy Parameters:\n")
        f.write(f"  {'Criterion':<10} | {'Strategy':<10} | {'w (Weight)':<12} | {'r (Rate)':<12} | {'Cost':<12} | {'s (Score)':<12}\n")
        f.write("  " + "-" * 79 + "\n")
        for i, j in sorted(model.Strategies):
            f.write(f"  {i:<10} | {j:<10} | {model.w[i, j]:<12.6f} | {model.r[i, j]:<12.4f} | {model.cost[i, j]:<12.2f} | {model.s[i, j]:<12.6f}\n")
        f.write("\n")
        
        # 4. Decision Variables
        f.write("--- DECISION VARIABLES ---\n")
        if is_optimal:
            f.write(f"  {'Criterion':<10} | {'Strategy':<10} | {'Value (x_ij)':<12} | {'Status':<12}\n")
            f.write("  " + "-" * 53 + "\n")
            for i, j in sorted(model.Strategies):
                val = value(model.x[i, j])
                val_clean = 0.0 if abs(val) < 1e-9 else val
                status = "Selected" if round(val_clean) == 1 else "Not Selected"
                f.write(f"  {i:<10} | {j:<10} | {val_clean:<12.1f} | {status:<12}\n")
        else:
            f.write("  No solution values available (model not solved to optimality).\n")
        f.write("\n")
        f.write("=" * 80 + "\n")
        
    print(f"Debug report {model_type} written to: {debug_path}")

def style_excel_file(file_path):
    """
    Styles the exported Excel file to have premium look-and-feel.
    Uses openpyxl to adjust styles, fonts, widths, and headers.
    """
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    
    wb = openpyxl.load_workbook(file_path)
    
    # Premium color palette
    font_family = "Segoe UI"
    header_fill = PatternFill(start_color="1A365D", end_color="1A365D", fill_type="solid") # Deep navy
    header_font = Font(name=font_family, size=11, bold=True, color="FFFFFF")
    data_font = Font(name=font_family, size=10, color="333333")
    bold_data_font = Font(name=font_family, size=10, bold=True, color="1A365D")
    
    border_side = Side(border_style="thin", color="E2E8F0")
    thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    center_align = Alignment(horizontal="center", vertical="center")
    
    # Custom fills for comparison status
    both_fill = PatternFill(start_color="DEF7EC", end_color="DEF7EC", fill_type="solid") # Soft green
    both_font = Font(name=font_family, size=10, bold=True, color="03543F")
    
    m1_only_fill = PatternFill(start_color="EBF5FF", end_color="EBF5FF", fill_type="solid") # Soft blue
    m1_only_font = Font(name=font_family, size=10, bold=True, color="1E429F")
    
    m2_only_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid") # Soft orange
    m2_only_font = Font(name=font_family, size=10, bold=True, color="92400E")
    
    neither_font = Font(name=font_family, size=10, color="9CA3AF")
    
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        ws.views.sheetView[0].showGridLines = True
        
        max_row = ws.max_row
        max_col = ws.max_column
        
        # Header Row (Row 1)
        headers = [ws.cell(row=1, column=col).value for col in range(1, max_col + 1)]
        for col in range(1, max_col + 1):
            cell = ws.cell(row=1, column=col)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center_align
            cell.border = thin_border
            ws.row_dimensions[1].height = 28
            
        # Data Rows
        for row in range(2, max_row + 1):
            ws.row_dimensions[row].height = 20
            for col in range(1, max_col + 1):
                cell = ws.cell(row=row, column=col)
                cell.font = data_font
                cell.border = thin_border
                
                header = headers[col - 1]
                val = cell.value
                
                if 'Summary' in sheet_name:
                    if col == 1:
                        cell.font = bold_data_font
                        cell.alignment = left_align
                    else:
                        cell.alignment = right_align
                elif sheet_name == 'Model_Comparison':
                    # Formatting logic for comparison sheet
                    if header in ['Criterion', 'Strategy']:
                        cell.alignment = center_align
                    elif header in ['w_i', 'r_ij', 's_ij']:
                        cell.alignment = right_align
                        cell.number_format = "0.000000" if header in ['w_i', 's_ij'] else "0.0000"
                    elif header == 'Cost':
                        cell.alignment = right_align
                        cell.number_format = "$#,##0.00"
                    elif header in ['Model 1 Selected', 'Model 2 Selected']:
                        cell.alignment = center_align
                        if val == 1:
                            cell.font = Font(name=font_family, size=10, bold=True)
                        else:
                            cell.font = neither_font
                    elif header == 'Comparison':
                        cell.alignment = center_align
                        if val == 'Both Selected':
                            cell.fill = both_fill
                            cell.font = both_font
                        elif val == 'Only Model 1':
                            cell.fill = m1_only_fill
                            cell.font = m1_only_font
                        elif val == 'Only Model 2':
                            cell.fill = m2_only_fill
                            cell.font = m2_only_font
                        else:
                            cell.font = neither_font
                else:
                    # Detailed strategy sheets for individual models
                    if header in ['Criterion', 'Strategy']:
                        cell.alignment = center_align
                    elif header in ['w_i', 'r_ij', 's_ij']:
                        cell.alignment = right_align
                        cell.number_format = "0.000000" if header in ['w_i', 's_ij'] else "0.0000"
                    elif header == 'Cost':
                        cell.alignment = right_align
                        cell.number_format = "$#,##0.00"
                    elif header == 'Selected':
                        cell.alignment = center_align
                        if val == 1:
                            cell.fill = both_fill
                            cell.font = both_font
                        else:
                            cell.font = neither_font
                            
        # Autofit columns
        for col in range(1, max_col + 1):
            col_letter = get_column_letter(col)
            max_len = 0
            for row in range(1, max_row + 1):
                cell = ws.cell(row=row, column=col)
                val = cell.value
                if val is not None:
                    val_str = str(val)
                    if cell.number_format == "$#,##0.00":
                        val_str = f"${float(val):,.2f}"
                    elif cell.number_format == "0.000000":
                        val_str = f"{float(val):.6f}"
                    elif cell.number_format == "0.0000":
                        val_str = f"{float(val):.4f}"
                    max_len = max(max_len, len(val_str))
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
            
    wb.save(file_path)
    print("Excel styling and formatting complete!")

def export_dual_results(model1, results1, solver_status1, termination_cond1, solve_time1,
                        model2, results2, solver_status2, termination_cond2, solve_time2,
                        output_path):
    """
    Extracts solution values from both models, builds detailed tables,
    creates a side-by-side comparison worksheet, and writes to Excel with styles.
    """
    is_opt1 = (termination_cond1 == TerminationCondition.optimal or solver_status1 == SolverStatus.ok)
    is_opt2 = (termination_cond2 == TerminationCondition.optimal or solver_status2 == SolverStatus.ok)
    
    # 1. Model 1 Summary
    m1_summary = []
    m1_summary.append(('Status', 'Optimal' if is_opt1 else f"Failed: {termination_cond1}"))
    obj_val1 = value(model1.obj) if is_opt1 else 0.0
    tot_impact1 = sum(model1.s[i, j] * value(model1.x[i, j]) for (i, j) in model1.Strategies) if is_opt1 else 0.0
    num_selected1 = sum(int(round(value(model1.x[i, j]))) for (i, j) in model1.Strategies) if is_opt1 else 0
    m1_summary.append(('Total Cost (Objective)', obj_val1))
    m1_summary.append(('Total Impact Achieved', tot_impact1))
    m1_summary.append(('Target Impact (T)', model1.T))
    m1_summary.append(('Strategies Selected', num_selected1))
    m1_summary.append(('Solver', 'Gurobi'))
    m1_summary.append(('Solve Time (Seconds)', solve_time1))
    df_m1_summary = pd.DataFrame(m1_summary, columns=['Metric', 'Value'])
    
    # 2. Model 2 Summary
    m2_summary = []
    m2_summary.append(('Status', 'Optimal' if is_opt2 else f"Failed: {termination_cond2}"))
    obj_val2 = value(model2.obj) if is_opt2 else 0.0
    tot_cost2 = sum(model2.cost[i, j] * value(model2.x[i, j]) for (i, j) in model2.Strategies) if is_opt2 else 0.0
    num_selected2 = sum(int(round(value(model2.x[i, j]))) for (i, j) in model2.Strategies) if is_opt2 else 0
    m2_summary.append(('Total Impact (Objective)', obj_val2))
    m2_summary.append(('Total Cost (Calculated)', tot_cost2))
    m2_summary.append(('Total Budget Limit (B_total)', model2.B_total))
    m2_summary.append(('Strategies Selected', num_selected2))
    m2_summary.append(('Solver', 'Gurobi'))
    m2_summary.append(('Solve Time (Seconds)', solve_time2))
    df_m2_summary = pd.DataFrame(m2_summary, columns=['Metric', 'Value'])
    
    # 3. Model 1 Strategy Tables
    m1_all = []
    m1_selected = []
    for (i, j) in model1.Strategies:
        sel = int(round(value(model1.x[i, j]))) if is_opt1 else 0
        row = {'Criterion': i, 'Strategy': j, 'w_i': model1.w[i, j], 'r_ij': model1.r[i, j], 'Cost': model1.cost[i, j], 's_ij': model1.s[i, j], 'Selected': sel}
        m1_all.append(row)
        if sel == 1:
            m1_selected.append({'Criterion': i, 'Strategy': j, 'w_i': model1.w[i, j], 'r_ij': model1.r[i, j], 'Cost': model1.cost[i, j], 's_ij': model1.s[i, j]})
    df_m1_all = pd.DataFrame(m1_all).sort_values(by=['Criterion', 'Strategy']).reset_index(drop=True)
    df_m1_sel = pd.DataFrame(m1_selected).sort_values(by=['Criterion', 'Strategy']).reset_index(drop=True) if m1_selected else pd.DataFrame(columns=['Criterion', 'Strategy', 'w_i', 'r_ij', 'Cost', 's_ij'])
    
    # 4. Model 2 Strategy Tables
    m2_all = []
    m2_selected = []
    for (i, j) in model2.Strategies:
        sel = int(round(value(model2.x[i, j]))) if is_opt2 else 0
        row = {'Criterion': i, 'Strategy': j, 'w_i': model2.w[i, j], 'r_ij': model2.r[i, j], 'Cost': model2.cost[i, j], 's_ij': model2.s[i, j], 'Selected': sel}
        m2_all.append(row)
        if sel == 1:
            m2_selected.append({'Criterion': i, 'Strategy': j, 'w_i': model2.w[i, j], 'r_ij': model2.r[i, j], 'Cost': model2.cost[i, j], 's_ij': model2.s[i, j]})
    df_m2_all = pd.DataFrame(m2_all).sort_values(by=['Criterion', 'Strategy']).reset_index(drop=True)
    df_m2_sel = pd.DataFrame(m2_selected).sort_values(by=['Criterion', 'Strategy']).reset_index(drop=True) if m2_selected else pd.DataFrame(columns=['Criterion', 'Strategy', 'w_i', 'r_ij', 'Cost', 's_ij'])
    
    # 5. Model Comparison Sheet
    # A. Summary Compare
    compare_summary_data = [
        ('Solver Status', 'Optimal' if is_opt1 else 'Failed', 'Optimal' if is_opt2 else 'Failed'),
        ('Optimization Objective', 'Minimize Cost (Budget)', 'Maximize Fertility Rate (s_ij)'),
        ('Objective Function Value', f"${obj_val1:,.2f}" if is_opt1 else "N/A", f"{obj_val2:.6f}" if is_opt2 else "N/A"),
        ('Total Cost (Budget Spent)', f"${obj_val1:,.2f}" if is_opt1 else "N/A", f"${tot_cost2:,.2f}" if is_opt2 else "N/A"),
        ('Total Impact Score Achieved', f"{tot_impact1:.6f}" if is_opt1 else "N/A", f"{obj_val2:.6f}" if is_opt2 else "N/A"),
        ('Strategies Selected Count', num_selected1, num_selected2),
        ('Solve Time (Seconds)', f"{solve_time1:.4f}", f"{solve_time2:.4f}")
    ]
    df_compare_summary = pd.DataFrame(compare_summary_data, columns=['Metric', 'Model 1 (Min Budget)', 'Model 2 (Max Fertility Rate)'])
    
    # B. Strategy Selection Compare
    strat_compare = []
    m1_selections = {(r['Criterion'], r['Strategy']): r['Selected'] for r in m1_all}
    m2_selections = {(r['Criterion'], r['Strategy']): r['Selected'] for r in m2_all}
    
    for (i, j) in model1.Strategies:
        s1 = m1_selections.get((i, j), 0)
        s2 = m2_selections.get((i, j), 0)
        
        if s1 == 1 and s2 == 1:
            comparison = 'Both Selected'
        elif s1 == 1 and s2 == 0:
            comparison = 'Only Model 1'
        elif s1 == 0 and s2 == 1:
            comparison = 'Only Model 2'
        else:
            comparison = 'Neither Selected'
            
        row = {
            'Criterion': i,
            'Strategy': j,
            'w_i': model1.w[i, j],
            'r_ij': model1.r[i, j],
            'Cost': model1.cost[i, j],
            's_ij': model1.s[i, j],
            'Model 1 Selected': s1,
            'Model 2 Selected': s2,
            'Comparison': comparison
        }
        strat_compare.append(row)
        
    df_strat_compare = pd.DataFrame(strat_compare).sort_values(by=['Criterion', 'Strategy']).reset_index(drop=True)
    
    # Write all sheets
    print(f"\nWriting comparison results to: {output_path}")
    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        df_compare_summary.to_excel(writer, sheet_name='Solution_Summary', index=False)
        df_strat_compare.to_excel(writer, sheet_name='Model_Comparison', index=False)
        
        df_m1_summary.to_excel(writer, sheet_name='M1_Summary', index=False)
        df_m1_sel.to_excel(writer, sheet_name='M1_Selected_Strategies', index=False)
        df_m1_all.to_excel(writer, sheet_name='M1_All_Strategies_Details', index=False)
        
        df_m2_summary.to_excel(writer, sheet_name='M2_Summary', index=False)
        df_m2_sel.to_excel(writer, sheet_name='M2_Selected_Strategies', index=False)
        df_m2_all.to_excel(writer, sheet_name='M2_All_Strategies_Details', index=False)
        
    style_excel_file(output_path)
    
    print("\n--- Comparative Metrics ---")
    for r in compare_summary_data:
        print(f"  {r[0]:<30} | Model 1: {r[1]:<30} | Model 2: {r[2]}")

def main():
    parser = argparse.ArgumentParser(description="Solve Model 1 and Model 2 using Pyomo and Gurobi.")
    parser.add_argument('--input', type=str, default='input_template.xlsx', help="Path to Excel input data file")
    parser.add_argument('--output', type=str, default='solution_output.xlsx', help="Path to Excel output results file")
    args = parser.parse_args()
    
    print(f"Input file: {args.input}")
    print(f"Output file: {args.output}")
    
    # 1. Load Data
    T, B_total, df_criteria, df_strategies = load_data(args.input)
    print(f"Loaded target T: {T}")
    print(f"Loaded total budget limit B_total: {B_total}")
    print(f"Loaded {len(df_criteria)} Criteria and {len(df_strategies)} Strategies.")
    
    # 2. Build Models
    model1 = build_model_1(T, df_criteria, df_strategies)
    model2 = build_model_2(B_total, df_criteria, df_strategies)
    print("Both Pyomo models compiled successfully.")
    
    # 3. Solve Models
    results1, solver_status1, termination_cond1, solve_time1 = solve_model(model1, log_path='solver_log_model_1.txt')
    results2, solver_status2, termination_cond2, solve_time2 = solve_model(model2, log_path='solver_log_model_2.txt')
    
    if results1 is None or results2 is None:
        print("Error: One or both models failed to solve.")
        sys.exit(1)
        
    # 4. Export Debug Plain Text Reports
    write_debug_info(model1, solver_status1, termination_cond1, solve_time1, 1, 'debug_info_model_1.txt')
    write_debug_info(model2, solver_status2, termination_cond2, solve_time2, 2, 'debug_info_model_2.txt')
    
    # 5. Export Comparative Excel Workbook
    export_results = export_dual_results(
        model1, results1, solver_status1, termination_cond1, solve_time1,
        model2, results2, solver_status2, termination_cond2, solve_time2,
        args.output
    )

if __name__ == '__main__':
    main()
