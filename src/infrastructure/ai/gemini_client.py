from typing import Any


def generate(api_key: str, model: str, text: str, config: Any) -> Any:
    from google import genai  # pylint: disable=import-outside-toplevel

    return genai.Client(api_key=api_key).models.generate_content(model=model, contents=text, config=config)
