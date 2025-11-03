# Smart Conversational QA Validator (Gemini Edition)

Python-based API testing for conversational models using Google Gemini.

- Calls Gemini `generateContent` API (default model: `gemini-1.5-flash`)
- Compares responses vs. expected strings (difflib similarity)
- Exports CSV for Sheets/Jira

## Quickstart (Windows PowerShell)

1) Create and activate venv

```powershell
python -m venv .venv
. .venv\Scripts\Activate.ps1
```

2) Install deps

```powershell
pip install -r requirements.txt
```

3) Put your API key in `.env/.env` (create the folder if missing)

```
GEMINI_API_KEY=YOUR_GOOGLE_API_KEY
GEMINI_MODEL=gemini-1.5-flash
```

4) Run

```powershell
python .\qa_validator.py
```

Outputs: `results_YYYYMMDD_HHMMSS.csv` in the project root.

## Test Cases

Edit `test_cases.json` to add or change scenarios. Each item needs `id`, `query`, `expected`.

## Tips

- Default PASS threshold is 70%; adjust in `qa_validator.py`.
- Ensure your Google API key has access to the Generative Language API.
- Parser concatenates all `candidates[0].content.parts[].text`.
- Do not commit secrets. Rotate any exposed keys.


