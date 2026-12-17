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


def test_customer_set_up_with_products_in_one_step_and_a_checklist(client, boss, outbox):
    email = f"{uid()}@example.com"
    r = boss.post("/admin/orgs", json={"name": "Ondo Surveyor-General", "plan": "advanced", "owner_name": "Dayo Owner", "owner_email": email,
                                        "subscription_ends": "2027-12-31",
                                        "products": {"land": {"plan": "advanced", "limits": {"seats": 5}}, "gis": {"plan": "standard"}}})
    assert r.status_code == 201, r.text
    org_id = r.json()["id"]
    got = {p["product"]: p for p in boss.get(f"/admin/orgs/{org_id}").json()["products"]}
    assert set(got) >= {"land", "gis"} and got["land"]["plan"] == "advanced" and got["land"]["limits"]["seats"] == 5
    assert got["land"]["subscription_ends"] == "2027-12-31"          # no dates of its own: the customer's
    assert any("Land Registry" in m["body"] for m in outbox if m["to"] == email)
    bad = boss.post("/admin/orgs", json={"name": "X", "owner_name": "Y", "owner_email": f"{uid()}@example.com", "products": {"nope": {"plan": "standard"}}})
    assert bad.status_code == 422


def test_checklist_ticks_itself(client, boss, outbox):
    owner = Actor(client, "List Owner")
    boss.put(f"/admin/orgs/{owner.org_id}/products/land", json={"plan": "standard"})
    done = lambda: {i["key"]: i["done"] for i in owner.get("/org/checklist").json()}
    d = done()
    assert d["people"] is False and d["access-land"] is False and d["branding"] is False and "mfa" in d
    member = add(owner, client, "Check Member")
    owner.put(f"/org/product-access/land/{member.id}", json={"granted": True})
    d = done()
    assert d["people"] is True and d["access-land"] is True
    assert member.get("/org/checklist").status_code == 403
