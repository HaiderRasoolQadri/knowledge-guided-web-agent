import pandas as pd
import json
import ast
import sys
sys.path.append('agent')
from kb2_filter import filter_elements
from llm_selector import ask_llm

df = pd.read_csv('data/train.csv')

with open('kb/kb1.json') as f:
    KB1 = json.load(f)

def get_action_type(action_repr):
    a = str(action_repr).upper()
    if   'SELECT' in a: return 'SELECT'
    elif 'TYPE'   in a: return 'TYPE'
    elif 'CLICK'  in a: return 'CLICK'
    elif 'SCROLL' in a: return 'SCROLL'
    else:               return 'CLICK'

def extract_html(actions_raw):
    if isinstance(actions_raw, str):
        # Try ast.literal_eval first
        try:
            actions_dict = ast.literal_eval(actions_raw)
            if isinstance(actions_dict, dict):
                return actions_dict.get('cleaned_html', None)
        except:
            pass
        # Fallback to string search
        start = actions_raw.find("'cleaned_html': '") + len("'cleaned_html': '")
        end   = actions_raw.find("', 'neg_candidates'")
        if start == -1 or end == -1:
            return None
        return actions_raw[start:end]
    return None

def parse_action_reprs(action_reprs):
    if isinstance(action_reprs, str):
        try:
            return ast.literal_eval(action_reprs)
        except:
            return [action_reprs]
    return action_reprs

def run_agent_on_task(row, use_kb2=True):
    task         = row['confirmed_task']
    actions_raw  = row['actions']
    action_reprs = parse_action_reprs(row['action_reprs'])

    html = extract_html(actions_raw)
    if not html:
        return []

    chosen_elements = []

    for action_repr in action_reprs:
        action_type = get_action_type(action_repr)

        if use_kb2:
            # FIX: Pass task_keyword for task-aware scoring
            candidates = filter_elements(html, action_type, task_keyword=task, top_n=5)
            if not candidates:
                chosen_elements.append(None)
                continue
            if len(candidates) == 1:
                chosen = candidates[0]
            else:
                try:
                    choice_num = ask_llm(task, action_type, candidates)
                    idx = max(0, min(choice_num - 1, len(candidates) - 1))
                    chosen = candidates[idx]
                except Exception as e:
                    print(f"LLM error: {e}, defaulting to rank 1")
                    chosen = candidates[0]
        else:
            chosen = None

        chosen_elements.append(
            chosen['backend_node_id'] if chosen else None
        )

    return chosen_elements

# Test on 3 tasks
print("Testing agent on 3 tasks...\n")
for i in range(3):
    row = df.iloc[i]
    print(f"Task {i}: {row['confirmed_task'][:60]}")
    results = run_agent_on_task(row, use_kb2=True)
    print(f"Agent chose elements: {results}")
    print()