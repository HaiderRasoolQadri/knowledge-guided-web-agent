import json
import re
from bs4 import BeautifulSoup, NavigableString

with open('kb/kb2.json', 'r') as f:
    KB2 = json.load(f)

def get_text(tag):
    return tag.get_text(separator=' ', strip=True).lower()


# ── Stop words ──────────────────────────────────────────────
_STOP_WORDS = frozenset({
    'a', 'the', 'an', 'in', 'on', 'at', 'for', 'to', 'of', 'and', 'or',
    'is', 'it', 'my', 'me', 'i', 'we', 'be', 'do', 'if', 'so', 'no',
    'up', 'by', 'as', 'but', 'not', 'can', 'has', 'had', 'was', 'are',
    'its', 'this', 'that', 'with', 'from', 'then', 'than', 'into',
    'find', 'search', 'get', 'book', 'check', 'select', 'type',
    'click', 'go', 'open', 'show', 'make', 'set', 'see', 'add',
    'browse', 'look', 'use', 'need', 'want', 'also', 'which',
    'most', 'best', 'top', 'first', 'last', 'new', 'all', 'should',
})

def _extract_keywords(task_text):
    """Extract meaningful keywords from task description."""
    words = set(re.findall(r'[a-z0-9]+', task_text.lower()))
    return words - _STOP_WORDS


def _get_parent_text(element, levels=2):
    """Get text from parent elements up to N levels."""
    texts = []
    current = element
    for _ in range(levels):
        parent = current.parent
        if parent and parent.name:
            # Get direct text of parent (not children's text)
            direct_text = []
            for child in parent.children:
                if isinstance(child, NavigableString):
                    direct_text.append(str(child).strip().lower())
            texts.append(' '.join(direct_text))
            # Also get parent's attributes
            for attr in ['aria-label', 'title', 'name', 'id']:
                val = parent.attrs.get(attr, '')
                if val:
                    texts.append(str(val).lower())
            current = parent
        else:
            break
    return ' '.join(texts)


def _get_label_text(element, soup):
    """Find associated label text for an element."""
    el_id = element.attrs.get('id', '')
    if el_id:
        label = soup.find('label', attrs={'for': el_id})
        if label:
            return label.get_text(strip=True).lower()
    # Check if element is inside a label
    parent = element.parent
    if parent and parent.name == 'label':
        return parent.get_text(strip=True).lower()
    # Check preceding sibling labels
    prev = element.find_previous_sibling('label')
    if prev:
        return prev.get_text(strip=True).lower()
    return ''


