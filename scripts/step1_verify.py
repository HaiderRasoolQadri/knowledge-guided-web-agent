import pandas as pd

# Change this line to read your CSV file
df = pd.read_csv('data/train.csv')  # Changed from read_parquet to read_csv, and filename
print(f"Total tasks: {len(df)}")
print(f"Columns: {df.columns.tolist()}")
print(f"\nDomains: {df['domain'].unique()}")
print(f"\nSample task: {df.iloc[0]['confirmed_task']}")
print(f"Sample action_reprs: {df.iloc[0]['action_reprs'][:3]}")