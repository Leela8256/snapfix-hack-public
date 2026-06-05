import os, base64, json
from services.llm import get_client
from models.schemas import StructuredContext

VISION_PROMPT = """
You are a debugging expert reading an error input.
Extract ALL of the following you can find:
1. error_message: the exact error text
2. file_references: list of filenames mentioned (e.g. auth.py, UserList.jsx)
3. line_numbers: any line numbers mentioned
4. repo_hints: any GitHub URLs, repo names, or project names visible
5. error_type: TypeError / SyntaxError / SecurityError / CIFailure / Other
6. description: plain English summary of what appears to be broken

If the input is handwritten text, read it carefully even if imperfect.
Return ONLY valid JSON matching these fields. No markdown.
"""


def parse_image(image_bytes: bytes, mime_type: str = "image/jpeg") -> StructuredContext:
    client = get_client()
    b64 = base64.b64encode(image_bytes).decode()
    response = client.chat.completions.create(
        model=os.getenv("VISION_MODEL", "gpt-4o"),
        messages=[{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}", "detail": "high"}},
                {"type": "text", "text": VISION_PROMPT}
            ]
        }],
        max_tokens=1000
    )
    raw = response.choices[0].message.content or ""
    try:
        data = json.loads(raw)
    except Exception:
        data = {"description": raw, "error_message": raw,
                "file_references": [], "line_numbers": [], "repo_hints": [], "error_type": "Other"}
    return StructuredContext(**{k: v for k, v in data.items() if k in StructuredContext.model_fields})
