-- Who in an organization may open which product. Owners and administrators always may; everyone else is given a place
-- by an administrator, and a product's seat cap counts the places in use.
CREATE TABLE IF NOT EXISTS product_access (
  org_id uuid NOT NULL REFERENCES organizations ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  product text NOT NULL CHECK (product IN ('land','check','farm','gis')),
  granted_by uuid REFERENCES users ON DELETE SET NULL,
  granted_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (org_id, user_id, product)
);
CREATE INDEX IF NOT EXISTS product_access_user_idx ON product_access (user_id);

-- Nobody loses access on deploy: everyone already in an organization keeps every product it has today.
INSERT INTO product_access (org_id, user_id, product)
SELECT om.org_id, om.user_id, p.product
FROM org_members om JOIN org_products p ON p.org_id = om.org_id
ON CONFLICT DO NOTHING;
