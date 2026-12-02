# Dataset setup

This project uses a CSV representation of the Mind2Web training split.

Source: https://github.com/OSU-NLP-Group/Mind2Web

Place the prepared CSV at `data/train.csv` relative to the repository root. The original CSV and conversion procedure are not included in this repository. Do not assume the upstream dataset is distributed in this exact CSV format.

Required columns:

| Column | Expected content |
|---|---|
| `confirmed_task` | Natural-language task |
| `domain` | Domain label |
| `subdomain` | Subdomain label |
| `action_reprs` | Serialized action representation sequence |
| `actions` | Serialized action dictionary or list of dictionaries containing `cleaned_html` and `pos_candidates` with `backend_node_id` values |

The historical evaluator uses the first 100 rows and extracts one page/target per row. Exact reproduction requires the original CSV serialization and row order. Some scripts accept only a dictionary-like representation, so conversion compatibility must be checked.

Run `python scripts/step1_verify.py` from the repository root to check the loaded data.

Raw datasets are intentionally excluded from Git. Follow the upstream dataset's access and license terms.
