-- schema_template.sql — MatrixSpace PoC 存储压测 schema 模板（Ⅲ级参考）
-- ============================================================================
-- 目标环境：PostgreSQL ≥ 12 / PostGIS ≥ 3（分区表与分区索引语法要求）
-- 用途：tools/poc-storage-bench/storage_bench.py postgis-import 的建表模板。
--
-- 设计要点
-- --------
-- 1. 分区：LIST (district_code) 行政区划分区，8 个命名分区（p1~p8）+ DEFAULT
--    兜底分区；district_code 由导入器对要素 id 做确定性哈希合成赋值（1~8），
--    仅用于验证分区裁剪与数据分布，**非真实行政区划**。
-- 2. 索引：GiST 空间索引 + 属性索引 + 分区键索引（见下方 INDEXES 段；
--    导入器默认在数据装载**后**创建索引以分别度量导入/索引耗时，
--    --no-indexes 可跳过）。
-- 3. 表名统一 ms_ 前缀；模板开头 DROP 重建，**仅限压测库使用**，
--    切勿指向生产/真实数据环境的同名库。
-- 4. 治理：与合成数据（data_src=SYNTHETIC）配套，不代表真实数据结论。
--
-- 列映射：与 ../gen_synthetic_data.py 输出 CSV 对齐（bld_id/seg_id/pt_id/poi_id
-- 为主键列，wkt 列由导入器经 ST_GeomFromText(wkt, 4326) 转 geometry）。
-- ============================================================================

-- === SCHEMA ===

DROP TABLE IF EXISTS ms_buildings CASCADE;
DROP TABLE IF EXISTS ms_pipelines CASCADE;
DROP TABLE IF EXISTS ms_points CASCADE;
DROP TABLE IF EXISTS ms_poi CASCADE;

-- 建筑（多边形）：LIST 分区父表 + 8 命名分区 + DEFAULT
CREATE TABLE ms_buildings (
    bld_id       text NOT NULL,
    name         text,
    use_type     text,
    floors       integer,
    height_m     real,
    footprint_m2 real,
    build_year   integer,
    data_src     text,
    district_code integer NOT NULL,
    geom         geometry(Geometry, 4326)
) PARTITION BY LIST (district_code);

CREATE TABLE ms_buildings_p1 PARTITION OF ms_buildings FOR VALUES IN (1);
CREATE TABLE ms_buildings_p2 PARTITION OF ms_buildings FOR VALUES IN (2);
CREATE TABLE ms_buildings_p3 PARTITION OF ms_buildings FOR VALUES IN (3);
CREATE TABLE ms_buildings_p4 PARTITION OF ms_buildings FOR VALUES IN (4);
CREATE TABLE ms_buildings_p5 PARTITION OF ms_buildings FOR VALUES IN (5);
CREATE TABLE ms_buildings_p6 PARTITION OF ms_buildings FOR VALUES IN (6);
CREATE TABLE ms_buildings_p7 PARTITION OF ms_buildings FOR VALUES IN (7);
CREATE TABLE ms_buildings_p8 PARTITION OF ms_buildings FOR VALUES IN (8);
CREATE TABLE ms_buildings_default PARTITION OF ms_buildings DEFAULT;

-- 管线（折线）
CREATE TABLE ms_pipelines (
    seg_id       text NOT NULL,
    pipe_type    text,
    material     text,
    diameter_mm  real,
    depth_m      real,
    build_year   integer,
    status       text,
    length_m     real,
    data_src     text,
    district_code integer NOT NULL,
    geom         geometry(Geometry, 4326)
) PARTITION BY LIST (district_code);

CREATE TABLE ms_pipelines_p1 PARTITION OF ms_pipelines FOR VALUES IN (1);
CREATE TABLE ms_pipelines_p2 PARTITION OF ms_pipelines FOR VALUES IN (2);
CREATE TABLE ms_pipelines_p3 PARTITION OF ms_pipelines FOR VALUES IN (3);
CREATE TABLE ms_pipelines_p4 PARTITION OF ms_pipelines FOR VALUES IN (4);
CREATE TABLE ms_pipelines_p5 PARTITION OF ms_pipelines FOR VALUES IN (5);
CREATE TABLE ms_pipelines_p6 PARTITION OF ms_pipelines FOR VALUES IN (6);
CREATE TABLE ms_pipelines_p7 PARTITION OF ms_pipelines FOR VALUES IN (7);
CREATE TABLE ms_pipelines_p8 PARTITION OF ms_pipelines FOR VALUES IN (8);
CREATE TABLE ms_pipelines_default PARTITION OF ms_pipelines DEFAULT;