def score_element(element, rules, task_keyword="", soup=None, element_index=0, total_same_type=1):
    """
    Score an element using a multi-signal approach:
    1. Rule-based tag/type matching (moderate weight)
    2. Direct keyword matching (high weight)
    3. Parent/context matching (medium weight)
    4. Label association matching (medium weight)
    5. Position-based tiebreaking (low weight)
    """
    score    = 0
    tag_name = element.name.lower() if element.name else ""
    attrs    = element.attrs if element.attrs else {}

    el_type  = str(attrs.get('type',        '')).lower()
    el_name  = str(attrs.get('name',        '')).lower()
    el_id    = str(attrs.get('id',          '')).lower()
    el_class = ' '.join(attrs.get('class',  [])).lower()
    el_role  = str(attrs.get('role',        '')).lower()
    el_aria  = str(attrs.get('aria-label',  '')).lower()
    el_ph    = str(attrs.get('placeholder', '')).lower()
    el_val   = str(attrs.get('value',       '')).lower()
    el_text  = get_text(element)
    el_href  = str(attrs.get('href',        '')).lower()
    el_title = str(attrs.get('title',       '')).lower()
    el_for   = str(attrs.get('for',         '')).lower()

    # ── Phase 1: Rule-based scoring (MODERATE weights) ───────
    for rule in rules:
        priority = rule['priority']
        weight_map = {1: 40, 2: 35, 3: 30, 4: 25, 5: 20, 6: 15, 7: 12, 8: 10, 9: 8, 10: 5}
        weight = weight_map.get(priority, 8)
        attr     = rule.get('attribute', '')
        matched  = False

        if attr == 'tag':
            matched = (tag_name == rule.get('value', ''))
        elif attr == 'type':
            matched = (el_type == rule.get('value', ''))
        elif attr == 'role':
            matched = (el_role == rule.get('value', ''))
        elif attr == 'name':
            if rule.get('matches_target') and task_keyword:
                task_words = _extract_keywords(task_keyword)
                matched = any(w in el_name for w in task_words if len(w) >= 3)
                if matched: weight = max(weight, 35)
            else:
                keywords = rule.get('contains', [rule.get('value', '')])
                matched  = any(k in el_name for k in keywords)
        elif attr in ('aria_label', 'aria-label'):
            if rule.get('matches_target') and task_keyword:
                task_words = _extract_keywords(task_keyword)
                matched = any(w in el_aria for w in task_words if len(w) >= 3)
                if matched: weight = max(weight, 30)
            else:
                keywords = rule.get('contains', [rule.get('value', '')])
                matched  = any(k in el_aria for k in keywords)
        elif attr == 'placeholder':
            if rule.get('matches_target') and task_keyword:
                task_words = _extract_keywords(task_keyword)
                matched = any(w in el_ph for w in task_words if len(w) >= 3)
                if matched: weight = max(weight, 30)
            else:
                keywords = rule.get('contains', [rule.get('value', '')])
                matched  = any(k in el_ph for k in keywords)
        elif attr == 'button_text':
            keywords = rule.get('contains', [rule.get('value', '')])
            matched  = any(k in el_text for k in keywords)
        elif attr == 'text_content':
            if rule.get('matches_target') and task_keyword:
                task_words = _extract_keywords(task_keyword)
                matched = any(w in el_text for w in task_words if len(w) >= 3)
                if matched: weight = max(weight, 25)
            else:
                keywords = rule.get('contains', [rule.get('value', '')])
                matched  = any(k in el_text for k in keywords)
        elif attr == 'class':
            keywords = rule.get('contains', [])
            matched  = any(k in el_class for k in keywords)
        elif attr == 'id':
            if rule.get('matches_target') and task_keyword:
                task_words = _extract_keywords(task_keyword)
                matched = any(w in el_id for w in task_words if len(w) >= 3)
                if matched: weight = max(weight, 30)
            else:
                keywords = rule.get('contains', [rule.get('value', '')])
                matched  = any(k in el_id for k in keywords)

        if matched:
            score += weight

    # ── Phase 2: Direct keyword matching ─────────────────────
    if task_keyword:
        task_words = _extract_keywords(task_keyword)

        for word in task_words:
            if len(word) < 3:
                continue
            if word in el_name:  score += 60
            if word in el_id:    score += 50
            if word in el_aria:  score += 50
            if word in el_ph:    score += 45
            if word in el_title: score += 25
            if word in el_for:   score += 25
            if word in el_text:  score += 20
            if word in el_val:   score += 15
            if word in el_class: score += 8
            if word in el_href:  score += 8

            primary_text = f"{el_name} {el_id} {el_aria} {el_ph} {el_title}"
            primary_matches = sum(1 for w in task_words if len(w) >= 3 and w in primary_text)
            if primary_matches >= 4:
                score += 60
            elif primary_matches >= 3:
                score += 35
            elif primary_matches >= 2:
                score += 15

    # Boost for any interactive ARIA attribute (helps non-matchable)
    if any(attr in attrs for attr in ['role', 'aria-label', 'aria-labelledby', 'aria-describedby']):
        score += 30
    if 'aria-selected' in attrs or 'aria-checked' in attrs:
        score += 40

    # ── Phase 3: Parent/context matching ─────────────────────
    if task_keyword and score < 100:  # Only if not already a strong match
        task_words = _extract_keywords(task_keyword)
        parent_text = _get_parent_text(element, levels=2)
        if parent_text:
            parent_matches = sum(1 for w in task_words if len(w) >= 3 and w in parent_text)
            score += parent_matches * 25 # Lower weight than direct matches

    # ── Phase 4: Label association ───────────────────────────
    if task_keyword and soup:
        task_words = _extract_keywords(task_keyword)
        label_text = _get_label_text(element, soup)
        if label_text:
            label_matches = sum(1 for w in task_words if len(w) >= 3 and w in label_text)
            score += label_matches * 30

    # ── Phase 5: Position-based tiebreaking ──────────────────
    # Earlier elements of the same type get a slight bonus
    # This helps when multiple identical-type elements compete
    if total_same_type > 1:
        position_bonus = max(0, 3 - (element_index * 3 // total_same_type))
        # Stronger position bias: first element gets +20, second +15, etc.
        position_boost = max(0, 20 - element_index * 2)
        score += position_boost

    # ── Phase 6: Negative scoring ────────────────────────────
    if el_type in ('hidden', 'csrf', 'token'):
        score -= 500
    if el_name in ('csrf_token', '_token', 'csrfmiddlewaretoken', 'utf8'):
        score -= 500
    if 'hidden' in el_class or 'sr-only' in el_class:
        score -= 100
    if 'disabled' in attrs:
        score -= 50

    return score


def filter_elements(html, action_type, task_keyword="", top_n=10):
    """
    Filter HTML elements using KB2 rules + multi-signal scoring.
    Returns top_n scored candidates.
    """
    if action_type not in KB2:
        if action_type in ('HOVER', 'PRESS'):
            action_type = 'CLICK'
        else:
            return []

    rules = KB2[action_type]['rules']
    soup  = BeautifulSoup(html, 'html.parser')

    INTERACTIVE = [
        'input', 'button', 'select', 'a', 'textarea',
        'div', 'span', 'label', 'option', 'li'
    ]
    all_elements = soup.find_all(INTERACTIVE)

    # Count elements per tag for position scoring
    tag_counts = {}
    tag_indices = {}
    for el in all_elements:
        tag = el.name
        tag_counts[tag] = tag_counts.get(tag, 0) + 1

    candidates = []
    current_tag_idx = {}
    for el in all_elements:
        el_type = str(el.attrs.get('type', '')).lower()
        if el_type == 'hidden':
            continue

        if el.name in ['div', 'span', 'li', 'label']:
            role = str(el.attrs.get('role', '')).lower()
            aria_label = str(el.attrs.get('aria-label', '')).lower()
            onclick = el.attrs.get('onclick')
            tabindex = el.attrs.get('tabindex')
            interactive_roles = [
                'button', 'link', 'checkbox', 'radio',
                'combobox', 'listbox', 'searchbox', 'textbox',
                'menuitem', 'tab', 'option', 'switch',
                'menuitemcheckbox', 'menuitemradio', 'treeitem'
            ]
            if not (role in interactive_roles or aria_label or onclick or tabindex):
                continue

        tag = el.name
        idx = current_tag_idx.get(tag, 0)
        current_tag_idx[tag] = idx + 1

        candidates.append((el, idx, tag_counts.get(tag, 1)))

    scored = []
    for el, idx, total in candidates:
        s = score_element(el, rules, task_keyword, soup=soup,
                         element_index=idx, total_same_type=total)
        if s > 0:
            scored.append({
                'score':           s,
                'tag':             el.name,
                'type':            el.attrs.get('type',        ''),
                'name':            el.attrs.get('name',        ''),
                'id':              el.attrs.get('id',          ''),
                'aria':            el.attrs.get('aria-label',  ''),
                'placeholder':     el.attrs.get('placeholder', ''),
                'text':            el.get_text(strip=True)[:80],
                'backend_node_id': el.attrs.get('backend_node_id', '')
            })

    # If all scores are low, boost parent/label for non-matchable tasks
    max_score = max([s['score'] for s in scored]) if scored else 0
    if max_score < 50:
        for s in scored:
            # Re-score with heavy parent/label only
            el = s['element']  # you need to store element in scored dict
            parent_text = _get_parent_text(el, levels=3)
            label_text = _get_label_text(el, soup)
            extra = (parent_text.count(' ') + label_text.count(' ')) * 5  # rough proxy
            s['score'] += extra

    scored.sort(key=lambda x: x['score'], reverse=True)
    return scored[:top_n]