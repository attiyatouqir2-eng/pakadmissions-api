# PakAdmissions Scraper and REST API

A Python scraper and FastAPI REST API that collects university admission information from https://www.pakadmissions.com/admissions.

## Requirements

- Python 3.12
- Git
- A GitHub account with access to this repository

## Getting the Code

Open a terminal (PowerShell on Windows, Terminal on macOS/Linux) and run:

```bash
git clone https://github.com/attiyatouqir2-eng/pakadmissions-api.git
cd pakadmissions-api
```

## Setting Up the Environment

Create a virtual environment named `.venv`:

```bash
python3.12 -m venv .venv          # Windows: py -3.12 -m venv .venv
```

Activate it:

```bash
source .venv/bin/activate         # macOS/Linux
.venv\Scripts\Activate.ps1        # Windows PowerShell
```

Install the exact dependency versions:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The `.venv` folder is not stored in GitHub. Every developer creates their own with the steps above.

