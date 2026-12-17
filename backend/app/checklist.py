"""The first steps for a new organization's owner, worked out from what exists, so they tick themselves."""
from . import product_access, products


async def of_org(conn, org_id) -> list[dict]:
    cur = await conn.execute("SELECT count(*) AS n FROM org_members WHERE org_id = %s", (org_id,))
    people = (await cur.fetchone())["n"]
    cur = await conn.execute("SELECT brand_color, logo_updated_at FROM organizations WHERE id = %s", (org_id,))
    org = await cur.fetchone()
    cur = await conn.execute("SELECT 1 FROM org_members om JOIN users u ON u.id = om.user_id WHERE om.org_id = %s AND om.role IN ('owner','admin') "
                             "AND u.totp_secret IS NOT NULL LIMIT 1", (org_id,))
    mfa = await cur.fetchone() is not None
    items = [{"key": "people", "title": "Add your people", "done": people > 1, "to": "org-add",
              "hint": "Create accounts or invite your colleagues. You are the only person here so far."}]
    owned = [p for p in await products.of_org(conn, org_id) if p["product"] != "hub"]
    for p in owned:
        cur = await conn.execute("SELECT 1 FROM product_access WHERE org_id = %s AND product = %s LIMIT 1", (org_id, p["product"]))
        items.append({"key": f"access-{p['product']}", "title": f"Give people a place in {p['name']}", "done": await cur.fetchone() is not None,
                      "to": "org-products-h", "hint": "Owners and administrators can already open it. Everyone else needs a place."})
    items.append({"key": "branding", "title": "Make it yours", "done": bool(org and (org["brand_color"] or org["logo_updated_at"])),
                  "to": "org-brand-h", "hint": "Add your logo and colour."})
    items.append({"key": "mfa", "title": "Turn on two-step sign-in for yourself", "done": mfa, "to": "/settings/security",
                  "hint": "Protects the account that controls everything else."})
    return items
