"""Parse provider-produced template proposals without evaluating generated code."""

import json
from dataclasses import dataclass
from typing import Protocol

from ..modeling.templates import TEMPLATES


class Provider(Protocol):
    def propose(self, instruction: str, current: dict | None = None) -> str:
        """Return a structured JSON proposal for user review."""


@dataclass(frozen=True)
class Proposal:
    template: str
    parameters: dict

    def preview(self):
        return TEMPLATES[self.template].generate(self.parameters)[0]


def validate_proposal(response):
    if not isinstance(response, str) or len(response.encode("utf-8")) > 16_384:
        raise ValueError("方案大小无效")
    record = json.loads(response)
    if type(record) is not dict or set(record) != {"template", "parameters"}:
        raise ValueError("请仅提供模板和参数")
    template, updates = record["template"], record["parameters"]
    if not isinstance(template, str) or template not in TEMPLATES or type(updates) is not dict:
        raise ValueError("模板方案无效")
    definition = TEMPLATES[template]
    parameters = definition.defaults()
    if set(updates) - set(parameters):
        raise ValueError("未知的模板参数")
    parameters.update(updates)
    proposal = Proposal(template, parameters)
    proposal.preview()
    return proposal
