from anthropic import Anthropic
from decouple import config

client = Anthropic(
    api_key=config("ANTHROPIC_API_KEY"),
)

anthropic_haiku_model = config("CLAUDE_MODEL_HAIKU")

# Support System Prompt --> Benjamin job description

# SUPPORT TOOLS --> Tool schemas, that ai agent will read

# execute_tool() --> bridge between claude and python functions

# agent loop --> while loop that loops until task is done
