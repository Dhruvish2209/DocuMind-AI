from components.chat import render_chat
from components.compare import render_compare
from components.flashcards import render_flashcards
from components.key_points import render_key_points
from components.quiz import render_quiz
from components.suggested_questions import render_suggested_questions
from components.summary import render_summary


def render_ai_tool(selected_tool: str) -> None:
    if selected_tool == "Chat":
        render_chat()
    elif selected_tool == "Executive Summary":
        render_summary()
    elif selected_tool == "Key Takeaways":
        render_key_points()
    elif selected_tool == "Flashcards":
        render_flashcards()
    elif selected_tool == "Quiz Generator":
        render_quiz()
    elif selected_tool == "Suggested Questions":
        render_suggested_questions()
    elif selected_tool == "Compare Documents":
        render_compare()
