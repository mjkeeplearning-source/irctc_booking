"""Verify Anthropic API key is valid."""

import os
import anthropic


def test_anthropic_api_key():
    """Send a minimal request to confirm the API key works."""
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=8,
        messages=[{"role": "user", "content": "Say hi"}],
    )
    assert response.content[0].text
    print(f"API key valid. Response: {response.content[0].text.strip()}")
