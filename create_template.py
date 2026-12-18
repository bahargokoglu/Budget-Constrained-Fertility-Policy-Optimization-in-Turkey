import pandas as pd

def create_template():
    # 1. General Parameters Sheet
    df_params = pd.DataFrame({
        'Parameter': ['TFR Target (T)'],
        'Value': [65.0]
    })
    
    # 2. Criteria Sheet
    # Criterion, MinStrategy (m_i), BudgetCap (B_i)
    df_criteria = pd.DataFrame({
        'Criterion': ['A', 'B', 'C', 'D', 'E', 'F', 'G'],
        'MinStrategy': [1, 1, 1, 1, 1, 1, 1],
        'BudgetCap': [100.0, 120.0, 150.0, 120.0, 100.0, 110.0, 180.0]
    })
    
    # 3. Strategies Sheet
    # Criterion, Strategy, Cost (c_ij), Impact (s_ij)
    # The strategies must contain indices 1, 2, 4, 5 for relevant criteria to support hardcoded constraints.
    strategies_data = [
        # Criterion A
        ('A', '1', 30.0, 5.0),
        ('A', '2', 45.0, 8.0),
        ('A', '3', 50.0, 9.0),
        # Criterion B
        ('B', '1', 55.0, 11.0),
        ('B', '2', 40.0, 8.0),
        ('B', '3', 60.0, 12.0),
        # Criterion C
        ('C', '1', 50.0, 10.0),
        ('C', '2', 40.0, 8.0),  # Precondition: C2 <= C1
        ('C', '3', 60.0, 12.0),
        ('C', '4', 30.0, 6.0),  # Mutual Exclusion: C4 + C1 <= 1
        # Criterion D
        ('D', '1', 40.0, 8.0),  # Mutual Exclusion: E1 + D1 <= 1
        ('D', '2', 50.0, 9.0),
        ('D', '3', 30.0, 5.0),
        ('D', '4', 60.0, 11.0),
        ('D', '5', 25.0, 4.0),  # Precondition: D5 <= D1
        # Criterion E
        ('E', '1', 40.0, 7.0),  # Mutual Exclusion: E1 + D1 <= 1
        ('E', '2', 35.0, 6.0),  # Precondition: E2 <= E1
        ('E', '3', 50.0, 10.0),
        # Criterion F
        ('F', '1', 65.0, 14.0),
        ('F', '2', 35.0, 7.0),
        ('F', '3', 45.0, 9.0),
        # Criterion G
        ('G', '1', 70.0, 15.0),
        ('G', '2', 50.0, 10.0),
        ('G', '3', 60.0, 12.0),
        ('G', '4', 45.0, 9.0),  # Precondition: G4 <= G1
    ]
    
    df_strategies = pd.DataFrame(strategies_data, columns=['Criterion', 'Strategy', 'Cost', 'Impact'])
    
    # Write to Excel workbook
    with pd.ExcelWriter('input_template.xlsx', engine='openpyxl') as writer:
        df_params.to_excel(writer, sheet_name='Parameters', index=False)
        df_criteria.to_excel(writer, sheet_name='Criteria', index=False)
        df_strategies.to_excel(writer, sheet_name='Strategies', index=False)
        
    print("Created input_template.xlsx successfully!")

if __name__ == '__main__':
    create_template()
