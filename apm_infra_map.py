#!/usr/bin/env python3
"""Export New Relic service -> infrastructure relationships to CSV.

Covers APM applications and OpenTelemetry services. Every service gets at least one
row. The status column says whether infrastructure was found.

Uses the New Relic entity relationship graph (HOSTS edges) through NerdGraph.
This is the same source the APM "Infrastructure" panel uses. It covers hosts,
VMs, ECS containers, Kubernetes containers and uninstrumented hosts/containers.

Usage:  NEW_RELIC_API_KEY=<user key> python3 apm_infra_map.py > apm_infra.csv

Environment:
  NEW_RELIC_API_KEY       Required. A New Relic User API key.
  NEW_RELIC_REGION        Optional. US (default) or EU.
  NEW_RELIC_ENTITY_QUERY  Optional. An entitySearch query that replaces the default
                          "(domain='APM' AND type='APPLICATION') OR (domain='EXT' AND type='SERVICE')".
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
ENTITY_QUERY = os.environ.get("NEW_RELIC_ENTITY_QUERY") or \
    "(domain='APM' AND type='APPLICATION') OR (domain='EXT' AND type='SERVICE')"
BATCH = 25  # entities(guids:) max per call
TYPE_NAMES = {("APM", "APPLICATION"): "APM", ("EXT", "SERVICE"): "OTEL"}


def gql(query, variables=None):
    req = urllib.request.Request(URL, json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 {"Content-Type": "application/json", "API-Key": KEY})
    body = json.load(urllib.request.urlopen(req, timeout=60))
    if body.get("errors"):
        sys.exit(f"NerdGraph error: {body['errors']}")
    return body["data"]["actor"]


def services():
    q = """query($q:String!,$c:String){actor{entitySearch(query:$q){
             results(cursor:$c){nextCursor entities{guid name type domain reporting accountId account{name}}}}}}"""
    cursor = None
    while True:
        res = gql(q, {"q": ENTITY_QUERY, "c": cursor})["entitySearch"]["results"]
        yield from res["entities"]
        cursor = res["nextCursor"]
        if not cursor:
            return


REL = """relatedEntities(cursor:$c filter:{direction:INBOUND relationshipTypes:{include:[HOSTS]}}){
  nextCursor results{source{guid entity{name type domain accountId}}}}"""
REL_Q = "query($g:[EntityGuid]!,$c:String){actor{entities(guids:$g){guid " + REL + "}}}"


def related(ent):
    """Yield every HOSTS relationship of one entity. Follow nextCursor past the first page."""
    page = ent.get("relatedEntities") or {}
    while True:
        yield from page.get("results") or []
        if not page.get("nextCursor"):
            return
        page = gql(REL_Q, {"g": [ent["guid"]], "c": page["nextCursor"]})["entities"][0]["relatedEntities"] or {}


svcs = {s["guid"]: s for s in services()}
guids = list(svcs)
out = csv.writer(sys.stdout)
out.writerow(["service_name", "service_guid", "service_type", "service_reporting", "service_account_id",
              "service_account_name", "status", "infra_type", "infra_domain", "infra_name", "infra_guid",
              "infra_account_id"])
for i in range(0, len(guids), BATCH):
    for ent in gql(REL_Q, {"g": guids[i:i + BATCH]})["entities"]:
        s = svcs[ent["guid"]]
        reporting = str(bool(s.get("reporting"))).lower()
        base = [s["name"], s["guid"], TYPE_NAMES.get((s["domain"], s["type"]), f"{s['domain']}/{s['type']}"),
                reporting, s["accountId"], (s.get("account") or {}).get("name")]
        rows = 0
        for r in related(ent):
            infra = r["source"]["entity"]
            if not infra:  # edge to a deleted or unknown entity
                continue
            out.writerow(base + ["infra_found", infra["type"], infra["domain"], infra["name"],
                                 r["source"]["guid"], infra.get("accountId")])
            rows += 1
        if not rows:
            out.writerow(base + ["no_infra_detected" if reporting == "true" else "not_reporting"] + [""] * 5)
