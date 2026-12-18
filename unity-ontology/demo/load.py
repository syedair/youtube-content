"""Load Larkfield into Unity Catalog: three table formats, documents, the ontology, users and grants. Needs UC_TOKEN (admin).

Run through start.sh, which starts from an empty catalog.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import pyarrow.dataset as ds
import pyarrow.parquet as pq
from deltalake import DeltaTable, write_deltalake
from pyiceberg.catalog import load_catalog
from pyiceberg.schema import Schema
from pyiceberg.types import BooleanType, DateType, DoubleType, IntegerType, LongType, NestedField, StringType, TimestampType
from unitycatalog.knowledge.client import KnowledgeClient
from unitycatalog.knowledge.errors import KnowledgeApiError

import assets as a
import ontology as o
from tables import TABLES, columns

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ["UC_DEMO_DATA_DIR"])
LAKE = DATA / "lake"
URI = os.environ.get("UC_URI", "http://localhost:8080")
TOKEN = os.environ["UC_TOKEN"]
MODEL_PAGE = f"http://localhost:{os.environ.get('UI_PORT', '5173')}/catalog/financial_crime/fraud/model/card_fraud_score"


class PatientClient(KnowledgeClient):
    """Retries a request that timed out. The server stops at 10 seconds, which a busy laptop can reach."""

    def request(self, *args, **kwargs):
        for attempt in range(6):
            try:
                return super().request(*args, **kwargs)
            except KnowledgeApiError as error:
                if attempt and "ALREADY_EXISTS" in str(error):  # The timed-out request did finish.
                    return {}
                if "RequestTimeoutException" not in str(error) or attempt == 5:
                    raise
                time.sleep(5)


client = PatientClient(URI, TOKEN)
# duckdb type: catalog type name, type text, JSON type, Iceberg type
TYPES = {"BIGINT": ("LONG", "bigint", "long", LongType()), "INTEGER": ("INT", "int", "integer", IntegerType()), "VARCHAR": ("STRING", "string", "string", StringType()),
         "DOUBLE": ("DOUBLE", "double", "double", DoubleType()), "BOOLEAN": ("BOOLEAN", "boolean", "boolean", BooleanType()), "DATE": ("DATE", "date", "date", DateType()),
         "TIMESTAMP": ("TIMESTAMP_NTZ", "timestamp_ntz", "timestamp_ntz", TimestampType())}
COMMENTS = {"group_shared": "Shared by every Larkfield business", "retail_banking": "Larkfield Bank", "insurance": "Larkfield Insurance", "financial_crime": "Financial Crime team. Restricted"}


def call(method, path, body=None, base="/api/2.1/unity-catalog"):
    request = urllib.request.Request(URI + base + path, data=None if body is None else json.dumps(body).encode(), method=method,
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {TOKEN}"})
    try:
        with urllib.request.urlopen(request) as response:
            text = response.read()
            return json.loads(text) if text.startswith((b"{", b"[")) else None
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path}: {error.code} {error.read().decode()[:400]}") from error


def load_tables():
    LAKE.mkdir(parents=True, exist_ok=True)
    # With logins on, storage must sit under a registered location. It must name a credential, which local files never use.
    call("POST", "/credentials", {"name": "local_files_placeholder", "purpose": "STORAGE", "comment": "Not a real role. Local files don't use it",
                                  "aws_iam_role": {"role_arn": "arn:aws:iam::000000000000:role/local-demo-not-used"}})
    call("POST", "/external-locations", {"name": "larkfield_lake", "url": LAKE.as_uri(), "credential_name": "local_files_placeholder", "comment": "Local folder standing in for cloud storage"})
    for catalog, comment in COMMENTS.items():
        (LAKE / catalog).mkdir()
        call("POST", "/catalogs", {"name": catalog, "comment": comment, "storage_root": (LAKE / catalog).as_uri()})
    for full_schema in sorted({name.rsplit(".", 1)[0] for name in TABLES}):
        catalog, schema = full_schema.split(".")
        call("POST", "/schemas", {"name": schema, "catalog_name": catalog})
    iceberg = load_catalog("uc", type="rest", uri=f"{URI}/api/2.1/unity-catalog/iceberg", warehouse="insurance", token=TOKEN)
    for full_name, (fmt, comment, _) in TABLES.items():
        catalog, schema, name = full_name.split(".")
        files = sorted((HERE / "staging" / full_name).glob("*.parquet"))
        cols = columns(full_name)
        rows = sum(pq.read_metadata(f).num_rows for f in files)
        if fmt == "ICEBERG":
            table = iceberg.create_table(f"{schema}.{name}", schema=Schema(*(NestedField(i, c, TYPES[t][3], required=False, doc=d) for i, (c, t, d) in enumerate(cols, 1))), properties={"comment": comment})
            for f in files:
                table.append(pq.read_table(f).cast(table.schema().as_arrow()))
            written = sum(task.file.record_count for task in table.scan().plan_files())
        else:
            # Under external/, so the files never sit inside a catalog's own managed storage.
            target = LAKE / "external" / catalog / schema / name
            if fmt == "DELTA":
                target.mkdir(parents=True)
                for f in files:
                    write_deltalake(str(target), ds.dataset(f).scanner().to_reader(), mode="append")
                written = DeltaTable(str(target)).to_pyarrow_dataset().count_rows()
            else:
                shutil.copytree(files[0].parent, target)
                written = ds.dataset(target).count_rows()
            call("POST", "/tables", {"name": name, "catalog_name": catalog, "schema_name": schema, "table_type": "EXTERNAL", "data_source_format": fmt, "storage_location": target.as_uri(), "comment": comment,
                                     "columns": [{"name": c, "type_name": TYPES[t][0], "type_text": TYPES[t][1], "position": i, "nullable": True, "comment": d,
                                                  "type_json": json.dumps({"name": c, "type": TYPES[t][2], "nullable": True, "metadata": {}})} for i, (c, t, d) in enumerate(cols)]})
        assert written == rows, f"{full_name}: {written} of {rows} rows"
        print(f"{fmt:8} {full_name:42} {written:>12,} rows", flush=True)


def load_documents():
    for schema, files in a.PROCEDURES.items():
        catalog, name = schema.split(".")
        folder = LAKE / "external" / catalog / name / "procedures"
        folder.mkdir(parents=True)
        for file in files:
            shutil.copy(HERE / "docs" / file, folder)
        call("POST", "/volumes", {"name": "procedures", "catalog_name": catalog, "schema_name": name, "volume_type": "EXTERNAL", "storage_location": folder.as_uri(), "comment": "Policies and procedures, as files"})
    print(f"VOLUMES  {len(a.PROCEDURES)} with {sum(map(len, a.PROCEDURES.values()))} documents", flush=True)


def load_metrics():
    for full_name, (comment, source, _, dimensions, measures) in a.METRIC_VIEWS.items():
        catalog, schema, name = full_name.split(".")
        fields = [(n, t, None, "dimension") for n, (_, t) in dimensions.items()] + [(n, t, c, "measure") for n, (_, t, c) in measures.items()]
        call("POST", "/tables", {"name": name, "catalog_name": catalog, "schema_name": schema, "table_type": "METRIC_VIEW", "comment": comment, "view_definition": a.metric_view_yaml(full_name),
                                 "view_dependencies": {"dependencies": [{"table": {"table_full_name": source}}]},
                                 "columns": [{"name": n, "type_name": TYPES[t][0], "type_text": TYPES[t][1], "position": i, "nullable": True, "comment": c,
                                              "type_json": json.dumps({"name": n, "type": TYPES[t][2], "nullable": True, "metadata": {"metric_view.type": kind}})} for i, (n, t, c, kind) in enumerate(fields)]})
    for full_name, (comment, params, returns, body) in a.FUNCTIONS.items():
        catalog, schema, name = full_name.split(".")
        call("POST", "/functions", {"function_info": {
            "name": name, "catalog_name": catalog, "schema_name": schema, "comment": comment, "data_type": TYPES[returns][0], "full_data_type": TYPES[returns][1], "routine_body": "EXTERNAL", "external_language": "python",
            "routine_definition": body, "parameter_style": "S", "is_deterministic": True, "sql_data_access": "NO_SQL", "is_null_call": False, "security_type": "DEFINER", "specific_name": name,
            "input_params": {"parameters": [{"name": n, "type_name": TYPES[t][0], "type_text": TYPES[t][1], "position": i, "comment": c, "type_json": json.dumps({"name": n, "type": TYPES[t][2], "nullable": True, "metadata": {}})}
                                            for i, (n, t, c) in enumerate(params)]}}})
    print(f"METRICS  {len(a.METRIC_VIEWS)} metric views, {len(a.FUNCTIONS)} functions", flush=True)


def load_model():
    place = {"catalog_name": "financial_crime", "schema_name": "fraud"}
    call("POST", "/models", {**place, "name": "card_fraud_score", "comment": "Scores how much an online card payment looks like fraud"})
    files = HERE / "model/files"
    version = call("POST", "/models/versions", {**place, "model_name": "card_fraud_score", "source": files.as_uri(), "comment": "Trained on online payments before October 2026"})
    # The catalog picks the folder. We copy the files there, then mark the version as ready.
    shutil.copytree(files, Path(urllib.request.url2pathname(urllib.parse.urlparse(version["storage_location"]).path)), dirs_exist_ok=True)
    full_name = "financial_crime.fraud.card_fraud_score"
    done = call("PATCH", f"/models/{full_name}/versions/{version['version']}/finalize", {"full_name": full_name, "version": version["version"]})
    print(f"MODEL    {full_name} version {done['version']}: {done['status']}", flush=True)


def load_ontology():
    metastore = {}
    for key, (title, text, schemas) in o.DOMAINS.items():
        client.create_domain(key, tag_key=key, subtitle=title, description=text)
        for schema in schemas:
            client.set_tag("schema", schema, key)

    def page(domain, name, **fields):
        return client.create_page(f"domains/{domain}", name, state="PUBLISHED", request_id=str(uuid.uuid4()), **fields)["name"]

    for domain, name, synonyms, description, body, tables in o.PAGES:
        created = page(domain, name, synonyms=synonyms, description=description, body=body)
        for table in tables:
            client.create_page_asset_link(created, "RELATED_ASSETS", "ASSET_TYPE_UC_TABLE", table)
        if name == "Fraud block rate":  # A page can't link to a model directly, so this is a web link.
            client.create_page_asset_link(created, "RELATED_ASSETS", "ASSET_TYPE_EXTERNAL_URL", MODEL_PAGE)
    ids = {}
    for name, (description, table, parent, props) in o.CLASSES.items():
        ids[name] = page("group", name, page_type="CLASS", description=description)
        client.create_page_asset_link(ids[name], "DATA_MAPPING", "ASSET_TYPE_UC_TABLE", table)
        if parent:
            client.create_page_asset_link(ids[name], "CHILD_OF", "ASSET_TYPE_ACCOUNT_PAGE", ids[parent].split("/")[-1])
        kinds = {c: (t, d) for c, t, d in columns(table)}
        for prop in props:
            page("group", f"{name} {prop.replace('_', ' ')}", page_type="PROPERTY", description=kinds[prop][1], datatype=o.DATATYPES[kinds[prop][0]], applies_to=ids[name],
                 data_mapping={"asset_type": "ASSET_TYPE_UC_TABLE", "asset_id": table}, column=prop)
    for name, origin, destination, cardinality, description in o.RELATIONSHIPS:
        page("group", f"{origin} {name} {destination[0].lower() + destination[1:]}", page_type="RELATIONSHIP", description=description, origin=ids[origin], destination=ids[destination], cardinality=cardinality)
    print(f"ONTOLOGY {len(o.DOMAINS)} domains, {len(o.PAGES)} definitions, {len(o.CLASSES)} classes, {len(o.RELATIONSHIPS)} relationships", flush=True)
    for folder in sorted((HERE / "docs").iterdir()):
        title = f"{o.DOMAINS[folder.name][0]} policies and SOPs"
        out = subprocess.run(["uc-knowledge", "sync", "markdown_folder", "--create-source", title, "--option", f"root={folder}", "--uri", URI],
                             capture_output=True, text=True, env={**os.environ, "UC_TOKEN": TOKEN})
        if out.returncode or "FAILED" in out.stdout:
            raise SystemExit(f"sync {folder.name}: {out.stdout}{out.stderr}")
        print(f"SYNC     {title}: {' '.join(out.stdout.split()[-2:])}", flush=True)


def load_users():
    (DATA / "mcp").mkdir(exist_ok=True)
    for who, (email, access) in o.USERS.items():
        call("POST", "/scim2/Users", {"displayName": who.title(), "emails": [{"value": email, "primary": True}]}, base="/api/1.0/unity-control")
        granted = [t for t in TABLES if any(t == x or t.startswith(x + ".") for x in access)]
        grants = {("catalog", t.split(".")[0], "USE CATALOG") for t in granted} | {("schema", t.rsplit(".", 1)[0], "USE SCHEMA") for t in granted} | {("table", t, "SELECT") for t in granted}
        # Files, metrics, functions and the model go only to people who can use the whole catalog.
        for kind, names, privilege in [("volume", [f"{s}.procedures" for s in a.PROCEDURES], "READ VOLUME"), ("table", a.METRIC_VIEWS, "SELECT"), ("function", a.FUNCTIONS, "EXECUTE"),
                                       ("registered_model", ["financial_crime.fraud.card_fraud_score"], "EXECUTE")]:
            grants |= {(kind, n, privilege) for n in names if n.split(".")[0] in access}
        for kind, name, privilege in sorted(grants):
            call("PATCH", f"/permissions/{kind}/{name}", {"changes": [{"principal": email, "add": [privilege], "remove": []}]})
        token = user_token(email)
        write_private(DATA / f"{who}.token", token)
        ontology = {"type": "http", "url": URI + "/api/2.1/unity-catalog/mcp/ontology", "headers": {"Authorization": f"Bearer {token}"}}
        sql = {"command": str(HERE / "run.sh"), "args": ["sql_server.py"], "env": {"UC_TOKEN": token, "UC_URI": URI}}
        write_private(DATA / "mcp" / f"{who}.json", json.dumps({"mcpServers": {"ontology": ontology, "sql": sql}}, indent=2))
        write_private(DATA / "mcp" / f"{who}-sql-only.json", json.dumps({"mcpServers": {"sql": sql}}, indent=2))
        print(f"USER     {email}: {len(granted)} of {len(TABLES)} tables", flush=True)


def user_token(email):
    # The signing key is in the container, so the token is made there.
    command = ["docker", "compose", "exec", "-T", "server", "sh", "-c", 'java -cp "$(cat server/target/classpath)" DevToken.java "$1"', "sh", email]
    return subprocess.run(command, cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()


def write_private(path, text):
    path.unlink(missing_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
        out.write(text)


if __name__ == "__main__":
    started = time.time()
    steps = {"tables": load_tables, "documents": load_documents, "metrics": load_metrics, "model": load_model, "ontology": load_ontology, "users": load_users}
    for name in sys.argv[1:] or steps:
        steps[name]()
    print(f"loaded in {time.time() - started:.0f}s")
