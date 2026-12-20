"""Plan one commercial service and its clients without touching the fleet."""
import hashlib
import json

FIELDS = {
    "workflow": "Which business task must still work? Include a measurable result.",
    "owner": "Who accepts the result and owns escalation?",
    "rights": "Reference the license decision for use, hosting and client distribution.",
    "server_version": "Pin the server build or OCI digest.",
    "client_version": "Pin the desktop release or supported browser baseline.",
    "schema": "Record the database schema and migration direction.",
    "baseline": "Which working server, schema and client can be restored?",
    "pilot": "Name the isolated test group and maintenance window.",
    "restore": "Where is the tested restore procedure, including data written after cutover?",
}
CHOICES = {
    "server": ("linux", "windows", "replacement"),
    "client": ("browser", "native", "wine", "remote"),
    "delivery": ("vendor", "internal", "open"),
    "order": ("server-first", "client-first", "coordinated"),
}
COMMON = {
    "license": "Confirm entitlement, support, activation, packaging and backup rights.",
    "recovery": "Restore a consistent backup on a disposable system and reconcile records.",
    "identity": "Test permitted and denied roles, TLS and revocation over the VPN.",
    "workload": "Run the business task end to end and compare results with the baseline.",
    "failure": "Test disconnect, retry, duplicate submission and recovery after restart.",
    "rollback": "Rehearse restoring the previous client, server and data together.",
    "pilot": "Record pilot acceptance, performance and an escalation contact.",
}


def checks(plan):
    tasks = COMMON.copy()
    tasks["server"] = {
        "linux": "Validate the Kiwi module, image digest, storage, backup and health in staging.",
        "windows": "Verify vendor support, Windows licenses, VM recovery and private connectivity.",
        "replacement": "Approve independent requirements, import/export parity and maintenance ownership.",
    }[plan["server"]]
    tasks["client"] = {
        "browser": "Check the supported browsers, SSO, uploads, downloads and print workflow.",
        "native": "Verify package signature, deployment, desktop entry and user settings.",
        "wine": "Verify Wine version, prefix recovery, file handoff, printers and vendor support limits.",
        "remote": "Verify remote access licenses, latency, printer and clipboard policy.",
    }[plan["client"]]
    tasks["delivery"] = {
        "vendor": "Validate vendor retrieval under the customer's entitlement without mirroring.",
        "internal": "Document mirroring permission and test denied access from an unenrolled device.",
        "open": "Verify redistribution terms, source obligations and absence of company information.",
    }[plan["delivery"]]
    tasks["transition"] = {
        "server-first": "Test the previous client against the new server before updating clients.",
        "client-first": "Test the new client against the previous server before updating the server.",
        "coordinated": "Block writes, drain sessions, upgrade both sides and validate before reopening.",
    }[plan["order"]]
    return tasks


def main(args):
    path = args.suite_file
    if args.new:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x") as stream:
            json.dump({**dict.fromkeys(FIELDS, ""), **dict.fromkeys(CHOICES, ""),
                       "evidence": {}}, stream, indent=2)
            stream.write("\n")
    plan = json.loads(path.read_text())
    if not isinstance(plan, dict) or not isinstance(plan.get("evidence"), dict):
        raise ValueError("Expected a release plan and an evidence object")
    if plan.keys() - (FIELDS.keys() | CHOICES.keys() | {"evidence"}):
        raise ValueError("Unknown field. Keep credentials and company data outside this file.")
    missing = {k: v for k, v in FIELDS.items()
               if not isinstance(plan.get(k), str) or not plan[k].strip()}
    for key, values in CHOICES.items():
        if plan.get(key) not in values:
            missing[key] = "Choose " + ", ".join(values)
    if missing:
        print(json.dumps({"needs_input": missing}, indent=2))
        return 0 if args.new else 1
    tasks = checks(plan)
    inputs = {k: v for k, v in plan.items() if k != "evidence"}
    revision = hashlib.sha256(json.dumps([inputs, tasks], sort_keys=True).encode()).hexdigest()
    evidence = plan["evidence"]
    if evidence.get("revision") != revision:
        evidence = {}
    pending = {key: text for key, text in tasks.items()
               if not isinstance(evidence.get(key), str) or not evidence[key].strip()}
    print(json.dumps(dict(revision=revision, order=plan["order"], pending=pending,
                          status="hold" if pending else "ready for administrator review"), indent=2))
    return int(bool(pending))
