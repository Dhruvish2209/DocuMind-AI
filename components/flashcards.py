"""
Clean interactive Flashcards study deck with flip cards, progress tracking, and downloads.
"""

from __future__ import annotations

import html
import random

import streamlit as st

from config import DEFAULT_FLASHCARD_COUNT
from utils.ai_service import AIServiceError
from utils.exporter import flashcards_to_csv, flashcards_to_markdown
from utils.flashcards import generate_flashcards
from utils.storage import save_artifact
from utils.ui import empty_state


def render_flashcards() -> None:
    st.header("Flashcards")
    st.caption("Flip through cards to learn and remember the main ideas faster.")
    st.divider()

    if st.session_state.get("vector_store") is None:
        empty_state("Upload a document first", "Add a file above to create study flashcards.")
        return

    workspace_id = st.session_state["active_workspace_id"]

    with st.expander("Customize flashcards", expanded=False):
        c1, c2, c3 = st.columns([1.8, 1.6, 1.2])
        with c1:
            count = st.slider("Number of cards", min_value=5, max_value=20, value=DEFAULT_FLASHCARD_COUNT, step=1, key="fc_count")
        with c2:
            view_mode = st.radio("Layout", ["Study Deck", "All Cards"], horizontal=True, key="fc_view_mode")
        with c3:
            st.write("")
            regenerate = st.button("New Cards", type="primary", use_container_width=True, key="regen_fc_btn")

    if st.session_state.get("flashcards") is None or regenerate:
        with st.spinner("Creating your flashcards..."):
            try:
                document_text = "\n\n".join(
                    f"[{p['file_name']} — Page {p['page']}]\n{p['text']}"
                    for p in st.session_state["documents"]
                )
                cards = generate_flashcards(document_text, count=count)
                st.session_state["flashcards"] = cards
                st.session_state["flashcard_index"] = 0
                st.session_state["flashcard_flipped"] = False
                st.session_state["flashcard_known"] = set()
                save_artifact(workspace_id, "flashcards", cards)
            except AIServiceError as exc:
                st.error(str(exc))
                return

    cards = st.session_state.get("flashcards") or []
    if not cards:
        st.warning("We couldn't create flashcards from this file. Try opening Customize flashcards and clicking New Cards.")
        return

    total = len(cards)
    idx = int(st.session_state.get("flashcard_index", 0)) % total
    st.session_state["flashcard_index"] = idx
    known: set[int] = st.session_state.get("flashcard_known", set())

    if view_mode == "Study Deck":
        st.progress(len(known) / total, text=f"Learned: {len(known)} of {total}")

        card = cards[idx]
        flipped = st.session_state.get("flashcard_flipped", False)
        side_cls = "answer-side" if flipped else ""
        side_label = "Answer" if flipped else "Question"
        body_text = card["answer"] if flipped else card["question"]
        category = card.get("category", "General")

        st.markdown(
            f"""
            <div class="flashcard-box {side_cls}">
                <div class="flashcard-label">{side_label} · Card {idx + 1} of {total}</div>
                <div class="flashcard-text">{html.escape(body_text)}</div>
                <div class="flashcard-meta">{html.escape(category)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        b1, b2, b3, b4, b5 = st.columns(5)
        with b1:
            if st.button("← Back", use_container_width=True, key="fc_prev"):
                st.session_state["flashcard_index"] = (idx - 1) % total
                st.session_state["flashcard_flipped"] = False
                st.rerun()
        with b2:
            if st.button("Show Answer" if not flipped else "Show Question", type="primary", use_container_width=True, key="fc_flip"):
                st.session_state["flashcard_flipped"] = not flipped
                st.rerun()
        with b3:
            is_known = idx in known
            label = "Review Again" if is_known else "Got It ✓"
            if st.button(label, use_container_width=True, key="fc_known_btn"):
                if is_known:
                    known.discard(idx)
                else:
                    known.add(idx)
                    st.session_state["flashcard_index"] = (idx + 1) % total
                    st.session_state["flashcard_flipped"] = False
                st.session_state["flashcard_known"] = known
                st.rerun()
        with b4:
            if st.button("Next →", use_container_width=True, key="fc_next"):
                st.session_state["flashcard_index"] = (idx + 1) % total
                st.session_state["flashcard_flipped"] = False
                st.rerun()
        with b5:
            if st.button("Shuffle", use_container_width=True, key="fc_shuffle"):
                shuffled = list(cards)
                random.shuffle(shuffled)
                st.session_state["flashcards"] = shuffled
                st.session_state["flashcard_index"] = 0
                st.session_state["flashcard_flipped"] = False
                st.session_state["flashcard_known"] = set()
                st.rerun()
    else:
        for i, card in enumerate(cards, start=1):
            category = card.get("category", "General")
            with st.expander(f"Card {i} · {category} — {card['question']}"):
                st.markdown(f"**Answer:** {card['answer']}")

    st.divider()
    d1, d2, _ = st.columns([1.3, 1.3, 3])
    with d1:
        st.download_button(
            "Download CSV",
            data=flashcards_to_csv(cards),
            file_name="documind_flashcards.csv",
            mime="text/csv",
            use_container_width=True,
            key="dl_fc_csv",
        )
    with d2:
        st.download_button(
            "Download Text",
            data=flashcards_to_markdown(cards),
            file_name="documind_flashcards.md",
            mime="text/markdown",
            use_container_width=True,
            key="dl_fc_md",
        )
