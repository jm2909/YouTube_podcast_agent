from __future__ import annotations
import json, re
from abc import ABC, abstractmethod
from core.llm_client import CachedLLM
from core.logging_config import get_logger
from core.models import AgentResult, AgentStatus

class BaseAgent(ABC):
    def __init__(self):
        self.llm    = CachedLLM()
        self.logger = get_logger(self.__class__.__name__)

    def _invoke(self, system: str, user: str) -> str:
        return self.llm.invoke(system, user)

    def _json(self, text: str) -> dict:
        for attempt in (text, re.sub(r"```(?:json)?\n?","",text).replace("```","").strip()):
            try: return json.loads(attempt)
            except json.JSONDecodeError: pass
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try: return json.loads(m.group())
            except: pass
        return {}

    def _ok(self, name:str, msg:str="", score:float=0.0, details:dict=None) -> AgentResult:
        return AgentResult(agent_name=name, status=AgentStatus.COMPLETED,
                           message=msg, score=score, details=details or {})

    def _fail(self, name:str, err:str) -> AgentResult:
        self.logger.error("%s failed: %s", name, err)
        return AgentResult(agent_name=name, status=AgentStatus.FAILED, message=err)

    @abstractmethod
    def run(self, state: dict) -> AgentResult:
        pass
