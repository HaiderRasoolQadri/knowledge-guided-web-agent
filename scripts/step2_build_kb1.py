import pandas as pd
import json
import os

# Check if file exists and is readable
csv_path = 'data/train.csv'
if not os.path.exists(csv_path):
    print(f"Error: {csv_path} not found!")
    print(f"Current directory: {os.getcwd()}")
    print(f"Files in data/: {os.listdir('data') if os.path.exists('data') else 'data directory not found'}")
    exit(1)

# Read CSV file instead of Parquet
df = pd.read_csv(csv_path)
print(f"Loaded {len(df)} rows from CSV")

kb1 = {}

for _, row in df.iterrows():
    # Check if required columns exist
    if 'domain' not in row or 'subdomain' not in row or 'action_reprs' not in row:
        print(f"Warning: Missing required columns in row {_}")
        continue
    
    domain    = str(row['domain']).lower().replace(' ', '_')
    subdomain = str(row['subdomain']).lower().replace(' ', '_')
    key       = f"{domain}_{subdomain}"
    
    actions = []
    action_reprs = row['action_reprs']
    
    # Handle if action_reprs is a string representation of a list
    if isinstance(action_reprs, str):
        try:
            action_reprs = eval(action_reprs)  # Convert string to list
        except:
            action_reprs = [action_reprs]  # Treat as single item
    
    for action_repr in action_reprs:
        a = str(action_repr).upper()
        if 'SELECT'   in a: actions.append('SELECT')
        elif 'TYPE'   in a: actions.append('TYPE')
        elif 'CLICK'  in a: actions.append('CLICK')
        elif 'SCROLL' in a: actions.append('SCROLL')
    
    # Only add if not already seen
    if key not in kb1 and len(actions) > 0:
        kb1[key] = actions

# Create kb directory if it doesn't exist
os.makedirs('kb', exist_ok=True)

with open('kb/kb1.json', 'w') as f:
    json.dump(kb1, f, indent=2)

print(f"KB1 built with {len(kb1)} task types")
print("\nSample entries:")
for k, v in list(kb1.items())[:5]:
    print(f"  {k}: {v}")