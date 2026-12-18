"""Read-only SQL over the whole Larkfield lake: Delta, Iceberg and Parquet, queried where the files sit.

DuckDB reads only the columns and row groups a query needs, so nothing is copied in at startup. Unity Catalog decides what each person
can see: a table appears only if their token may read it, and DuckDB is locked to exactly those files.

It also runs metric views, which DuckDB can't do by itself. The formula comes from Unity Catalog, and MEASURE(name) is swapped for it.
"""
import logging
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import duckdb
import yaml
from deltalake import DeltaTable
from pyiceberg.catalog import load_catalog

sys.path.insert(0, str(Path(__file__).resolve().parent / "vendor"))
import sql_server as demo  # noqa: E402
import sql_tool  # noqa: E402
from unitycatalog.knowledge.client import KnowledgeClient  # noqa: E402

URI = os.environ.get("UC_URI", "http://localhost:8080")
sql_tool._QUERY_TIMEOUT_SECONDS = 120
logger = logging.getLogger(__name__)
# Text in quotes or comments is matched first, so a MEASURE( inside it is left alone.
MEASURE = re.compile(r"""'(?:[^']|'')*'|--[^\n]*|/\*.*?\*/|\bmeasure\s*\(\s*(?:\w+\s*\.\s*)?(?:"(?P<quoted>[^"]+)"|(?P<plain>\w+))\s*\)""", re.IGNORECASE | re.DOTALL)


def quoted(full_name):
    return ".".join(map(sql_tool._quote_id, full_name.split(".")))


def local(url):
    return unquote(urlparse(url).path) if url.startswith("file:") else url


def data_files(table, icebergs, token):
    """The current data files of a table, whatever its format."""
    location, fmt = local(table["storage_location"]), table["data_source_format"]
    if fmt == "DELTA":
        return [local(f) for f in DeltaTable(location).file_uris()]
    if fmt == "ICEBERG":
        catalog = table["catalog_name"]
        if catalog not in icebergs:
            icebergs[catalog] = load_catalog("uc", type="rest", uri=f"{URI}/api/2.1/unity-catalog/iceberg", warehouse=catalog, token=token or "not_used")
        tasks = list(icebergs[catalog].load_table((table["schema_name"], table["name"])).scan().plan_files())
        if any(task.delete_files for task in tasks):
            raise ValueError("this tool does not read Iceberg delete files")
        return [local(task.file.file_path) for task in tasks]
    return sorted(str(f) for f in Path(location).glob("*.parquet"))


