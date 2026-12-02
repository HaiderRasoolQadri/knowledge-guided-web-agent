import json
with open('kb/kb1.json', 'r') as f:
    KB1 = json.load(f)
import random
import pandas as pd
import csv
import ast
import sys
import os
import re
sys.path.append('agent')
from llm_selector import ask_llm
from kb2_filter import filter_elements, _extract_keywords
from bs4 import BeautifulSoup

os.makedirs('results', exist_ok=True)
df = pd.read_csv('data/train.csv')

def get_action_type_from_task_and_kb1(task, domain, subdomain):
    key = f"{domain}_{subdomain}"
    if key in KB1:
        return KB1[key][0]
    task_lower = task.lower()
    if any(w in task_lower for w in ['type', 'enter', 'input', 'write', 'provide', 'fill']):
        return 'TYPE'
    elif any(w in task_lower for w in ['select', 'choose', 'pick', 'set']):
        return 'SELECT'
    elif any(w in task_lower for w in ['click', 'press', 'tap', 'submit', 'go', 'search']):
        return 'CLICK'
    else:
        return 'CLICK'

def extract_html(actions_raw):
    if not isinstance(actions_raw, str):
        if isinstance(actions_raw, dict):
            return actions_raw.get('cleaned_html', None)
        return None
    try:
        actions_dict = ast.literal_eval(actions_raw)
        if isinstance(actions_dict, dict):
            return actions_dict.get('cleaned_html', None)
        elif isinstance(actions_dict, list) and len(actions_dict) > 0:
            if isinstance(actions_dict[0], dict):
                return actions_dict[0].get('cleaned_html', None)
    except:
        pass
    match = re.search(r"'cleaned_html':\s*'(.*?)'(?:,\s*'(?:neg_candidates|pos_candidates))", actions_raw, re.DOTALL)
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
            elif isinstance(actions_dict, list) and len(actions_dict) > 0:
                if isinstance(actions_dict[0], dict):
                    pos = actions_dict[0].get('pos_candidates', [])
                    if isinstance(pos, list) and len(pos) > 0:
                        candidate = pos[0]
                        if isinstance(candidate, dict):
                            return str(candidate.get('backend_node_id', ''))
        except:
            pass
        pos_start = actions_raw.find("'pos_candidates'")
        if pos_start == -1:
            pos_start = actions_raw.find('"pos_candidates"')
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

def parse_action_reprs(action_reprs):
    if isinstance(action_reprs, str):
        try:
            return ast.literal_eval(action_reprs)
        except:
            return [action_reprs]
    return action_reprs

results = []
TOTAL = min(100, len(df))
skipped = 0
skip_reasons = {'no_html': 0, 'no_gt': 0}

print(f"Running evaluation on {TOTAL} tasks...\n")
print(f"{'Task':<6} {'Action':<8} {'GT_ID':>8} {'Base':>5} {'T1':>4} {'T3':>4} {'T5':>4} {'T10':>4} {'Elems':>6} {'Match':>6} {'Rand':>5}")
print("-" * 75)

