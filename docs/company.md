# Running one business system with Kiwi

Treat one business task as the unit of migration. For example, a clerk opens
an order, reserves stock, prints a label and retrieves the order from another
workstation. A successful migration preserves the order number, inventory
balance, permissions and audit history. Test the full transaction before
moving the second department.

Win2Free can package a prepared desktop app and track the rollout locally.
It cannot grant vendor rights, convert arbitrary software, administer a live
Kiwi fleet or push updates to Android. The private source design below is a
proposal. No access to a production network is required to use the planner.

## Start with the least work for one admin

| Situation | First route to test | What the admin maintains |
| --- | --- | --- |
| Supported Linux server and browser UI | Vendor build behind the Kiwi VPN and reverse proxy | One server, supported browsers |
| Supported Linux backend with a Windows-only editor | Vendor service plus native or Wine client | Compatible version pair, user profiles and data |
| Windows service with SQL Server, AD integration, drivers or license dongles | Keep it on a supported licensed Windows host or VM. Test the vendor client or remote desktop from Linux | Windows patching, access licenses, recovery and Linux endpoints |
| Small internal forms and reports with a documented export | Evaluate an existing product, then a purpose-built web app | One codebase, database, backups, access control and maintenance owner |

A Win32 service that runs under Wine once is insufficient evidence for an
unattended database service. Confirm vendor support, authentication, print
queues, hardware, concurrent access, performance and failure recovery. A
browser UI normally removes the need to ship a separate desktop client.

**For a small replacement**, have the business owner specify the inputs,
calculations, permissions, audit events, exports and acceptance examples
independently. Check contracts, data rights, privacy and regulatory duties.
Use authorized exports and documented APIs. Keep proprietary source, assets,
screens and customer data out of prompts and public repositories. Build a
single vertical slice against synthetic records. Reconcile totals, IDs and
exceptions against approved exports. Run read-only comparisons before cutover.
Choose a single system of record, freeze writes for the final import, and plan
how to transfer new writes back if the change fails. Keep the vendor system
available through acceptance. Reconsider a rewrite for payroll, accounting,
clinical systems or undocumented workflows where liability or maintenance
exceeds the benefit. AI-generated code still needs review and an owner.

## Make the release decision locally

From the checkout, create one file per change in a protected company directory.
The example uses work/ which Git ignores. Ignoring a file is not access control.

```sh
umask 077
python3 win2free.py suite work/orders.json --new
# Fill in the requested fields using a text editor, then run
python3 win2free.py suite work/orders.json
```

Record references to approved decisions, never passwords or product keys.
A fictional plan for a legacy system might look like this.

```json
{
  "workflow": "Reserve three units once, print the label and reopen the same order",
  "owner": "Operations lead, escalation to vendor support",
  "rights": "Reference the signed entitlement and remote-use decision here",
  "server": "windows",
  "server_version": "Orders Server 6.4.2 on Windows Server 2022",
  "client": "remote",
  "client_version": "Orders Desktop 6.4.2 on licensed session host",
  "schema": "42 to 43, restore required for downgrade",
  "baseline": "Server and desktop 6.4.1 with schema 42",
  "delivery": "vendor",
  "order": "coordinated",
  "pilot": "Two test users in staging, Friday after close",
  "restore": "Recovery runbook ORD-7, replay approved post-cutover orders",
  "evidence": {}
}
```

Use `vendor` for customer-entitled downloads, `internal` for an authorized
company mirror and `open` only for redistributable releases. Choose the order
from the vendor compatibility matrix. A server-first release must accept the
previous client, and a client-first release must work on the old server. If
neither combination is supported, schedule downtime and upgrade together.

The command returns 1 while inputs or evidence are missing. Run the tests,
put the printed revision under `evidence.revision`, then add a nonempty
evidence reference for each passed item under its printed key. Leave failed
items blank. Changing the server, client, database, deployment plan or check
list invalidates the record. Archive the prior file before changing versions.
Completion means ready for human review. The planner checks for records, not
their truth, and never starts a deployment.

