"""Who in an organization may open which product, and the seats each product's licence allows.

Owners and administrators always have access to every product the organization has. Everyone else needs a place,
given by an administrator. A product's `seats` cap (from its plan, or set for the organization) counts the people with
access, administrators included; it only stops further places being given, never an administrator's own access."""
from . import products
from .errors import Problem

ALWAYS = ("owner", "admin")


async def has_access(conn, org_id, user_id, role: str, product: str) -> bool:
    if product == "hub" or role in ALWAYS:
        return True
    cur = await conn.execute("SELECT 1 FROM product_access WHERE org_id = %s AND user_id = %s AND product = %s", (org_id, user_id, product))
    return await cur.fetchone() is not None


async def seats_used(conn, org_id, product: str) -> int:
    cur = await conn.execute(
        "SELECT count(*) AS n FROM org_members om WHERE om.org_id = %(o)s AND (om.role IN ('owner','admin') OR EXISTS ("
        "  SELECT 1 FROM product_access a WHERE a.org_id = om.org_id AND a.user_id = om.user_id AND a.product = %(p)s))",
        {"o": org_id, "p": product})
    return (await cur.fetchone())["n"]


async def overview(conn, org_id) -> list[dict]:
    """Per product the organization has: its licence, seats, and each person's access. For the organization's admins."""
    cur = await conn.execute("SELECT u.id AS user_id, u.name, u.email, om.role FROM org_members om JOIN users u ON u.id = om.user_id "
                             "WHERE om.org_id = %s ORDER BY array_position(ARRAY['owner','admin','member','collector','viewer'], om.role), lower(u.name)", (org_id,))
    people = await cur.fetchall()
    cur = await conn.execute("SELECT user_id, product FROM product_access WHERE org_id = %s", (org_id,))
    given = {(r["user_id"], r["product"]) for r in await cur.fetchall()}
    out = []
    for p in await products.of_org(conn, org_id):
        if p["product"] == "hub":
            continue
        rows = [{**x, "always": x["role"] in ALWAYS, "has": x["role"] in ALWAYS or (x["user_id"], p["product"]) in given} for x in people]
        out.append({"product": p["product"], "name": p["name"], "plan_name": p["plan_name"], "status": p["status"], "status_name": p["status_name"],
                    "subscription_ends": p["subscription_ends"], "features": p["features"], "seats": p["limits"].get("seats"),
                    "used": sum(1 for r in rows if r["has"]), "people": rows})
    return out


async def grant(conn, org_id, user_id, product: str, by) -> None:
    if product not in products.OTHER:
        raise Problem(404, "No such product.", code="not_found")
    cur = await conn.execute("SELECT plan, limits, features FROM org_products WHERE org_id = %s AND product = %s", (org_id, product))
    lic = await cur.fetchone()
    if not lic:
        raise Problem(409, "Your organization does not have this product.", code="no_product")
    cur = await conn.execute("SELECT role FROM org_members WHERE org_id = %s AND user_id = %s", (org_id, user_id))
    m = await cur.fetchone()
    if not m:
        raise Problem(404, "That person is not in your organization.", code="not_found")
    if m["role"] in ALWAYS or await has_access(conn, org_id, user_id, m["role"], product):
        return
    cap = products.limits(product, lic["plan"], lic["limits"]).get("seats")
    used = await seats_used(conn, org_id, product)
    if cap is not None and used + 1 > cap:
        raise Problem(402, f"Your {products.PRODUCTS[product]} licence includes {cap} seats, and all are in use. Take access from someone "
                           "first, or contact GeoEstate to add more.", code="plan_limit", fields={"seats": [f"limit {cap}, using {used}"]})
    await conn.execute("INSERT INTO product_access (org_id, user_id, product, granted_by) VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
                       (org_id, user_id, product, by))


async def revoke(conn, org_id, user_id, product: str) -> None:
    await conn.execute("DELETE FROM product_access WHERE org_id = %s AND user_id = %s AND product = %s", (org_id, user_id, product))
