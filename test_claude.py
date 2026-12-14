from anthropic import Anthropic
from decouple import config

client = Anthropic(
    api_key=config("ANTHROPIC_API_KEY"),
)

response = client.messages.create(
    model=config("CLAUDE_MODEL_HAIKU"),
    max_tokens=1500,
    messages=[{
        "role": "user",
        "content": "Explain why x == x + 1.0 can be True in Python"
    }],
)
print("".join(b.text for b in response.content if b.type == "text"))
print(response.stop_reason, response.usage)
