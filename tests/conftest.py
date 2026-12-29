"""Shared test setup.

Blank the LLM keys before backend.config is imported. load_dotenv() does not override
variables that already exist, so tests never call a paid API when .env holds a real key.
"""

import os

os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
