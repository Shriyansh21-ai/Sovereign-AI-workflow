from openai import AsyncOpenAI
import os


class OpenAIClient:

    def __init__(self):
        # Defer AsyncOpenAI construction: building it here raises when
        # OPENAI_API_KEY is absent, which breaks application import in keyless
        # environments (e.g. CI). The client is built lazily on first use via
        # the ``client`` property below.
        self._client = None

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise RuntimeError(
                    "OPENAI_API_KEY is not set; OpenAIClient requires an OpenAI "
                    "API key to run."
                )
            self._client = AsyncOpenAI(api_key=api_key)
        return self._client

    async def generate(
        self,
        prompt: str,
        model: str = "gpt-4o-mini"
    ):

        response = await self.client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an AI financial intelligence assistant."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2
        )

        return response.choices[0].message.content
    
    async def stream_generate(
    self,
    prompt: str,
    model: str = "gpt-4o-mini"
):

        stream = await self.client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an AI financial intelligence assistant."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            stream=True
        )

        async for chunk in stream:

            delta = chunk.choices[0].delta.content

            if delta:

                yield delta