"""Select response procedures from the SafeMate JSON database."""
import json
from pathlib import Path

from schemas import CallButton, DamageState, RespondResponse, Step

DB_PATH = Path(__file__).resolve().parent / "data" / "response_procedures.json"
with DB_PATH.open(encoding="utf-8-sig") as database_file:
    _DATABASE = json.load(database_file)

_SELECTION = _DATABASE["selection"]
_PROCEDURES = _DATABASE["procedures"]
_SOURCES = _DATABASE["sources"]
_CONTACTS = _DATABASE["contacts"]
_FIELDS = _DATABASE["input"]["required_fields"]
_DISPLAY = _DATABASE["api_response"]


def respond(state: DamageState) -> RespondResponse:
    """Combine matching procedures and return the existing API response model."""
    answers = {field: getattr(state, field) for field in _FIELDS}
    mapped = {
        field: _SELECTION["answer_for_selection"][answer]
        for field, answer in answers.items()
    }
    rules = [
        _SELECTION["per_field"][field][answer]
        for field, answer in mapped.items()
    ]
    rules.extend(
        rule
        for rule in _SELECTION["additional_rules"]
        if all(mapped[field] == answer for field, answer in rule["when"].items())
    )

    procedure_ids = set(_SELECTION["common"])
    for rule in rules:
        procedure_ids.update(rule["add"])
    for rule in rules:
        procedure_ids.difference_update(rule.get("suppress", []))

    ordered_ids = sorted(
        procedure_ids,
        key=lambda procedure_id: (
            _SELECTION["priority_order"].index(_PROCEDURES[procedure_id]["priority"]),
            _PROCEDURES[procedure_id]["order"],
            procedure_id,
        ),
    )
    steps = []
    contact_ids = set()
    for procedure_id in ordered_ids:
        procedure = _PROCEDURES[procedure_id]
        source = _SOURCES[procedure["source_ids"][0]]
        steps.append(
            Step(
                id=procedure_id,
                when=procedure["priority"],
                title=procedure["title"],
                detail=procedure["instruction"],
                source=source["organization"],
                url=source["original_url"],
            )
        )
        contact_ids.update(procedure["contact_ids"])

    calls = []
    seen_numbers = set()
    for contact_id in _DISPLAY["calls"]["priority_order"]:
        contact = _CONTACTS[contact_id]
        if contact_id in contact_ids and contact["number"] not in seen_numbers:
            calls.append(CallButton(label=contact["label"], number=contact["number"]))
            seen_numbers.add(contact["number"])

    tags = [
        _DATABASE["input"]["fields"][field]["situation_label"]
        + ("?" if answers[field] == "unknown" else "")
        for field in _DISPLAY["situation"]["field_order"]
        if answers[field] != _DISPLAY["situation"]["omit_answer"]
    ]
    return RespondResponse(
        situation=tags or list(_DISPLAY["situation"]["when_all_no"]),
        steps=steps,
        calls=calls,
    )