for i in range(TOTAL):
    row = df.iloc[i]
    task = row['confirmed_task']
    actions_raw = row['actions']
    action_reprs = parse_action_reprs(row['action_reprs'])

    html = extract_html(actions_raw)
    if not html:
        skipped += 1
        skip_reasons['no_html'] += 1
        continue

    ground_truth = get_ground_truth(actions_raw)
    if not ground_truth:
        skipped += 1
        skip_reasons['no_gt'] += 1
        continue

    domain = row['domain']
    subdomain = row['subdomain']
    action_type = get_action_type_from_task_and_kb1(task, domain, subdomain)

    candidates = filter_elements(html, action_type, task_keyword=task, top_n=10)
    all_ids = [c['backend_node_id'] for c in candidates] if candidates else []

    random.seed(42)
    random_choice = random.choice(all_ids) if all_ids else None
    random_correct = 1 if random_choice == ground_truth else 0

    kb2_top1 = 1 if (len(all_ids) >= 1 and all_ids[0] == ground_truth) else 0
    kb2_top3 = 1 if ground_truth in all_ids[:3] else 0
    kb2_top5 = 1 if ground_truth in all_ids[:5] else 0
    kb2_top10 = 1 if ground_truth in all_ids[:10] else 0

    llm_correct = 0
    if candidates:
        try:
            choice_num = ask_llm(task, action_type, candidates[:5])
            llm_pick = candidates[choice_num - 1]['backend_node_id']
            llm_correct = 1 if llm_pick == ground_truth else 0
        except:
            llm_correct = 0

    gt_rank = -1
    for rank_idx, cid in enumerate(all_ids):
        if cid == ground_truth:
            gt_rank = rank_idx + 1
            break

    soup_check = BeautifulSoup(html, 'html.parser')
    gt_el = soup_check.find(attrs={'backend_node_id': ground_truth})
    keyword_matchable = False
    if gt_el:
        task_words = _extract_keywords(task)
        gt_attrs_text = ' '.join([
            str(gt_el.attrs.get('name', '')).lower(),
            str(gt_el.attrs.get('id', '')).lower(),
            str(gt_el.attrs.get('aria-label', '')).lower(),
            str(gt_el.attrs.get('placeholder', '')).lower(),
            gt_el.get_text(strip=True).lower()[:100]
        ])
        keyword_matchable = any(w in gt_attrs_text for w in task_words if len(w) >= 3)

    all_interactive = soup_check.find_all(['input','button','select','a','textarea','div','span'])
    all_base_ids = [el.attrs.get('backend_node_id','') for el in all_interactive]
    base_correct = 1 if ground_truth in all_base_ids else 0
    total_elements = len(all_interactive)

    results.append({
        'task_id': i,
        'task': task[:60],
        'action_type': action_type,
        'ground_truth_id': ground_truth,
        'total_elements': total_elements,
        'top10_ids': str(all_ids),
        'kb2_top1': kb2_top1,
        'kb2_top3': kb2_top3,
        'kb2_top5': kb2_top5,
        'kb2_top10': kb2_top10,
        'llm_correct': llm_correct,
        'gt_rank': gt_rank,
        'baseline_correct': base_correct,
        'random_correct': random_correct,
        'keyword_matchable': 1 if keyword_matchable else 0
    })

    match_flag = 'KM' if keyword_matchable else '--'
    print(f"{i:<6} {action_type:<8} {ground_truth:>8} {'Y' if base_correct else 'N':>5} {'Y' if kb2_top1 else 'N':>4} {'Y' if kb2_top3 else 'N':>4} {'Y' if kb2_top5 else 'N':>4} {'Y' if kb2_top10 else 'N':>4} {total_elements:>6} {match_flag:>6} {'Y' if random_correct else 'N':>5}")