## Which system does what today?

- **Windows services → Kiwi modules** only when there is a supported Linux
  service to run. Use [Kiwi's own app guide](https://github.com/derlocke-ng/kiwi-server/blob/main/docs/own-apps.md)
  to create a source with `kiwi-server sources new company-modules`. Define
  module.yaml and docker-compose.yml.j2, storage, backup, VPN scope, health
  and a pinned image. Use the generated checker with kiwi-modules alongside.
  Plan a consistent database export or snapshot. Copying live database files
  into the nightly backup may yield an unusable restore.
- **Server Manager → Kiwi control node.** Preview the intended machine changes,
  back up, test restoration separately, apply to staging, and promote only
  after the business task passes. Keep updates of coupled images under the
  same release decision. A mutable image tag can defeat a pinned module.
- **Remote administration → [Kiwi Android](https://github.com/derlocke-ng/kiwi-app/blob/main/docs/machines.md).**
  The control node runs management actions. Use the phone for existing machine
  status, previews, backups and supported changes. A web app can be listed in
  the [service directory](https://github.com/derlocke-ng/kiwi-app/blob/main/docs/services.md).
  A green service check alone cannot confirm order processing. Neither the
  Android app nor the network update button currently runs Win2Free's planner.
- **Desktop software distribution → [signed release channels](updates.md).**
  Keep desktop rollout separate from machine updates. Record the oldest
  compatible client and test a laptop that missed the update. For a breaking
  upgrade, block incompatible clients with a clear update message.

## Proposed private module sources

The [current module reference](https://github.com/derlocke-ng/kiwi-server/blob/main/docs/modules.md)
pins a commit in the fleet file. Each renderer fetches it independently. The
control-node guide currently requires a repository readable without login.
Local folder sources are for terminal use. A reachable, approved internal
read-only source can work for non-confidential recipes where policy allows.
Keep private inputs off that path. Never expose a private repository just to
make the current fetch work.

**First change Kiwi Server.** Keep the existing URL, commit and tag. Add
an optional opaque credential reference scoped to a network and source.
Resolve it in the control node's secret store. Allow a repository-scoped
read-only deploy credential or short-lived GitHub App access to a selected
repository. Keep write access and signing keys separate. Do not put credentials
in a URL, fleet export, generated bundle, phone, build log or diagnostic dump.
For a provider app, issue short-lived tokens only to the fetching service.

1. An administrator adds the source once on the control node. Verify the
   provider identity, permitted repository and pinned signing identity.
   Bootstrap the control node without depending on that private source.
2. Fetch the pinned commit, verify the approved signature and source identity,
   and cache an immutable snapshot. Modules can execute with full machine
   privileges. Require review of template, script, image and permission diffs
   even for private repositories.
3. Render centrally and send only the required per-node configuration. For
   existing independent renderers, either delegate rendering to the control
   node or provision separate scoped read access for each renderer. An
   offline recovery controller needs a tested backup of approved snapshots,
   trust anchors and a secure procedure for restoring source access.
4. Nodes pull signed OCI images by digest using separate registry permissions.
   Linux desktops receive only the entitled package channel. No Git credential
   goes to clients. A source change cannot silently grant access to paid apps.
5. The proposed Android view shows current and candidate versions, migration
   risk, last successful restore test, pilot status and the next allowed
   action. The control node enforces authorization, serializes jobs, records
   the actor and outcomes and resumes status after the phone disconnects.
   Add a web view first so existing controllers can use it before a phone update.
6. On revoked access, bad signatures or source outages, stop new promotions
   and keep the last working deployment. Distinguish stale status from healthy.
   Never fall back to an anonymous remote. Test rotation, revocation, expired
   entitlement, a lost phone, recovery of the control node and an offline site.

**One-admin routine.** Review one change summary, run a verified backup and
pilot, approve the tested pair for a maintenance window, then confirm one real
transaction. If validation fails, stop the rollout, preserve logs, freeze
writes and follow the recorded restore procedure. A binary downgrade alone
cannot undo a database migration.
