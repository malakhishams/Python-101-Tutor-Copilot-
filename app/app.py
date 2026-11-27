import base64
import contextlib
import os
import sys
import time

import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# ──────────────────────────────────────────────────────────────────────────
# Logo (inline SVG so it works offline at the expo; override via assets/)
# ──────────────────────────────────────────────────────────────────────────

_SNAKE = (
    "M54.9 0C50.3 0 46 .4 42.1 1.1 30.8 3.1 28.7 7.3 28.7 15v10.3h26.8v3.4H18.6"
    "C10.9 28.7 4 33.3 1.9 42.3c-2.5 10.2-2.6 16.6 0 27.2 1.9 7.9 6.5 13.6 14.2 "
    "13.6h9.2V70.9c0-8.9 7.7-16.7 16.8-16.7h26.8c7.5 0 13.4-6.1 13.4-13.6V15c0-7.3"
    "-6.1-12.7-13.4-13.9C64.3.3 59.5 0 54.9 0zM40.4 8.2c2.8 0 5 2.3 5 5.1 0 2.8-2.2"
    " 5.1-5 5.1s-5-2.3-5-5.1c0-2.8 2.2-5.1 5-5.1z"
)

DEFAULT_LOGO_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 110 110">
<defs>
<linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5A9FD4"/><stop offset="1" stop-color="#306998"/></linearGradient>
<linearGradient id="y" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFD43B"/><stop offset="1" stop-color="#FFE873"/></linearGradient>
</defs>
<path fill="url(#b)" d="{_SNAKE}"/>
<path fill="url(#y)" transform="rotate(180 55 55)" d="{_SNAKE}"/>
</svg>"""


def _logo_data_uri() -> str:
    """Return a data: URI for the logo. Prefers assets/python-logo.(png|svg)."""
    for name, mime in (("python-logo.png", "image/png"), ("python-logo.svg", "image/svg+xml")):
        path = os.path.join(ROOT, "assets", name)
        if os.path.exists(path):
            with open(path, "rb") as f:
                return f"data:{mime};base64," + base64.b64encode(f.read()).decode()
    return "data:image/svg+xml;base64," + base64.b64encode(DEFAULT_LOGO_SVG.encode()).decode()


LOGO_URI = _logo_data_uri()

# The browser-tab icon: official favicon from python.org, with a local fallback
# if the user supplied their own logo file.
_local_icon = os.path.join(ROOT, "assets", "python-logo.png")
PAGE_ICON = _local_icon if os.path.exists(_local_icon) else "https://www.python.org/static/favicon.ico"

st.set_page_config(
    page_title="Python 101 Tutor Copilot",
    page_icon=PAGE_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────────────────────────────────
# Suggested questions (categories chosen to exercise every path in the graph)
# Each item: (button label, question, optional pasted code)
# ──────────────────────────────────────────────────────────────────────────

SUGGESTIONS = {
    " Learn a concept": [
        ("What is a Python list?", "What is a Python list?", None),
        ("List vs tuple?", "What is the difference between a list and a tuple in Python?", None),
        ("How do for loops work?", "How does a for loop work in Python?", None),
        ("What is a function?", "What is a function and how do I define one in Python?", None),
    ],
    " Practice": [
        ("3-question list quiz", "Create a 3-question beginner quiz about Python lists", None),
        ("Quiz me on loops", "Give me a 5 question practice quiz on loops", None),
        ("Exercises for functions", "Recommend exercises for functions", None),
    ],
    " Debug my code": [
        (
            "IndexError in my loop",
            "Why am I getting an IndexError in my for loop?",
            "my_list = [1, 2, 3]\nfor i in range(4):\n    print(my_list[i])",
        ),
        (
            "Indentation problem",
            "Why is my indentation failing?",
            "if True:\nprint('hi')",
        ),
        ("Vague error (no code!)", "Why am I getting an error?", None),
    ],
    " Get human help": [
        ("Ask a TA", "I'm stuck on recursion, I need a TA to help me", None),
    ],
}

WELCOME_PICKS = [
    ("", "What is a Python list?", "What is a Python list?", None),
    ("", "Quiz me on lists", "Create a 3-question beginner quiz about Python lists", None),
    (
        "",
        "Debug an IndexError",
        "Why am I getting an IndexError in my for loop?",
        "my_list = [1, 2, 3]\nfor i in range(4):\n    print(my_list[i])",
    ),
    ("", "How do loops work?", "How does a for loop work in Python?", None),
    ("", "List vs tuple?", "What is the difference between a list and a tuple in Python?", None),
    ("", "I need a TA", "I'm stuck on recursion, I need a TA to help me", None),
]

NODE_INFO = {
    "intake_plan": ("", "Understanding your question & planning"),
    "react_router": ("", "ReAct router choosing the next step"),
    "retrieve": ("", "Searching the textbook in Qdrant"),
    "draft": ("", "Drafting a beginner-friendly answer"),
    "reflect": ("", "Reflecting on correctness, tone & grounding"),
    "route_decision": ("", "Deciding: finalize or retry"),
    "tool_handler": ("", "Running a validated classroom tool"),
    "ask_clarifying_question": ("", "Asking a clarifying question"),
}

# ──────────────────────────────────────────────────────────────────────────
# Styling
# ──────────────────────────────────────────────────────────────────────────

st.markdown(
    """