-- 管线附属点
CREATE TABLE ms_points (
    pt_id        text NOT NULL,
    point_type   text,
    related_seg  text,
    data_src     text,
    district_code integer NOT NULL,
    geom         geometry(Geometry, 4326)
) PARTITION BY LIST (district_code);

CREATE TABLE ms_points_p1 PARTITION OF ms_points FOR VALUES IN (1);
CREATE TABLE ms_points_p2 PARTITION OF ms_points FOR VALUES IN (2);
CREATE TABLE ms_points_p3 PARTITION OF ms_points FOR VALUES IN (3);
CREATE TABLE ms_points_p4 PARTITION OF ms_points FOR VALUES IN (4);
CREATE TABLE ms_points_p5 PARTITION OF ms_points FOR VALUES IN (5);
CREATE TABLE ms_points_p6 PARTITION OF ms_points FOR VALUES IN (6);
CREATE TABLE ms_points_p7 PARTITION OF ms_points FOR VALUES IN (7);
CREATE TABLE ms_points_p8 PARTITION OF ms_points FOR VALUES IN (8);
CREATE TABLE ms_points_default PARTITION OF ms_points DEFAULT;

-- POI（点）
CREATE TABLE ms_poi (
    poi_id       text NOT NULL,
    name         text,
    category     text,
    data_src     text,
    district_code integer NOT NULL,
    geom         geometry(Geometry, 4326)
) PARTITION BY LIST (district_code);

CREATE TABLE ms_poi_p1 PARTITION OF ms_poi FOR VALUES IN (1);
CREATE TABLE ms_poi_p2 PARTITION OF ms_poi FOR VALUES IN (2);
CREATE TABLE ms_poi_p3 PARTITION OF ms_poi FOR VALUES IN (3);
CREATE TABLE ms_poi_p4 PARTITION OF ms_poi FOR VALUES IN (4);
CREATE TABLE ms_poi_p5 PARTITION OF ms_poi FOR VALUES IN (5);
CREATE TABLE ms_poi_p6 PARTITION OF ms_poi FOR VALUES IN (6);
CREATE TABLE ms_poi_p7 PARTITION OF ms_poi FOR VALUES IN (7);
CREATE TABLE ms_poi_p8 PARTITION OF ms_poi FOR VALUES IN (8);
CREATE TABLE ms_poi_default PARTITION OF ms_poi DEFAULT;

-- === INDEXES ===
-- 以下索引由 storage_bench.py 在数据装载后执行（度量导入/索引分离耗时）；
-- 在分区父表上建索引会自动下发到各分区（PostgreSQL ≥ 11 分区索引）。

-- GiST 空间索引
CREATE INDEX idx_ms_buildings_geom   ON ms_buildings USING GIST (geom);
CREATE INDEX idx_ms_pipelines_geom   ON ms_pipelines USING GIST (geom);
CREATE INDEX idx_ms_points_geom      ON ms_points   USING GIST (geom);
CREATE INDEX idx_ms_poi_geom         ON ms_poi      USING GIST (geom);

-- 属性索引
CREATE INDEX idx_ms_buildings_use    ON ms_buildings (use_type);
CREATE INDEX idx_ms_pipelines_ts     ON ms_pipelines (pipe_type, status);
CREATE INDEX idx_ms_points_type      ON ms_points   (point_type);
CREATE INDEX idx_ms_poi_category     ON ms_poi      (category);

-- 分区键索引（配合 district_code 过滤与分区裁剪观测）
CREATE INDEX idx_ms_buildings_district   ON ms_buildings (district_code);
CREATE INDEX idx_ms_pipelines_district   ON ms_pipelines (district_code);
CREATE INDEX idx_ms_points_district      ON ms_points   (district_code);
CREATE INDEX idx_ms_poi_district         ON ms_poi      (district_code);