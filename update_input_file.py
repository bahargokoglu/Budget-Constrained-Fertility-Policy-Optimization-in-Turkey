import pandas as pd
import os

def update_input_template():
    file_path = 'input_template.xlsx'
    if not os.path.exists(file_path):
        print(f"Error: {file_path} not found.")
        return

    # Read existing sheets
    xl = pd.ExcelFile(file_path)
    df_params = pd.read_excel(file_path, sheet_name='Parameters')
    df_criteria = pd.read_excel(file_path, sheet_name='Criteria')
    df_strategies = pd.read_excel(file_path, sheet_name='Strategies')
    
    # 1. Update Parameters sheet
    # Append B_total if not present
    if not df_params['Parameter'].astype(str).str.contains('B_total|Total Budget', case=False, na=False).any():
        new_row = pd.DataFrame({'Parameter': ['Total Budget (B_total)'], 'Value': [200.0]})
        df_params = pd.concat([df_params, new_row], ignore_index=True)
        print("Added B_total to Parameters.")
        
    # 2. Update Criteria sheet
    # Add Alpha if not present
    if 'Alpha' not in df_criteria.columns:
        df_criteria['Alpha'] = 0.05
        print("Added Alpha column to Criteria.")
        
    # Add Capacity if not present
    if 'Capacity' not in df_criteria.columns:
        df_criteria['Capacity'] = 4
        print("Added Capacity column to Criteria.")
        
    # Write back to the same Excel workbook
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        df_params.to_excel(writer, sheet_name='Parameters', index=False)
        df_criteria.to_excel(writer, sheet_name='Criteria', index=False)
        df_strategies.to_excel(writer, sheet_name='Strategies', index=False)
        
    print(f"Successfully updated {file_path} in-place!")

if __name__ == '__main__':
    update_input_template()