<style>
:root { --py-blue:#4B8BBE; --py-deep:#306998; --py-yellow:#FFD43B; }
.block-container { padding-top: 3.6rem; max-width: 1100px; }
#MainMenu, footer, .stAppDeployButton { visibility: hidden; }

/* Hero */
.hero { display:flex; align-items:center; gap:1.4rem; padding:1.4rem 1.6rem; border-radius:20px;
  background: radial-gradient(1200px 300px at 0% 0%, rgba(75,139,190,.35), transparent 60%),
              radial-gradient(900px 300px at 100% 100%, rgba(255,212,59,.18), transparent 60%),
              linear-gradient(135deg, #14203a, #0f1a30);
  border:1px solid rgba(255,255,255,.08); box-shadow:0 10px 40px rgba(0,0,0,.35); margin-bottom:1rem; }
.hero img { width:84px; height:84px; filter:drop-shadow(0 6px 14px rgba(0,0,0,.45)); animation: float 4s ease-in-out infinite; }
@keyframes float { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-6px)} }
.hero h1 { margin:0; font-size:2.3rem; font-weight:800; letter-spacing:-.02em;
  background:linear-gradient(90deg,#8cc2ec,#FFD43B); -webkit-background-clip:text; background-clip:text;
  -webkit-text-fill-color:transparent; }
.hero p { margin:.25rem 0 0; color:#b9c6e0; font-size:1.02rem; }

/* Stat chips */
.chips { display:flex; flex-wrap:wrap; gap:.5rem; margin:.2rem 0 1.1rem; }
.chip { padding:.28rem .7rem; border-radius:999px; font-size:.8rem; font-weight:600;
  background:rgba(75,139,190,.16); border:1px solid rgba(75,139,190,.4); color:#cfe4f7; }
.chip.y { background:rgba(255,212,59,.12); border-color:rgba(255,212,59,.45); color:#ffe681; }
.chip.g { background:rgba(60,200,120,.12); border-color:rgba(60,200,120,.45); color:#9ff0c2; }
.chip.r { background:rgba(240,90,90,.12); border-color:rgba(240,90,90,.45); color:#ffb3b3; }

/* Cards / buttons */
div[data-testid="stButton"] > button { border-radius:12px; border:1px solid rgba(255,255,255,.10);
  transition: all .15s ease; text-align:left; }
div[data-testid="stButton"] > button:hover { border-color:var(--py-yellow); transform:translateY(-2px);
  box-shadow:0 6px 18px rgba(255,212,59,.15); }
.section-title { font-size:.8rem; letter-spacing:.12em; text-transform:uppercase; color:#8fa3c8; font-weight:700; margin:.4rem 0 .5rem; }
.tool-card { padding:1rem 1.2rem; border-radius:14px; background:rgba(255,212,59,.08);
  border:1px solid rgba(255,212,59,.35); margin:.3rem 0 .6rem; }
.tool-card b { color:#ffe681; }
.sidebar-brand { display:flex; align-items:center; gap:.7rem; margin-bottom:.4rem; }
.sidebar-brand img { width:44px; height:44px; }
.sidebar-brand span { font-weight:800; font-size:1.05rem; line-height:1.1; }
</style>
""",
    unsafe_allow_html=True,
)

# ──────────────────────────────────────────────────────────────────────────
# Backend (real pipeline) — loaded once and cached
# ──────────────────────────────────────────────────────────────────────────


@st.cache_resource(show_spinner="Loading models and connecting to Qdrant…")
def load_backend():
    """Build clients + compiled LangGraph once. Returns (graph, qdrant, error)."""
    try:
        from run import build_clients
        from graph.build_graph import build_graph

        llm_client, qdrant_client, embedding_client = build_clients()
        graph = build_graph(llm_client, qdrant_client, embedding_client)
        return graph, qdrant_client, None
    except Exception as exc:  # noqa: BLE001 — surfaced in the UI
        return None, None, f"{type(exc).__name__}: {exc}"


@st.cache_data(ttl=20, show_spinner=False)
def qdrant_status(_qdrant) -> tuple[bool, int | None]:
    """(online?, number of indexed chunks)"""
    if _qdrant is None:
        return False, None
    try:
        name = os.getenv("QDRANT_COLLECTION", "python101_textbook")
        info = _qdrant.get_collection(name)
        return True, info.points_count
    except Exception:  # noqa: BLE001
        return False, None


def langfuse_ready() -> bool:
    try:
        from observability.langfuse_setup import langfuse_is_configured

        return bool(langfuse_is_configured())
    except Exception:  # noqa: BLE001
        return False


graph, qdrant, backend_error = load_backend()
q_online, chunk_count = qdrant_status(qdrant)
gemini_ok = bool(os.getenv("GEMINI_API_KEY"))
if not gemini_ok:
    try:
        from dotenv import load_dotenv

        load_dotenv()
        gemini_ok = bool(os.getenv("GEMINI_API_KEY"))
    except Exception:  # noqa: BLE001
        pass
lf_ok = langfuse_ready()

# ──────────────────────────────────────────────────────────────────────────
# Session state + callbacks
# ──────────────────────────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []
if "code_input" not in st.session_state:
    st.session_state.code_input = ""
if st.session_state.pop("_clear_code", False):
    st.session_state.code_input = ""


def pick(question: str, code: str | None):
    """Button callback: queue a suggested question (and its code, if any)."""
    st.session_state.pending = question
    st.session_state.code_input = code or ""


def clear_chat():
    st.session_state.messages = []
    st.session_state.code_input = ""


# ──────────────────────────────────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        f'<div class="sidebar-brand"><img src="{LOGO_URI}"/><span>Python 101<br/>Tutor Copilot</span></div>',
        unsafe_allow_html=True,
    )
    st.caption("Agentic RAG tutor · LangGraph · Qdrant · Langfuse")

    st.markdown('<div class="section-title"> Try asking</div>', unsafe_allow_html=True)
    st.caption("No idea what to ask? Tap any question:")
    for category, items in SUGGESTIONS.items():
        with st.expander(category, expanded=(category.startswith(""))):
            for i, (label, question, code) in enumerate(items):
                st.button(
                    label,
                    key=f"sb_{category}_{i}",
                    on_click=pick,
                    args=(question, code),
                    use_container_width=True,
                )

    with st.expander("📎 Attach code or an error (optional)"):
        st.text_area(
            "Paste code / traceback",
            key="code_input",
            height=140,
            placeholder="for i in range(4):\n    print(my_list[i])",
            label_visibility="collapsed",
        )
        st.caption("Sent with your next question. Debug questions need this — otherwise the tutor asks for it.")

    st.markdown('<div class="section-title"> Controls</div>', unsafe_allow_html=True)
    show_trace = st.toggle("Show pipeline trace under answers", value=True)
    trace_on = st.toggle(
        "Send traces to Langfuse",
        value=lf_ok,
        disabled=not lf_ok,
        help="Requires LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY in .env"
        if not lf_ok
        else "Each run is recorded as a Langfuse trace.",
    )
    st.button("🗑️ Clear conversation", on_click=clear_chat, use_container_width=True)

    st.markdown('<div class="section-title">📊 System status</div>', unsafe_allow_html=True)
    (st.success if graph is not None else st.error)(
        "Agent graph: ready" if graph is not None else "Agent graph: not loaded"
    )
    (st.success if q_online else st.error)(
        f"Qdrant: online · {chunk_count:,} chunks" if q_online and chunk_count is not None else
        ("Qdrant: online" if q_online else "Qdrant: offline")
    )
    (st.success if gemini_ok else st.error)("Gemini API key: found" if gemini_ok else "Gemini API key: missing")
    (st.success if lf_ok else st.warning)("Langfuse: configured" if lf_ok else "Langfuse: not configured (optional)")
    if graph is None:
        if st.button("🔄 Retry connection", use_container_width=True):
            load_backend.clear()
            qdrant_status.clear()
            st.rerun()

# ──────────────────────────────────────────────────────────────────────────
# Header
# ──────────────────────────────────────────────────────────────────────────

st.markdown(
    f"""
<div class="hero">
  <img src="{LOGO_URI}" alt="Python logo"/>
  <div>
    <h1>Python 101 Tutor Copilot</h1>
    <p>Ask anything about beginner Python. Every answer is grounded in the course textbook, checked by a reflection step, and fully traceable.</p>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

chips = [
    ('<span class="chip">🧠 LangGraph agent</span>'),
    ('<span class="chip"> RAG over the course textbook</span>'),
    ('<span class="chip y"> Reflect &amp; retry loop</span>'),
    ('<span class="chip y"> 4 validated tools</span>'),
]
if chunk_count:
    chips.append(f'<span class="chip g">{chunk_count:,} textbook chunks indexed</span>')
st.markdown(f'<div class="chips">{"".join(chips)}</div>', unsafe_allow_html=True)

if graph is None:
    st.error(
        f"**The tutor backend isn't ready.**\n\n`{backend_error}`\n\n"
        "Checklist: ① `docker compose up -d` (Qdrant on :6333)  ② `.env` has `GEMINI_API_KEY`  "
        "③ you ran `python -m ingestion.embed_and_index`  ④ `pip install -r requirements.txt`. "
        "Then press **Retry connection** in the sidebar."
    )

# ──────────────────────────────────────────────────────────────────────────
# Rendering helpers
# ──────────────────────────────────────────────────────────────────────────


def render_assistant(msg: dict, show_trace_panel: bool):
    meta = msg.get("meta", {})

    if msg.get("error"):
        st.error(msg["content"])
        return

    # Tool result → highlighted card
    for call in meta.get("tool_calls", []):
        result = call.get("result") or {}
        if isinstance(result, dict) and result.get("action"):
            icon = {
                "create_practice_quiz": "",
                "recommend_exercises": "",
                "log_student_question": "",
                "escalate_to_ta": "",
            }.get(result["action"], "")
            st.markdown(
                f'<div class="tool-card">{icon} <b>Tool executed:</b> <code>{call["tool_name"]}</code> — '
                f'{result.get("message", result.get("status", ""))}</div>',
                unsafe_allow_html=True,
            )

    st.markdown(msg["content"])

    # Badges
    badges = []
    if meta.get("intent"):
        badges.append(f'<span class="chip">intent: {meta["intent"]}</span>')
    if meta.get("verdict"):
        cls = "g" if meta["verdict"] == "pass" else "r"
        badges.append(f'<span class="chip {cls}">reflection: {meta["verdict"]}</span>')
    if meta.get("retries"):
        badges.append(f'<span class="chip y">retries: {meta["retries"]}</span>')
    if meta.get("clarification"):
        badges.append('<span class="chip y">needs more info</span>')
    if meta.get("total_s") is not None:
        badges.append(f'<span class="chip">⏱ {meta["total_s"]:.1f}s</span>')
    if meta.get("traced"):
        badges.append('<span class="chip g">traced in Langfuse</span>')
    if badges:
        st.markdown(f'<div class="chips">{"".join(badges)}</div>', unsafe_allow_html=True)

    chunks = meta.get("chunks") or []
    if chunks:
        with st.expander(f" Textbook sources ({len(chunks)})"):
            for c in chunks:
                score = float(c.get("score") or 0)
                st.markdown(f"**{c.get('chapter') or 'Chapter ?'}** · page {c.get('page', '?')}")
                st.progress(max(0.0, min(1.0, score)), text=f"similarity {score:.2f}")
                text = (c.get("text") or "").strip()
                st.caption(text[:420] + ("…" if len(text) > 420 else ""))
                st.divider()
    elif meta.get("citations"):
        with st.expander(" Citations"):
            for cit in meta["citations"]:
                st.write(f"- {cit}")

    if show_trace_panel and meta.get("steps"):
        with st.expander(" How the agent got here (live pipeline trace)"):
            if meta.get("plan"):
                st.markdown("**Plan**")
                for step in meta["plan"]:
                    st.markdown(f"- {step}")
                st.markdown("**Execution**")
            for s in meta["steps"]:
                icon, label = NODE_INFO.get(s["node"], ("•", s["node"]))
                detail = f" — {s['detail']}" if s.get("detail") else ""
                st.markdown(f"{icon} `{s['node']}` · {s['secs']:.2f}s{detail}")


def step_detail(node: str, state: dict) -> str:
    try:
        if node == "intake_plan":
            return f"intent = **{state.get('intent')}**"
        if node == "react_router":
            if state.get("requested_tool"):
                return f"tool request → `{state['requested_tool']}`"
            if state.get("needs_clarification"):
                return "missing context → clarify"
            return "normal question → retrieve"
        if node == "retrieve":
            chunks = state.get("retrieved_chunks") or []
            if not chunks:
                return "no strong match"
            return f"{len(chunks)} chunks, best score {max(c['score'] for c in chunks):.2f}"
        if node == "reflect":
            return f"verdict = **{state.get('reflection_verdict')}**"
        if node == "route_decision":
            return f"retries so far: {state.get('retry_count', 0)}"
        if node == "tool_handler":
            calls = state.get("tool_calls") or []
            return f"ran `{calls[-1]['tool_name']}`" if calls else ""
    except Exception:  # noqa: BLE001
        pass
    return ""


def run_question(question: str, code: str | None, trace: bool) -> dict:
    """Stream the real graph node-by-node, updating the UI live."""
    from graph.state import create_initial_state

    state = dict(create_initial_state(student_question=question, student_code=code))
    steps: list[dict] = []

    lf = None
    if trace and lf_ok:
        try:
            from observability.langfuse_setup import get_langfuse_client

            lf = get_langfuse_client()
        except Exception:  # noqa: BLE001
            lf = None

    ctx = (
        lf.start_as_current_observation(
            as_type="span",
            name="python-101-tutor-copilot-run",
            input={"student_question": question, "student_code": code},
        )
        if lf
        else contextlib.nullcontext()
    )

    t_start = time.perf_counter()
    with st.status("Copilot is working…", expanded=True) as status:
        with ctx as span:
            last = time.perf_counter()
            for update in graph.stream(dict(state), stream_mode="updates"):
                for node, patch in update.items():
                    now = time.perf_counter()
                    if isinstance(patch, dict):
                        state.update(patch)
                    icon, label = NODE_INFO.get(node, ("•", node))
                    detail = step_detail(node, state)
                    steps.append({"node": node, "secs": now - last, "detail": detail.replace("**", "")})
                    st.markdown(f"{icon} {label} &nbsp; <small>({now - last:.1f}s){' · ' + detail if detail else ''}</small>",
                                unsafe_allow_html=True)
                    last = now

            if span is not None:
                span.update(
                    output={
                        "final_answer": state.get("final_answer"),
                        "citations": state.get("citations"),
                        "retry_count": state.get("retry_count"),
                        "needs_clarification": state.get("needs_clarification"),
                        "tool_calls": state.get("tool_calls"),
                    }
                )
        total = time.perf_counter() - t_start
        status.update(label=f" Done in {total:.1f}s", state="complete", expanded=False)

    if lf is not None:
        try:
            from observability.langfuse_setup import flush_langfuse

            flush_langfuse()
        except Exception:  # noqa: BLE001
            pass

    return {
        "role": "assistant",
        "content": state.get("final_answer") or "_(The tutor returned an empty answer.)_",
        "meta": {
            "intent": state.get("intent"),
            "plan": state.get("plan") or [],
            "steps": steps,
            "chunks": state.get("retrieved_chunks") or [],
            "citations": state.get("citations") or [],
            "tool_calls": state.get("tool_calls") or [],
            "verdict": state.get("reflection_verdict"),
            "retries": state.get("retry_count", 0),
            "clarification": bool(state.get("needs_clarification")),
            "total_s": total,
            "traced": lf is not None,
        },
    }


# ──────────────────────────────────────────────────────────────────────────
# Main area: welcome cards OR conversation
# ──────────────────────────────────────────────────────────────────────────

pending = st.session_state.pop("pending", None)

if not st.session_state.messages and not pending:
    st.markdown('<div class="section-title"> Not sure what to ask? Start here</div>', unsafe_allow_html=True)
    cols = st.columns(3)
    for i, (icon, label, question, code) in enumerate(WELCOME_PICKS):
        with cols[i % 3]:
            st.button(
                f"{icon}  {label}",
                key=f"welcome_{i}",
                on_click=pick,
                args=(question, code),
                use_container_width=True,
            )
    st.caption("…or type your own question below. More ideas are in the sidebar.")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar=LOGO_URI if msg["role"] == "assistant" else None):
        if msg["role"] == "user":
            st.markdown(msg["content"])
            if msg.get("code"):
                st.code(msg["code"], language="python")
        else:
            render_assistant(msg, show_trace)

typed = st.chat_input("Ask a Python question, e.g. “What is a dictionary?”", disabled=graph is None)
prompt = pending or typed

if prompt and graph is not None:
    code = (st.session_state.code_input or "").strip() or None
    st.session_state.messages.append({"role": "user", "content": prompt, "code": code})
    with st.chat_message("user"):
        st.markdown(prompt)
        if code:
            st.code(code, language="python")

    with st.chat_message("assistant", avatar=LOGO_URI):
        try:
            reply = run_question(prompt, code, trace_on)
        except Exception as exc:  # noqa: BLE001
            reply = {
                "role": "assistant",
                "error": True,
                "content": f"Something went wrong while running the agent:\n\n`{type(exc).__name__}: {exc}`\n\n"
                "Check that Qdrant is running and your Gemini key is valid.",
            }
    st.session_state.messages.append(reply)
    st.session_state._clear_code = True  # attached code is one-shot
    st.rerun()