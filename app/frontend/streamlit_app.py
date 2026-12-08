"""Streamlit frontend for Policy Desk Assistant (Northfield Institute)."""

from __future__ import annotations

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
        --border-subtle: #26385E;
        --accent-gold: #C8A96A;
        --text-primary: #F1F4F8;
        --text-muted: #9FB0CC;
    }

    .stApp {
        background-color: var(--bg-midnight);
        color: var(--text-primary);
        font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
    }

    section[data-testid="stSidebar"] {
        background-color: var(--surface-navy);
        border-right: 1px solid var(--border-subtle);
    }

    .ni-header {
        padding: 1.5rem 1.75rem;
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-left: 3px solid var(--accent-gold);
        border-radius: 10px;
        margin-bottom: 1.5rem;
    }

    .ni-eyebrow {
        font-size: 0.78rem;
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
        margin: 0 0 0.35rem 0;
        line-height: 1.25;
    }

    .ni-subtitle {
        font-size: 0.96rem;
        color: var(--text-muted);
        margin: 0;
    }

    .ni-panel {
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.25rem;
    }

    .ni-panel-title {
        font-size: 1.02rem;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 0.4rem;
    }

    .ni-panel-text {
        font-size: 0.92rem;
        color: var(--text-muted);
        line-height: 1.55;
        margin: 0;
    }

    .ni-disclaimer {
        background-color: var(--surface-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 8px;
        padding: 0.9rem 1.15rem;
        font-size: 0.86rem;
        color: var(--text-muted);
        line-height: 1.5;
        margin-top: 1.25rem;
    }

    .ni-meta-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-top: 0.65rem;
        font-size: 0.82rem;
    }

    .ni-badge {
        background-color: var(--surface-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 6px;
        padding: 0.2rem 0.55rem;
        color: var(--text-muted);
    }

    .ni-badge-gold {
        border-color: var(--accent-gold);
        color: var(--accent-gold);
    }

    .ni-escalation {
        margin-top: 0.65rem;
        padding: 0.6rem 0.85rem;
        background-color: #2A1F2D;
        border: 1px solid #C8A96A;
        border-radius: 6px;
        font-size: 0.86rem;
        color: #F6DFB5;
    }

    .ni-status-ok {
        color: #7FD1AE;
        font-weight: 600;
    }

    .ni-status-off {
        color: #E3A07C;
        font-weight: 600;
    }

    div.stButton > button {
        background-color: var(--surface-elevated);
        color: var(--text-primary);
        border: 1px solid var(--accent-gold);
        border-radius: 6px;
        padding: 0.45rem 1rem;
        font-weight: 500;
        width: 100%;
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
    """Render an assistant message along with its structured sources, confidence, and escalation."""
    st.markdown(message.get("content", ""))

    sources = message.get("sources") or []
    confidence = str(message.get("confidence", "low")).lower()
    escalate = bool(message.get("escalate_to_human", False))

    if sources:
        st.markdown("**Policy Sources:**")
        for src in sources:
            doc = src.get("document", "Unknown Policy")
            sec = src.get("section", "N/A")
            st.markdown(f"- {doc} — Section `{sec}`")
    else:
        st.caption("Sources: No supporting public policy sections cited.")

    st.markdown(
        f"""
        <div class="ni-meta-row">
            <span class="ni-badge ni-badge-gold">Confidence: {confidence.upper()}</span>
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
            <div class="ni-eyebrow">Northfield Institute</div>
            <div style="font-size: 1.15rem; font-weight: 600; color: #F1F4F8; margin-bottom: 1rem;">
                Policy Desk Assistant
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("New Conversation", key="new_conversation_btn"):
            reset_conversation()
            st.toast("Conversation session cleared.")
            st.rerun()

        st.markdown("---")

        health = fetch_backend_health(backend_url)
        if health and health.get("status") == "ok":
            model_name = health.get("gemini_model", settings.gemini_model_id)
            st.markdown(
                f"""
                <div style="font-size: 0.85rem; color: #9FB0CC; margin-bottom: 0.25rem;">
                    Backend Status
                </div>
                <div class="ni-status-ok">Connected (Healthy)</div>
                <div style="font-size: 0.8rem; color: #9FB0CC; margin-top: 0.35rem;">
                    Endpoint: <code>{backend_url}</code><br/>
                    Model: <code>{model_name}</code>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div style="font-size: 0.85rem; color: #9FB0CC; margin-bottom: 0.25rem;">
                    Backend Status
                </div>
                <div class="ni-status-off">Unavailable</div>
                <div style="font-size: 0.8rem; color: #9FB0CC; margin-top: 0.35rem;">
                    Expected at: <code>{backend_url}</code>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("---")
        st.markdown(
            """
            <div style="font-size: 0.82rem; color: #9FB0CC; line-height: 1.5;">
                <strong>Session Privacy</strong><br/>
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
                    Ask about Northfield Institute student policies such as attendance requirements,
                    late submissions, assessments, tuition refunds, student leave, academic appeals,
                    or student conduct. Responses are grounded in public policy documents and include
                    structured source citations.
                </p>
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
