-- Esquema de los pedidos. Se ejecuta al crear por primera vez el volumen de
-- PostgreSQL (docker-entrypoint-initdb.d). Las columnas añadidas para pedidos
-- registrados por la API son nullable para no alterar la semilla histórica.

CREATE TABLE IF NOT EXISTS shipments (
    shipment_id VARCHAR(50) PRIMARY KEY,
    order_date TIMESTAMP NOT NULL,
    shipping_mode VARCHAR(50) NOT NULL,
    customer_segment VARCHAR(50) NOT NULL,
    market VARCHAR(50) NOT NULL,
    order_region VARCHAR(100) NOT NULL,
    late_delivery_risk BOOLEAN,
    delay_probability REAL NOT NULL CHECK (delay_probability >= 0 AND delay_probability <= 1),
    delay_risk BOOLEAN,
    prediction_threshold REAL,
    risk_level VARCHAR(10) NOT NULL CHECK (risk_level IN ('Alto', 'Medio', 'Bajo')),
    status VARCHAR(30) NOT NULL,
    source VARCHAR(20) NOT NULL DEFAULT 'seed',
    payload TEXT
);

CREATE TABLE IF NOT EXISTS order_items (
    item_id BIGINT PRIMARY KEY,
    shipment_id VARCHAR(50) NOT NULL REFERENCES shipments(shipment_id) ON DELETE CASCADE,
    product_category_id INTEGER NOT NULL,
    product_price NUMERIC(12, 2) NOT NULL,
    order_item_quantity INTEGER NOT NULL,
    order_item_discount NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS regions (
    order_region VARCHAR(100) PRIMARY KEY,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_shipments_order_date ON shipments(order_date);
CREATE INDEX IF NOT EXISTS idx_shipments_risk_level ON shipments(risk_level);
CREATE INDEX IF NOT EXISTS idx_shipments_order_region ON shipments(order_region);
CREATE INDEX IF NOT EXISTS idx_shipments_source ON shipments(source);
CREATE INDEX IF NOT EXISTS idx_order_items_shipment_id ON order_items(shipment_id);
