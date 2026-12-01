from pathlib import Path
from datetime import date
import streamlit as st
import pandas as pd

from src.memory_engine import MemoryStore, today_iso

st.set_page_config(page_title="MemoryMesh", page_icon="🧠", layout="wide")
st.title("🧠 MemoryMesh")
st.caption("Conflict-aware long-term AI memory · MVP")

DATA_PATH = Path("data/memories.json")
store = MemoryStore(DATA_PATH)

with st.sidebar:
    st.header("Add a memory")
    with st.form("add_memory_form", clear_on_submit=True):
        entity = st.text_input("Entity", placeholder="Server A")
        attribute = st.text_input("Attribute", placeholder="runtime")
        value = st.text_input("Value", placeholder="Python 3.12")
        context = st.text_input("Context (optional)", placeholder="production")
        valid_from = st.date_input("Valid from", value=date.today())
        source = st.text_input("Source", value="User input")
        confidence = st.slider("Confidence", 0.0, 1.0, 0.8, 0.05)
        correction = st.checkbox("Explicit correction of a previous memory")
        dependency_options = {f"{m.memory_id} · {m.entity}: {m.attribute}={m.value}": m.memory_id for m in store.memories}
        selected_dependencies = st.multiselect("Depends on (optional)", list(dependency_options.keys()))
        submitted = st.form_submit_button("Process memory", type="primary")
    if submitted:
        try:
            result = store.add(
                entity, attribute, value, context, valid_from.isoformat(), source, confidence,
                correction, [dependency_options[item] for item in selected_dependencies]
            )
            st.session_state["last_result"] = result
            st.rerun()
        except Exception as exc:
            st.error(str(exc))

if "last_result" in st.session_state:
    result = st.session_state["last_result"]
    st.info(f"Operation: **{result['operation'].upper()}** — {result['reason']}")
    del st.session_state["last_result"]

tab_memory, tab_retrieve, tab_graph, tab_test = st.tabs(["Memory Store", "Retrieve", "Memory Graph", "Demo / Evaluation"])

with tab_memory:
    st.subheader("Stored memories")
    if store.memories:
        rows = []
        for m in store.memories:
            rows.append({
                "ID": m.memory_id, "Entity": m.entity, "Attribute": m.attribute, "Value": m.value,
                "Context": m.context, "Valid from": m.valid_from, "Valid to": m.valid_to or "Current",
                "Source": m.source, "Confidence": m.confidence, "Status": m.status,
                "Conflict": m.conflict_group or "",
            })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.metric("Total memory records", len(store.memories))
        st.metric("Conflict groups", len(store.conflict_groups()))
    else:
        st.warning("No memories yet. Add a memory from the sidebar.")

with tab_retrieve:
    st.subheader("Context-aware retrieval")
    query = st.text_input("Ask about stored information", placeholder="What runtime does Server A use?")
    col1, col2 = st.columns(2)
    with col1:
        query_date = st.date_input("As of date", value=date.today(), key="retrieve_date")
    with col2:
        query_context = st.text_input("Context filter (optional)", key="retrieve_context")
    if st.button("Retrieve memories"):
        results = store.retrieve(query, query_date.isoformat(), query_context)
        if results:
            for memory, score in results:
                with st.container(border=True):
                    st.markdown(f"**{memory.entity} — {memory.attribute}: {memory.value}**")
                    st.caption(f"Score {score} · Valid {memory.valid_from} to {memory.valid_to or 'current'} · Source: {memory.source} · Confidence: {memory.confidence}")
                    if memory.conflict_group:
                        st.warning(f"Conflict group: {memory.conflict_group}")
        else:
            st.warning("No valid matching memories found for this date/query.")

with tab_graph:
    st.subheader("Memory graph")
    st.caption("Entity → memory → source. Red edges mark overlapping conflicts.")
    if store.memories:
        st.graphviz_chart(store.graph_dot(), width="stretch")
    else:
        st.info("Add memories to build the graph.")

with tab_test:
    st.subheader("One-click demo scenario")
    st.write("Adds a temporal update: Server A moves from Python 3.10 to Python 3.12.")
    if st.button("Load temporal demo"):
        store.add("Server A", "runtime", "Python 3.10", "production", "2025-01-01", "Infrastructure inventory", 0.9)
        store.add("Server A", "runtime", "Python 3.12", "production", "2026-01-01", "Migration record", 0.95)
        st.success("Demo facts added. Test current and historical retrieval in the Retrieve tab.")
        st.rerun()

    st.subheader("Reset demo data")
    st.warning("This permanently clears the local JSON memory file.")
    if st.button("Clear all memories"):
        store.memories = []
        store.save()
        st.success("Memory store cleared.")
        st.rerun()
