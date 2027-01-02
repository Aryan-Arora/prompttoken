# Log integrations: Loki, Datadog, OpenTelemetry

Pull logs straight from where they live and get the compacted version: every distinct warning and
error kept, repeats collapsed. No copy and paste. All of this runs on your machine with the `toksnip`
package (`pip install toksnip`); credentials stay in your environment and go only to their own service.

## Command line: `toksnip-logs`

```bash
# Grafana Loki (self-hosted or Grafana Cloud)
export LOKI_URL=https://logs-prod-012.grafana.net LOKI_USER=123456 LOKI_PASSWORD=glc_...
toksnip-logs loki --query '{app="api"} |= "error"' --since 1h > incident.txt

# Datadog
export DD_API_KEY=... DD_APP_KEY=... DD_SITE=datadoghq.eu
toksnip-logs datadog --query 'service:api status:(error OR warn)' --since 30m

# Anything else, via stdin
kubectl logs deploy/api --since=1h | toksnip-logs file -
```

The compacted text goes to stdout and a summary to stderr:
`[toksnip] loki: 4,812 lines, 96,140 -> 7,905 tokens (92% saved)`.

Next to it, the command says how many different warnings and errors were in the fetched lines and how
many of them are in the output, counted by comparing the two. It also says when the line limit was
reached, because lines past it were never fetched, and when nothing matched the query.

`--level light|medium|aggressive`, `--limit` (most lines fetched, default 5,000, at most 50,000).
For Loki, multiple streams are merged in time order, and labels that differ between streams (say
`pod=`) are kept in front of each line.

## OpenTelemetry

**Receiver.** `toksnip-logs otel-receive` (which does not answer pages open in a browser from another site) listens on `127.0.0.1:4318` for OTLP/HTTP logs (JSON encoding)
and keeps the newest 20,000 lines. Add it as an extra exporter in the Collector:

```yaml
exporters:
  otlphttp/toksnip:
    endpoint: http://127.0.0.1:4318
    encoding: json
service:
  pipelines:
    logs:
      exporters: [otlphttp/toksnip, your_existing_exporter]
```

Then `curl http://127.0.0.1:4318/compact` (or `?level=light`) gives the compacted logs; `/raw` the
lines as received; `/clear` empties the buffer. Protobuf encoding is refused with 415: set `encoding: json`.

**Files.** The Collector's `file` exporter writes one JSON request per line:
`toksnip-logs otlp-file /var/log/otel/logs.json`.

## In Claude, Cursor or VS Code (MCP)

Set the same variables in the MCP server's environment and two more tools appear:

- `loki_logs_compressed(query, since="1h", limit=5000, level="medium")`
- `datadog_logs_compressed(query, since="1h", limit=5000, level="medium")`

They are listed only when `LOKI_URL` or `DD_API_KEY` + `DD_APP_KEY` are set, so users without them
don't pay for two extra tool descriptions in every conversation. Example config:

```json
{"mcpServers": {"toksnip": {"command": "toksnip-mcp",
  "env": {"LOKI_URL": "https://logs.example.com", "LOKI_TOKEN": "..."}}}}
```

## What was tested

Request and response shapes follow the Loki `query_range` API, Datadog's Logs Search API (v2, with
cursor paging) and OTLP/HTTP JSON. The tests run against fake servers speaking those formats. On
2026-12-25 the Loki command and MCP tool were also run against a real Loki 3.5.0 on one machine,
without a login. Grafana Cloud and Datadog accounts are untested.
