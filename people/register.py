"""Reading the answers of the Chamber's data service (data.dekamer.be/opda) about the bodies of a legislature.

The service gives, per body (the plenary assembly, each political group), the persons with a role in it and the
dates of that role. It says in every answer that its data are test data, not necessarily complete or up to date, and
its start page still calls the project a concept: what is read here supports a lookup and is shown with that notice
and the day it was read, never as the only source of a published fact.

Read from a role: the person's number, family name and given name, the role's number, begin and end, status and
function. Nothing else of the answer is read: not the initials of other given names printed in brackets after the
name, not the language code of a role. The address of a person (/actr/<number>),
which gives a form of address, is never asked for.

Pure: bytes in, records out. An answer in another layout raises RegisterError and nothing is stored from it; a line
that names no person (the service holds a placeholder ". , N") is returned apart, with the reason.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date

from .names import letters, split_register

PARSER_VERSION = "register-0.1"
BASE = "https://data.dekamer.be/opda"
PAGE_ROWS = 200  # the most the service gives in one answer


class RegisterError(ValueError):
    """The answer is not in the layout this reader knows; the message says what is missing."""


@dataclass(frozen=True)
class Listed:
    id: int
    code: str
    path_nl: str
    path_fr: str


@dataclass(frozen=True)
class Line:
    role_id: int
    register_id: int
    name_printed: str
    family_name: str
    given_name: str
    begin: date
    end: date | None
    status: str
    function: str


@dataclass(frozen=True)
class Body:
    id: int
    label_nl: str
    label_fr: str
    path_nl: str
    lines: tuple
    not_read: tuple  # (role number, name as printed, reason)
    disclaimer: str


def groups_url(legislature: int) -> str:
    return f"{BASE}/orgn?code=05.1.{legislature}.06*&rows={PAGE_ROWS}"


def plenary_url(legislature: int) -> str:
    return f"{BASE}/orgn?code=05.1.{legislature}.04.01.990*&rows={PAGE_ROWS}"


def body_url(body_id: int) -> str:
    return f"{BASE}/orgn/{int(body_id)}"


def groups_path(legislature: int) -> str:
    return f"/Wetgevende macht/Kvvcr/Leg {legislature}/Politieke fracties"


def plenary_path(legislature: int) -> str:
    return f"/Wetgevende macht/Kvvcr/Leg {legislature}/Plenum/PLENUMVERGADERING"


def _load(raw: bytes, what: str) -> dict:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise RegisterError(f"{what}: the answer is not JSON in UTF-8 ({exc})") from exc
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise RegisterError(f"{what}: the answer has no list 'items'")
    return data


def _field(record, key: str, kind, what: str):
    value = record.get(key) if isinstance(record, dict) else None
    if not isinstance(value, kind) or isinstance(value, bool):
        raise RegisterError(f"{what}: '{key}' is missing or not {kind.__name__ if isinstance(kind, type) else 'of the expected kind'} ({value!r})")
    return value


def _number(value, what: str) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit() and int(value) > 0:
        return int(value)
    raise RegisterError(f"{what}: {value!r} is not a number of the register")


def _day(value, what: str) -> date:
    if not (isinstance(value, str) and len(value) == 8 and value.isascii() and value.isdigit()):
        raise RegisterError(f"{what}: {value!r} is not a date printed as YYYYMMDD")
    try:
        return date(int(value[:4]), int(value[4:6]), int(value[6:]))
    except ValueError as exc:
        raise RegisterError(f"{what}: {value!r} is not a valid date") from exc


def parse_list(raw: bytes, what: str = "list of bodies") -> list[Listed]:
    """The bodies an answer lists. An answer that holds only part of the list is refused: nothing may be left out unseen."""
    data = _load(raw, what)
    total = _field(data, "total", int, what)
    if total != len(data["items"]) or _field(data, "start", int, what) != 0:
        raise RegisterError(f"{what}: the answer holds {len(data['items'])} of {total} bodies; a list in several parts is not read")
    return [Listed(id=_number(item.get("id") if isinstance(item, dict) else None, what), code=_field(item, "code", str, what),
                   path_nl=_field(item, "fullName_NL", str, what), path_fr=_field(item, "fullName_FR", str, what)) for item in data["items"]]


def group_bodies(listed: list[Listed], legislature: int) -> list[Listed]:
    """The political groups among the listed bodies: those under the legislature's groups that no other listed body lies under."""
    root = groups_path(legislature)
    stray = [b.path_nl for b in listed if b.path_nl != root and not b.path_nl.startswith(root + "/")]
    if stray or not listed:
        raise RegisterError(f"the list of political groups of legislature {legislature} holds {'nothing' if not listed else 'a body that is not one: ' + stray[0]}")
    return [b for b in listed if not any(other.path_nl.startswith(b.path_nl + "/") for other in listed) and b.path_nl != root]


def plenary_body(listed: list[Listed], legislature: int) -> Listed:
    found = [b for b in listed if b.path_nl == plenary_path(legislature)]
    if len(found) != 1:
        raise RegisterError(f"the service lists {len(found)} bodies named {plenary_path(legislature)}; exactly one is expected")
    return found[0]


def parse_body(raw: bytes, what: str = "body") -> Body:
    """One body with the lines about its persons."""
    data = _load(raw, what)
    if len(data["items"]) != 1:
        raise RegisterError(f"{what}: the answer holds {len(data['items'])} bodies; one is expected")
    item = data["items"][0]
    body_id = _number(item.get("id") if isinstance(item, dict) else None, what)
    lines, not_read = [], []
    for record in _field(item, "role", list, what):
        role_id = _number(record.get("id") if isinstance(record, dict) else None, f"{what}: a line")
        where = f"{what}: line {role_id}"
        if _number(_field(record, "ouSummary", dict, where).get("id"), where) != body_id:
            raise RegisterError(f"{where} is about another body than the one asked for")
        person = _field(record, "personSummary", dict, where)
        short = " ".join(_field(person, "shortName", str, where).split())
        register_id = _number(person.get("id"), where)
        try:
            family, given = split_register(short)
        except ValueError as exc:
            raise RegisterError(f"{where}: {exc}") from exc
        if not letters(family):
            not_read.append((role_id, short, "the line names no person"))
            continue
        printed = f"{family}, {given}"  # as printed, without the bracket that holds the initials of other given names
        end, status, function = record.get("endDate"), record.get("status"), record.get("functionSummary")
        if status is not None and not isinstance(status, str):
            raise RegisterError(f"{where}: the status {status!r} is not text")
        if function is not None:
            function = _field(function, "fullNameNL", str, where).split("/Functiecodes per mandaat/")[-1].strip("/")
        lines.append(Line(role_id=role_id, register_id=register_id, name_printed=printed, family_name=family, given_name=given,
                          begin=_day(record.get("beginDate"), f"{where}: begin"), end=None if end is None else _day(end, f"{where}: end"),
                          status=status or "", function=function or ""))
    disclaimer = data.get("disclaimer")
    return Body(id=body_id, label_nl=_field(item, "NL", str, what), label_fr=_field(item, "FR", str, what), path_nl=_field(item, "fullNameNL", str, what),
                lines=tuple(lines), not_read=tuple(not_read), disclaimer=disclaimer if isinstance(disclaimer, str) else "")
