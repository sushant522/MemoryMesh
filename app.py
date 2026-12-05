from pathlib import Path
from datetime import date
import streamlit as st
import pandas as pd

from src.memory_engine import MemoryStore
from src.explainability import retrieval_evidence, summarize_conflict_group
from src.demo import load_conflict_demo, load_temporal_demo
from src.timeline import build_timeline_records
from src.intelligence import intelligence_snapshot, dependency_impact

st.set_page_config(page_title="MemoryMesh", page_icon="🧠", layout="wide")
st.title("🧠 MemoryMesh")
st.caption("Conflict-aware long-term AI memory · Explainable MVP")

DATA_PATH = Path("data/memories.json")
store = MemoryStore(DATA_PATH)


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
                st.caption("Explanation is based on explicit rules and stored fields; it is not an LLM judgement.")
    explanation = result.get("explanation")
    if explanation:
        with st.expander("Additional structured conflict/correction details", expanded=False):
            st.json(explanation)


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
        dependency_options = {
            f"{m.memory_id} · {m.entity}: {m.attribute}={m.value}": m.memory_id
            for m in store.memories
        }
        selected_dependencies = st.multiselect(
            "Depends on (optional)", list(dependency_options.keys())
        )
        submitted = st.form_submit_button("Process memory", type="primary")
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

if "last_result" in st.session_state:
    render_decision(st.session_state.pop("last_result"))

tab_memory, tab_timeline, tab_retrieve, tab_conflicts, tab_intelligence, tab_graph, tab_demo = st.tabs([
    "Memory Store", "Memory Timeline", "Retrieve", "Conflicts & Explainability",
    "Memory Intelligence", "Memory Graph", "Demo / Evaluation"
])

with tab_memory:
    st.subheader("Stored memories")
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
        col1, col2 = st.columns(2)
        col1.metric("Total memory records", len(store.memories))
        col2.metric("Conflict groups", len(store.conflict_groups()))
    else:
        st.warning("No memories yet. Add a memory from the sidebar.")

with tab_timeline:
    st.subheader("Interactive memory timeline")
    st.caption("Read-only chronological view of stored facts, validity intervals, provenance and conflict links.")
    if not store.memories:
        st.info("Add memories to explore their timeline.")
    else:
        entities = sorted({m.entity for m in store.memories}, key=str.casefold)
        selected_entity = st.selectbox("Entity", ["All entities"] + entities, key="timeline_entity")
        scoped = [m for m in store.memories if selected_entity == "All entities" or m.entity.casefold() == selected_entity.casefold()]
        contexts = sorted({m.context for m in scoped if m.context}, key=str.casefold)
        selected_context = st.selectbox("Context", ["All contexts"] + contexts, key="timeline_context")
        records = build_timeline_records(scoped, context=None if selected_context == "All contexts" else selected_context)
        st.caption(f"Showing {len(records)} record(s), ordered by valid-from date. This view never modifies stored memories.")
        if records:
            for row in records:
                with st.container(border=True):
                    left, right = st.columns([3, 2])
                    left.markdown(f"**{row['valid_from']} → {row['valid_to'] or 'Present (open-ended)'}**")
                    left.markdown(f"{row['entity']} · {row['attribute']} = **{row['value']}**")
                    conflict = f" · Conflict {row['conflict_group']}" if row['conflict_group'] else ""
                    right.markdown(f"**{row['status'].upper()}**{conflict}")
                    right.caption(f"Source: {row['source']} · Confidence: {row['confidence']:.2f}")
                    if row['context']:
                        st.caption(f"Context: {row['context']}")
                    st.caption(f"Memory ID: {row['memory_id']}")
            st.markdown("**Timeline records**")
            st.dataframe(pd.DataFrame([{
                "Valid from": r["valid_from"], "Valid to": r["valid_to"] or "Open-ended",
                "Entity": r["entity"], "Attribute": r["attribute"], "Value": r["value"],
                "Status": r["status"], "Source": r["source"], "Confidence": r["confidence"],
                "Conflict group": r["conflict_group"] or "", "Memory ID": r["memory_id"],
            } for r in records]), width="stretch", hide_index=True)
        else:
            st.info("No memories match the selected filters.")

