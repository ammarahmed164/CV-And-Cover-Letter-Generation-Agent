# AI CV & Cover Letter Generator

A Streamlit application that uses Gemini to create a tailored CV and cover letter, preview both documents, and export them as designed PDFs.

Features include separate LinkedIn, GitHub, portfolio and additional-profile links, optional extra notes, a live profile-photo editor with full-image and custom-crop modes, responsive forms, clickable PDF links, and polished CV/cover-letter layouts.

## Requirements

- Python 3.13+
- A Gemini API key from Google AI Studio
- `uv` package manager

## Setup

```powershell
uv sync
Copy-Item .env.example .env
```

Open `.env` and replace the placeholder with your Gemini API key.

## Run

```powershell
uv run streamlit run app.py
```

Then open <http://localhost:8501>.

## Configuration

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Yes | — | Authenticates requests to Gemini |
| `GEMINI_MODEL` | No | `gemini-3.6-flash` | Selects the Gemini chat model |

Do not commit the `.env` file. It is excluded by `.gitignore`.

## Application flow

1. Enter and validate personal information.
2. Optionally add a professional photo, portfolio links, and additional details.
3. Enter professional experience and the target role.
4. Generate the CV and cover letter in parallel.
5. Preview and download both PDF documents.
