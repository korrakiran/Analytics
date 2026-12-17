-- Demonstration data. Production must use a separately managed read-only role.
CREATE ROLE analytics_reader LOGIN PASSWORD 'local-reader';
CREATE TABLE sales (
  tenant_id text NOT NULL,
  region text NOT NULL,
  product text NOT NULL,
  revenue numeric(12,2) NOT NULL,
  orders integer NOT NULL,
  order_date date NOT NULL
);
INSERT INTO sales (tenant_id, region, product, revenue, orders, order_date) VALUES
 ('acme','North','Widget',1200,12,'2025-01-10'),
 ('acme','South','Widget',800,8,'2025-01-11'),
 ('acme','North','Gadget',500,5,'2025-02-12'),
 ('other','North','Widget',99999,999,'2025-01-10');
ALTER TABLE sales ENABLE ROW LEVEL SECURITY;
ALTER TABLE sales FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_read ON sales FOR SELECT TO analytics_reader
  USING (tenant_id = current_setting('app.tenant_id', true));
CREATE VIEW analytics_sales WITH (security_invoker = true) AS SELECT tenant_id, region, product, revenue, orders, order_date FROM sales;
GRANT SELECT ON sales, analytics_sales TO analytics_reader;
