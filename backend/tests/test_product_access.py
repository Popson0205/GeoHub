import json

import pytest

from app.config import settings
from conftest import Actor, uid
from test_geoestate_id import CALLBACK, SECRET, apps, code_for  # noqa: F401  (fixtures)
from test_staff_console import boss, outbox, sql  # noqa: F401  (fixtures)


def add(owner, client, name, role="member"):
    email = f"{uid()}@example.com"
    r = owner.post("/org/accounts", json={"name": name, "email": email, "role": role, "delivery": "temporary"})
    assert r.status_code == 201, r.text
    login = client.post("/auth/login", json={"email": email, "password": r.json()["temporary_password"]}).json()
    who = Actor.__new__(Actor)
    who.c, who.email, who.id = client, email, login["user"]["id"]
    who.h = {"Authorization": f"Bearer {login['access_token']}"}
    return who


def sign_in(person, v, apps_):
    return person.post("/id/authorize", json={"client_id": "land", "redirect_uri": CALLBACK, "state": "s",
                                              "code_challenge": apps_.challenge(v)})


def test_admins_assign_products_and_seats_are_counted(client, boss, outbox, apps):
    owner = Actor(client, "Chief Owner")
    boss.put(f"/admin/orgs/{owner.org_id}/products/land", json={"plan": "standard", "limits": {"seats": 2}})
    ana, bayo = add(owner, client, "Ana"), add(owner, client, "Bayo")
    v = apps.new_verifier()

    # a member with no place cannot open the product; the owner always can
    r = sign_in(ana, v, apps)
    assert r.status_code == 403 and r.json()["code"] == "no_product_access"
    assert sign_in(owner, v, apps).status_code == 200

    view = owner.get("/org/product-access").json()
    land = next(p for p in view if p["product"] == "land")
    assert land["seats"] == 2 and land["used"] == 1 and land["plan_name"] == "Land Registry Standard"
    assert {x["name"]: x["has"] for x in land["people"]} == {"Chief Owner": True, "Ana": False, "Bayo": False}

    # only admins manage it
    assert ana.get("/org/product-access").status_code == 403
    assert ana.put(f"/org/product-access/land/{ana.id}", json={"granted": True}).status_code == 403

    # give Ana a place: she is in, and the seat is used
    r = owner.put(f"/org/product-access/land/{ana.id}", json={"granted": True})
    assert r.status_code == 200 and r.json()["used"] == 2
    assert sign_in(ana, v, apps).status_code == 200

    # the cap stops a third place; taking one back frees it
    full = owner.put(f"/org/product-access/land/{bayo.id}", json={"granted": True})
    assert full.status_code == 402 and full.json()["code"] == "plan_limit"
    assert owner.put(f"/org/product-access/land/{ana.id}", json={"granted": False}).json()["used"] == 1
    assert sign_in(ana, v, apps).status_code == 403
    assert owner.put(f"/org/product-access/land/{bayo.id}", json={"granted": True}).status_code == 200

    # not a product they have, and not someone outside the organization
    assert owner.put(f"/org/product-access/farm/{bayo.id}", json={"granted": True}).status_code == 409
    assert owner.put(f"/org/product-access/land/{uid()}", json={"granted": True}).status_code in (404, 422)


def test_existing_members_keep_access_after_deploy(client, boss, outbox, apps):
    owner = Actor(client, "Old Owner")
    member = add(owner, client, "Old Member")
    boss.put(f"/admin/orgs/{owner.org_id}/products/land", json={"plan": "advanced"})
    sql("INSERT INTO product_access (org_id, user_id, product) SELECT org_id, user_id, 'land' FROM org_members WHERE org_id = %s", owner.org_id)
    assert sign_in(member, apps.new_verifier(), apps).status_code == 200
