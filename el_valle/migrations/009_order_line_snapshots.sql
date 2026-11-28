-- RC2 order snapshots.  These values are intentionally immutable: catalog
-- edits made after a sale must never rewrite an order, its cost or its kitchen
-- instructions.
ALTER TABLE orders ADD COLUMN request_fingerprint TEXT;

ALTER TABLE order_items ADD COLUMN product_name_snapshot TEXT NOT NULL DEFAULT '';
ALTER TABLE order_items ADD COLUMN line_note TEXT NOT NULL DEFAULT '';
ALTER TABLE order_items ADD COLUMN modifiers_snapshot TEXT NOT NULL DEFAULT '[]';
ALTER TABLE order_items ADD COLUMN recipe_snapshot TEXT NOT NULL DEFAULT '{}';
ALTER TABLE order_items ADD COLUMN promotion_id TEXT;

CREATE INDEX idx_order_items_promotion ON order_items(promotion_id);
