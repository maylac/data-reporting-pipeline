-- PostgreSQL Database 1 初期化SQL
-- センサーデータテーブル

CREATE TABLE IF NOT EXISTS sensor_readings (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP NOT NULL,
    sensor_id VARCHAR(50) NOT NULL,
    temperature DECIMAL(5,2),
    humidity DECIMAL(5,2),
    pressure DECIMAL(7,2)
);

-- テストデータ挿入
INSERT INTO sensor_readings (timestamp, sensor_id, temperature, humidity, pressure) VALUES
    ('2024-01-01 00:00:00', 'sensor_001', 23.5, 65.0, 1013.25),
    ('2024-01-01 01:00:00', 'sensor_001', 24.1, 63.5, 1013.50),
    ('2024-01-01 02:00:00', 'sensor_001', 24.8, 62.0, 1013.75),
    ('2024-01-01 03:00:00', 'sensor_001', 25.2, 60.5, 1014.00),
    ('2024-01-01 04:00:00', 'sensor_001', 25.9, 59.0, 1014.25),
    ('2024-01-02 00:00:00', 'sensor_002', 22.8, 68.0, 1012.50),
    ('2024-01-02 01:00:00', 'sensor_002', 23.2, 67.0, 1012.75),
    ('2024-01-02 02:00:00', 'sensor_002', 23.7, 66.0, 1013.00),
    ('2024-01-02 03:00:00', 'sensor_002', 24.0, 65.0, 1013.25),
    ('2024-01-02 04:00:00', 'sensor_002', 24.5, 64.0, 1013.50);

-- インデックス作成
CREATE INDEX idx_sensor_readings_timestamp ON sensor_readings(timestamp);
CREATE INDEX idx_sensor_readings_sensor_id ON sensor_readings(sensor_id);
