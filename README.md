# newrelic-apm-infra-map

Export New Relic APM application to infrastructure relationships to CSV.

The script finds each APM application in your New Relic organisation. It then lists the infrastructure entities that host each application. These entities include hosts, VMs, ECS containers and Kubernetes containers. The output is one CSV row for each application and infrastructure pair. You can load the CSV into a CMDB or an asset tool.

## How it works

1. The script runs an `entitySearch` NerdGraph query for APM applications. The default query is `domain='APM' AND type='APPLICATION' AND reporting='true'`.
2. The script sends the application GUIDs to `actor.entities(guids:)`. Each call contains up to 25 GUIDs.
3. For each application, the script reads `relatedEntities`. The filter uses the relationship type `HOSTS` and the direction `INBOUND`.
4. The script writes one CSV row for each related infrastructure entity to standard output.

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
python3 apm_infra_map.py > apm_infra.csv
```

EU region:

```sh
NEW_RELIC_REGION=EU python3 apm_infra_map.py > apm_infra.csv
```

One account only:

```sh
NEW_RELIC_ENTITY_QUERY="domain='APM' AND type='APPLICATION' AND reporting='true' AND accountId=1234567" \
  python3 apm_infra_map.py > apm_infra.csv
```

One tag only:

```sh
NEW_RELIC_ENTITY_QUERY="domain='APM' AND type='APPLICATION' AND reporting='true' AND tags.team='payments'" \
  python3 apm_infra_map.py > apm_infra.csv
```

### Environment variables

| Variable | Required | Description |
|---|---|---|
| `NEW_RELIC_API_KEY` | Yes | A New Relic User API key. |
| `NEW_RELIC_REGION` | No | `US` (default) uses `https://api.newrelic.com/graphql`. `EU` uses `https://api.eu.newrelic.com/graphql`. |
| `NEW_RELIC_ENTITY_QUERY` | No | An `entitySearch` query. It replaces the default query. Use it to limit the export to one account or tag. |

## Output columns

| Column | Description |
|---|---|
| `app_name` | Name of the APM application. |
| `app_guid` | Entity GUID of the APM application. |
| `app_account_id` | ID of the account that owns the application. |
| `app_account_name` | Name of the account that owns the application. |
| `infra_type` | Entity type of the infrastructure, for example `HOST` or `CONTAINER`. |
| `infra_domain` | Entity domain of the infrastructure. See the table below. |
| `infra_name` | Name of the infrastructure entity. |
| `infra_guid` | Entity GUID of the infrastructure entity. |
| `infra_account_id` | ID of the account that owns the infrastructure entity. |

### infra_domain values

| Value | Meaning |
|---|---|
| `INFRA` | The infrastructure agent monitors the entity. |
| `UNINSTRUMENTED` | Only APM knows the entity. No infrastructure agent runs on it. |

## Known limits

- The script reads the first page of `relatedEntities` for each application only. An application with more than 100 related entities loses the extra rows.
- The script skips relationships to entities that New Relic deleted or cannot resolve.
- The script reads applications that have `reporting='true'` only, unless you change the entity query.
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

1. Make sure that the applications report data now.
2. Check your `NEW_RELIC_ENTITY_QUERY`. A wrong filter can match no application.
3. Look at the APM Infrastructure panel for one application. If the panel shows no hosts, the relationship graph has no data for it.

## Licence

Apache-2.0. See [LICENSE](LICENSE).
