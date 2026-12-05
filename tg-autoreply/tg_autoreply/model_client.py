"""OpenRouter API client for tg-autoreply."""

import asyncio
import json
import random
import time
from pathlib import Path
from typing import Optional

import httpx
from pydantic import ValidationError

from .config import get_config, get_env
from .models import ModelResponse
from .database import get_db


class ModelClient:
    """Client for calling OpenRouter API with fallback support."""
    
    def __init__(self):
        self.config = get_config()
        self.env = get_env()
        self.api_key = self.env["OPENROUTER_API_KEY"]
        self._last_error_notify = 0
        self._style_examples = []
        self._system_prompt = ""
        self._load_prompt_and_examples()
    
    def _load_prompt_and_examples(self):
        prompt_dir = Path(__file__).parent.parent / "prompts"
        # A private personal.txt overrides the tracked, sanitized example template.
        # The private file is gitignored and excluded from the Docker build context.
        prompt_path = prompt_dir / "personal.txt"
        if not prompt_path.exists():
            prompt_path = prompt_dir / "personal.example.txt"
        if prompt_path.exists():
            self._system_prompt = prompt_path.read_text(encoding="utf-8")
        
        # The prompt comes from the private override or the sanitized example; style examples are optional.
        if self.config.use_style_examples:
            examples_path = Path(__file__).parent.parent / "data" / "style_examples.json"
            if examples_path.exists():
                try:
                    self._style_examples = json.loads(examples_path.read_text(encoding="utf-8"))
                except Exception:
                    self._style_examples = []
            else:
                self._style_examples = []
        else:
            self._style_examples = []
    
    def _build_system_prompt(self):
        if not self._system_prompt:
            return ""
        examples = self._style_examples
        if len(examples) > 20:
            examples = random.sample(examples, 20)
        examples_text = "\n".join([f'- "{ex["in"]}" -> "{ex["out"]}"' for ex in examples])
        return self._system_prompt.replace("{STYLE_EXAMPLES}", examples_text)
    
    def _build_user_prompt(self, history, new_message):
        history_lines = []
        for msg in history:
            prefix = "Я: " if msg["from_me"] else "Собеседник: "
            text = msg["text"] or "[не текст]"
            history_lines.append(f"{prefix}{text}")
        history_text = "\n".join(history_lines) if history_lines else "(история пуста)"
        return f"""<history>
{history_text}
</history>
<new_message>
{new_message}
</new_message>"""
    
    def _extract_json(self, text):
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            json_text = text[start:end+1]
            try:
                return json.loads(json_text)
            except json.JSONDecodeError:
                pass
        return None
    
    async def _call_model(self, model, system_prompt, user_prompt):
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
            "max_tokens": 300,
        }
        timeout = httpx.Timeout(self.config.models.model_timeout_seconds)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
                if response.status_code == 429:
                    return None
                if response.status_code >= 500:
                    return None
                response.raise_for_status()
                data = response.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                if not content:
                    return None
                json_data = self._extract_json(content)
                if not json_data:
                    return None
                return ModelResponse(**json_data)
        except (httpx.TimeoutException, httpx.RequestError, ValidationError, KeyError):
            return None
    
    async def generate_reply(self, chat_id, history, new_message):
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(history, new_message)
        models = self.config.models.models
        if not models:
            await self._notify_model_error("No models configured in config.yaml")
            return None
        for model in models:
            result = await self._call_model(model, system_prompt, user_prompt)
            if result is not None:
                return result
            await asyncio.sleep(0.5)
        await self._notify_model_error(f"All {len(models)} models failed for chat {chat_id}")
        return None
    
    async def _notify_model_error(self, message):
        now = time.time()
        if now - self._last_error_notify < 600:
            return
        self._last_error_notify = now
        db = await get_db()
        await db.set_state("last_model_error", message)


async def get_model_client():
    global _model_client
    if _model_client is None:
        _model_client = ModelClient()
    return _model_client


_model_client = None