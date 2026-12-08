-- Archivo generado por scripts/generate_db_seed.py.
-- Fuente: data/raw/DataCoSupplyChainDataset.csv (gitignored; no viaja en la imagen Docker).
-- Solo contrato de /predict, Order Id/Item Id y etiqueta histórica Late_delivery_risk.
-- Sin nombres, correos, identificadores de cliente ni direcciones.
-- Se ejecuta solo si el volumen pgdata está vacío; para recargar: docker compose down -v.
BEGIN;

INSERT INTO regions (order_region, latitude, longitude) VALUES ('Caribbean', 18.2208, -66.5901) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('Central America', 14.6349, -90.5069) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('East of USA', 39.0, -77.0) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('Northern Europe', 55.0, 15.0) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('South America', -14.235, -51.9253) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('South Asia', 20.5937, 78.9629) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('Southeast Asia', 8.7812, 115.6103) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('Southern Europe', 40.0, 15.0) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('West Asia', 29.0, 45.0) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('West of USA', 37.7749, -122.4194) ON CONFLICT (order_region) DO NOTHING;
INSERT INTO regions (order_region, latitude, longitude) VALUES ('Western Europe', 48.8566, 2.3522) ON CONFLICT (order_region) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('2129', '2015-02-01 01:31:00', 'Standard Class', 'Home Office', 'LATAM', 'Central America', TRUE, 0.477581, 'Medio', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (5329, '2129', 29, 39.99, 1, 8.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (5330, '2129', 48, 199.99, 1, 40.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (5331, '2129', 29, 39.99, 4, 23.99) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (5332, '2129', 46, 49.98, 1, 5.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (5333, '2129', 9, 99.99, 2, 11.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('4481', '2015-03-07 09:32:00', 'Standard Class', 'Corporate', 'LATAM', 'South America', FALSE, 0.381585, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (11214, '4481', 48, 199.99, 1, 4.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (11215, '4481', 40, 24.99, 3, 1.50) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (11216, '4481', 13, 31.99, 4, 11.52) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (11217, '4481', 43, 299.98, 1, 51.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('7990', '2015-04-27 14:54:00', 'Standard Class', 'Home Office', 'LATAM', 'Caribbean', TRUE, 0.457383, 'Medio', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (19974, '7990', 18, 129.99, 1, 0.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (19975, '7990', 36, 17.99, 1, 4.50) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (19976, '7990', 13, 27.99, 2, 2.80) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (19977, '7990', 29, 39.99, 1, 6.80) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (19978, '7990', 13, 31.99, 1, 1.28) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('9089', '2015-05-13 15:55:00', 'Same Day', 'Corporate', 'LATAM', 'Central America', TRUE, 0.935570, 'Alto', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (22660, '9089', 18, 129.99, 1, 23.40) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('15820', '2015-08-19 22:06:00', 'Standard Class', 'Corporate', 'Europe', 'Northern Europe', TRUE, 0.369744, 'Bajo', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (39541, '15820', 24, 50.00, 3, 13.50) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (39542, '15820', 17, 59.99, 3, 0.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (39543, '15820', 17, 59.99, 2, 6.60) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (39544, '15820', 45, 399.98, 1, 100.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('17691', '2015-09-16 05:35:00', 'First Class', 'Corporate', 'Europe', 'Southern Europe', TRUE, 0.959288, 'Alto', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (44199, '17691', 17, 59.99, 4, 43.19) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('19540', '2015-10-13 05:22:00', 'Standard Class', 'Consumer', 'Europe', 'Southern Europe', FALSE, 0.368456, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (48842, '19540', 24, 50.00, 3, 24.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (48843, '19540', 33, 65.00, 3, 1.95) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (48844, '19540', 17, 59.99, 4, 59.99) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (48845, '19540', 29, 39.99, 2, 1.60) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('23586', '2015-12-11 06:52:00', 'Standard Class', 'Corporate', 'Pacific Asia', 'Southeast Asia', FALSE, 0.368490, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (59003, '23586', 17, 59.99, 1, 1.80) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (59004, '23586', 43, 299.98, 1, 21.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (59005, '23586', 24, 50.00, 5, 22.50) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('25638', '2016-01-10 05:46:00', 'Same Day', 'Corporate', 'Pacific Asia', 'Southeast Asia', FALSE, 0.033587, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (64219, '25638', 18, 129.99, 1, 0.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('27811', '2016-02-10 23:04:00', 'Second Class', 'Corporate', 'Pacific Asia', 'Southeast Asia', FALSE, 0.780124, 'Alto', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (69622, '27811', 46, 49.98, 3, 4.50) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (69623, '27811', 43, 299.98, 1, 60.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('31801', '2016-04-09 04:57:00', 'Standard Class', 'Consumer', 'USCA', 'West of USA', FALSE, 0.381967, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (79463, '31801', 35, 39.99, 2, 10.40) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (79464, '31801', 17, 59.99, 3, 5.40) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (79465, '31801', 24, 50.00, 4, 40.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (79466, '31801', 26, 39.99, 3, 18.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (79467, '31801', 43, 299.98, 1, 36.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('35963', '2016-06-08 23:05:00', 'Standard Class', 'Consumer', 'USCA', 'West of USA', FALSE, 0.377549, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (89814, '35963', 29, 30.00, 4, 19.20) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (89815, '35963', 17, 59.99, 4, 16.80) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (89816, '35963', 44, 29.99, 4, 3.60) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('38981', '2016-07-23 00:25:00', 'Standard Class', 'Consumer', 'USCA', 'East of USA', FALSE, 0.370564, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (97321, '38981', 45, 399.98, 1, 52.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (97322, '38981', 24, 50.00, 4, 6.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (97323, '38981', 29, 39.99, 1, 2.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('43553', '2016-09-27 18:12:00', 'Standard Class', 'Consumer', 'Pacific Asia', 'West Asia', FALSE, 0.377755, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (108767, '43553', 24, 50.00, 3, 18.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (108768, '43553', 45, 399.98, 1, 28.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('51994', '2017-01-28 23:27:00', 'Second Class', 'Consumer', 'LATAM', 'Central America', TRUE, 0.816849, 'Alto', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (129910, '51994', 29, 39.99, 1, 6.40) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (129911, '51994', 24, 50.00, 4, 32.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (129912, '51994', 18, 129.99, 1, 16.90) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (129913, '51994', 17, 59.99, 2, 1.20) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('52197', '2017-01-31 22:35:00', 'First Class', 'Consumer', 'LATAM', 'Central America', TRUE, 0.958984, 'Alto', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (130401, '52197', 46, 49.98, 1, 7.50) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (130402, '52197', 24, 50.00, 4, 4.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('52515', '2017-02-05 13:59:00', 'Standard Class', 'Consumer', 'LATAM', 'Central America', TRUE, 0.371943, 'Bajo', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (131257, '52515', 9, 99.99, 1, 1.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (131258, '52515', 32, 19.99, 4, 19.99) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (131259, '52515', 37, 31.99, 4, 6.40) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (131260, '52515', 43, 299.98, 1, 21.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('61807', '2017-06-21 05:23:00', 'First Class', 'Corporate', 'Europe', 'Western Europe', TRUE, 0.956590, 'Alto', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (154498, '61807', 18, 129.99, 1, 20.80) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (154499, '61807', 17, 59.99, 1, 9.60) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (154500, '61807', 24, 50.00, 1, 7.50) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('62859', '2017-07-06 13:57:00', 'Standard Class', 'Consumer', 'Europe', 'Southern Europe', TRUE, 0.365399, 'Bajo', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (157173, '62859', 17, 59.99, 4, 43.19) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (157174, '62859', 24, 50.00, 2, 10.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (157175, '62859', 17, 59.99, 4, 40.79) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (157176, '62859', 24, 50.00, 2, 9.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('63909', '2017-07-21 21:49:00', 'Standard Class', 'Consumer', 'Europe', 'Southern Europe', TRUE, 0.392442, 'Bajo', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (159757, '63909', 17, 59.99, 3, 21.60) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (159758, '63909', 29, 39.99, 1, 3.60) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (159759, '63909', 46, 49.98, 4, 10.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('65656', '2017-08-16 09:52:00', 'Standard Class', 'Corporate', 'Europe', 'Western Europe', FALSE, 0.429068, 'Medio', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (164078, '65656', 48, 199.99, 1, 50.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (164079, '65656', 43, 299.98, 1, 75.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (164080, '65656', 48, 199.99, 1, 40.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('68227', '2017-09-22 22:36:00', 'Standard Class', 'Home Office', 'Europe', 'Northern Europe', FALSE, 0.434149, 'Medio', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (170571, '68227', 10, 399.99, 1, 8.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (170572, '68227', 9, 99.99, 3, 50.99) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (170573, '68227', 46, 49.98, 2, 7.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (170574, '68227', 35, 299.99, 1, 3.00) ON CONFLICT (item_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (170575, '68227', 48, 199.99, 1, 24.00) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('68954', '2017-10-03 13:18:00', 'Standard Class', 'Home Office', 'Europe', 'Northern Europe', TRUE, 0.362918, 'Bajo', 'Retrasado') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (172269, '68954', 59, 31.08, 1, 7.77) ON CONFLICT (item_id) DO NOTHING;

INSERT INTO shipments (shipment_id, order_date, shipping_mode, customer_segment, market, order_region, late_delivery_risk, delay_probability, risk_level, status) VALUES ('74958', '2017-12-30 04:46:00', 'Standard Class', 'Consumer', 'Pacific Asia', 'South Asia', FALSE, 0.393735, 'Bajo', 'A tiempo') ON CONFLICT (shipment_id) DO NOTHING;
INSERT INTO order_items (item_id, shipment_id, product_category_id, product_price, order_item_quantity, order_item_discount) VALUES (178273, '74958', 66, 461.48, 1, 25.38) ON CONFLICT (item_id) DO NOTHING;

-- Rango presente en la semilla: 2015-02-01 01:31:00 .. 2017-12-30 04:46:00.
COMMIT;
