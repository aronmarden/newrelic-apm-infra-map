# newrelic-apm-infra-map

Export New Relic service to infrastructure relationships to CSV.

The script finds each APM application and each OpenTelemetry service in your New Relic organisation. It then lists the infrastructure entities that host each service. These entities include hosts, VMs, ECS containers and Kubernetes containers or pods. The output is a CSV file. You can load the CSV into a CMDB or an asset tool.

Every service gets at least one row. The script does not drop a service that has no infrastructure. The `status` column shows what the script found.

## How it works

1. The script runs an `entitySearch` NerdGraph query. The default query selects APM applications (`domain='APM' AND type='APPLICATION'`) and OpenTelemetry services (`domain='EXT' AND type='SERVICE'`). The query does not filter on `reporting`.
2. The script sends the service GUIDs to `actor.entities(guids:)`. Each call contains up to 25 GUIDs.
3. For each service, the script reads `relatedEntities`. The filter uses the relationship type `HOSTS` and the direction `INBOUND`. If the result has a `nextCursor`, the script reads the next page until no page remains.
4. The script writes one CSV row for each related infrastructure entity. If a service has no related infrastructure entity, the script writes one row with empty infrastructure columns.

The relationship graph is the same source that the APM Infrastructure panel uses. It covers more infrastructure types than a Kubernetes-only query.

## Requirements

- Python 3.8 or later. The script uses the standard library only.
- A New Relic User API key. See [New Relic API keys](https://docs.newrelic.com/docs/apis/intro-apis/new-relic-api-keys/).
- Read access to the accounts that you want to export.

## Install

1. Clone the repository.
2. Open the repository directory.

```sh
git clone https://github.com/aronmarden/newrelic-apm-infra-map.git
cd newrelic-apm-infra-map
```

No other install step is necessary.

## Usage

Set `NEW_RELIC_API_KEY`, then run the script. The script writes CSV to standard output. Redirect the output to a file.

US region (default):

```sh
export NEW_RELIC_API_KEY="<your user key>"
python3 apm_infra_map.py > service_infra.csv
```

EU region:

```sh
NEW_RELIC_REGION=EU python3 apm_infra_map.py > service_infra.csv
```

One account only:

```sh
NEW_RELIC_ENTITY_QUERY="((domain='APM' AND type='APPLICATION') OR (domain='EXT' AND type='SERVICE')) AND accountId=1234567" \
  python3 apm_infra_map.py > service_infra.csv
```

One tag only:

```sh
NEW_RELIC_ENTITY_QUERY="((domain='APM' AND type='APPLICATION') OR (domain='EXT' AND type='SERVICE')) AND tags.team='payments'" \
  python3 apm_infra_map.py > service_infra.csv
```

### Environment variables

| Variable | Required | Description |
|---|---|---|
| `NEW_RELIC_API_KEY` | Yes | A New Relic User API key. |
| `NEW_RELIC_REGION` | No | `US` (default) uses `https://api.newrelic.com/graphql`. `EU` uses `https://api.eu.newrelic.com/graphql`. |
| `NEW_RELIC_ENTITY_QUERY` | No | An `entitySearch` query. It replaces the default query. Use it to limit the export to one account or tag. Keep the `domain` and `type` terms in your query. |

## Output columns

| Column | Description |
|---|---|
| `service_name` | Name of the service. |
| `service_guid` | Entity GUID of the service. |
| `service_type` | `APM` for an APM application. `OTEL` for an OpenTelemetry service. Other entity types show as `domain/type`. |
| `service_reporting` | `true` if the service reports data now. Otherwise `false`. This is the `reporting` field of the entity. |
| `service_account_id` | ID of the account that owns the service. |
| `service_account_name` | Name of the account that owns the service. |
| `status` | The result for this row. See the table below. |
| `infra_type` | Entity type of the infrastructure, for example `HOST`, `CONTAINER` or `KUBERNETES_POD`. Empty if `status` is not `infra_found`. |
| `infra_domain` | Entity domain of the infrastructure. Empty if `status` is not `infra_found`. |
| `infra_name` | Name of the infrastructure entity. Empty if `status` is not `infra_found`. |
| `infra_guid` | Entity GUID of the infrastructure entity. Empty if `status` is not `infra_found`. |
| `infra_account_id` | ID of the account that owns the infrastructure entity. Empty if `status` is not `infra_found`. |

### status values

| Value | Meaning |
|---|---|
| `infra_found` | The service has a related infrastructure entity. The script writes one row for each entity. |
| `no_infra_detected` | The service reports data. The service has no `HOSTS` relationship. The infrastructure columns are empty. |
| `not_reporting` | The service does not report data now. The service has no `HOSTS` relationship. The infrastructure columns are empty. |

A service that does not report data can still have the status `infra_found`. Use `service_reporting` to see if the service reports data.

### infra_domain values

| Value | Meaning |
|---|---|
| `INFRA` | The infrastructure agent monitors the entity. |
| `UNINSTRUMENTED` | Only APM knows the entity. No infrastructure agent runs on it. |

## Known limits

- The script reads the `HOSTS` relationship only. An OpenTelemetry service gets infrastructure rows only when New Relic links it to a host, container or pod with this relationship.
- The script skips relationships to entities that New Relic deleted or cannot resolve. If a service has only such relationships, it gets one row with a `no_infra_detected` or `not_reporting` status.
- The OpenTelemetry scope is `domain='EXT' AND type='SERVICE'`. This scope matches the OpenTelemetry services in the "APM & Services" list. It can also include other external services. To select only services with the OpenTelemetry tag, add `AND tags.instrumentation.provider='opentelemetry'` to `NEW_RELIC_ENTITY_QUERY`.
- A value in `infra_domain` other than the two above can appear. New Relic can add domains.

## Troubleshooting

### The script prints "NEW_RELIC_API_KEY is not set"

1. Set the variable `NEW_RELIC_API_KEY` in your shell.
2. Run the script again.

### The script prints a NerdGraph error

1. Read the error text.
2. Make sure that the key is a User API key. Other key types do not work.
3. Make sure that the key belongs to a user with access to the accounts.
4. Make sure that `NEW_RELIC_REGION` matches the region of your account.

### The CSV has a header and no rows

1. Check your `NEW_RELIC_ENTITY_QUERY`. A wrong filter can match no service.
2. Make sure that the key can read the accounts that own the services.

## Licence

Apache-2.0. See [LICENSE](LICENSE).
