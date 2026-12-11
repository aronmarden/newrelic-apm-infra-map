#!/usr/bin/env python3
"""Export New Relic APM application -> infrastructure relationships to CSV.

Uses the New Relic entity relationship graph (HOSTS edges) through NerdGraph.
This is the same source the APM "Infrastructure" panel uses. It covers hosts,
VMs, ECS containers, Kubernetes containers and uninstrumented hosts/containers.

Usage:  NEW_RELIC_API_KEY=<user key> python3 apm_infra_map.py > apm_infra.csv

Environment:
  NEW_RELIC_API_KEY       Required. A New Relic User API key.
  NEW_RELIC_REGION        Optional. US (default) or EU.
  NEW_RELIC_ENTITY_QUERY  Optional. An entitySearch query that replaces the default
                          "domain='APM' AND type='APPLICATION' AND reporting='true'".
"""
import csv, json, os, sys, urllib.request

KEY = os.environ.get("NEW_RELIC_API_KEY")
if not KEY:
    sys.exit("Error: NEW_RELIC_API_KEY is not set. Set it to a New Relic User API key.")
REGION = os.environ.get("NEW_RELIC_REGION", "US").strip().upper()
URLS = {"US": "https://api.newrelic.com/graphql", "EU": "https://api.eu.newrelic.com/graphql"}
if REGION not in URLS:
    sys.exit(f"Error: NEW_RELIC_REGION must be US or EU, not {REGION!r}.")
URL = URLS[REGION]
ENTITY_QUERY = os.environ.get("NEW_RELIC_ENTITY_QUERY") or "domain='APM' AND type='APPLICATION' AND reporting='true'"
BATCH = 25  # entities(guids:) max per call


def gql(query, variables=None):
    req = urllib.request.Request(URL, json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 {"Content-Type": "application/json", "API-Key": KEY})
    body = json.load(urllib.request.urlopen(req, timeout=60))
    if body.get("errors"):
        sys.exit(f"NerdGraph error: {body['errors']}")
    return body["data"]["actor"]


def apm_apps():
    q = """query($q:String!,$c:String){actor{entitySearch(query:$q){
             results(cursor:$c){nextCursor entities{guid name accountId account{name}}}}}}"""
    cursor = None
    while True:
        res = gql(q, {"q": ENTITY_QUERY, "c": cursor})["entitySearch"]["results"]
        yield from res["entities"]
        cursor = res["nextCursor"]
        if not cursor:
            return


REL_Q = """query($g:[EntityGuid]!){actor{entities(guids:$g){guid
  relatedEntities(filter:{direction:INBOUND relationshipTypes:{include:[HOSTS]}}){results{
  source{guid entity{name type domain accountId}}}}}}}"""

apps = {a["guid"]: a for a in apm_apps()}
guids = list(apps)
out = csv.writer(sys.stdout)
out.writerow(["app_name", "app_guid", "app_account_id", "app_account_name",
              "infra_type", "infra_domain", "infra_name", "infra_guid", "infra_account_id"])
for i in range(0, len(guids), BATCH):
    for ent in gql(REL_Q, {"g": guids[i:i + BATCH]})["entities"]:
        app = apps[ent["guid"]]
        # ponytail: first page of relatedEntities only (no cursor loop); add one if an app has >100 hosts
        for r in (ent.get("relatedEntities") or {}).get("results", []):
            infra = r["source"]["entity"]
            if not infra:  # ponytail: skip edges to deleted/unknown entities
                continue
            out.writerow([app["name"], app["guid"], app["accountId"], (app.get("account") or {}).get("name"),
                          infra["type"], infra["domain"], infra["name"], r["source"]["guid"], infra.get("accountId")])
