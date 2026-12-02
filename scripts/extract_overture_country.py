"""Extract one country bbox from Overture Places (remote S3) to local parquet.

Usage: .venv/bin/python scripts/extract_overture_country.py CR -85.9 8.0 -82.5 11.3
Schema kept minimal: id, name_primary, categories, lat, lon, country, confidence.
License: Overture CDL - attribution required (see data/README.md).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = "2026-11-18.0"
BASE = "s3://overturemaps-us-west-2/release/%s/theme=places/type=place/*" % RELEASE


def main():
    cc = sys.argv[1]
    xmin, ymin, xmax, ymax = float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
    q = "COPY (SELECT id, names.primary AS name, basic_category AS category, ST_Y(geometry) AS lat, ST_X(geometry) AS lon, addresses[1].country AS country, confidence FROM read_parquet('%s', hive_partitioning=false) WHERE bbox.xmin > %f AND bbox.xmax < %f AND bbox.ymin > %f AND bbox.ymax < %f) TO '%s' (FORMAT parquet)" % (BASE, xmin - 1, xmax + 1, ymin - 1, ymax + 1, str(ROOT / "data" / ("places_%s.parquet" % cc)))
    con.execute(q)
    n = con.execute("SELECT count(*) FROM read_parquet('%s')" % str(ROOT / "data" / ("places_%s.parquet" % cc)))
    print("places_%s rows:" % cc, n.fetchone()[0])


if __name__ == "__main__":
    main()
