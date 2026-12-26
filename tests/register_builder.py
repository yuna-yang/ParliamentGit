"""Answers of the Chamber's data service, built for tests in the layout seen on 26 December 2026. Invented names."""
import json

DISCLAIMER = ("De beschikbare gegevens zijn niet noodzakelijk up-to-date en compleet. De gegevens die in de huidige fase op deze site "
              "gepubliceerd worden, zijn test-gegevens.")
ROOT = "/Wetgevende macht/Kvvcr/Leg {leg}"
ROOT_FR = "/Pouvoir législatif/Kvvcr/Leg {leg}"


def listing(*bodies, total=None) -> bytes:
    """A list of bodies: (id, code, Dutch path, French path)."""
    items = [{"link": {"href": f"http://data.dekamer.be/v0/orgn/{i}", "rel": "self"}, "id": i, "code": code, "fullName_NL": nl, "fullName_FR": fr}
             for i, code, nl, fr in bodies]
    return json.dumps({"start": 0, "total": len(items) if total is None else total, "items": items, "disclaimer": DISCLAIMER}, ensure_ascii=False).encode()


def group_listing(groups: dict, leg=56) -> bytes:
    """{id: label} as the groups of a legislature, under the two parents the service also lists."""
    root, root_fr = ROOT.format(leg=leg), ROOT_FR.format(leg=leg)
    rows = [(9001, f"05.1.{leg}.06", f"{root}/Politieke fracties", f"{root_fr}/Groupes politiques"),
            (9002, f"05.1.{leg}.06.1", f"{root}/Politieke fracties/Erkende", f"{root_fr}/Groupes politiques/Reconnus")]
    rows += [(i, f"05.1.{leg}.06.1.{n:02d}", f"{root}/Politieke fracties/Erkende/{label}", f"{root_fr}/Groupes politiques/Reconnus/{label}")
             for n, (i, label) in enumerate(groups.items(), start=1)]
    return listing(*rows)


def plenary_listing(body_id=9100, leg=56) -> bytes:
    root, root_fr = ROOT.format(leg=leg), ROOT_FR.format(leg=leg)
    return listing((body_id, f"05.1.{leg}.04.01.990", f"{root}/Plenum/PLENUMVERGADERING", f"{root_fr}/Plénière/SEANCE PLENIERE"))


def role(role_id, person_id, short_name, begin, end=None, body_id=9100, function="Lid-Kamer/Plenum lid", status=None, **extra) -> dict:
    """One line of a body. The service prints more about a role than is read; some of it is here to show it is left alone."""
    return {"beginDate": begin, "endDate": end, "functionCode": "M.02",
            "functionSummary": {"code": "M.02", "fullNameNL": f"/Beheer objecten/Functiecodes per mandaat/{function}", "id": 1} if function else None,
            "id": role_id, "languageCode": "N", "mandateCode": "M", "ouSummary": {"id": body_id, "code": "x"},
            "personSummary": {"id": str(person_id), "shortName": short_name}, "status": status or ("passive" if end else "active"), **extra}


def body(body_id, label, roles, path=None, leg=56, **extra) -> bytes:
    path = path or f"{ROOT.format(leg=leg)}/Politieke fracties/Erkende/{label}"
    item = {"id": str(body_id), "code": "05.1.x", "NL": label, "FR": label, "fullNameNL": path, "fullNameFR": path.replace("Wetgevende macht", "Pouvoir législatif"),
            "role": roles, **extra}
    return json.dumps({"disclaimer": DISCLAIMER, "items": [item]}, ensure_ascii=False).encode()


def plenary(roles, body_id=9100, leg=56) -> bytes:
    return body(body_id, "PLENUMVERGADERING", roles, path=f"{ROOT.format(leg=leg)}/Plenum/PLENUMVERGADERING", leg=leg)
