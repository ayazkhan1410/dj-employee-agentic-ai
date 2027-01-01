from decouple import config
from langchain_anthropic import ChatAnthropic

# Initialize Anthropic
llm = ChatAnthropic(
    model=config("CLAUDE_MODEL_HAIKU"),
    api_key=config("ANTHROPIC_API_KEY"),
)
