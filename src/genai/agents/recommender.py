from openai import OpenAI
import os

# Lazily constructed, cached OpenAI client. Building the client at import time
# raises when OPENAI_API_KEY is absent, which breaks application/test imports in
# keyless environments (e.g. CI). Defer construction until an LLM call is made.
_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set; RecommenderAgent requires an OpenAI "
                "API key to run."
            )
        _client = OpenAI(api_key=api_key)
    return _client


class RecommenderAgent:
    async def run(self, analysis: str):
        prompt = f"""
You are a recommendation agent.

Based on this analysis:
{analysis}

Give clear, actionable recommendations.
"""

        response = _get_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
        )

        return response.choices[0].message.content
