"""
Global configuration for DocuMind AI.
Update values here instead of changing them across the project.
"""

import os
from pathlib import Path

# App metadata
APP_NAME = "DocuMind AI"
APP_VERSION = "4.0"

# Privacy / multi-user mode:
# When True (default, recommended for public deployment), every visitor gets
# a private, isolated session that cannot see anyone else's documents or chats.
# Set DOCUMIND_SINGLE_USER=1 in .env for persistent local single-user notebooks.
MULTI_USER_MODE = os.getenv("DOCUMIND_SINGLE_USER", "0") != "1"

# Upload safety guardrails for public deployment
MAX_FILE_SIZE_MB = 25
MAX_FILES_PER_UPLOAD = 10

# Paths
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
CSS_PATH = ASSETS_DIR / "css" / "main.css"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "documind.db"
INDEX_DIR = DATA_DIR / "indexes"

# Gemini models & generation
MODEL_NAME = "gemini-3.5-flash-lite"
FALLBACK_MODELS = [
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
    "gemini-3.8-flash",
]
DEFAULT_TEMPERATURE = 0.2
REQUEST_TIMEOUT_MS = 25_000
MAX_RETRIES = 2

# Embeddings & reranking
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Text splitting
CHUNK_SIZE = 800
CHUNK_OVERLAP = 150

# Retrieval
RETRIEVE_TOP_K = 15
RERANK_TOP_K = 5
RRF_K = 60

# Chat
MAX_CHAT_HISTORY = 8
ENABLE_QUERY_REWRITE = True

# Document limits & ingestion
SUPPORTED_EXTENSIONS = ["pdf", "docx", "txt", "md", "csv"]
MAX_SINGLE_PASS_CHARS = 120_000
MAP_CHUNK_CHARS = 60_000
MIN_PAGE_TEXT_CHARS = 25

# Generator defaults
SUMMARY_LENGTH = 250
DEFAULT_FLASHCARD_COUNT = 10
DEFAULT_QUIZ_COUNT = 8
DEFAULT_SUGGESTED_QUESTIONS = 8
