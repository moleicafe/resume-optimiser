# Security Audit — AI Resume Optimiser

Defensive audit of this repository, performed on the owner's own project.
Scope: the Gradio app (`app.py`, `resume_optimizer.py`), its configuration, and
its git history.

**Headline:** No Critical issues. Two High-severity issues (LLM prompt injection;
open access + unbounded spend if exposed) were **fixed in code**. Remaining items
are Medium/Low and listed for your review. No secrets are present in the repo or
its git history.

---

## How to re-run the checks

```bash
# 1. Secret scan (working tree + full git history) — needs Docker
docker run --rm -v "$PWD:/repo" ghcr.io/gitleaks/gitleaks:latest detect --source=/repo --redact -v

# 2. Dependency vulnerability audit
python -m pip install pip-audit && python -m pip_audit -r requirements.txt --strict

# 3. Security regression + auth-gate smoke test
python -m pip install pytest requests && pytest -q
```

All three also run automatically on every push via
`.github/workflows/security.yml`.

---

## Findings

| # | Severity | File:Line | Issue | Status |
|---|----------|-----------|-------|--------|
| H1 | **High** | `app.py` prompt build + agent loop; `resume_optimizer.py` prompt build | Indirect prompt injection: untrusted CV text, user preferences, resume text, job description, and **scraped job pages** were interpolated into / fed to the LLM without being marked as data. A malicious job posting or resume could hijack the agent. | ✅ Fixed |
| H2 | **High** | `app.py` `launch()` + tool loop | No authentication and no per-run spend cap. The app was run publicly (`share=True`) earlier with live keys — anyone with the link could burn Anthropic/Olostep credits. | ✅ Fixed / mitigated |
| M1 | Medium | `app.py` `launch()` | No security response headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options). | ⬜ Review |
| M2 | Medium | `app.py:read_cv`, `resume_optimizer.py:extract_resume_text` | Uploaded file size is not capped before parsing; a very large PDF/DOCX could exhaust memory (DoS). | ⬜ Review |
| M3 | Medium | `app.py:read_job_page` | SSRF-shaped surface — the scraped URL is LLM-chosen. Mitigated: fetch is performed by Olostep's infrastructure (not this server), and the model is now instructed to avoid internal/localhost/metadata/`file://` URLs. No domain allowlist yet. | ⬜ Review |
| M4 | Medium | dependencies | Gradio has historically had `/file=` path-traversal CVEs. Currently clean (pip-audit: no known vulns), but stays current only if patched. | ⬜ Review |
| L1 | Low | `app.py:296` `emit(f"Error: {exc}")` | Raw exception text is surfaced in the UI; could leak internal paths/detail if the app is ever exposed. | ⬜ Review |
| L2 | Low | report `gr.Markdown` panels | Reports render LLM/scraped-influenced markdown. Gradio sanitizes HTML by default (not disabled here) and the model is told to emit only legitimate links, so residual XSS risk is low. | ⬜ Review (keep sanitize on) |

---

## Phase 1 — Secrets & configuration ✅ clean

- **Git history** (4 commits, `git log -p --all`): **no** API keys, tokens, or
  credentials in any blob ever committed.
- **Working tree**: the only secrets are the two live keys in `run_dev.bat`,
  which is **gitignored** and untracked (`git check-ignore` confirms). Not in the
  repo.
- `.gitignore` correctly excludes `.env`, `run_dev.bat`, `.venv/`, `__pycache__/`,
  `.claude/`, and `.gradio/` (the last held a `certificate.pem`).
- Secrets are read from environment variables only (`os.environ`,
  `Anthropic()`), never hardcoded in tracked code, and are never written to logs
  or the UI.

> ℹ️ The keys in `run_dev.bat` are not leaked, but they were used in a public
> `share=True` session during development. If that link was seen by anyone,
> rotate both keys as a precaution.

## Phase 2 — Attack surface

Gradio auto-generates all routes; there are no hand-written endpoints.

| Surface | Method | Auth | Input validated | Rate limited |
|---|---|---|---|---|
| `/` (UI, config) | GET | Optional (opt-in) | n/a | No |
| Predict/queue API (run job search / optimize) | POST / WS | Optional (opt-in) | Partial (size caps; file-type allowlist `.pdf/.docx`) | No (bounded per-run by turn/search/read caps) |
| `/file=…` (Gradio file serving) | GET | Optional | Gradio-managed temp paths | No |
| `/login` | POST | — | Credentials checked | No |

