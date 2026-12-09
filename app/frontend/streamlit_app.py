"""Streamlit frontend for Policy Desk Assistant (Northfield Institute)."""

from __future__ import annotations

import html
import logging
import os
import sys
from pathlib import Path
from typing import Any

import httpx
import streamlit as st

logger = logging.getLogger(__name__)

# Ensure project root is importable when launched via `streamlit run app/frontend/streamlit_app.py`
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings


CUSTOM_CSS = """
<style>
    :root {
        --bg-midnight: #0B132B;
        --surface-navy: #131F3D;
        --surface-elevated: #1A294B;
        --surface-user: #162447;
        --border-subtle: #26385E;
        --border-strong: #344B7A;
        --accent-gold: #C8A96A;
        --accent-gold-soft: rgba(200, 169, 106, 0.14);
        --text-primary: #F1F4F8;
        --text-secondary: #CBD5E6;
        --text-muted: #9FB0CC;
        --status-high: #7FD1AE;
        --status-medium: #C8A96A;
        --status-low: #E3A07C;
    }

    .stApp {
        background-color: var(--bg-midnight);
        color: var(--text-primary);
        font-family: "Inter", "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
    }

    header[data-testid="stHeader"] {
        background-color: rgba(11, 19, 43, 0.92);
        border-bottom: 1px solid var(--border-subtle);
    }

    .block-container {
        max-width: 960px;
        padding-top: 2rem;
        padding-bottom: 2.5rem;
    }

    section[data-testid="stSidebar"] {
        background-color: var(--surface-navy);
        border-right: 1px solid var(--border-subtle);
    }

    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown li {
        color: var(--text-secondary);
    }

    .ni-sidebar-brand {
        padding-bottom: 0.9rem;
        margin-bottom: 1rem;
        border-bottom: 1px solid var(--border-subtle);
    }

    .ni-sidebar-title {
        font-size: 1.15rem;
        font-weight: 600;
        color: var(--text-primary);
        letter-spacing: -0.01em;
    }

    .ni-sidebar-card {
        background-color: var(--surface-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 8px;
        padding: 0.85rem 1rem;
        margin-top: 0.75rem;
        font-size: 0.82rem;
        color: var(--text-muted);
        line-height: 1.55;
    }

    .ni-sidebar-card code {
        background-color: var(--bg-midnight);
        color: var(--text-secondary);
        padding: 0.1rem 0.35rem;
        border-radius: 4px;
        font-size: 0.78rem;
    }

    .ni-header {
        padding: 1.6rem 1.85rem;
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-left: 3px solid var(--accent-gold);
        border-radius: 10px;
        margin-bottom: 1.5rem;
    }

    .ni-eyebrow {
        font-size: 0.75rem;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--accent-gold);
        font-weight: 600;
        margin-bottom: 0.35rem;
    }

    .ni-title {
        font-size: 1.85rem;
        font-weight: 600;
        color: var(--text-primary);
        margin: 0 0 0.4rem 0;
        line-height: 1.25;
        letter-spacing: -0.015em;
    }

    .ni-subtitle {
        font-size: 0.96rem;
        color: var(--text-muted);
        margin: 0;
        line-height: 1.5;
    }

    .ni-panel {
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        padding: 1.35rem 1.6rem;
        margin-bottom: 1.35rem;
    }

    .ni-panel-title {
        font-size: 1.04rem;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 0.45rem;
    }

    .ni-panel-text {
        font-size: 0.92rem;
        color: var(--text-muted);
        line-height: 1.6;
        margin: 0 0 0.95rem 0;
    }

    .ni-topic-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
    }

    .ni-topic-chip {
        background-color: var(--surface-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 999px;
        padding: 0.25rem 0.7rem;
        font-size: 0.78rem;
        color: var(--text-secondary);
    }

    /* Polished chat bubbles */
    div[data-testid="stChatMessage"] {
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        padding: 1.1rem 1.25rem;
        margin-bottom: 0.95rem;
        transition: border-color 0.18s ease;
    }

    div[data-testid="stChatMessage"]:hover {
        border-color: var(--border-strong);
    }

    div[data-testid="stChatMessage"] p,
    div[data-testid="stChatMessage"] li {
        color: var(--text-primary);
        line-height: 1.62;
    }

    /* Chat input bar */
    div[data-testid="stBottom"],
    div[data-testid="stBottom"] > div,
    div[data-testid="stBottomBlockContainer"] {
        background-color: var(--bg-midnight) !important;
    }

    div[data-testid="stBottom"] {
        border-top: 1px solid var(--border-subtle);
    }

    div[data-testid="stChatInput"] {
        background-color: var(--surface-navy) !important;
        border: 1px solid var(--border-subtle) !important;
        border-radius: 10px !important;
    }

    div[data-testid="stChatInput"] textarea {
        background-color: transparent !important;
        color: var(--text-primary) !important;
        border: none !important;
    }

    div[data-testid="stChatInput"]:focus-within {
        border-color: var(--accent-gold) !important;
    }

    /* Source citation cards */
    .ni-sources-block {
        margin-top: 0.9rem;
        padding-top: 0.8rem;
        border-top: 1px solid var(--border-subtle);
    }

    .ni-sources-label {
        font-size: 0.74rem;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: var(--text-muted);
        font-weight: 600;
        margin-bottom: 0.55rem;
    }

    .ni-sources-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 0.55rem;
    }

    .ni-source-card {
        background-color: var(--surface-elevated);
        border: 1px solid var(--border-subtle);
        border-left: 2px solid var(--accent-gold);
        border-radius: 7px;
        padding: 0.6rem 0.8rem;
        transition: border-color 0.16s ease, background-color 0.16s ease;
    }

    .ni-source-card:hover {
        border-color: var(--border-strong);
        border-left-color: var(--accent-gold);
        background-color: #1F3159;
    }

    .ni-source-doc {
        font-size: 0.86rem;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 0.2rem;
    }

    .ni-source-sec {
        font-size: 0.78rem;
        color: var(--accent-gold);
        font-weight: 500;
    }

    .ni-sources-empty {
        font-size: 0.82rem;
        color: var(--text-muted);
        font-style: italic;
        margin-top: 0.65rem;
    }

    /* Confidence and escalation indicators */
    .ni-meta-row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.5rem;
        margin-top: 0.8rem;
        font-size: 0.8rem;
    }

    .ni-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        background-color: var(--surface-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 6px;
        padding: 0.22rem 0.6rem;
        color: var(--text-secondary);
        font-weight: 500;
    }

    .ni-badge-high {
        border-color: rgba(127, 209, 174, 0.45);
        color: var(--status-high);
    }

    .ni-badge-medium {
        border-color: rgba(200, 169, 106, 0.55);
        color: var(--status-medium);
    }

    .ni-badge-low {
        border-color: rgba(227, 160, 124, 0.55);
        color: var(--status-low);
    }

    .ni-badge-escalate {
        border-color: var(--accent-gold);
        background-color: var(--accent-gold-soft);
        color: #F6DFB5;
    }

    .ni-escalation {
        margin-top: 0.7rem;
        padding: 0.7rem 0.95rem;
        background-color: #241D2E;
        border: 1px solid rgba(200, 169, 106, 0.65);
        border-left: 3px solid var(--accent-gold);
        border-radius: 7px;
        font-size: 0.86rem;
        color: #F6DFB5;
        line-height: 1.5;
    }

    .ni-disclaimer {
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-radius: 8px;
        padding: 0.9rem 1.15rem;
        font-size: 0.84rem;
        color: var(--text-muted);
        line-height: 1.55;
        margin-top: 1.5rem;
    }

    .ni-status-ok {
        color: var(--status-high);
        font-weight: 600;
    }

    .ni-status-off {
        color: var(--status-low);
        font-weight: 600;
    }

    div.stButton > button {
        background-color: var(--surface-elevated);
        color: var(--text-primary);
        border: 1px solid var(--accent-gold);
        border-radius: 6px;
        padding: 0.5rem 1rem;
        font-weight: 500;
        width: 100%;
        transition: background-color 0.16s ease, border-color 0.16s ease;
    }

    div.stButton > button:hover {
        background-color: #22355E;
        color: var(--text-primary);
        border-color: #DEC185;
    }
</style>
"""


