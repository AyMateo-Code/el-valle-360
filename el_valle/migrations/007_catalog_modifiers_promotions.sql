ALTER TABLE products ADD COLUMN description TEXT;
ALTER TABLE products ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1));
ALTER TABLE products ADD COLUMN available_takeaway INTEGER NOT NULL DEFAULT 1 CHECK(available_takeaway IN (0, 1));
ALTER TABLE products ADD COLUMN created_at TEXT;
ALTER TABLE products ADD COLUMN updated_at TEXT;

CREATE TABLE recipe_versions (
    id TEXT PRIMARY KEY,
    product_id TEXT NOT NULL REFERENCES products(id),
    version_number INTEGER NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(product_id, version_number)
);
CREATE TABLE recipe_version_items (
    recipe_version_id TEXT NOT NULL REFERENCES recipe_versions(id),
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    PRIMARY KEY(recipe_version_id, ingredient_id)
);
CREATE INDEX idx_recipe_versions_product ON recipe_versions(product_id, version_number DESC);

CREATE TABLE modifier_groups (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    selection_mode TEXT NOT NULL CHECK(selection_mode IN ('single', 'multiple')),
    required INTEGER NOT NULL DEFAULT 0 CHECK(required IN (0, 1)),
    min_selections INTEGER NOT NULL DEFAULT 0 CHECK(min_selections >= 0),
    max_selections INTEGER,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE modifier_options (
    id TEXT PRIMARY KEY,
    group_id TEXT NOT NULL REFERENCES modifier_groups(id),
    name TEXT NOT NULL,
    option_type TEXT NOT NULL CHECK(option_type IN ('selection', 'addition', 'exclusion', 'instruction')),
    price_adjustment TEXT NOT NULL DEFAULT '0',
    operational_instruction TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1)),
    created_at TEXT NOT NULL,
    UNIQUE(group_id, name)
);
CREATE TABLE modifier_ingredient_adjustments (
    option_id TEXT NOT NULL REFERENCES modifier_options(id),
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    quantity_delta INTEGER NOT NULL CHECK(quantity_delta <> 0),
    PRIMARY KEY(option_id, ingredient_id)
);
CREATE TABLE product_modifier_groups (
    product_id TEXT NOT NULL REFERENCES products(id),
    group_id TEXT NOT NULL REFERENCES modifier_groups(id),
    display_order INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(product_id, group_id)
);

CREATE TABLE promotions (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    sale_price TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft', 'published', 'paused', 'archived')),
    allowed_mode TEXT NOT NULL DEFAULT 'ambas' CHECK(allowed_mode IN ('mesa', 'para_llevar', 'ambas')),
    max_sales INTEGER,
    max_per_order INTEGER,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK(ends_at >= starts_at)
);
CREATE TABLE promotion_items (
    promotion_id TEXT NOT NULL REFERENCES promotions(id),
    product_id TEXT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    PRIMARY KEY(promotion_id, product_id)
);
CREATE TABLE order_promotions (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(id),
    promotion_id TEXT REFERENCES promotions(id),
    promotion_code_snapshot TEXT NOT NULL,
    name_snapshot TEXT NOT NULL,
    normal_price_snapshot TEXT NOT NULL,
    sale_price_snapshot TEXT NOT NULL,
    components_snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX idx_promotions_window ON promotions(status, starts_at, ends_at);
CREATE INDEX idx_order_promotions_order ON order_promotions(order_id);
