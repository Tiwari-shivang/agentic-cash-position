from typing import Any, Dict, Optional

import json
import openai

from app.services.prompts import cash_summary_prompt


class LlmService:
    def __init__(self, client: Optional[openai.OpenAI] = None) -> None:
        # Allow dependency injection for testing; otherwise create a default client.
        self.client = client or openai.OpenAI()

    def cash_summarise(self, prompt: str, payload: Dict[str, Any]) -> str:
        """
        Call OpenAI to summarise cash drift reason. Falls back gracefully on failure.
        """
        prompt_to_use = prompt or cash_summary_prompt
        try:
            completion = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": prompt_to_use},
                    {"role": "user", "content": f"Cash drift data: {json.dumps(payload)}"},
                ],
                max_tokens=200,
                temperature=0.2,
            )
            message = completion.choices[0].message.content if completion.choices else ""
            return message or "Reason unavailable"
        except Exception:
            return "Reason unavailable"