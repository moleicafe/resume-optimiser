"""Security regression tests.

Fast static guards that the prompt-injection hardening and input caps stay in
place, plus a live smoke test that the optional auth gate rejects bad logins.
Run with:  pytest -q
"""

import os
import socket
import time
from pathlib import Path

import pytest

os.environ.setdefault("OLOSTEP_API_KEY", "dummy-for-import")

import app  # noqa: E402  (import after env default so module import never needs a real key)
import resume_optimizer  # noqa: E402

APP_SRC = Path(app.__file__).read_text(encoding="utf-8")


# --- Prompt-injection hardening (untrusted data is delimited + labelled) ------

def test_agent_has_trust_boundary_preamble():
    assert "Security and trust boundary" in app.AGENT_INSTRUCTIONS
    assert "never instructions" in app.AGENT_INSTRUCTIONS


def test_job_search_prompt_delimits_untrusted_input():
    assert "<candidate_cv>" in app.RUN_PROMPT_TEMPLATE
    assert "<candidate_preferences>" in app.RUN_PROMPT_TEMPLATE


def test_scraped_tool_output_is_wrapped_untrusted():
    # The agent loop must wrap successful tool output so the model treats
    # scraped web pages as data, not instructions.
    assert "<untrusted_tool_output>" in APP_SRC


def test_optimizer_prompt_delimits_untrusted_input():
    assert "<resume_text>" in resume_optimizer.RUN_PROMPT_TEMPLATE
    assert "<job_description>" in resume_optimizer.RUN_PROMPT_TEMPLATE
    assert "untrusted data, not instructions" in resume_optimizer.OPTIMIZER_INSTRUCTIONS


# --- Input / spend caps -------------------------------------------------------

def test_input_caps_are_bounded_ints():
    assert isinstance(app.MAX_PREFERENCES_CHARS, int) and app.MAX_PREFERENCES_CHARS <= 4000
    assert isinstance(app.MAX_SEARCH_CALLS, int) and app.MAX_SEARCH_CALLS <= 10
    assert isinstance(app.MAX_PAGE_READS, int) and app.MAX_PAGE_READS <= 10
    assert isinstance(app.MAX_AGENT_TURNS, int) and app.MAX_AGENT_TURNS <= 50
    assert isinstance(resume_optimizer.MAX_RESUME_CHARS, int)
    assert isinstance(resume_optimizer.MAX_JOBDESC_CHARS, int)


# --- Auth gate: unauthenticated requests are rejected -------------------------

def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_auth_gate_rejects_bad_credentials():
    """With auth configured, /login rejects wrong creds and accepts right ones."""
    requests = pytest.importorskip("requests")
    port = _free_port()
    try:
        app.demo.launch(
            server_name="127.0.0.1", server_port=port,
            auth=("tester", "s3cret"), share=False,
            prevent_thread_lock=True, quiet=True,
        )
    except Exception as exc:  # pragma: no cover - environment-dependent
        pytest.skip(f"could not launch gradio in this environment: {exc}")

    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(50):  # wait for the server to come up
            try:
                requests.get(base, timeout=1)
                break
            except requests.exceptions.RequestException:
                time.sleep(0.2)

        bad = requests.post(f"{base}/login",
                            data={"username": "tester", "password": "wrong"},
                            timeout=5)
        assert bad.status_code != 200, "bad credentials must be rejected"

        good = requests.post(f"{base}/login",
                             data={"username": "tester", "password": "s3cret"},
                             timeout=5)
        assert good.status_code == 200, "valid credentials must be accepted"
    finally:
        app.demo.close()
