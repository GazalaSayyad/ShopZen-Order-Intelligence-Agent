"""
Provides helper functions for observability. Handles formatting and sending
agent queries, responses, and tool calls to Google Cloud Logging to aid
in monitoring and debugging the E-Commerce Order Intelligence Agent Team.

LOCAL MODE: If Google Cloud Logging is unavailable (running on your laptop),
falls back to standard Python logging so the app still works fine.
"""
import logging
import os

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmResponse, LlmRequest

# Try to connect to Cloud Logging — silently fall back if not available locally
try:
    import google.cloud.logging
    if os.getenv("GOOGLE_CLOUD_PROJECT"):
        _client = google.cloud.logging.Client()
        _client.setup_logging()
except Exception:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s"
    )


def log_query_to_model(callback_context: CallbackContext, llm_request: LlmRequest):
    try:
        if llm_request.contents and llm_request.contents[-1].role == 'user':
            parts = llm_request.contents[-1].parts
            if parts and hasattr(parts[0], 'text') and parts[0].text:
                logging.info(f"[query → {callback_context.agent_name}]: {parts[0].text[:200]}")
    except Exception:
        pass  # Never let logging crash the agent


def log_model_response(callback_context: CallbackContext, llm_response: LlmResponse):
    try:
        if llm_response.content and llm_response.content.parts:
            for part in llm_response.content.parts:
                if hasattr(part, 'text') and part.text:
                    logging.info(f"[response ← {callback_context.agent_name}]: {part.text[:200]}")
                elif hasattr(part, 'function_call') and part.function_call:
                    logging.info(f"[tool call — {callback_context.agent_name}]: {part.function_call.name}")
    except Exception:
        pass
