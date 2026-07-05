# AI Resume Optimiser

**AI-powered job search and resume optimizer for the Singapore market — a Claude agent finds and ranks live job listings that fit your CV, then rewrites your resume into an ATS-friendly, auto-fitted two-page DOCX/PDF.**

Job hunting means juggling four job boards, guessing what Applicant Tracking Software wants, and hand-tuning your resume for every application. AI Resume Optimiser collapses that into two clicks: upload a CV and get a ranked shortlist of real, current listings from LinkedIn Jobs, JobStreet, Indeed, and Glassdoor — then get your resume rewritten with quantified achievement bullets, scored for ATS compatibility, and exported as a polished document that fits exactly two pages.

> 🖼️ **Screenshots coming soon** — Discord-dark UI on OLED black.

## Features

- **Agentic job search** — a Claude tool-use loop searches the major job boards (Singapore-first) via Olostep, reads the most promising listings, and writes a ranked report: best match, fit scores out of 100, apply / maybe / skip decisions, and why each rejected posting didn't make the cut
- **Live progress streaming** — every tool call, query, and page read streams to the UI while the agent works
- **ATS scoring with receipts** — the optimizer reports a before/after compatibility score, missing keywords worth adding, and a plain-language explanation a non-technical reader can act on
- **No-fabrication guarantee** — the rewriter is instructed to never invent employers, dates, or metrics; inconsistencies (like overlapping employment dates) are flagged for *you* to resolve instead of silently "fixed"
- **Auto-fit to two pages** — the DOCX generator tries four density presets loosest-first, measuring the real rendered page count through Word, so short resumes stay airy and long ones tighten only as much as needed
- **Resilient by design** — transient scrape failures retry automatically, and a failed page read is fed back to the agent as an error result so one bad URL never kills the whole run

## Tech stack

| Layer | Choice |
|---|---|
| LLM | Claude (`claude-opus-4-8`) via the Anthropic Python SDK — manual tool-use loop, no agent framework |
| Web search / scraping | Olostep Search & Scrape APIs |
| UI | Gradio 6 with a custom Discord-dark theme (OLED black canvas, blurple accent) |
| Documents | `pypdf` (CV parsing), `python-docx` (resume generation), `docx2pdf` + Word COM (PDF export & page-count measurement) |

## Getting started

**Prerequisites**

- Python 3.12+
- An [Anthropic API key](https://platform.claude.com/) (both features)
- An [Olostep API key](https://olostep.com/) (job search only — the resume optimizer works without it)
- Microsoft Word (Windows/macOS) for PDF export; the two-page auto-fit measurement uses Word COM on Windows. Without Word you still get the DOCX at a sensible compact density.

**Install**

```bash
git clone https://github.com/moleicafe/resume-optimiser.git
cd resume-optimiser
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt   # Windows
```

**Configure** — copy `.env.example` and set your keys as environment variables:

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
$env:OLOSTEP_API_KEY   = "olostep_..."
```

(If you use `ant auth login`, the Anthropic SDK picks up your profile automatically and `ANTHROPIC_API_KEY` can be skipped.)

**Run**

```bash
python app.py
```

Open `http://127.0.0.1:7860`, then:

- **Job Search** — upload a CV PDF, tweak the preferences (pre-filled for Singapore AI/ML/data/cloud roles), and generate the report
- **Resume Optimizer** — upload a resume (PDF or DOCX), optionally paste a target job description for keyword tailoring, and download the optimized DOCX/PDF

## Status

✅ **Working end-to-end.** PDF export and two-page auto-fit are Windows-first (Word COM); on systems without Word the app degrades gracefully to DOCX-only output.

## Acknowledgements

The job-search concept started from [kingabzpro/JobFit-AI](https://github.com/kingabzpro/JobFit-AI) (Apache-2.0, built on Kimi + the OpenAI Agents SDK). This version rewrites the backend on the Anthropic SDK with a hand-rolled tool-use loop, and adds the entire resume-optimization pipeline (ATS scoring, no-fabrication rewriting, density-based two-page auto-fit, DOCX/PDF export), the plain-language report renderer, and the custom UI.

## License

[MIT](LICENSE)