# Save CSV
if results:
    with open('results/results.csv', 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

# ── Summary ─────────────────────────────────────────────────
n_all = len(results)
print(f"\nSkipped {skipped} tasks (no_html={skip_reasons['no_html']}, no_gt={skip_reasons['no_gt']})")

print("\n" + "="*75)
print("RESULTS SUMMARY — ALL TASKS")
print("="*75)
print(f"\n{'Action':<12} {'N':>4} {'Baseline':>10} "
      f"{'Top-1':>8} {'Top-3':>8} {'Top-5':>8} {'Top-10':>8} {'MRR':>8}")
print("-" * 70)

for at in ['SELECT','TYPE','CLICK','SCROLL']:
    sub = [r for r in results if r['action_type'] == at]
    if not sub:
        continue
    n = len(sub)
    base = sum(r['baseline_correct'] for r in sub) / n * 100
    t1   = sum(r['kb2_top1'] for r in sub) / n * 100
    t3   = sum(r['kb2_top3'] for r in sub) / n * 100
    t5   = sum(r['kb2_top5'] for r in sub) / n * 100
    t10  = sum(r['kb2_top10'] for r in sub) / n * 100
    mrr  = sum(1.0/r['gt_rank'] if r['gt_rank'] > 0 else 0 for r in sub) / n
    print(f"{at:<12} {n:>4} {base:>9.1f}% "
          f"{t1:>7.1f}% {t3:>7.1f}% {t5:>7.1f}% {t10:>7.1f}% {mrr:>7.3f}")

base_all = sum(r['baseline_correct'] for r in results) / n_all * 100
t1_all   = sum(r['kb2_top1'] for r in results) / n_all * 100
t3_all   = sum(r['kb2_top3'] for r in results) / n_all * 100
t5_all   = sum(r['kb2_top5'] for r in results) / n_all * 100
t10_all  = sum(r['kb2_top10'] for r in results) / n_all * 100
mrr_all  = sum(1.0/r['gt_rank'] if r['gt_rank'] > 0 else 0 for r in results) / n_all
print("-" * 70)
print(f"{'OVERALL':<12} {n_all:>4} {base_all:>9.1f}% "
      f"{t1_all:>7.1f}% {t3_all:>7.1f}% {t5_all:>7.1f}% "
      f"{t10_all:>7.1f}% {mrr_all:>7.3f}")

llm_all = sum(r['llm_correct'] for r in results) / n_all * 100
print(f"{'LLM (KB2+)':<12} {n_all:>4} {'—':>10} "
      f"{llm_all:>7.1f}%  {'—':>7}  {'—':>7}  {'—':>7}  {'—':>7}")

# ── Keyword-Matchable Analysis ──────────────────────────────
print("\n" + "="*75)
print("RESULTS — KEYWORD-MATCHABLE TASKS ONLY")
print("(Tasks where GT element has at least 1 task-keyword in its attributes)")
print("="*75)

km_results = [r for r in results if r['keyword_matchable'] == 1]
nkm_results = [r for r in results if r['keyword_matchable'] == 0]

print(f"\nKeyword-matchable tasks: {len(km_results)}/{n_all} ({len(km_results)/n_all*100:.0f}%)")
print(f"Non-matchable tasks:    {len(nkm_results)}/{n_all} ({len(nkm_results)/n_all*100:.0f}%)")

if km_results:
    n_km = len(km_results)
    print(f"\n{'Action':<12} {'N':>4} {'Baseline':>10} "
          f"{'Top-1':>8} {'Top-3':>8} {'Top-5':>8} {'Top-10':>8} {'MRR':>8}")
    print("-" * 70)

    for at in ['SELECT','TYPE','CLICK','SCROLL']:
        sub = [r for r in km_results if r['action_type'] == at]
        if not sub:
            continue
        n = len(sub)
        base = sum(r['baseline_correct'] for r in sub) / n * 100
        t1   = sum(r['kb2_top1'] for r in sub) / n * 100
        t3   = sum(r['kb2_top3'] for r in sub) / n * 100
        t5   = sum(r['kb2_top5'] for r in sub) / n * 100
        t10  = sum(r['kb2_top10'] for r in sub) / n * 100
        mrr  = sum(1.0/r['gt_rank'] if r['gt_rank'] > 0 else 0 for r in sub) / n
        print(f"{at:<12} {n:>4} {base:>9.1f}% "
              f"{t1:>7.1f}% {t3:>7.1f}% {t5:>7.1f}% {t10:>7.1f}% {mrr:>7.3f}")

    base_km = sum(r['baseline_correct'] for r in km_results) / n_km * 100
    t1_km   = sum(r['kb2_top1'] for r in km_results) / n_km * 100
    t3_km   = sum(r['kb2_top3'] for r in km_results) / n_km * 100
    t5_km   = sum(r['kb2_top5'] for r in km_results) / n_km * 100
    t10_km  = sum(r['kb2_top10'] for r in km_results) / n_km * 100
    mrr_km  = sum(1.0/r['gt_rank'] if r['gt_rank'] > 0 else 0 for r in km_results) / n_km
    print("-" * 70)
    print(f"{'OVERALL':<12} {n_km:>4} {base_km:>9.1f}% "
          f"{t1_km:>7.1f}% {t3_km:>7.1f}% {t5_km:>7.1f}% "
          f"{t10_km:>7.1f}% {mrr_km:>7.3f}")

    print(f"\n  Search Space Reduction: Baseline considers ALL {sum(r['total_elements'] for r in km_results)/n_km:.0f} elements avg")
    print(f"  KB2 narrows to top-10 → {10/((sum(r['total_elements'] for r in km_results)/n_km)):.1%} of search space")

# ── Element Reduction Analysis ──────────────────────────────
print("\n" + "="*75)
print("ELEMENT REDUCTION ANALYSIS")
print("="*75)

total_elements_sum = sum(r['total_elements'] for r in results)
avg_elements = total_elements_sum / n_all
print(f"Average interactive elements per page: {avg_elements:.0f}")
print(f"KB2 Top-5 candidate pool:  5 elements ({5/avg_elements:.1%} of page)")
print(f"KB2 Top-10 candidate pool: 10 elements ({10/avg_elements:.1%} of page)")

# Diagnostic
print("\n" + "="*75)
print("DIAGNOSTIC: Non-matchable tasks (GT has no keyword overlap)")
print("="*75)
for r in nkm_results[:10]:
    print(f"  Task {r['task_id']}: [{r['action_type']}] {r['task']}")
    print(f"    GT={r['ground_truth_id']} | Rank={r['gt_rank']} | Top10={r['top10_ids'][:60]}")

print(f"\nSaved to results/results.csv")