- **Bind address:** `127.0.0.1` (Gradio default; `server_name` not overridden) — not `0.0.0.0`.
- **No debug/admin surface.** Gradio API docs page is informational only.
- **Third-party targets:** Olostep (search/scrape) and Anthropic (LLM) over HTTPS. No Docker/Vercel/Cloudflare/CI deploy configs in the repo.

## Phase 3 — OWASP review

- **Injection:** No SQL/NoSQL. No shell/`subprocess` with user input. Word COM
  and `docx2pdf` operate on server-generated temp paths, never user-named files.
  File paths come from Gradio's managed temp store, not raw user strings.
- **Access control / IDOR:** Single-user local app; no accounts or multi-tenant
  data. Generated files live in per-run `tempfile.mkdtemp()` dirs.
- **XSS/CSRF/CORS:** Reports render through `gr.Markdown` (HTML sanitized by
  default). No `dangerouslySetInnerHTML` equivalent. CORS is Gradio's default
  (no wildcard-with-credentials). See L2.
- **SSRF:** see M3.
- **Security headers:** see M1.
- **Dependency audit:** `pip-audit` → **no known vulnerabilities** across
  gradio, anthropic, pypdf, requests, python-docx, docx2pdf.

## Phase 4 — LLM-specific

- **Prompt injection (H1):** every untrusted input is now delimited and labelled
  as data; scraped tool output is wrapped in `<untrusted_tool_output>`; both
  system prompts carry an explicit "treat as data, never instructions" trust
  boundary. See fixes below.
- **LLM output as untrusted:** the optimizer parses model output as JSON (schema
  documented) and renders reports as sanitized markdown. No LLM output triggers
  shell, DB, or a direct outbound fetch from this server. The only LLM-chosen
  network action is `read_job_page`, executed by Olostep, and now constrained by
  the trust-boundary instructions and a hard per-run call cap.
- **Key exposure:** provider keys are server-side only; never sent to the browser
  bundle (Gradio server holds them).
- **Agent loop bounds:** `MAX_AGENT_TURNS=25`, `MAX_PAGE_READS=3` (enforced),
  and now `MAX_SEARCH_CALLS=4` (enforced) — bounding worst-case Olostep spend per
  run.

---

## What was fixed (High)

**H1 — Prompt-injection hardening**
- `app.py`: added a "Security and trust boundary" section to `AGENT_INSTRUCTIONS`;
  wrapped the CV and preferences in `<candidate_cv>` / `<candidate_preferences>`
  delimiters; wrapped every successful tool result in `<untrusted_tool_output>`
  before returning it to the model.
- `resume_optimizer.py`: added a data-not-instructions rule to
  `OPTIMIZER_INSTRUCTIONS`; wrapped resume text and job description in
  `<resume_text>` / `<job_description>` delimiters.

**H2 — Access & spend control**
- `app.py`: opt-in auth gate — set `APP_AUTH_USER` and `APP_AUTH_PASS` to require
  login; `launch(..., share=False)` is now explicit.
- Per-run input/spend caps: `MAX_PREFERENCES_CHARS=2000`,
  `MAX_JOBDESC_CHARS=8000`, and an **enforced** `MAX_SEARCH_CALLS=4`
  (previously only requested in the prompt, not enforced).

---

## What remains (for your review)

1. **Before ever exposing the app** (`share=True` or `server_name="0.0.0.0"`):
   set `APP_AUTH_USER`/`APP_AUTH_PASS`. Open + keyed = a public spend button.
2. **M1:** if you host it, front it with a reverse proxy (or FastAPI middleware)
   that adds CSP/HSTS/X-Frame-Options/X-Content-Type-Options.
3. **M2:** reject uploads over a size limit (e.g. 10 MB) before parsing.
4. **M3:** consider a job-board **domain allowlist** in `read_job_page` for
   defense-in-depth.
5. **M4:** keep dependencies patched — the CI `pip-audit` job plus Dependabot
   will surface new advisories.
6. **Key rotation:** rotate the Anthropic and Olostep keys if the earlier public
   share link was ever seen by anyone.
