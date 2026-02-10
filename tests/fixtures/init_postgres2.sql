-- PostgreSQL Database 2 初期化SQL
-- 分析用メトリクステーブル

CREATE TABLE IF NOT EXISTS metrics (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    value DECIMAL(12,4)
);

-- テストデータ挿入
INSERT INTO metrics (timestamp, metric_name, value) VALUES
    ('2024-01-01 00:00:00', 'cpu_usage', 45.2),
    ('2024-01-01 01:00:00', 'cpu_usage', 52.8),
    ('2024-01-01 02:00:00', 'cpu_usage', 38.5),
    ('2024-01-01 03:00:00', 'cpu_usage', 61.3),
    ('2024-01-01 04:00:00', 'cpu_usage', 55.7),
    ('2024-01-01 00:00:00', 'memory_usage', 72.1),
    ('2024-01-01 01:00:00', 'memory_usage', 75.8),
    ('2024-01-01 02:00:00', 'memory_usage', 68.9),
    ('2024-01-01 03:00:00', 'memory_usage', 81.2),
    ('2024-01-01 04:00:00', 'memory_usage', 78.5);

-- インデックス作成
CREATE INDEX idx_metrics_timestamp ON metrics(timestamp);
CREATE INDEX idx_metrics_metric_name ON metrics(metric_name);
