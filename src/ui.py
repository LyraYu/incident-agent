"""
Web UI for engineers: describe an incident, read the report, ask follow-ups.
A single self-contained page served by the existing API process — no build
step, no frontend framework, no new dependencies. All logic stays in
investigate()/follow_up(); this file only renders.
"""

import html
import logging
import uuid
from urllib.parse import quote

import markdown
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from src.agent import follow_up, investigate
from src.quota import take

# In-memory, single-process session store; a production deployment would
# externalize this (e.g. Redis) and add expiry. Shared by the REST API.
SESSIONS: dict[str, list] = {}


class IncidentRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class FollowUpRequest(BaseModel):
    session_id: str
    question: str = Field(min_length=1, max_length=2000)


router = APIRouter()
log = logging.getLogger("uvicorn.error")

GITHUB = "https://github.com/LyraYu/incident-agent"

# The made-up plant the agent knows. Shown on the page so visitors know what
# they can ask about: the agent only investigates equipment in this dataset.
MACHINES = [("Etcher-07", "Etch"), ("CMP-04", "CMP"), ("CVD-02", "Deposition"),
            ("Litho-03", "Lithography"), ("Implant-02", "Implant"), ("PVD-05", "Metallization"),
            ("Diffusion-01", "Thermal"), ("CDSEM-02", "Metrology")]
