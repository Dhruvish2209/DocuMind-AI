"""
Clean Practice Quiz view with difficulty settings, instant scoring, and explanations.
"""

from __future__ import annotations

import streamlit as st

from config import DEFAULT_QUIZ_COUNT
from utils.ai_service import AIServiceError
from utils.exporter import quiz_to_markdown
from utils.quiz import generate_quiz
from utils.storage import save_artifact
from utils.ui import empty_state


def render_quiz() -> None:
    st.header("Practice Quiz")
    st.caption("Check your understanding with instant feedback and clear explanations.")
    st.divider()

    if st.session_state.get("vector_store") is None:
        empty_state("Upload a document first", "Add a file above to generate a practice quiz.")
        return

    workspace_id = st.session_state["active_workspace_id"]

    with st.expander("Customize quiz", expanded=False):
        c1, c2, c3 = st.columns([1.5, 1.5, 1.3])
        with c1:
            difficulty = st.selectbox("Level", ["Easy", "Medium", "Hard"], index=1, key="quiz_difficulty")
        with c2:
            count = st.slider("Questions", min_value=5, max_value=20, value=DEFAULT_QUIZ_COUNT, step=1, key="quiz_count")
        with c3:
            st.write("")
            regenerate = st.button("New Quiz", type="primary", use_container_width=True, key="regen_quiz_btn")

    if st.session_state.get("quiz") is None or regenerate:
        with st.spinner("Creating your quiz..."):
            try:
                document_text = "\n\n".join(
                    f"[{p['file_name']} — Page {p['page']}]\n{p['text']}"
                    for p in st.session_state["documents"]
                )
                quiz = generate_quiz(document_text, count=count, difficulty=difficulty)
                st.session_state["quiz"] = quiz
                st.session_state["quiz_submitted"] = False
                for k in list(st.session_state.keys()):
                    if k.startswith("quiz_sel_"):
                        del st.session_state[k]
                save_artifact(workspace_id, "quiz", quiz)
            except AIServiceError as exc:
                st.error(str(exc))
                return

    quiz = st.session_state.get("quiz") or []
    if not quiz:
        st.warning("We couldn't create a quiz from this file. Try opening Customize quiz and clicking New Quiz.")
        return

    submitted = st.session_state.get("quiz_submitted", False)

    if submitted:
        correct_count = 0
        for i, q in enumerate(quiz):
            chosen = st.session_state.get(f"quiz_sel_{i}")
            correct_idx = q.get("correct_index", 0)
            correct_opt = q["options"][correct_idx]
            if chosen == correct_opt:
                correct_count += 1
        pct = int(round((correct_count / len(quiz)) * 100))
        st.markdown(
            f"""
            <div class="score-banner">
                <div>
                    <div class="score-title">Your Score</div>
                    <div style="color:#CBD5E1;font-size:0.9rem;">Scroll down to review every answer and explanation.</div>
                </div>
                <div class="score-value">{correct_count} / {len(quiz)} ({pct}%)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    for i, q in enumerate(quiz):
        options = q["options"]
        correct_idx = q.get("correct_index", 0)
        correct_opt = options[correct_idx]

        st.markdown(f"#### {i + 1}. {q['question']}")
        choice = st.radio(
            label=f"Question {i + 1}",
            options=options,
            index=None,
            disabled=submitted,
            label_visibility="collapsed",
            key=f"quiz_sel_{i}",
        )

        if submitted:
            if choice == correct_opt:
                st.success(f"Correct! {q.get('explanation', '')}")
            else:
                your_ans = choice if choice is not None else "Skipped"
                st.error(
                    f"Not quite (you picked: **{your_ans}**). "
                    f"Right answer: **{correct_opt}**"
                )
                if q.get("explanation"):
                    st.caption(f"Why: {q['explanation']}")

        st.divider()

    a1, a2, _ = st.columns([1.4, 1.3, 3])
    with a1:
        if not submitted:
            if st.button("Check My Answers", type="primary", use_container_width=True, key="submit_quiz_btn"):
                st.session_state["quiz_submitted"] = True
                st.rerun()
        else:
            if st.button("Try Again", type="primary", use_container_width=True, key="retake_quiz_btn"):
                st.session_state["quiz_submitted"] = False
                for k in list(st.session_state.keys()):
                    if k.startswith("quiz_sel_"):
                        del st.session_state[k]
                st.rerun()
    with a2:
        st.download_button(
            "Download Quiz",
            data=quiz_to_markdown(quiz),
            file_name="documind_quiz.md",
            mime="text/markdown",
            use_container_width=True,
            key="dl_quiz_md",
        )
