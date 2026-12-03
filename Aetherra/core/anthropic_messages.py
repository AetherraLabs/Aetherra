# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors

"""Shared model defaults and text extraction for Claude Messages."""

# Standard library imports
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Third party imports
    from anthropic.types import Message

CLAUDE_HAIKU_MODEL = "claude-haiku-4-5-20251001"
CLAUDE_SONNET_MODEL = "claude-sonnet-5-5"


def message_text(message: "Message") -> str:
    text = "".join(block.text for block in message.content if block.type == "text")
    if not text.strip():
        raise ValueError("anthropic_response_empty")
    return text
