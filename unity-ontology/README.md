# Unity Ontology: Teach Your AI Agent What Your Data Means

Unity Ontology is part of the open source version of Unity Catalog. It gives AI agents the meaning behind your tables: what a metric counts, which rule applies, and how things connect.

This folder has the demo from the video: Larkfield Financial Group, a made-up US bank and insurer with about 90 million rows. You can follow every step on your own laptop.

> **This is an early prototype.** It uses the `ontology` branch of Unity Catalog, pinned to the version in the video (commit `b71d00c6`). I tested it on a Mac. The people, companies, weather and high-risk countries are all invented.

## Links

| | |
|---|---|
| Unity Catalog (Apache 2.0) | https://github.com/unitycatalog/unitycatalog |
| Unity Ontology guide | https://github.com/unitycatalog/unitycatalog/blob/ontology/docs/usage/ontology.md |
| My issues | [Mac demo script](https://github.com/unitycatalog/unitycatalog/issues/2648), [missing database files](https://github.com/unitycatalog/unitycatalog/issues/2649), [metric formulas in the MCP](https://github.com/unitycatalog/unitycatalog/issues/2650) |
| My pull requests | [Mac demo script](https://github.com/unitycatalog/unitycatalog/pull/2655), [missing database files](https://github.com/unitycatalog/unitycatalog/pull/2693) |

## 1. Install what you need

[Docker](https://docs.docker.com/get-docker/), [uv](https://docs.astral.sh/uv/), git and [Claude Code](https://code.claude.com/docs). Give Docker at least 4 GB of memory, and keep about 10 GB of disk free.

## 2. Start the demo

```bash
git clone https://github.com/syedair/youtube-content.git
cd youtube-content/unity-ontology/demo
./start.sh
```

The first run builds Unity Catalog from GitHub and makes the data, so it takes a while. After that, it takes about a minute. It ends with `Ready at http://localhost:5173`.

`./start.sh` always starts from nothing. To keep what you changed, use `./stop.sh` and `./resume.sh`.

## 3. Sign in to the web app

```bash
./token.sh investigator
```

This copies a sign-in token. Paste it at http://localhost:5173/login. The ontology is in the sidebar, under **Knowledge**.

| Login | What they can read |
|---|---|
| `admin` | Everything, and can load documents |
| `investigator` | All 18 tables |
| `cfo` | 15 tables, no fraud cases |
| `claims` | 7 tables, insurance only |

To see two people side by side, use a private window for the second one. Logging out ends that person's token everywhere.

## 4. Ask without the ontology

Claude can see the tables and run SQL, but it has no definitions.

```bash
./chat.sh cfo without
```

```text
Card sales look weak this quarter. Find out why, what it is costing us, and what we should do.
```

Press Ctrl+C twice to leave, then try the next one.

```bash
./chat.sh investigator without
```

```text
What share of our loans is nonperforming?
```

```text
What is our fraud block rate so far this year?
```

The first time, Claude Code asks if you trust the folder. It's an empty folder that `chat.sh` makes.

## 5. Load a document

`./start.sh` already loaded the seven documents in `docs/`. This loads one more:

```bash
uv tool install "unitycatalog-knowledge @ git+https://github.com/unitycatalog/unitycatalog.git@b71d00c6#subdirectory=ai/knowledge"
```

```bash
export UC_TOKEN=$(cat .data-docker/admin.token)
```

```bash
uc-knowledge sync markdown_folder \
  --create-source "Follow-up calls" \
  --option root=extra-docs \
  --uri http://localhost:8080
```

Sign in as `admin` and open **Snippets** to see it. The lines between `+++` at the top of the document say which tables it's about.

## 6. Ask with the ontology

Same model, same data, same questions.

```bash
./chat.sh investigator with
./chat.sh cfo with
```

The investigator can follow the money:

```text
Payment scams jumped in August. Find out what happened, follow the money as far as you can, and tell me what we should do.
```

The claims analyst can't see fraud cases:

```bash
./chat.sh claims with
```

```text
How many open insurance claims should we refer for special investigation because of bank fraud, and how much is reserved on them?
```

```text
Are there any open auto claims we should worry about? Look at the adjuster notes as well as the numbers.
```

Claude's wording changes every time, so your answers won't match mine word for word.

## 7. Connect your own agent

The MCP is part of the server. You need its address and a token.

```bash
export UC_TOKEN=$(cat .data-docker/investigator.token)
```

```bash
claude mcp add --transport http ontology \
  http://localhost:8080/api/2.1/unity-catalog/mcp/ontology \
  --header 'Authorization: Bearer ${UC_TOKEN}'
```

Check that it's connected:

```bash
claude mcp get ontology
```

You should see `✔ Connected`. Claude Code reads `UC_TOKEN` each time it starts, so set it first. Tokens last 24 hours. After that, run `./start.sh` again for new ones.

This MCP finds meaning. It doesn't run queries. For that, `chat.sh` adds a small SQL tool on DuckDB ([`demo/sql_server.py`](./demo/sql_server.py)), which checks the same permissions.

## 8. Take the ontology with you

```bash
./export.sh
```

This writes `larkfield.ttl`, a Turtle file that other ontology tools can read.

## My results

Seven metric questions, three times each, with Claude Sonnet 5.5 on 17 December 2026. The answers are in [`demo/answers`](./demo/answers).

| | Matched our definitions |
|---|---|
| Without the ontology | 7 of 21 |
| With the ontology | 21 of 21 |

I wrote both the definitions and the expected answers, so this shows that Claude follows the rules once it has them. It doesn't show that Claude got smarter. To run it yourself, use `./eval.sh 4`. It asks 14 questions.

## Remove everything

```bash
docker compose -p larkfield down --volumes --rmi local
uv tool uninstall unitycatalog-knowledge
claude mcp remove ontology
```

Then delete the folder.

## License

`demo/vendor` and `demo/DevToken.java` are from Unity Catalog, under Apache 2.0. See [`demo/vendor/README.md`](./demo/vendor/README.md).
