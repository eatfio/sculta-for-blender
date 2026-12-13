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
        raise ValueError("Invalid proposal size")
    record = json.loads(response)
    if type(record) is not dict or set(record) != {"template", "parameters"}:
        raise ValueError("Provide only a template and parameters")
    template, updates = record["template"], record["parameters"]
    if not isinstance(template, str) or template not in TEMPLATES or type(updates) is not dict:
        raise ValueError("Invalid template proposal")
    definition = TEMPLATES[template]
    parameters = definition.defaults()
    if set(updates) - set(parameters):
        raise ValueError("Unknown template parameter")
    parameters.update(updates)
    proposal = Proposal(template, parameters)
    proposal.preview()
    return proposal
