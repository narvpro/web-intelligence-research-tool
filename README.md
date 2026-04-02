# Web Intelligence Research Tool

A Streamlit app that lets you scan any public website and research companies and their leadership using publicly available information.

## Features

- **Website Scanner** — enter any URL to discover company info, team pages, news pages, emails, phones, and social links
- **People & Orgs** — extract executives and staff from public team/leadership pages
- **News & Media** — aggregate press releases from the site plus live DuckDuckGo news search
- **Research Profile** — deep-research any person or company: web results, news coverage, and professional directory links

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Fork / push this repo to your GitHub account
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**
3. Select this repository and set **Main file path** to `app.py`
4. Click **Deploy**

## Ethical use

This tool only gathers **publicly available** information. Use in compliance with applicable privacy laws (PIPEDA, GDPR, etc.) and each website's Terms of Service.
