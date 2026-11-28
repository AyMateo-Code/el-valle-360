ALTER TABLE counts ADD COLUMN expected_movement_id INTEGER;
ALTER TABLE counts ADD COLUMN reviewed_at TEXT;
ALTER TABLE counts ADD COLUMN reviewed_by TEXT;

CREATE INDEX idx_inventory_movements_ingredient_id ON inventory_movements(ingredient_id, id);
CREATE INDEX idx_counts_status_counted_at ON counts(status, counted_at DESC);
CREATE INDEX idx_counts_ingredient_id ON counts(ingredient_id, id DESC);
CREATE INDEX idx_authorizations_reference ON authorizations(action_type, reference_id);
