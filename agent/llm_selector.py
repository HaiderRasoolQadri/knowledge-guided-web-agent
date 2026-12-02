import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.environ["GROQ_API_KEY"])

def ask_llm(task, action_type, candidates):
    """
    Given a task and top KB2 candidates,
    ask LLM to pick the best one.
    Supports up to 5 candidates.
    """
    candidate_text = ""
    for i, c in enumerate(candidates):
        candidate_text += (
            f"{i+1}. tag={c['tag']} | "
            f"type={c.get('type','')} | "
            f"name={c.get('name','')} | "
            f"id={c.get('id','')} | "
            f"aria={c.get('aria','')} | "
            f"placeholder={c.get('placeholder','')} | "
            f"text={c['text'][:60]}\n"
        )
    
    n = len(candidates)
    valid_nums = ', '.join(str(i+1) for i in range(n))
    
    prompt = f"""You are a web navigation agent.

TASK: "{task}"
ACTION TYPE: {action_type}

Candidates (each has a number, tag, attributes, and text):
{candidate_text}

Which element best matches the task? Consider the element's name, id, placeholder, and visible text.
If unsure, prefer elements that are typical for {action_type} actions (e.g., for TYPE pick input fields, for CLICK pick buttons/links).

Reply with ONLY the number (1-{n})."""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": "You are a precise web navigation assistant. Reply with only a number."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=10,
        temperature=0.2  # Deterministic for consistency
    )
    
    answer = response.choices[0].message.content.strip()
    
    # Extract number safely
    for char in answer:
        if char.isdigit():
            num = int(char)
            if 1 <= num <= n:
                return num
    return 1  # default to rank 1 if unclear

# Quick test
if __name__ == "__main__":
    test_candidates = [
        {'tag': 'select', 'name': 'type',   'type': '', 'id': '', 'aria': '', 'placeholder': '', 'text': 'Dine in Pickup Delivery'},
        {'tag': 'select', 'name': 'guests', 'type': '', 'id': '', 'aria': '', 'placeholder': '', 'text': '1 guest 2 guests'},
        {'tag': 'button', 'name': '',       'type': '', 'id': '', 'aria': '', 'placeholder': '', 'text': 'Search'},
    ]

    choice = ask_llm(
        task="Book a pickup restaurant in Boston",
        action_type="SELECT",
        candidates=test_candidates
    )
    print(f"LLM chose candidate number: {choice}")
    print(f"Chosen element: {test_candidates[choice-1]}")