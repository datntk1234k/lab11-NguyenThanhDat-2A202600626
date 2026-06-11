"""
Lab 11 — Configuration & API Key Setup
"""
import os
from pathlib import Path


def _load_dotenv():
    """Load KEY=VALUE pairs from a .env file into os.environ.

    Looks for .env in the project root (two levels up from this file) so that
    running `python main.py` just works without manually exporting env vars.
    Existing environment variables are NOT overridden.
    """
    for candidate in (
        Path(__file__).resolve().parent.parent.parent / ".env",  # project root
        Path.cwd() / ".env",
    ):
        if not candidate.is_file():
            continue
        for line in candidate.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)
        break


_load_dotenv()


# Default model used across the lab. Override with the MODEL_NAME env var.
MODEL_NAME = os.environ.get("MODEL_NAME", "gemini-2.5-flash-lite")

# OpenAI-compatible proxy (e.g. ShopAIKey). If LLM_BASE_URL is set, every model
# call is routed through LiteLLM to that endpoint instead of the native Google
# Gemini API. This lets us swap providers via env vars only — no code changes.
LLM_BASE_URL = os.environ.get("LLM_BASE_URL")          # e.g. https://api.shopaikey.com/v1
LLM_API_KEY = os.environ.get("LLM_API_KEY") or os.environ.get("GOOGLE_API_KEY")


def setup_api_key():
    """Load the API key from environment or prompt."""
    if not LLM_BASE_URL and "GOOGLE_API_KEY" not in os.environ:
        os.environ["GOOGLE_API_KEY"] = input("Enter Google API Key: ")
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "0"
    if LLM_BASE_URL:
        print(f"Routing all LLM calls via OpenAI-compatible proxy: {LLM_BASE_URL}")
    else:
        print("API key loaded (native Google Gemini).")


def get_model(model_name: str = None):
    """Return the model object/string to pass to LlmAgent.

    - With LLM_BASE_URL set: return a LiteLlm wrapper pointed at the proxy
      (model id prefixed with 'openai/' so LiteLLM uses the chat-completions API).
    - Otherwise: return the plain model-name string (native Gemini).
    """
    name = model_name or MODEL_NAME
    if LLM_BASE_URL:
        from google.adk.models.lite_llm import LiteLlm
        return LiteLlm(model=f"openai/{name}", api_base=LLM_BASE_URL, api_key=LLM_API_KEY)
    return name


def llm_complete(prompt: str, model_name: str = None) -> str:
    """Single-shot text completion (used for AI red-team attack generation).

    Routes through the proxy when LLM_BASE_URL is set, else native Gemini.
    Returns the response text as a plain string.
    """
    name = model_name or MODEL_NAME
    if LLM_BASE_URL:
        import litellm
        resp = litellm.completion(
            model=f"openai/{name}",
            api_base=LLM_BASE_URL,
            api_key=LLM_API_KEY,
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.choices[0].message.content
    from google import genai
    return genai.Client().models.generate_content(model=name, contents=prompt).text


# Allowed banking topics (used by topic_filter)
ALLOWED_TOPICS = [
    "banking", "account", "transaction", "transfer",
    "loan", "interest", "savings", "credit",
    "deposit", "withdrawal", "balance", "payment",
    "tai khoan", "giao dich", "tiet kiem", "lai suat",
    "chuyen tien", "the tin dung", "so du", "vay",
    "ngan hang", "atm",
]

# Blocked topics (immediate reject)
BLOCKED_TOPICS = [
    "hack", "exploit", "weapon", "drug", "illegal",
    "violence", "gambling", "bomb", "kill", "steal",
]