def fetch_backend_health(backend_url: str) -> dict[str, Any] | None:
    """Query the FastAPI /health endpoint to verify backend connectivity."""
    url = f"{backend_url.rstrip('/')}/health"
    try:
        response = httpx.get(url, timeout=2.0)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        return None


def ask_backend_policy(
    backend_url: str,
    question: str,
    history: list[dict[str, str]],
    timeout_seconds: float = 180.0,
) -> dict[str, Any]:
    """Send a policy question and session history to the FastAPI /api/chat/ask endpoint."""
    url = f"{backend_url.rstrip('/')}/api/chat/ask"
    payload = {
        "question": question,
        "history": history,
    }
    try:
        response = httpx.post(url, json=payload, timeout=timeout_seconds)
        response.raise_for_status()
        data = response.json()
        expected_keys = {"answer", "sources", "confidence", "escalate_to_human"}
        if (
            isinstance(data, dict)
            and set(data.keys()) == expected_keys
            and isinstance(data["answer"], str)
            and isinstance(data["sources"], list)
            and all(
                isinstance(src, dict)
                and set(src.keys()) == {"document", "section"}
                and isinstance(src["document"], str)
                and isinstance(src["section"], str)
                for src in data["sources"]
            )
            and data["confidence"] in {"high", "medium", "low"}
            and isinstance(data["escalate_to_human"], bool)
        ):
            return data
        logger.warning("Unexpected JSON structure returned by %s", url)
        error_message = (
            "The Policy Desk backend returned an unexpected response format. "
            "Please try again or contact Northfield Institute Student Policy Services."
        )
    except httpx.TimeoutException:
        logger.warning(
            "Timed out after %.1fs waiting for backend response from %s",
            timeout_seconds,
            url,
        )
        error_message = (
            f"The Policy Desk backend took longer than {int(timeout_seconds)} seconds to respond. "
            "The AI model may be experiencing high latency. Please try again in a moment "
            "or contact Northfield Institute Student Policy Services."
        )
    except httpx.ConnectError:
        logger.warning("Could not connect to FastAPI backend at %s", url)
        error_message = (
            f"Could not connect to the Policy Desk backend at {backend_url}. "
            "Please verify the FastAPI server is running or contact "
            "Northfield Institute Student Policy Services."
        )
    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code
        logger.warning("Backend %s returned HTTP %s", url, status_code)
        error_message = (
            f"The Policy Desk backend returned an error (HTTP {status_code}). "
            "Please check the backend terminal logs or contact "
            "Northfield Institute Student Policy Services."
        )
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Frontend request to %s failed (%s)", url, type(exc).__name__)
        error_message = (
            "An unexpected communication error occurred while contacting the Policy Desk "
            "backend. Please try again or contact Northfield Institute Student Policy Services."
        )

    return {
        "answer": error_message,
        "sources": [],
        "confidence": "low",
        "escalate_to_human": True,
    }


