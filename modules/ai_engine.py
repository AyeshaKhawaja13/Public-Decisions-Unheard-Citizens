import os

from groq import Groq


class GroqEngine:
    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        placeholder_keys = {"", "your_groq_api_key_here", "changeme", "replace_me"}
        self.model = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
        normalized_key = api_key.strip() if api_key else ""
        self.client = (
            Groq(api_key=normalized_key)
            if normalized_key and normalized_key.lower() not in placeholder_keys
            else None
        )

    def is_configured(self) -> bool:
        return self.client is not None

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_configured():
            raise RuntimeError(
                "GROQ_API_KEY is not configured. Add it to the .env file."
            )
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=1800,
            )
            text = response.choices[0].message.content
            if not text or not text.strip():
                raise RuntimeError("The AI service returned an empty response.")
            return text.strip()
        except Exception as exc:
            raise RuntimeError(f"AI request failed: {exc}") from exc
