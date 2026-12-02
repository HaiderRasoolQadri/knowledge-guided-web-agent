import pandas as pd
import json
import sys
import ast  # For safely evaluating string representations
sys.path.append('agent')
from kb2_filter import filter_elements

# Read CSV instead of Parquet
df = pd.read_csv('data/train.csv')
print(f"Loaded {len(df)} rows from CSV")
print(f"Columns: {df.columns.tolist()}")

# Test on first 5 tasks
for i in range(min(5, len(df))):
    row = df.iloc[i]
    task = row['confirmed_task']
    actions_raw = row['actions']
    
    # Check if actions_raw is a string representation of a dict
    if isinstance(actions_raw, str):
        try:
            # Try to evaluate as Python literal
            actions_dict = ast.literal_eval(actions_raw)
            html = actions_dict.get('cleaned_html', '')
        except:
            # Fall back to string search
            html_start = actions_raw.find("'cleaned_html': '") + len("'cleaned_html': '")
            html_end   = actions_raw.find("', 'neg_candidates'")
            
            if html_start == -1 or html_end == -1:
                print(f"Task {i}: Could not extract HTML, skipping")
                continue
            
            html = actions_raw[html_start:html_end]
    else:
        # If it's already a dict
        html = actions_raw.get('cleaned_html', '')
    
    # Get action type from action_reprs
    action_reprs = row['action_reprs']
    
    # Handle if action_reprs is a string representation of a list
    if isinstance(action_reprs, str):
        try:
            action_reprs = ast.literal_eval(action_reprs)
        except:
            action_reprs = [action_reprs]
    
    first_action = str(action_reprs[0]).upper()
    if   'SELECT' in first_action: action_type = 'SELECT'
    elif 'TYPE'   in first_action: action_type = 'TYPE'
    elif 'CLICK'  in first_action: action_type = 'CLICK'
    else:                          action_type = 'CLICK'
    
    print(f"\nTask {i}: {task[:60]}")
    print(f"Action type: {action_type}")
    
    results = filter_elements(html, action_type)
    
    if results:
        print(f"KB2 returned {len(results)} candidates:")
        for j, r in enumerate(results):
            print(f"  Rank {j+1} | score={r['score']} | "
                  f"tag={r['tag']} | name={r['name']} | "
                  f"text={r['text'][:40]}")
    else:
        print("KB2 returned 0 candidates — rules need adjustment")