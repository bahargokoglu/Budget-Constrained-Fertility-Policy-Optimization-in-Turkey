#!/usr/bin/env python3
"""
Driver script to run the Pyomo-Gurobi BILP Optimization model.
It activates the virtual environment if it isn't already active,
runs the model solver script, and displays the final results.
"""
import os
import subprocess
import sys

def main():
    # Workspace path
    workspace_dir = "/Users/sami/AHP"
    
    # Path to virtualenv python
    venv_python = os.path.join(workspace_dir, ".venv", "bin", "python3")
    solver_script = os.path.join(workspace_dir, "model.py")
    input_file = os.path.join(workspace_dir, "input_template.xlsx")
    output_file = os.path.join(workspace_dir, "solution_output.xlsx")
    
    if not os.path.exists(venv_python):
        print(f"Error: Virtual environment python '{venv_python}' not found.")
        print("Please create the virtual environment first.")
        sys.exit(1)
        
    print("=" * 60)
    print("      Starting Pyomo-Gurobi BILP Optimization Solver")
    print("=" * 60)
    
    # Construct command
    cmd = [venv_python, solver_script, "--input", input_file, "--output", output_file]
    
    print(f"Running command: {' '.join(cmd)}")
    try:
        # Run process
        result = subprocess.run(cmd, cwd=workspace_dir, check=True)
        if result.returncode == 0:
            print("\n" + "=" * 60)
            print("      Optimization Completed Successfully!")
            print(f"      Results saved to: {output_file}")
            print("=" * 60)
    except subprocess.CalledProcessError as e:
        print(f"\nError running optimization: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