class LakeEngine(sql_tool.SqlEngine):
    def __init__(self, client, token):
        self._conn = duckdb.connect(":memory:")
        allowed, icebergs, self.tables, self.metrics, metric_views = [], {}, [], {}, []
        for catalog in (c["name"] for c in client.list_catalogs()):
            made = set()
            for schema in (s["name"] for s in client.list_schemas(catalog)):
                for table in client.list_tables(catalog, schema):
                    if table.get("table_type") == "METRIC_VIEW":
                        metric_views.append(table)
                        continue
                    name = sql_tool.table_full_name(table)
                    if not sql_tool._may_read_data(client, name, table.get("table_id")):
                        continue
                    try:
                        files = data_files(table, icebergs, token)
                    except Exception as error:  # one unreadable table must not hide the others
                        logger.warning("Skipping %s: %s", name, error)
                        continue
                    if not made:
                        self._conn.execute(f"ATTACH ':memory:' AS {sql_tool._quote_id(catalog)}")
                    if schema not in made:
                        self._conn.execute(f"CREATE SCHEMA {sql_tool._quote_id(catalog)}.{sql_tool._quote_id(schema)}")
                        made.add(schema)
                    paths = "[" + ", ".join(map(sql_tool._quote_string, files)) + "]"
                    self._conn.execute(f"CREATE VIEW {quoted(name)} AS SELECT * FROM read_parquet({paths})")
                    allowed += files
                    self.tables.append(name)
        self._conn.execute(f"SET allowed_paths = [{', '.join(map(sql_tool._quote_string, allowed))}]")
        for setting in ("temp_directory = ''", "memory_limit = '6GB'", "enable_progress_bar = false", "enable_external_access = false", "lock_configuration = true"):
            self._conn.execute(f"SET {setting}")
        # After the lock, so a formula can't reach any file that the person can't.
        for table in metric_views:
            try:
                self._add_metric_view(sql_tool.table_full_name(table), table)
            except Exception as error:
                logger.warning("Skipping metric view %s: %s", sql_tool.table_full_name(table), error)

    def _add_metric_view(self, name, table):
        """A DuckDB view with the source's rows and the dimensions. The measures are kept for MEASURE()."""
        view = yaml.safe_load(table["view_definition"])
        if view["source"] not in self.tables:
            raise ValueError("this person can't read its source table")
        source = quoted(view["source"])
        columns = {row[0].lower() for row in self._conn.execute(f"DESCRIBE {source}").fetchall()}
        added = [d for d in view["dimensions"] if d["expr"].lower() != d["name"].lower()]
        if clash := columns & {item["name"].lower() for item in added + view["measures"]}:
            raise ValueError(f"names already used in the source table: {clash}")
        sql = f"CREATE VIEW {quoted(name)} AS SELECT *" + "".join(f", ({d['expr']}) AS {sql_tool._quote_id(d['name'])}" for d in added) + f" FROM {source} WHERE ({view.get('filter', 'true')})"
        if len(duckdb.extract_statements(sql)) != 1:
            raise ValueError("a formula must be one expression")
        catalog, schema, _ = name.split(".")
        self._conn.execute(f"CREATE SCHEMA IF NOT EXISTS {sql_tool._quote_id(catalog)}.{sql_tool._quote_id(schema)}")
        self._conn.execute(sql)
        self.metrics[name] = {"dimensions": [d["name"] for d in view["dimensions"]], "measures": {m["name"].lower(): m["expr"] for m in view["measures"]}}

    def query(self, sql, max_rows=200):
        used = [m["measures"] for name, m in self.metrics.items() if name in sql.lower().replace('"', "")]

        def formula(match):
            name = (match["quoted"] or match["plain"] or "").lower()
            found = [measures[name] for measures in used if name in measures]
            if not name:
                return match[0]
            if len(found) != 1:
                raise ValueError(f"MEASURE({name}) must match one metric view in this query. Use the metric view's full name.")
            return f"({found[0]})"

        try:
            return super().query(MEASURE.sub(formula, sql), max_rows)
        except ValueError as error:
            return {"error": str(error)}

    def describe_metrics(self):
        return "; ".join(f"{name} (dimensions: {', '.join(m['dimensions'])}; measures: {', '.join(m['measures'])})" for name, m in self.metrics.items())

    def close(self):
        self._conn.close()


def main():
    token = os.environ.get("UC_TOKEN", "")
    # stdout carries only MCP messages; anything a library prints goes to stderr.
    transport = os.fdopen(os.dup(sys.stdout.fileno()), "w", buffering=1)
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    sys.stdout = sys.stderr
    client = KnowledgeClient(URI, token or None)
    engine = LakeEngine(client, token)
    demo.TOOLS[0]["description"] = ("Run one read-only SELECT (DuckDB dialect) over the tables below. Use full names such as retail_banking.core.customers. Queries can join across catalogs. "
                                    "Results stop at 200 rows, so aggregate in SQL. Tables you can read: " + ", ".join(engine.tables))
    if engine.metrics:
        demo.TOOLS[0]["description"] += (". Metric views hold agreed formulas. Use them when one fits, like SELECT topic, MEASURE(cases) FROM retail_banking.service.support_metrics GROUP BY topic. "
                                         "Metric views you can read: " + engine.describe_metrics())
    try:
        demo.serve(sys.stdin, transport, client, engine)
    finally:
        engine.close()
        transport.close()


if __name__ == "__main__":
    main()