with tab_retrieve:
    st.subheader("Context-aware retrieval")
    query = st.text_input(
        "Ask about stored information",
        placeholder="What runtime does Server A use?",
    )
    col1, col2 = st.columns(2)
    with col1:
        query_date = st.date_input("As of date", value=date.today(), key="retrieve_date")
    with col2:
        query_context = st.text_input("Context filter (optional)", key="retrieve_context")
    if st.button("Retrieve memories", type="primary"):
        results = store.retrieve(query, query_date.isoformat(), query_context)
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
                    st.markdown(f"**#{rank} · {memory.entity} — {memory.attribute}: {memory.value}**")
                    st.caption(
                        f"Ranking score: {score} · Valid {memory.valid_from} to "
                        f"{memory.valid_to or 'open-ended'} · Source: {memory.source}"
                    )
                    with st.expander("Why this memory was retrieved"):
                        st.write("Literal query-term overlap (not a claim of semantic understanding):")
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
                        st.warning(f"Belongs to conflict group: {memory.conflict_group}")

with tab_conflicts:
    st.subheader("Conflict groups and resolution history")
    groups = store.conflict_groups()
    if not groups:
        st.info("No conflict groups have been recorded yet.")
    else:
        for group_id, claims in groups.items():
            summary = summarize_conflict_group(claims)
            label = "UNRESOLVED" if summary["status"] == "unresolved" else "RESOLVED / HISTORICAL"
            with st.expander(f"Conflict {group_id} · {label} · {summary['claim_count']} active/historical claims", expanded=True):
                st.write(
                    "Unresolved means at least two distinct, non-superseded claims have overlapping validity intervals. "
                    "Otherwise the group is resolved or historical."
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
                    st.warning(f"Overlapping competing claim pairs: {len(summary['overlapping_conflict_pairs'])}")
                else:
                    st.success("No overlapping competing claims remain among non-superseded records.")

with tab_intelligence:
    st.subheader("Memory intelligence diagnostics")
    st.caption("Deterministic diagnostics for claim overlap, confidence signals and dependency impact. These rules do not claim general semantic understanding.")
    snapshot = intelligence_snapshot(store.memories)
    metric_cols = st.columns(3)
    metric_cols[0].metric("Stored records", snapshot["memory_count"])
    metric_cols[1].metric("Low-confidence records", len(snapshot["low_confidence_memory_ids"]))
    metric_cols[2].metric("Overlapping distinct claims", len(snapshot["overlapping_distinct_claim_pairs"]))

    if snapshot["overlapping_distinct_claim_pairs"]:
        st.warning("Potential unresolved overlapping claims detected by entity, attribute, context and value rules.")
        st.dataframe(pd.DataFrame(snapshot["overlapping_distinct_claim_pairs"],
                                  columns=["Memory ID A", "Memory ID B"]),
                     width="stretch", hide_index=True)
    else:
        st.success("No overlapping distinct active claim pairs detected by the current rules.")

    if snapshot["low_confidence_memory_ids"]:
        low_rows = [m for m in store.memories if m.memory_id in snapshot["low_confidence_memory_ids"]]
        st.markdown("**Low-confidence records (below 0.60)**")
        st.dataframe(pd.DataFrame([{
            "Memory ID": m.memory_id, "Entity": m.entity, "Claim": f"{m.attribute}: {m.value}",
            "Confidence": m.confidence, "Source": m.source, "Status": m.status
        } for m in low_rows]), width="stretch", hide_index=True)

    if store.memories:
        st.markdown("**Dependency impact inspector**")
        labels = {
            f"{m.memory_id} | {m.entity}: {m.attribute}={m.value}": m.memory_id
            for m in store.memories
        }
        selected = st.selectbox("Inspect dependents of memory", list(labels), key="dependency_inspector")
        impact = dependency_impact(store.memories, [labels[selected]])
        st.write({
            "Direct dependents": impact["direct_dependents"],
            "Transitive dependents": impact["transitive_dependents"],
            "Impact count": impact["impact_count"],
            "Automatic cascade": impact["automatic_cascade"],
        })
        st.caption("Dependency impact is diagnostic only; no dependent memory is automatically changed.")
    st.caption("Confidence bands are heuristic labels for user-supplied scores, not calibrated probabilities.")

with tab_graph:
    st.subheader("Memory graph")
    st.caption("Entity → memory → source. Red edges mark conflict-group relationships; dashed edges mark dependencies.")
    if store.memories:
        st.graphviz_chart(store.graph_dot(), width="stretch")
    else:
        st.info("Add memories to build the graph.")

with tab_demo:
    st.subheader("Temporal demonstration")
    st.write(
        "Uses a dedicated ‘MemoryMesh Demo Server’ entity so the demonstration "
        "does not modify your Server A or Server B memories. A later runtime "
        "fact should close the earlier fact's validity interval."
    )
    if st.button("Load temporal demo"):
        st.session_state["temporal_demo_result"] = load_temporal_demo(store)

    demo_result = st.session_state.get("temporal_demo_result")
    if demo_result:
        outcomes = [item["operation"] for item in demo_result["outcomes"]]
        st.write("Actual memory-engine outcomes:")
        st.json(outcomes)
        if demo_result["already_loaded"]:
            st.info("The isolated demo timeline already exists. No duplicate memories were added.")
        elif outcomes == ["add", "replace"]:
            st.success("Temporal demo completed: the later fact replaced the active timeline while preserving history.")
        else:
            st.warning("The demo ran, but returned an unexpected operation sequence. Review the records below.")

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
    st.subheader("Guided conflict demonstration")
    st.write(
        "Load two same-date database claims from different sources. MemoryMesh should "
        "preserve both claims, mark the disagreement as unresolved, and retrieve both "
        "instead of silently choosing one."
    )
    if st.button("Load conflict demo"):
        st.session_state["conflict_demo_result"] = load_conflict_demo(store)

    conflict_demo = st.session_state.get("conflict_demo_result")
    if conflict_demo:
        conflict_outcomes = [item["operation"] for item in conflict_demo["outcomes"]]
        if conflict_demo["already_loaded"]:
            st.info("The isolated conflict scenario already exists. No duplicate memories were added.")
        elif conflict_outcomes == ["add", "coexist"]:
            st.success("Conflict detected: both same-date claims were preserved (ADD → COEXIST).")
        else:
            st.warning(f"Unexpected conflict-demo operations: {conflict_outcomes}")

        conflict_summary = summarize_conflict_group(conflict_demo["records"])
        if conflict_summary["status"] == "unresolved":
            st.warning(
                f"UNRESOLVED conflict · {conflict_summary['claim_count']} claims · "
                f"{len(conflict_summary['overlapping_conflict_pairs'])} overlapping pair(s)"
            )
        else:
            st.error("Expected an unresolved conflict, but the claims do not overlap.")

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
        conflict_retrieval = store.retrieve(
            "What database MemoryMesh Demo Database", date.today().isoformat(), "demo"
        )
        if {item.value for item, _ in conflict_retrieval} == {"PostgreSQL", "MySQL"}:
            st.success("Both competing claims were retrieved; neither was silently discarded.")
            for item, score in conflict_retrieval:
                st.write(
                    f"- **{item.value}** · score {score} · source: {item.source} · "
                    f"confidence: {item.confidence:.2f}"
                )
        else:
            st.error("The retrieval result did not contain both expected competing claims.")

    st.subheader("Reset demo data")
    st.warning("This permanently clears the local JSON memory file.")
    confirmed = st.checkbox("I understand this will delete every stored memory.")
    if st.button("Clear all memories", disabled=not confirmed):
        store.memories = []
        store.save()
        st.session_state.pop("last_retrieval", None)
        st.success("Memory store cleared.")
        st.rerun()
