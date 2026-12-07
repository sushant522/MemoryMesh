from pathlib import Path
from datetime import date
import json

import pandas as pd
import streamlit as st

from src.memory_engine import MemoryStore
from src.explainability import retrieval_evidence, summarize_conflict_group
from src.demo import load_builtin_demo_dataset, load_conflict_demo, load_temporal_demo
from src.timeline import build_timeline_records
from src.intelligence import intelligence_snapshot, dependency_impact
from src.data_management import (
    MemoryImportError,
    export_memories,
    remove_demo_memories,
    restore_memories,
)


# ---------------------------------------------------------------------------
# Page setup and visual system
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="MemoryMesh | AI Memory Intelligence",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

    :root {
        --mm-bg: #080d18;
        --mm-panel: #101a2b;
        --mm-panel-2: #142137;
        --mm-border: rgba(148, 163, 184, .17);
        --mm-text: #edf3ff;
        --mm-muted: #9aaac2;
        --mm-violet: #9b8cff;
        --mm-cyan: #55d6e8;
        --mm-green: #52d6a0;
    }

    html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
    }
    .stApp {
        background:
          radial-gradient(ellipse at 8% 0%, rgba(100, 75, 210, .16), transparent 32%),
          radial-gradient(ellipse at 92% 8%, rgba(34, 190, 210, .10), transparent 28%),
          var(--mm-bg);
        color: var(--mm-text);
    }
    [data-testid="stHeader"] { background: rgba(8, 13, 24, .82); }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #101a2b 0%, #0b1322 100%);
        border-right: 1px solid var(--mm-border);
    }
    [data-testid="stSidebar"] > div { padding-top: 1.4rem; }
    h1, h2, h3, h4 {
        font-family: 'Space Grotesk', sans-serif !important;
        letter-spacing: -.035em;
        color: var(--mm-text);
    }
    p, label, li, [data-testid="stMarkdownContainer"] {
        color: #d5deed;
    }
    /* Fluid main canvas: use the available browser width */
    .block-container {
        max-width: none !important;
        width: 100% !important;
        padding: 1.5rem clamp(1rem, 2.4vw, 2.5rem) 3rem !important;
        box-sizing: border-box !important;
    }

    /* Sidebar width is controlled by Streamlit's layout variable */
    :root {
        --sidebar-width: 25rem;
    }
    [data-testid="stAppViewContainer"] {
        --sidebar-width: 25rem !important;
    }
    section[data-testid="stSidebar"] {
        width: var(--sidebar-width) !important;
        min-width: var(--sidebar-width) !important;
        max-width: var(--sidebar-width) !important;
        flex: 0 0 var(--sidebar-width) !important;
        flex-shrink: 0 !important;
    }
    section[data-testid="stSidebar"] > div,
    [data-testid="stSidebarContent"] {
        width: 100% !important;
        min-width: 0 !important;
        box-sizing: border-box !important;
    }

    /* High-visibility sidebar open/close control */
    [data-testid="stSidebarCollapseButton"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="stSidebar"] button[kind="header"] {
        width: 46px !important;
        min-width: 46px !important;
        height: 46px !important;
        min-height: 46px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        background: #765cff !important;
        border: 2px solid #ffffff !important;
        border-radius: 12px !important;
        color: #ffffff !important;
        opacity: 1 !important;
        visibility: visible !important;
        box-shadow: 0 3px 14px rgba(0,0,0,.6) !important;
        z-index: 100000 !important;
        cursor: pointer !important;
    }
    [data-testid="stSidebarCollapseButton"] svg,
    [data-testid="stSidebarCollapsedControl"] svg,
    [data-testid="stSidebar"] button[kind="header"] svg {
        width: 25px !important;
        height: 25px !important;
        min-width: 25px !important;
        min-height: 25px !important;
        color: #ffffff !important;
        stroke: #ffffff !important;
        fill: none !important;
        opacity: 1 !important;
        stroke-width: 2.8 !important;
    }
    [data-testid="stSidebarCollapseButton"] *,
    [data-testid="stSidebarCollapsedControl"] * {
        color: #ffffff !important;
        opacity: 1 !important;
    }

    /* Prevent long tables and graphs from forcing page overflow */
    [data-testid="stDataFrame"],
    [data-testid="stTable"],
    [data-testid="stGraphVizChart"],
    .element-container {
        max-width: 100%;
    }
    [data-testid="stDataFrame"] {
        overflow-x: auto !important;
    }

    /* Tablet and mobile layout */
    @media (max-width: 900px) {
        .block-container {
            padding: 1.1rem 1rem 2rem !important;
        }
        :root,
        [data-testid="stAppViewContainer"] {
            --sidebar-width: 21rem !important;
        }
        section[data-testid="stSidebar"] {
            width: var(--sidebar-width) !important;
            min-width: var(--sidebar-width) !important;
            max-width: var(--sidebar-width) !important;
            flex: 0 0 var(--sidebar-width) !important;
        }
        div[data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
            gap: .8rem !important;
        }
        div[data-testid="column"] {
            min-width: min(100%, 260px) !important;
            flex: 1 1 260px !important;
        }
        .mm-hero {
            padding: 22px 20px;
        }
    }

    /* Custom responsive workspace navigation (Streamlit radio, styled as cards) */
    div[data-testid="stRadio"] > label {
        display: none !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] {
        display: flex !important;
        flex-wrap: wrap !important;
        align-items: stretch !important;
        gap: .65rem !important;
        width: 100% !important;
        overflow: visible !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] > label {
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        flex: 1 1 190px !important;
        min-width: 155px !important;
        min-height: 3.65rem !important;
        margin: 0 !important;
        padding: .65rem .9rem !important;
        border: 1px solid rgba(148, 163, 184, .28) !important;
        border-radius: 13px !important;
        background: linear-gradient(145deg, #142238, #101a2b) !important;
        transition: border-color .15s ease, background .15s ease, transform .15s ease;
        cursor: pointer !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] > label:hover {
        border-color: #9b8cff !important;
        background: #1a2942 !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {
        border: 1.5px solid #9b8cff !important;
        background: linear-gradient(145deg, #302b59, #172a43) !important;
        box-shadow: 0 0 0 1px rgba(155, 140, 255, .16), 0 5px 18px rgba(0,0,0,.18) !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child {
        display: none !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] > label p {
        color: #edf3ff !important;
        font-size: 1.08rem !important;
        font-weight: 650 !important;
        line-height: 1.25 !important;
        margin: 0 !important;
        white-space: normal !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] > label span {
        color: #edf3ff !important;
        opacity: 1 !important;
    }

    @media (max-width: 600px) {
        div[data-testid="stRadio"] div[role="radiogroup"] {
            gap: .45rem !important;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label {
            flex: 1 1 145px !important;
            min-width: 135px !important;
            min-height: 3.25rem !important;
            padding: .55rem .65rem !important;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label p {
            font-size: .98rem !important;
        }
        .block-container {
            padding: .8rem .75rem 1.5rem !important;
        }
        .mm-hero {
            padding: 18px 16px;
            border-radius: 14px;
        }
        .mm-hero p {
            font-size: .9rem;
        }
        .mm-chip {
            margin-top: 10px;
            margin-right: 4px;
            font-size: .7rem;
        }
        h1 {
            font-size: 1.65rem !important;
        }
    }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, rgba(20, 33, 55, .96), rgba(13, 23, 40, .96));
        border: 1px solid var(--mm-border);
        border-radius: 16px;
        padding: 16px 18px;
        box-shadow: 0 10px 30px rgba(0,0,0,.13);
    }
    [data-testid="stMetricLabel"] { color: var(--mm-muted) !important; }
    [data-testid="stMetricValue"] {
        color: #f4f7ff !important;
        font-family: 'Space Grotesk', sans-serif;
    }
    /* Larger, easier-to-read workspace navigation labels and icons */
    /* Larger workspace tabs: increase both the tab label and its leading icon */
    div[data-testid="stTabs"] button {
        border-radius: 11px 11px 0 0;
        font-weight: 750 !important;
        font-size: 1.30rem !important;
        min-height: 3.8rem !important;
        padding: 0.9rem 1.2rem !important;
        gap: 0.65rem !important;
        line-height: 1.35 !important;
    }
    div[data-testid="stTabs"] button p,
    div[data-testid="stTabs"] button [data-testid="stMarkdownContainer"] {
        font-size: 1.30rem !important;
        font-weight: 750 !important;
        line-height: 1.35 !important;
    }
    /* The navigation symbols are Unicode/emoji characters in the tab label,
       so enlarge the label font itself to enlarge both symbol and tab name. */
    div[data-testid="stTabs"] button span,
    div[data-testid="stTabs"] button [data-testid="stIconMaterial"],
    div[data-testid="stTabs"] button .material-symbols-rounded,
    div[data-testid="stTabs"] button .material-icons {
        font-size: 1.55rem !important;
        line-height: 1.1 !important;
    }

    /* Enlarge navigation symbols/icons independently from their labels */
    div[data-testid="stTabs"] button svg {
        width: 1.45rem !important;
        height: 1.45rem !important;
        min-width: 1.45rem !important;
        min-height: 1.45rem !important;
        stroke-width: 2.4 !important;
    }
    div[data-testid="stTabs"] button img {
        width: 1.45rem !important;
        height: 1.45rem !important;
        object-fit: contain !important;
    }
    div[data-testid="stTabs"] button [data-testid="stIconMaterial"],
    div[data-testid="stTabs"] button span[aria-hidden="true"] {
        font-size: 1.45rem !important;
        line-height: 1 !important;
    }

    div[data-testid="stTabs"] button [data-testid="stIconMaterial"],
    div[data-testid="stTabs"] button .material-symbols-rounded,
    div[data-testid="stTabs"] button .material-icons,
    div[data-testid="stTabs"] button [class*="icon"] {
        font-size: 1.55rem !important;
        line-height: 1 !important;
        width: 1.55rem !important;
        min-width: 1.55rem !important;
        height: 1.55rem !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    div[data-testid="stTabs"] button[aria-selected="true"] {
        color: #c5baff;
        border-bottom-color: var(--mm-violet);
    }
    .stButton > button, .stDownloadButton > button {
        border-radius: 10px;
        border: 1px solid rgba(155, 140, 255, .48);
        background: linear-gradient(100deg, #6c5ce7, #4b79d8);
        color: white;
        font-weight: 700;
        min-height: 2.65rem;
        transition: .18s ease;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        border-color: #a99cff;
        color: white;
        filter: brightness(1.12);
        transform: translateY(-1px);
    }
    .stButton > button:disabled { opacity: .42; }
    input, textarea, [data-baseweb="select"] > div {
        border-radius: 9px !important;
    }
    [data-testid="stExpander"] {
        border: 1px solid var(--mm-border);
        border-radius: 12px;
        background: rgba(16, 26, 43, .55);
    }
    [data-testid="stDataFrame"], [data-testid="stTable"] {
        border: 1px solid var(--mm-border);
        border-radius: 12px;
        overflow: hidden;
    }
    hr { border-color: var(--mm-border); }
    .mm-brand {
        display:flex; align-items:center; gap:12px;
        margin: 0 0 1.2rem 0;
    }
    .mm-logo {
        width:48px; height:48px; display:flex; align-items:center;
        justify-content:center; border-radius:15px; font-size:25px;
        background: linear-gradient(135deg, rgba(155,140,255,.28), rgba(85,214,232,.20));
        border:1px solid rgba(155,140,255,.42);
        box-shadow: 0 8px 26px rgba(100,90,220,.18);
    }
    .mm-brand-name {
        font-family:'Space Grotesk',sans-serif; font-size:1.35rem;
        font-weight:700; color:#f5f7ff; line-height:1.1;
    }
    .mm-brand-sub { color:#94a7c2; font-size:.76rem; margin-top:4px; }
    .mm-hero {
        position:relative; overflow:hidden; padding:27px 30px;
        border:1px solid rgba(155,140,255,.28); border-radius:20px;
        background:linear-gradient(112deg, rgba(31,39,78,.94), rgba(15,43,62,.91));
        box-shadow:0 18px 50px rgba(0,0,0,.20);
        margin: 0 0 1.35rem 0;
    }
    .mm-hero:after {
        content:""; position:absolute; width:270px; height:270px;
        right:-65px; top:-145px; border-radius:50%;
        background:radial-gradient(circle, rgba(85,214,232,.24), transparent 68%);
    }
    .mm-eyebrow {
        color:#9de7ed; text-transform:uppercase; letter-spacing:.15em;
        font-size:.70rem; font-weight:700; margin-bottom:9px;
    }
    .mm-hero h1 {
        font-size:clamp(1.8rem,3vw,2.55rem); margin:0 0 8px 0;
        color:#fff; line-height:1.12;
    }
    .mm-hero p {
        max-width:760px; color:#c0cde0; margin:0; font-size:.98rem;
    }
    .mm-chip {
        display:inline-block; margin-top:17px; margin-right:7px;
        padding:5px 10px; border-radius:999px;
        background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.13);
        color:#dce8f8; font-size:.74rem;
    }
    .mm-section-kicker {
        color:#9b8cff; font-size:.72rem; font-weight:700;
        letter-spacing:.12em; text-transform:uppercase; margin-bottom:3px;
    }
    .mm-note {
        padding:12px 15px; border-radius:12px;
        border:1px solid var(--mm-border); background:rgba(20,33,55,.65);
        color:#b9c7db; font-size:.88rem;
    }
    .mm-status-dot {
        display:inline-block; width:8px; height:8px; border-radius:50%;
        background:#52d6a0; margin-right:7px;
        box-shadow:0 0 12px rgba(82,214,160,.7);
    }
    .mm-card-title { font-weight:700; color:#eff4ff; font-size:1rem; }
    .mm-muted { color:#9aaac2; font-size:.82rem; }

    /* High-contrast Streamlit alerts (warning, info, success, error) */
    div[data-testid="stAlert"] {
        background: #fff4cc !important;
        border: 1px solid #d6a84f !important;
        border-left: 5px solid #b7791f !important;
        border-radius: 10px !important;
    }
    div[data-testid="stAlert"] *,
    div[data-testid="stAlert"] p,
    div[data-testid="stAlert"] span {
        color: #292524 !important;
        opacity: 1 !important;
        -webkit-text-fill-color: #292524 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


DATA_PATH = Path("data/memories.json")
store = MemoryStore(DATA_PATH)

# Seed a reproducible judge-ready workspace only when this browser session first
# opens an empty store. Existing user records are never replaced or cleared.
if not st.session_state.get("_builtin_demo_seed_checked", False):
    if not store.memories:
        load_builtin_demo_dataset(store)
    st.session_state["_builtin_demo_seed_checked"] = True


def section_heading(kicker: str, title: str, description: str | None = None) -> None:
    st.markdown(f'<div class="mm-section-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.subheader(title)
    if description:
        st.caption(description)


def render_decision(result: dict) -> None:
    operation = result.get("operation", "unknown").upper()
    reason = result.get("reason", "No decision explanation was returned.")

    if operation == "REJECT":
        st.error(f"Decision: {operation} — {reason}")
    elif operation in {"COEXIST", "MODIFY", "REPLACE"}:
        st.success(f"Decision: {operation} — {reason}")
    else:
        st.info(f"Decision: {operation} — {reason}")

    memory = result.get("memory")
    if memory:
        with st.expander("New or selected memory record", expanded=True):
            st.write({
                "Entity": memory.entity,
                "Attribute": memory.attribute,
                "Value": memory.value,
                "Context": memory.context or "Context-independent",
                "Valid from": memory.valid_from,
                "Valid to": memory.valid_to or "Open-ended",
                "Source": memory.source,
                "Confidence": memory.confidence,
                "Status": memory.status,
                "Memory ID": memory.memory_id,
            })

    previous = result.get("previous") or result.get("conflicts") or []
    if previous:
        st.markdown("**Previously stored competing or affected records**")
        st.dataframe(pd.DataFrame([
            {
                "Value": item.value,
                "Source": item.source,
                "Confidence": item.confidence,
                "Valid from": item.valid_from,
                "Valid to": item.valid_to or "Open-ended",
                "Status": item.status,
                "Memory ID": item.memory_id,
            }
            for item in previous
        ]), width="stretch", hide_index=True)

    decision_evidence = result.get("decision_evidence")
    if decision_evidence:
        with st.expander("Why MemoryMesh made this decision", expanded=True):
            st.write(f"**Trigger:** {decision_evidence['trigger']}")
            st.write(f"**Temporal effect:** {decision_evidence['temporal_effect']}")
            st.write(f"**History preserved:** {'Yes' if decision_evidence['history_preserved'] else 'No'}")
            provenance = decision_evidence.get("provenance")
            if provenance:
                st.write(
                    f"**Provenance:** {provenance['source']} · "
                    f"Confidence {provenance['confidence']:.2f}"
                )
            affected = decision_evidence.get("affected_memories") or []
            if affected:
                st.write("**Evidence considered:**")
                st.dataframe(pd.DataFrame(affected), width="stretch", hide_index=True)
            claim_analysis = decision_evidence.get("claim_analysis")
            if claim_analysis:
                st.write("**Intelligence assessment:**")
                st.write({
                    "Comparable claims": claim_analysis["comparable_claim_count"],
                    "Equivalent": claim_analysis["equivalent_claims"],
                    "Distinct": claim_analysis["distinct_claims"],
                    "Polarity conflicts": claim_analysis["polarity_conflicts"],
                    "Overlapping": claim_analysis["overlapping_claims"],
                    "Method": claim_analysis["method"],
                })
                st.caption(
                    "Explanation is based on explicit rules and stored fields; "
                    "it is not an LLM judgement."
                )

    explanation = result.get("explanation")
    if explanation:
        with st.expander("Additional structured conflict/correction details", expanded=False):
            st.json(explanation)


def run_temporal_showcase() -> dict:
    """Run the temporal judge scenario in a fresh, non-persistent store."""
    demo_store = MemoryStore()
    return load_temporal_demo(demo_store)


def run_conflict_showcase() -> dict:
    """Run conflict demo and retrieval in a fresh, non-persistent store."""
    demo_store = MemoryStore()
    result = load_conflict_demo(demo_store)
    result["retrieval"] = demo_store.retrieve(
        "What database MemoryMesh Demo Database",
        date.today().isoformat(),
        "demo",
    )
    return result


# ---------------------------------------------------------------------------
# Sidebar: primary action
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div class="mm-brand">
          <div class="mm-logo">🧠</div>
          <div>
            <div class="mm-brand-name">MemoryMesh</div>
            <div class="mm-brand-sub">CONFLICT-AWARE AI MEMORY</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('<div class="mm-section-kicker">MEMORY INPUT</div>', unsafe_allow_html=True)
    st.markdown("### Add a memory")
    st.caption("Submit a fact with its context, time, source and confidence.")

    with st.form("add_memory_form", clear_on_submit=True):
        entity = st.text_input("Entity", placeholder="Server A")
        attribute = st.text_input("Attribute", placeholder="runtime")
        value = st.text_input("Value", placeholder="Python 3.12")
        context = st.text_input("Context (optional)", placeholder="production")
        valid_from = st.date_input("Valid from", value=date.today())
        source = st.text_input("Source", value="User input")
        confidence = st.slider("Confidence", 0.0, 1.0, 0.8, 0.05)
        correction = st.checkbox("Explicit correction of a previous memory")
        dependency_options = {
            f"{m.memory_id} · {m.entity}: {m.attribute}={m.value}": m.memory_id
            for m in store.memories
        }
        selected_dependencies = st.multiselect(
            "Depends on (optional)", list(dependency_options.keys())
        )
        submitted = st.form_submit_button(
            "Process memory  →", type="primary", use_container_width=True
        )

    if submitted:
        try:
            result = store.add(
                entity, attribute, value, context, valid_from.isoformat(),
                source, confidence, correction,
                [dependency_options[item] for item in selected_dependencies],
            )
            st.session_state["last_result"] = result
            st.rerun()
        except Exception as exc:
            st.error(str(exc))

    st.divider()
    st.caption("LOCAL-FIRST STORAGE")
    st.markdown(
        '<span class="mm-status-dot"></span> Memory file connected',
        unsafe_allow_html=True,
    )
    st.caption("Your records remain in the local data folder.")


# ---------------------------------------------------------------------------
# Main dashboard header and at-a-glance metrics
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="mm-hero">
      <div class="mm-eyebrow">LONG-TERM MEMORY · DECISION INTELLIGENCE</div>
      <h1>Memory that knows when facts change.</h1>
      <p>
        A conflict-aware memory layer that tracks what was true, when it was true,
        where it came from, and why competing claims are preserved or rejected.
      </p>
      <span class="mm-chip">Temporal reasoning</span>
      <span class="mm-chip">Conflict detection</span>
      <span class="mm-chip">Source provenance</span>
      <span class="mm-chip">Explainable decisions</span>
    </div>
    """,
    unsafe_allow_html=True,
)

if "last_result" in st.session_state:
    render_decision(st.session_state.pop("last_result"))

snapshot_overview = intelligence_snapshot(store.memories)
overview_cols = st.columns(4)
overview_cols[0].metric("MEMORY RECORDS", len(store.memories))
overview_cols[1].metric("CONFLICT GROUPS", len(store.conflict_groups()))
overview_cols[2].metric(
    "OVERLAPPING CLAIMS",
    len(snapshot_overview["overlapping_distinct_claim_pairs"]),
)
overview_cols[3].metric(
    "LOW CONFIDENCE",
    len(snapshot_overview["low_confidence_memory_ids"]),
)
st.markdown(
    '<div class="mm-note"><span class="mm-status-dot"></span>'
    '<b>System ready.</b> Deterministic memory engine · Local JSON persistence · '
    'Explainable rule-based decisions</div>',
    unsafe_allow_html=True,
)
st.write("")


# ---------------------------------------------------------------------------
# Workspace navigation
# ---------------------------------------------------------------------------
NAV_SECTIONS = [
    "🗃️  Memory Store",
    "🕒  Timeline",
    "🔎  Retrieve",
    "⚡  Conflicts",
    "✨  Intelligence",
    "🕸️  Memory Graph",
    "🚀  Judge Showcase",
    "🛡️  Data & Safety",
]
active_section = st.radio(
    "Workspace navigation",
    options=NAV_SECTIONS,
    index=0,
    horizontal=True,
    label_visibility="collapsed",
    key="memorymesh_active_section",
)


if active_section == NAV_SECTIONS[0]:
    section_heading(
        "01 / KNOWLEDGE BASE",
        "Stored memories",
        "Every record retains its time range, provenance, confidence, context and relationships.",
    )
    if store.memories:
        rows = []
        for memory in store.memories:
            rows.append({
                "ID": memory.memory_id,
                "Entity": memory.entity,
                "Attribute": memory.attribute,
                "Value": memory.value,
                "Context": memory.context or "Context-independent",
                "Valid from": memory.valid_from,
                "Valid to": memory.valid_to or "Open-ended",
                "Source": memory.source,
                "Confidence": memory.confidence,
                "Status": memory.status,
                "Conflict": memory.conflict_group or "",
                "Dependencies": ", ".join(memory.depends_on or []),
            })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.caption("Records are shown as stored. Use the timeline and conflict views to inspect their relationships.")
    else:
        st.info("No memories yet. Add a memory from the sidebar.")


elif active_section == NAV_SECTIONS[1]:
    section_heading(
        "02 / TEMPORAL HISTORY",
        "Memory timeline",
        "Inspect how facts evolve over time without changing the underlying records.",
    )
    if not store.memories:
        st.info("Add memories to explore their timeline.")
    else:
        entities = sorted({m.entity for m in store.memories}, key=str.casefold)
        selected_entity = st.selectbox(
            "Entity", ["All entities"] + entities, key="timeline_entity"
        )
        scoped = [
            m for m in store.memories
            if selected_entity == "All entities"
            or m.entity.casefold() == selected_entity.casefold()
        ]
        contexts = sorted({m.context for m in scoped if m.context}, key=str.casefold)
        selected_context = st.selectbox(
            "Context", ["All contexts"] + contexts, key="timeline_context"
        )
        records = build_timeline_records(
            scoped,
            context=None if selected_context == "All contexts" else selected_context,
        )
        st.caption(
            f"Showing {len(records)} record(s), ordered by valid-from date. "
            "This view is read-only."
        )
        if records:
            for row in records:
                with st.container(border=True):
                    left, right = st.columns([3, 2])
                    left.markdown(
                        f"**{row['valid_from']} → "
                        f"{row['valid_to'] or 'Present (open-ended)'}**"
                    )
                    left.markdown(
                        f"{row['entity']} · {row['attribute']} = **{row['value']}**"
                    )
                    conflict = (
                        f" · Conflict {row['conflict_group']}"
                        if row["conflict_group"] else ""
                    )
                    right.markdown(f"**{row['status'].upper()}**{conflict}")
                    right.caption(
                        f"Source: {row['source']} · "
                        f"Confidence: {row['confidence']:.2f}"
                    )
                    if row["context"]:
                        st.caption(f"Context: {row['context']}")
                    st.caption(f"Memory ID: {row['memory_id']}")

            st.markdown("**Timeline records**")
            st.dataframe(pd.DataFrame([{
                "Valid from": r["valid_from"],
                "Valid to": r["valid_to"] or "Open-ended",
                "Entity": r["entity"],
                "Attribute": r["attribute"],
                "Value": r["value"],
                "Status": r["status"],
                "Source": r["source"],
                "Confidence": r["confidence"],
                "Conflict group": r["conflict_group"] or "",
                "Memory ID": r["memory_id"],
            } for r in records]), width="stretch", hide_index=True)
        else:
            st.info("No memories match the selected filters.")


elif active_section == NAV_SECTIONS[2]:
    section_heading(
        "03 / CONTEXTUAL RECALL",
        "Retrieve a memory",
        "Search stored facts for a requested date and optional context.",
    )
    query = st.text_input(
        "Ask about stored information",
        placeholder="What runtime does Server A use?",
    )
    col1, col2 = st.columns(2)
    with col1:
        query_date = st.date_input(
            "As of date", value=date.today(), key="retrieve_date"
        )
    with col2:
        query_context = st.text_input(
            "Context filter (optional)", key="retrieve_context"
        )

    if st.button("Retrieve memories  →", type="primary", key="retrieve_button"):
        results = store.retrieve(
            query, query_date.isoformat(), query_context
        )
        st.session_state["last_retrieval"] = {
            "query": query,
            "date": query_date.isoformat(),
            "context": query_context,
            "results": [(memory.memory_id, score) for memory, score in results],
        }
        if not results:
            st.warning("No valid matching memories found for this date/query.")
        else:
            st.success(f"Retrieved {len(results)} matching memory record(s).")
            for rank, (memory, score) in enumerate(results, start=1):
                evidence = retrieval_evidence(
                    memory, query, query_context, query_date.isoformat()
                )
                with st.container(border=True):
                    st.markdown(
                        f"**#{rank} · {memory.entity} — "
                        f"{memory.attribute}: {memory.value}**"
                    )
                    st.caption(
                        f"Ranking score: {score} · Valid {memory.valid_from} to "
                        f"{memory.valid_to or 'open-ended'} · Source: {memory.source}"
                    )
                    with st.expander("Why this memory was retrieved"):
                        st.write(
                            "Literal query-term overlap (not a claim of semantic understanding):"
                        )
                        st.write({
                            "Entity terms": evidence["entity_matches"],
                            "Attribute terms": evidence["attribute_matches"],
                            "Value terms": evidence["value_matches"],
                            "Context terms": evidence["context_matches"],
                        })
                        st.write({
                            "Selected context compatible": evidence["context_filter_matches"],
                            "Valid on requested date": evidence["valid_on_date"],
                            "Confidence": evidence["confidence"],
                        })
                    if memory.conflict_group:
                        st.warning(
                            f"Belongs to conflict group: {memory.conflict_group}"
                        )


elif active_section == NAV_SECTIONS[3]:
    section_heading(
        "04 / CONTRADICTION HANDLING",
        "Conflicts & explainability",
        "See where claims disagree and whether competing validity intervals still overlap.",
    )
    groups = store.conflict_groups()
    if not groups:
        st.info("No conflict groups have been recorded yet.")
    else:
        for group_id, claims in groups.items():
            summary = summarize_conflict_group(claims)
            label = (
                "UNRESOLVED"
                if summary["status"] == "unresolved"
                else "RESOLVED / HISTORICAL"
            )
            with st.expander(
                f"Conflict {group_id} · {label} · "
                f"{summary['claim_count']} active/historical claims",
                expanded=True,
            ):
                st.write(
                    "Unresolved means at least two distinct, non-superseded claims "
                    "have overlapping validity intervals. Otherwise the group is "
                    "resolved or historical."
                )
                st.dataframe(pd.DataFrame([
                    {
                        "Entity": item.entity,
                        "Attribute": item.attribute,
                        "Claim": item.value,
                        "Context": item.context or "Context-independent",
                        "Source": item.source,
                        "Confidence": item.confidence,
                        "Valid from": item.valid_from,
                        "Valid to": item.valid_to or "Open-ended",
                        "Status": item.status,
                        "Memory ID": item.memory_id,
                    }
                    for item in claims
                ]), width="stretch", hide_index=True)
                if summary["overlapping_conflict_pairs"]:
                    st.warning(
                        "Overlapping competing claim pairs: "
                        f"{len(summary['overlapping_conflict_pairs'])}"
                    )
                else:
                    st.success(
                        "No overlapping competing claims remain among "
                        "non-superseded records."
                    )


elif active_section == NAV_SECTIONS[4]:
    section_heading(
        "05 / RULE-BASED ANALYSIS",
        "Memory intelligence",
        "Deterministic diagnostics for claim overlap, confidence signals and dependency impact.",
    )
    snapshot = intelligence_snapshot(store.memories)
    metric_cols = st.columns(3)
    metric_cols[0].metric("Stored records", snapshot["memory_count"])
    metric_cols[1].metric(
        "Low-confidence records", len(snapshot["low_confidence_memory_ids"])
    )
    metric_cols[2].metric(
        "Overlapping distinct claims",
        len(snapshot["overlapping_distinct_claim_pairs"]),
    )

    if snapshot["overlapping_distinct_claim_pairs"]:
        st.warning(
            "Potential unresolved overlapping claims detected by entity, "
            "attribute, context and value rules."
        )
        st.dataframe(
            pd.DataFrame(
                snapshot["overlapping_distinct_claim_pairs"],
                columns=["Memory ID A", "Memory ID B"],
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.success(
            "No overlapping distinct active claim pairs detected by the current rules."
        )

    if snapshot["low_confidence_memory_ids"]:
        low_rows = [
            m for m in store.memories
            if m.memory_id in snapshot["low_confidence_memory_ids"]
        ]
        st.markdown("**Low-confidence records (below 0.60)**")
        st.dataframe(pd.DataFrame([{
            "Memory ID": m.memory_id,
            "Entity": m.entity,
            "Claim": f"{m.attribute}: {m.value}",
            "Confidence": m.confidence,
            "Source": m.source,
            "Status": m.status,
        } for m in low_rows]), width="stretch", hide_index=True)

    if store.memories:
        st.markdown("**Dependency impact inspector**")
        labels = {
            f"{m.memory_id} | {m.entity}: {m.attribute}={m.value}": m.memory_id
            for m in store.memories
        }
        selected = st.selectbox(
            "Inspect dependents of memory", list(labels), key="dependency_inspector"
        )
        impact = dependency_impact(store.memories, [labels[selected]])
        impact_cols = st.columns(3)
        impact_cols[0].metric("Direct dependents", len(impact["direct_dependents"]))
        impact_cols[1].metric(
            "Transitive dependents", len(impact["transitive_dependents"])
        )
        impact_cols[2].metric("Impact count", impact["impact_count"])
        st.write({
            "Direct dependents": impact["direct_dependents"],
            "Transitive dependents": impact["transitive_dependents"],
            "Automatic cascade": impact["automatic_cascade"],
        })
        st.caption(
            "Dependency impact is diagnostic only; no dependent memory is "
            "automatically changed."
        )
    st.caption(
        "Confidence bands are heuristic labels for user-supplied scores, "
        "not calibrated probabilities."
    )


elif active_section == NAV_SECTIONS[5]:
    section_heading(
        "06 / RELATIONSHIP MAP",
        "Memory graph explorer",
        "Explore the complete network or slide through entities to inspect their memories, provenance and conflicts.",
    )

    if not store.memories:
        st.info("Add memories to build the graph.")
    else:
        graph_entities = sorted(
            {memory.entity for memory in store.memories},
            key=str.casefold,
        )

        graph_view_mode = st.radio(
            "Graph view",
            ["Explore entities", "Complete network"],
            horizontal=True,
            key="graph_view_mode",
        )

        if graph_view_mode == "Complete network":
            st.markdown(
                '<div class="mm-note">Complete relationship map · '
                'All stored entities and their memory records.</div>',
                unsafe_allow_html=True,
            )
            st.graphviz_chart(store.graph_dot(), width="stretch")
        else:
            # Keep the selected entity in session state so Previous / Next
            # controls behave like a simple sliding explorer.
            if "graph_entity" not in st.session_state or (
                st.session_state["graph_entity"] not in graph_entities
            ):
                st.session_state["graph_entity"] = graph_entities[0]

            # Streamlit executes button callbacks before rerunning the script.
            # This safely updates the selectbox's keyed state before the widget
            # is instantiated on the next run.
            def _move_graph_entity(step):
                current = st.session_state.get("graph_entity", graph_entities[0])
                current_index = graph_entities.index(current)
                next_index = max(0, min(len(graph_entities) - 1, current_index + step))
                st.session_state["graph_entity"] = graph_entities[next_index]

            selected_entity = st.selectbox(
                "Explore entity",
                graph_entities,
                key="graph_entity",
            )
            selected_index = graph_entities.index(selected_entity)

            previous_col, position_col, next_col = st.columns([1, 2, 1])
            with previous_col:
                st.button(
                    "← Previous",
                    disabled=selected_index == 0,
                    use_container_width=True,
                    key="graph_previous_entity",
                    on_click=_move_graph_entity,
                    args=(-1,),
                )
            with position_col:
                st.markdown(
                    f'<div style="text-align:center;padding:.55rem 0;'
                    f'color:#aebdd3;font-size:.85rem;font-weight:600;">'
                    f'ENTITY {selected_index + 1:02d} / {len(graph_entities):02d}'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            with next_col:
                st.button(
                    "Next →",
                    disabled=selected_index == len(graph_entities) - 1,
                    use_container_width=True,
                    key="graph_next_entity",
                    on_click=_move_graph_entity,
                    args=(1,),
                )

            entity_memories = [
                memory for memory in store.memories
                if memory.entity.casefold() == selected_entity.casefold()
            ]
            entity_conflict_ids = {
                memory.conflict_group
                for memory in entity_memories
                if memory.conflict_group
            }
            entity_conflict_count = sum(
                1 for group_id in entity_conflict_ids
                if len([
                    memory for memory in store.conflict_groups().get(group_id, [])
                    if memory.status not in {"rejected", "superseded"}
                ]) > 1
            )
            active_count = sum(
                memory.status == "active" for memory in entity_memories
            )

            summary_cols = st.columns(3)
            summary_cols[0].metric("MEMORY RECORDS", len(entity_memories))
            summary_cols[1].metric("ACTIVE RECORDS", active_count)
            summary_cols[2].metric("CONFLICT GROUPS", entity_conflict_count)

            st.markdown(
                f'<div class="mm-note"><b>{selected_entity}</b> · '
                f'{len(entity_memories)} stored record(s). '
                'The focused graph below shows this entity and its directly '
                'associated provenance and conflict links.</div>',
                unsafe_allow_html=True,
            )

            # Reuse the existing graph builder on a temporary, in-memory view.
            # This does not save, mutate or replace the real memory store.
            focused_graph_store = MemoryStore()
            focused_graph_store.memories = entity_memories
            st.graphviz_chart(
                focused_graph_store.graph_dot(),
                width="stretch",
            )

            st.markdown("### Entity memory details")
            for memory in sorted(
                entity_memories,
                key=lambda item: (item.valid_from, item.created_at),
                reverse=True,
            ):
                with st.container(border=True):
                    left, right = st.columns([3, 1])
                    left.markdown(
                        f"**{memory.attribute}: {memory.value}**"
                    )
                    left.caption(
                        f"Valid {memory.valid_from} → "
                        f"{memory.valid_to or 'Present'} · "
                        f"Source: {memory.source}"
                    )
                    if memory.context:
                        left.caption(f"Context: {memory.context}")
                    right.metric("Confidence", f"{memory.confidence:.2f}")
                    status_color = (
                        "success" if memory.status == "active"
                        else "secondary" if memory.status == "historical"
                        else "warning"
                    )
                    st.markdown(
                        f'<span class="mm-chip">{memory.status.upper()}</span>',
                        unsafe_allow_html=True,
                    )
                    if memory.conflict_group:
                        st.caption(
                            f"Conflict group: {memory.conflict_group}"
                        )
                    if memory.depends_on:
                        st.caption(
                            "Depends on: " + ", ".join(memory.depends_on)
                        )


elif active_section == NAV_SECTIONS[6]:
    section_heading(
        "07 / LIVE PRODUCT WALKTHROUGH",
        "Judge showcase",
        "Two isolated scenarios demonstrate temporal replacement and conflict coexistence.",
    )
    st.markdown(
        '<div class="mm-note">The showcase uses dedicated demo entities and the same '
        'memory engine as the main application. It is designed to leave your other '
        'stored memories untouched.</div>',
        unsafe_allow_html=True,
    )
    if st.button(
        "▶  Run complete showcase",
        type="primary",
        key="run_complete_showcase",
    ):
        st.session_state["temporal_demo_result"] = run_temporal_showcase()
        st.session_state["conflict_demo_result"] = run_conflict_showcase()
        st.success(
            "Both demonstration scenarios have been executed. "
            "Review the temporal and conflict results below."
        )

    st.divider()
    st.markdown("### A. Temporal reasoning")
    st.write(
        "A later runtime fact should close the earlier fact's validity interval "
        "while preserving the historical record."
    )
    if st.button("Load temporal demo", key="load_temporal_demo"):
        st.session_state["temporal_demo_result"] = run_temporal_showcase()

    demo_result = st.session_state.get("temporal_demo_result")
    if demo_result:
        outcomes = [item["operation"] for item in demo_result["outcomes"]]
        st.write("**Actual memory-engine outcomes**")
        st.json(outcomes)
        if demo_result["already_loaded"]:
            st.info(
                "The isolated demo timeline already exists. "
                "No duplicate memories were added."
            )
        elif outcomes == ["add", "replace"]:
            st.success(
                "Temporal demo completed: the later fact replaced the active "
                "timeline while preserving history."
            )
        else:
            st.warning(
                "The demo ran, but returned an unexpected operation sequence. "
                "Review the records below."
            )

        if demo_result["records"]:
            st.markdown("**Demo timeline**")
            st.dataframe(pd.DataFrame([
                {
                    "Entity": item.entity,
                    "Value": item.value,
                    "Valid from": item.valid_from,
                    "Valid to": item.valid_to or "Open-ended",
                    "Status": item.status,
                    "Source": item.source,
                    "Memory ID": item.memory_id,
                }
                for item in demo_result["records"]
            ]), width="stretch", hide_index=True)

    st.divider()
    st.markdown("### B. Conflict-aware coexistence")
    st.write(
        "Two same-date database claims from different sources should both be "
        "preserved and marked as an unresolved disagreement."
    )
    if st.button("Load conflict demo", key="load_conflict_demo"):
        st.session_state["conflict_demo_result"] = run_conflict_showcase()

    conflict_demo = st.session_state.get("conflict_demo_result")
    if conflict_demo:
        conflict_outcomes = [
            item["operation"] for item in conflict_demo["outcomes"]
        ]
        if conflict_demo["already_loaded"]:
            st.info(
                "The isolated conflict scenario already exists. "
                "No duplicate memories were added."
            )
        elif conflict_outcomes == ["add", "coexist"]:
            st.success(
                "Conflict detected: both same-date claims were preserved "
                "(ADD → COEXIST)."
            )
        else:
            st.warning(
                f"Unexpected conflict-demo operations: {conflict_outcomes}"
            )

        conflict_summary = summarize_conflict_group(conflict_demo["records"])
        if conflict_summary["status"] == "unresolved":
            st.warning(
                f"UNRESOLVED conflict · {conflict_summary['claim_count']} claims · "
                f"{len(conflict_summary['overlapping_conflict_pairs'])} "
                "overlapping pair(s)"
            )
        else:
            st.error(
                "Expected an unresolved conflict, but the claims do not overlap."
            )

        st.dataframe(pd.DataFrame([
            {
                "Claim": item.value,
                "Source": item.source,
                "Confidence": item.confidence,
                "Valid from": item.valid_from,
                "Valid to": item.valid_to or "Open-ended",
                "Status": item.status,
                "Conflict group": item.conflict_group,
            }
            for item in conflict_demo["records"]
        ]), width="stretch", hide_index=True)

        st.markdown("**Context-aware retrieval of the competing claims**")
        # Use the retrieval result from the same temporary store that created
        # these claims. Never query or mutate the user's persistent store here.
        conflict_retrieval = conflict_demo.get("retrieval", [])
        if {item.value for item, _ in conflict_retrieval} == {
            "PostgreSQL", "MySQL"
        }:
            st.success(
                "Both competing claims were retrieved; neither was silently discarded."
            )
            for item, score in conflict_retrieval:
                st.write(
                    f"- **{item.value}** · score {score} · source: {item.source} · "
                    f"confidence: {item.confidence:.2f}"
                )
        else:
            st.error(
                "The retrieval result did not contain both expected competing claims."
            )

    st.divider()
    st.markdown("### C. Reset isolated demo data")
    st.caption(
        "This removes only records belonging to the two built-in demo entities "
        "in the 'demo' context. Your other memories are preserved."
    )
    confirmed = st.checkbox(
        "I understand this removes the built-in demo scenarios only.",
        key="confirm_demo_reset",
    )
    if st.button(
        "Remove demo records",
        disabled=not confirmed,
        key="remove_demo_records",
    ):
        try:
            removed = remove_demo_memories(store)
            st.session_state.pop("temporal_demo_result", None)
            st.session_state.pop("conflict_demo_result", None)
            st.success(
                f"Removed {removed} demo record(s). Other memories were preserved."
            )
            st.rerun()
        except MemoryImportError as exc:
            st.error(str(exc))


elif active_section == NAV_SECTIONS[7]:
    section_heading(
        "08 / PORTABILITY & CONTROL",
        "Data export, restore and safety",
        "Create a portable backup or restore a previously exported MemoryMesh JSON file.",
    )
    st.info(
        "Cloud storage note: records are stored in the app's local JSON file. "
        "Streamlit Community Cloud may reset this file after a restart or rebuild. "
        "Export a JSON backup regularly if you need to keep your own records."
    )
    st.markdown("### Export current memory store")
    export_bytes = export_memories(store.memories)
    st.download_button(
        "↓  Download memory backup (JSON)",
        data=export_bytes,
        file_name="memorymesh_memories_backup.json",
        mime="application/json",
        help=(
            "Downloads all current memory records. "
            "Store the file somewhere private and secure."
        ),
        use_container_width=True,
    )

    st.divider()
    st.markdown("### Restore from a JSON backup")
    st.warning(
        "Restore replaces the current memory store. The uploaded file is validated "
        "and the current store is backed up first."
    )
    uploaded = st.file_uploader(
        "Choose a JSON backup", type=["json"], key="memory_restore_upload"
    )
    restore_confirmed = st.checkbox(
        "I understand that restore replaces the current memory store. "
        "The current file will be backed up first.",
        key="confirm_memory_restore",
    )
    if st.button(
        "Validate and restore backup",
        disabled=uploaded is None or not restore_confirmed,
        key="restore_backup",
    ):
        try:
            payload = json.loads(uploaded.getvalue().decode("utf-8"))
            restored_count, backup_path = restore_memories(DATA_PATH, payload)
            store.load()
            st.session_state.pop("last_result", None)
            st.session_state.pop("last_retrieval", None)
            if backup_path:
                st.success(
                    f"Restored {restored_count} record(s). "
                    f"Previous data backup: {backup_path.name}"
                )
            else:
                st.success(
                    f"Restored {restored_count} record(s). "
                    "No previous store existed to back up."
                )
            st.rerun()
        except (
            UnicodeDecodeError,
            json.JSONDecodeError,
            MemoryImportError,
            OSError,
        ) as exc:
            st.error(f"Restore cancelled: {exc}")

    st.divider()
    st.markdown("### Data safety notes")
    st.markdown(
        """
        - Memory data is stored locally in `data/memories.json` by default.
        - Export files may contain sensitive operational or personal facts; keep them private.
        - Restore replaces the current store only after validation and creates a backup first.
        - Demo reset removes only the two built-in demo entities; it does not clear other memories.
        """
    )


st.divider()
st.markdown(
    """
    <div style="text-align:center;padding:8px 0 2px 0;color:#8092ad;font-size:.78rem;">
      <b style="color:#c6c0ff;">MemoryMesh</b> · Conflict-aware long-term AI memory
      <br/>Deterministic · Temporal · Provenance-aware · Explainable
    </div>
    """,
    unsafe_allow_html=True,
)
