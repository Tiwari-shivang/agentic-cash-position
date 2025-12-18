from typing import Any, Dict, Optional

import json
import openai

from app.services.prompts import cash_summary_prompt
from app.services.prompts import cash_follow_up_prompt, position_summrise, position_follow_up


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

    def classify_intent(self, message: str) -> str:
        """
        Lightweight classifier to detect REMINDER intent vs CHAT.
        """
        system_prompt = (
            "Classify the user message as REMINDER or CHAT. "
            "REMINDER includes phrases like 'set a reminder', 'remind me', 'reminder'. "
            "Return only REMINDER or CHAT."
        )
        try:
            completion = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message},
                ],
                max_tokens=4,
                temperature=0.0,
            )
            content = completion.choices[0].message.content.strip().upper() if completion.choices else ""
            return "REMINDER" if "REMINDER" in content else "CHAT"
        except Exception:
            return "CHAT"

    def extract_time(self, message: str) -> str:
        """
        Extract a time phrase from the user message; fallback to '1 hour'.
        """
        system_prompt = (
            "Extract the time/duration phrase from this reminder request. "
            "If none is explicit, respond with '1 hour'. "
            "Respond with only the time phrase."
        )
        try:
            completion = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message},
                ],
                max_tokens=12,
                temperature=0.0,
            )
            return completion.choices[0].message.content.strip() if completion.choices else "1 hour"
        except Exception:
            return "1 hour"

    def generate_reminder_title(self, last_question: str) -> str:
        """
        Turn the last question into a short, imperative reminder title.
        """
        system_prompt = (
            "Create a concise, imperative reminder title based on the user's last question. "
            "Single line, no quotes."
        )
        try:
            completion = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": last_question},
                ],
                max_tokens=24,
                temperature=0.0,
            )
            return (completion.choices[0].message.content or "").strip()
        except Exception:
            return last_question.strip() or "Follow up on cash drift recommendations"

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

    def position_follow_up(self, prompt: str, payload: Dict[str, Any]) -> str:
        """
        Call OpenAI to generate a smart position analysis follow-up.
        Returns a strict JSON response or a graceful fallback.
        """
        prompt_to_use = prompt or position_follow_up
        try:
            completion = self.client.chat.completions.create(
                model="gpt-4o-mini",
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": prompt_to_use},
                    {"role": "user", "content": json.dumps(payload)},
                ],
                temperature=0.2,
            )

            message = (
                completion.choices[0].message.content
                if completion.choices and completion.choices[0].message
                else ""
            )

            return message.strip() if message else json.dumps({
                "responseSummary": "Position analysis could not be generated due to insufficient response.",
                "recommendations": [
                    "Review position data for completeness.",
                    "Retry analysis after data validation.",
                    "Escalate for manual review if issue persists."
                ],
                "nextFollowUpQuestion": "Would you like to review another account?"
            })

        except Exception:
            return json.dumps({
                "responseSummary": "Position analysis unavailable due to a processing error.",
                "recommendations": [
                    "Verify input payload structure.",
                    "Retry the request.",
                    "Perform manual position review if needed."
                ],
                "nextFollowUpQuestion": "Would you like to retry the position analysis?"
            })
