"""
Diagnostic: For failing tasks, find the ground truth element in HTML
and compare its attributes to what KB2 ranked highest.
This tells us exactly WHY the correct element isn't ranking.
"""
import pandas as pd
import ast
import re
import sys
sys.path.append('agent')
from bs4 import BeautifulSoup
from kb2_filter import filter_elements, score_element, _extract_keywords
import json

with open('kb/kb2.json', 'r') as f:
    KB2 = json.load(f)

df = pd.read_csv('data/train.csv')

def extract_html(actions_raw):
    if not isinstance(actions_raw, str):
        return None
    try:
        actions_dict = ast.literal_eval(actions_raw)
        if isinstance(actions_dict, dict):
            return actions_dict.get('cleaned_html', None)
    except:
        pass
    match = re.search(r"'cleaned_html':\s*'(.*?)'(?:,\s*'(?:neg_candidates|pos_candidates))", 
                      actions_raw, re.DOTALL)
    if match:
        return match.group(1)
    start = actions_raw.find("'cleaned_html': '") + len("'cleaned_html': '")
    end   = actions_raw.find("', 'neg_candidates'")
    if start > 16 and end > start:
        return actions_raw[start:end]
    return None

def get_ground_truth(actions_raw):
    try:
        try:
            actions_dict = ast.literal_eval(actions_raw)
            if isinstance(actions_dict, dict):
                pos = actions_dict.get('pos_candidates', [])
                if isinstance(pos, list) and len(pos) > 0:
                    candidate = pos[0]
                    if isinstance(candidate, dict):
                        return str(candidate.get('backend_node_id', ''))
        except:
            pass
        pos_start = actions_raw.find("'pos_candidates'")
        if pos_start == -1:
            return None
        pos_chunk = actions_raw[pos_start:pos_start + 1500]
        neg_pos = pos_chunk.find("neg_candidates")
        if neg_pos > 0:
            pos_chunk = pos_chunk[:neg_pos]
        id_pattern = re.compile(r"""['"]backend_node_id['"]:\s*['"](\d+)['"]""")
        matches = id_pattern.findall(pos_chunk)
        if matches:
            return matches[-1]
        return None
    except:
        return None

def get_action_type(action_repr):
    a = str(action_repr).upper()
    if   'SELECT' in a: return 'SELECT'
    elif 'TYPE'   in a: return 'TYPE'
    elif 'CLICK'  in a: return 'CLICK'
    elif 'SCROLL' in a: return 'SCROLL'
    else:               return 'CLICK'

# Failing tasks from diagnostic output
failing_tasks = [3, 6, 7, 9, 17, 18, 19, 21, 23, 24, 26, 27, 28, 29, 30]

for i in failing_tasks[:10]:  # Examine first 10
    row = df.iloc[i]
    task = row['confirmed_task']
    actions_raw = row['actions']
    action_reprs = row['action_reprs']
    
    if isinstance(action_reprs, str):
        try:
            action_reprs = ast.literal_eval(action_reprs)
        except:
            action_reprs = [action_reprs]
    
    action_type = get_action_type(action_reprs[0])
    html = extract_html(actions_raw)
    gt_id = get_ground_truth(actions_raw)
    
    if not html or not gt_id:
        continue
    
    soup = BeautifulSoup(html, 'html.parser')
    
    # Find the ground truth element
    gt_element = soup.find(attrs={'backend_node_id': gt_id})
    
    print(f"\n{'='*80}")
    print(f"TASK {i}: {task[:70]}")
    print(f"Action: {action_type} | GT backend_node_id: {gt_id}")
    print(f"{'='*80}")
    
    if gt_element:
        print(f"\n  GROUND TRUTH ELEMENT:")
        print(f"    tag:         {gt_element.name}")
        print(f"    type:        {gt_element.attrs.get('type', '')}")
        print(f"    name:        {gt_element.attrs.get('name', '')}")
        print(f"    id:          {gt_element.attrs.get('id', '')}")
        print(f"    class:       {' '.join(gt_element.attrs.get('class', []))}")
        print(f"    aria-label:  {gt_element.attrs.get('aria-label', '')}")
        print(f"    placeholder: {gt_element.attrs.get('placeholder', '')}")
        print(f"    role:        {gt_element.attrs.get('role', '')}")
        print(f"    value:       {gt_element.attrs.get('value', '')}")
        print(f"    text:        {gt_element.get_text(strip=True)[:80]}")
        
        # Score the ground truth element
        rules = KB2.get(action_type, {}).get('rules', [])
        gt_score = score_element(gt_element, rules, task_keyword=task)
        print(f"    KB2 SCORE:   {gt_score}")
        
        # Show task keywords
        keywords = _extract_keywords(task)
        print(f"    Task keywords: {keywords}")
    else:
        print(f"\n  *** GROUND TRUTH ELEMENT NOT FOUND IN HTML! ***")
        # Search for it more broadly
        all_els = soup.find_all(True)
        for el in all_els:
            if el.attrs.get('backend_node_id') == gt_id:
                print(f"    Found at: <{el.name}> with attrs: {dict(el.attrs)}")
                break
    
    # Show KB2 top candidates
    candidates = filter_elements(html, action_type, task_keyword=task, top_n=5)
    print(f"\n  KB2 TOP CANDIDATES:")
    for j, c in enumerate(candidates):
        print(f"    Rank {j+1}: score={c['score']} | tag={c['tag']} | "
              f"name={c['name']} | id={c['id']} | "
              f"aria={c.get('aria','')} | ph={c.get('placeholder','')} | "
              f"text={c['text'][:50]}")
    
    print()