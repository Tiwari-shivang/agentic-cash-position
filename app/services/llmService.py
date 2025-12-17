from typing import Any, Dict, Optional

import json
import openai

from app.services.prompts import cash_summary_prompt
from app.services.prompts import cash_follow_up_prompt, position_summrise


class LlmService:
    def __init__(self, client: Optional[openai.OpenAI] = None) -> None:
        # Allow dependency injection for testing; otherwise create a default client.
        self.client = client or openai.OpenAI()

    def cash_summarise(self, prompt: str, payload: Dict[str, Any], max_tokens: int = 600) -> str:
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
                max_tokens=max_tokens,
                temperature=0.2,
            )
            message = completion.choices[0].message.content if completion.choices else ""
            return message or "Reason unavailable"
        except Exception:
            return "Reason unavailable"
    
    def cash_follow_up(self, prompt: str, payload: Dict[str, Any]) -> str:
        """
        Call OpenAI to generate a smart cash analysis follow-up.
        Returns a strict JSON response or a graceful fallback.
        """
        prompt_to_use = prompt or cash_follow_up_prompt

        try:
            completion = self.client.chat.completions.create(
                model="gpt-4o-mini",
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": prompt_to_use
                    },
                    {
                        "role": "user",
                        "content": json.dumps(payload)
                    }
                ],
                temperature=0.2,         # Low temperature for deterministic advisor output
            )

            message = (
                completion.choices[0].message.content
                if completion.choices and completion.choices[0].message
                else ""
            )

            # Ensure something predictable is returned
            return message.strip() if message else json.dumps({
                "responseSummary": "Cash analysis could not be generated due to insufficient response.",
                "recommendations": [
                    "Review cash data for completeness.",
                    "Retry analysis after data validation.",
                    "Escalate for manual review if issue persists."
                ],
                "nextFollowUpQuestion": "Would you like to review another account?"
            })

        except Exception:
            return json.dumps({
                "responseSummary": "Cash analysis unavailable due to a processing error.",
                "recommendations": [
                "Verify input payload structure.",
                "Retry the request.",
                "Perform manual cash review if needed."
            ],
            "nextFollowUpQuestion": "Would you like to retry the cash analysis?"
        })

    def position_summarise(self, prompt: str, payload: Dict[str, Any], max_tokens: int = 600) -> str:
        """
        Call OpenAI to summarise position drift reason. Falls back gracefully on failure.
        """
        prompt_to_use = prompt or position_summrise
        try:
            completion = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": prompt_to_use},
                    {"role": "user", "content": f"Position drift data: {json.dumps(payload)}"},
                ],
                max_tokens=max_tokens,
                temperature=0.2,
            )
            message = completion.choices[0].message.content if completion.choices else ""
            return message or "Reason unavailable"
        except Exception:
            return "Reason unavailable"