EXAMPLES = [
    "Etcher-07 shows RF Power Fluctuation since 09:40. Down about 50 minutes. Lot LOT2104 on the tool. Operator says this alarm came up twice last week.",
    "CMP-04 slurry warning. Down 22 minutes. Lot LOT2107.",
    "CVD-02 precursor flow below setpoint, MFC reading low. Downtime 38 min.",
]

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Incident Investigation Agent</title>
<style>
  :root {{ --ink:#1f2b46; --ink2:#4b5770; --dim:#8a93a3; --line:#e1e7e9; --line2:#cbd5d9; --blue:#4fa8c4; --gold:#c2a066; --page:#f7f9f9; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--page); color: var(--ink); font: 15px/1.7 -apple-system, "Segoe UI", Roboto, Arial, sans-serif; }}
  main {{ max-width: 52rem; margin: 0 auto; padding: 2.4rem 1.2rem 5rem; }}
  h1 {{ font: 500 1.7rem/1.25 Georgia, "Times New Roman", serif; margin: 0 0 .3rem; }}
  h2 {{ font: 500 1.05rem/1.3 Georgia, serif; margin: 2rem 0 .5rem; }}
  .lead {{ color: var(--ink2); margin: .2rem 0 0; }}
  .links {{ font-size: .88rem; margin-top: .6rem; }}
  .links a, a {{ color: var(--ink); text-decoration-color: var(--line2); text-underline-offset: 3px; }}
  .plant {{ display: flex; flex-wrap: wrap; gap: .4rem .5rem; margin: .4rem 0 0; padding: 0; list-style: none; }}
  .plant li {{ font-size: .85rem; border: 1px solid var(--line2); border-radius: 2px; padding: .1rem .55rem; background: #fff; }}
  .plant li span {{ color: var(--dim); margin-left: .3rem; }}
  .ex {{ display: grid; gap: .5rem; margin-top: .4rem; }}
  .ex a {{ display: block; text-decoration: none; background: #fff; border: 1px solid var(--line); padding: .6rem .8rem; font-size: .92rem; color: var(--ink2); }}
  .ex a:hover {{ border-color: var(--ink); color: var(--ink); }}
  form {{ display: flex; gap: .5rem; margin: .5rem 0 .4rem; }}
  input[type=text] {{ flex: 1; padding: .65rem .7rem; font: inherit; border: 1px solid var(--line2); border-radius: 2px; background: #fff; color: var(--ink); }}
  input[type=text]:focus {{ outline: none; border-color: var(--ink); }}
  button {{ padding: .6rem 1.2rem; font: inherit; cursor: pointer; background: var(--ink); color: #f7f9f9; border: 1px solid var(--ink); border-radius: 2px; }}
  button:disabled {{ opacity: .5; cursor: default; }}
  .hint {{ color: var(--dim); font-size: .85rem; margin: 0; }}
  .card {{ background: #fff; border: 1px solid var(--line); padding: 1rem 1.5rem; margin-top: 1.2rem; }}
  .card h1, .card h2, .card h3 {{ font-family: Georgia, serif; font-weight: 500; }}
  .issues {{ color: #a2563f; }}
  .wait {{ display: none; color: var(--ink2); font-size: .9rem; margin-top: .6rem; }}
  .busy .wait {{ display: block; }}
  @media (max-width: 560px) {{ form {{ flex-direction: column; }} }}
</style></head><body><main>
<h1>Incident Investigation Agent</h1>
<p class="lead">An AI agent that helps an equipment engineer look into a machine breakdown. Describe what happened; it pulls the machine's history, alarms, manuals and sensor data, writes a report, and decides whether to escalate. The model investigates and writes; code checks every fact and owns the escalation verdict.</p>
<p class="links"><a href="{github}" target="_blank" rel="noopener">Code and design notes on GitHub →</a></p>
{intro}
<h2>Describe an incident</h2>
<form method="get" action="/ui" onsubmit="document.body.classList.add('busy');this.querySelector('button').disabled=true">
  <input type="text" name="text" placeholder="e.g. CMP-04 slurry warning. Down 22 minutes. Lot LOT2107." value="{text}" minlength="1" maxlength="2000" required>
  <button type="submit">Investigate</button>
</form>
<p class="hint">An investigation takes about one to two minutes.</p>
<p class="wait">Investigating… the agent is going through the plant data.</p>
{body}
</main></body></html>"""

_INTRO = """<h2>The plant</h2>
<p class="hint">This is a made-up chip plant; every machine, lot, person and reading is fictional. The agent only knows these eight machines:</p>
<ul class="plant">{machines}</ul>
<h2>Try an example</h2>
<div class="ex">{examples}</div>"""

_FOLLOWUP_FORM = """
<form method="get" action="/ui/follow_up" onsubmit="document.body.classList.add('busy');this.querySelector('button').disabled=true">
  <input type="hidden" name="session_id" value="{sid}">
  <input type="text" name="question" placeholder="Ask a follow-up, e.g. 'What fixed H091 last time?'" minlength="1" maxlength="2000" required>
  <button type="submit">Ask</button>
</form>"""


def _intro() -> str:
    machines = "".join(f"<li>{html.escape(n)}<span>{html.escape(a)}</span></li>" for n, a in MACHINES)
    examples = "".join(f'<a href="/ui?text={quote(e)}" onclick="document.body.classList.add(\'busy\')">{html.escape(e)}</a>'
                       for e in EXAMPLES)
    return _INTRO.format(machines=machines, examples=examples)


def _page(text: str = "", body: str = "", intro: bool = False) -> str:
    return _PAGE.format(text=text, body=body, github=GITHUB, intro=_intro() if intro else "")


def _card(md_text: str, issues: list[str] | None = None) -> str:
    rendered = markdown.markdown(md_text, extensions=["nl2br"])
    tail = ""
    if issues:
        items = "".join(f"<li>{i}</li>" for i in issues)
        tail = f"<p class='issues'>Cross-check issues:</p><ul class='issues'>{items}</ul>"
    return f"<div class='card'>{rendered}{tail}</div>"


@router.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse("/ui")


@router.get("/ui", response_class=HTMLResponse)
def ui_home(request: Request, text: str = "") -> str:
    """The engineer-facing page: investigate and follow up in one place."""
    if not text.strip():
        return _page(intro=True)
    req = IncidentRequest(text=text.strip())          # same validation as the API
    limit = take(request)
    if limit:
        return _page(text=html.escape(req.text), body=_card(limit), intro=True)
    history: list = []
    try:
        result = investigate(req.text, history=history)
    except Exception:
        log.exception("investigation failed")
        return _page(text=html.escape(req.text), body=_card("**The model did not answer.** It may be busy, or the demo may be over its free quota. Please try again in a minute."), intro=True)
    if result.status == "needs_clarification":
        return _page(text=html.escape(req.text), body=_card(result.clarification), intro=True)
    sid = str(uuid.uuid4())
    SESSIONS[sid] = history
    body = (_card(result.report, result.cross_check_issues)
            + _FOLLOWUP_FORM.format(sid=sid))
    return _page(text=html.escape(req.text), body=body)


@router.get("/ui/follow_up", response_class=HTMLResponse)
def ui_follow_up(request: Request, session_id: str, question: str) -> str:
    history = SESSIONS.get(session_id)
    if history is None:
        return _page(body=_card("**Session expired.** Start a new investigation above."), intro=True)
    req = FollowUpRequest(session_id=session_id, question=question.strip())
    limit = take(request)
    if limit:
        return _page(body=_card(limit) + _FOLLOWUP_FORM.format(sid=session_id))
    try:
        answer, issues = follow_up(req.question, history)
    except Exception:
        log.exception("follow-up failed")
        return _page(body=_card("**The model did not answer.** It may be busy, or the demo may be over its free quota. Please try again in a minute.") + _FOLLOWUP_FORM.format(sid=session_id))
    body = (_card(answer, issues) + _FOLLOWUP_FORM.format(sid=session_id))
    return _page(body=body)
