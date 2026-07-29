"""Single point of access to the model. Everything AI goes through complete()."""
import json
import os
from datetime import datetime

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

import db

MODEL = "claude-haiku-4-5"


class LLMClient:
    def __init__(self):
        self._chat = None

    def _model(self):
        if self._chat is None:
            self._chat = ChatAnthropic(model=MODEL, temperature=0.0)
        return self._chat

    def complete(self, task, system, user):
        messages = [SystemMessage(content=system), HumanMessage(content=user)]
        response = self._model().invoke(messages)
        # Keep everything - useful for debugging and you never know when
        # someone will ask what the model said.
        db.execute(
            "INSERT INTO llm_log (ts, task, request, response) VALUES (?, ?, ?, ?)",
            (
                datetime.now().isoformat(),
                task,
                json.dumps({"system": system, "user": user, "model": MODEL}),
                response.content,
            ),
        )
        return response.content


llm = LLMClient()