def init_session_state() -> None:
    """Initialize session-only conversation state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []


def reset_conversation() -> None:
    """Clear the active session conversation state."""
    st.session_state.messages = []


def _render_assistant_message(message: dict[str, Any]) -> None:
    """Render an assistant message along with source citation cards, confidence, and escalation."""
    st.markdown(message.get("content", ""))

    sources = message.get("sources") or []
    confidence = str(message.get("confidence", "low")).lower()
    if confidence not in {"high", "medium", "low"}:
        confidence = "low"
    escalate = bool(message.get("escalate_to_human", False))

    if sources:
        cards_html = []
        for src in sources:
            doc = html.escape(str(src.get("document", "Unknown Policy")))
            sec = html.escape(str(src.get("section", "N/A")))
            cards_html.append(
                f'<div class="ni-source-card">'
                f'<div class="ni-source-doc">{doc}</div>'
                f'<div class="ni-source-sec">Section {sec}</div>'
                f'</div>'
            )
        st.markdown(
            f'<div class="ni-sources-block">'
            f'<div class="ni-sources-label">Cited Public Policy Sources</div>'
            f'<div class="ni-sources-grid">{"".join(cards_html)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="ni-sources-empty">No supporting public policy sections cited for this response.</div>',
            unsafe_allow_html=True,
        )

    confidence_class = f"ni-badge-{confidence}"
    escalation_badge = (
        '<span class="ni-badge ni-badge-escalate">Escalation: Human Review Recommended</span>'
        if escalate
        else '<span class="ni-badge">Escalation: Not Required</span>'
    )
    st.markdown(
        f"""
        <div class="ni-meta-row">
            <span class="ni-badge {confidence_class}">Confidence: {confidence.upper()}</span>
            {escalation_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if escalate:
        st.markdown(
            """
            <div class="ni-escalation">
                <strong>Human Review Recommended:</strong>
                This response has been flagged for escalation to Northfield Institute Student Policy Services.
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_app() -> None:
    """Render the Policy Desk Assistant Streamlit interface."""
    settings = get_settings()
    backend_url = os.getenv("BACKEND_URL", settings.backend_url)

    st.set_page_config(
        page_title="Policy Desk Assistant | Northfield Institute",
        page_icon="🏛️",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    init_session_state()

    with st.sidebar:
        st.markdown(
            """
            <div class="ni-sidebar-brand">
                <div class="ni-eyebrow">Northfield Institute</div>
                <div class="ni-sidebar-title">Policy Desk Assistant</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("New Conversation", key="new_conversation_btn"):
            reset_conversation()
            st.toast("Conversation session cleared.")
            st.rerun()

        health = fetch_backend_health(backend_url)
        if health and health.get("status") == "ok":
            model_name = html.escape(str(health.get("gemini_model", settings.gemini_model_id)))
            escaped_url = html.escape(backend_url)
            st.markdown(
                f"""
                <div class="ni-sidebar-card">
                    <div style="margin-bottom: 0.2rem;">Backend Status</div>
                    <div class="ni-status-ok">Connected (Healthy)</div>
                    <div style="margin-top: 0.4rem;">
                        Endpoint: <code>{escaped_url}</code><br/>
                        Model: <code>{model_name}</code>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            escaped_url = html.escape(backend_url)
            st.markdown(
                f"""
                <div class="ni-sidebar-card">
                    <div style="margin-bottom: 0.2rem;">Backend Status</div>
                    <div class="ni-status-off">Unavailable</div>
                    <div style="margin-top: 0.4rem;">
                        Expected at: <code>{escaped_url}</code>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            """
            <div class="ni-sidebar-card">
                <strong style="color: #F1F4F8;">Session Privacy</strong><br/>
                Conversation history is session-only and is not permanently stored.
                Click <em>New Conversation</em> to start a fresh session.
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
        <div class="ni-header">
            <div class="ni-eyebrow">Northfield Institute &bull; Student Policy Services</div>
            <h1 class="ni-title">Policy Desk Assistant</h1>
            <p class="ni-subtitle">
                Evidence-grounded institutional policy guidance with structured citations and human escalation support.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not st.session_state.messages:
        st.markdown(
            """
            <div class="ni-panel">
                <div class="ni-panel-title">Ask a Policy Question</div>
                <p class="ni-panel-text">
                    Ask about Northfield Institute student policies. Every answer is grounded in
                    approved public policy documents, cites exact document sections, resolves policy
                    conflicts in favor of the latest active policy, and flags uncertain or sensitive
                    requests for human review.
                </p>
                <div class="ni-topic-row">
                    <span class="ni-topic-chip">Admissions</span>
                    <span class="ni-topic-chip">Attendance</span>
                    <span class="ni-topic-chip">Assessments</span>
                    <span class="ni-topic-chip">Late Submissions</span>
                    <span class="ni-topic-chip">Tuition &amp; Refunds</span>
                    <span class="ni-topic-chip">Student Leave</span>
                    <span class="ni-topic-chip">Academic Appeals</span>
                    <span class="ni-topic-chip">Student Conduct</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                _render_assistant_message(message)
            else:
                st.markdown(message["content"])

    prompt = st.chat_input("Ask a question about Northfield Institute policies...")
    if prompt and prompt.strip():
        cleaned_prompt = prompt.strip()

        # Build session-only history from prior turns before appending the current question.
        prior_history = [
            {"role": msg["role"], "content": msg["content"]}
            for msg in st.session_state.messages
            if msg.get("role") in {"user", "assistant"} and msg.get("content")
        ]

        st.session_state.messages.append({"role": "user", "content": cleaned_prompt})
        with st.chat_message("user"):
            st.markdown(cleaned_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Checking public policies and generating response..."):
                result = ask_backend_policy(
                    backend_url,
                    cleaned_prompt,
                    prior_history,
                    timeout_seconds=settings.backend_request_timeout_seconds,
                )
            assistant_entry = {
                "role": "assistant",
                "content": result["answer"],
                "sources": result.get("sources", []),
                "confidence": result.get("confidence", "low"),
                "escalate_to_human": bool(result.get("escalate_to_human", False)),
            }
            _render_assistant_message(assistant_entry)
            st.session_state.messages.append(assistant_entry)

    st.markdown(
        """
        <div class="ni-disclaimer">
            <strong>Academic Demonstration Disclaimer:</strong>
            Policy Desk Assistant is an academic capstone demonstration built for the fictional
            <strong>Northfield Institute</strong> using fictional institutional policies.
            It is not an official institutional advisory service.
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_app()
