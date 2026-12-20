# How a release reaches a workstation

Use one update owner per component. For a managed Flatpak, the builder fetches
or builds the approved version, the publisher signs it and the client updates
from a remote. The app should not replace its executable on each launch.
Flatpak's /app is read-only. Running a downloaded updater under the user's
data directory would defeat reproducible rollout and rollback. Use the vendor
updater only when that is the supported route and the vendor owns that update.

## Decide what may move

| Vendor terms | Build input | Distribution |
| --- | --- | --- |
| Open, redistribution allowed | Verified source or release | Public recipe and signed package with notices, corresponding source and other required materials |
| Company permitted to repackage internally | Entitled download in an isolated private build | Private artifact service and restricted signed channel, limited to licensed users or machines |
| End-user download only | Each entitled user or device retrieves from vendor | Ship just permitted integration code and pinned verification metadata. Keep installation local |
| Repackaging or Wine unsupported | Vendor-managed install | Supported host, browser, VM or remote desktop under the applicable license |

Price does not determine rights. Check the actual agreement for hosting,
caching, offline copies, virtualization, support and concurrent seats. If the
vendor requires an interactive download, use an approved local input flow.
Flatpak extra-data can fetch a pinned public asset on install or update when
permitted. It does not solve private login or entitlement. Win2Free's current
exporter packages a prepared tree and has no extra-data implementation.

Keep the upstream Win2Free tools public. Separate company recipes and test
records, licensed inputs, server images, and desktop releases. A private Git
repository does not restrict a publicly served build. Keep proprietary payloads
out of Git history, CI logs, public caches, job artifacts and exported project
archives. A signing key proves origin, not access rights. For a paid app,
enforce access at the artifact service, including metadata and objects.
A VPN-only mirror can suit a whole-site entitlement. For smaller groups use a
supported authenticated distribution service or broker with per-device
authorization and revocation. Test the actual client refresh flow. Never embed
a shared password in a remote URL. Removing access stops future downloads,
not installed copies. Plan deprovisioning with the vendor.

## Candidate to production

1. Check for an upstream release on a build system. For this example run
   `python3 examples/notepad-plus-plus/check_release.py`. Exit 0 means the
   pinned version matches metadata, 10 means review a candidate, and 1 means
   investigate a failure. The check never downloads executables or publishes.
   Run it from an existing scheduled job if desired. No scheduler is installed.
2. Review vendor release notes, security fixes, minimum server/schema version
   and license changes. Check the advertised hash against the signed release.
   Review signer changes independently. Add the new pin to prepare.py and
   select the approved version in app.json. Keep the prior pin for rollback.
   For an internal app use a restricted build runner and approved source.
3. Build once. Record the payload, architecture, toolchain, runtime and image
   digests. Test the exact artifact with a clean profile and an upgraded one.
   Review added permissions and pass the [paired release checks](company.md).
   Never expose production signing credentials to a build running third-party
   code or an untrusted pull request.
4. Sign and publish only the tested content. Pilot on a small group. Keep
   clients on the previous release until the compatibility window permits
   promotion. Distribute trust anchors through a separate trusted channel.
5. On a client use the desktop software manager or a managed `flatpak --user
   update APP_ID` in the user's session. Flatpak remotes do not schedule
   updates by themselves. Check success after restart. Keep prior commits and
   application-consistent data backups. Test a rollback before pruning.

## Rehearse a signed Flatpak release

This is a local rehearsal with **Pocket Note**, which uses the GNOME runtime.
The Notepad++ walkthrough uses host Wine. A Wine Flatpak needs a maintained
Wine build, winepath, runtime libraries and a separately tested sandbox.
A GNOME runtime alone will not run it.

Use Bash, Flatpak, OSTree and an existing test signing identity. Use fresh
directories. Set KEY to the signing fingerprint. The example uses one test
identity for both repos. In production isolate the publisher and verify the
incoming candidate before promotion.

```bash
set -eu
: "${KEY:?Set KEY to the test signing fingerprint}"
python3 win2free.py flatpak examples/pocket-note dist/stage --gpg-sign "$KEY"
ref="app/org.example.PocketNote/$(flatpak --default-arch)/stable"
commit=$(ostree --repo=dist/stage rev-parse "$ref")
echo "$commit"
```

Record that commit and test it from staging. Stop on failure. In the same
shell, after approval, promote from that exact commit to a separate repository.
Run the init command once. The publisher creates a new signed commit with the
approved files. It does not rebuild the app.

```bash
ostree init --repo=dist/stable --mode=archive-z2
flatpak build-commit-from --src-repo=dist/stage --src-ref="$commit" \
  --gpg-sign="$KEY" dist/stable "$ref"
flatpak build-update-repo --gpg-sign="$KEY" dist/stable
gpg --export "$KEY" > dist/publisher.gpg
flatpak --user remote-add --gpg-import=dist/publisher.gpg w2f-test "file://$PWD/dist/stable"
flatpak --user remote-ls --app w2f-test
```

The local test confirmed signed export, promotion and client listing. Before
production verify installation, updates, refusal of untrusted signatures,
expiry and rollback from a fresh machine. Serve an atomic snapshot over HTTPS.
To roll back a fleet, promote the last approved content as a new release after
checking database and profile compatibility. For an individual workstation,
use a retained commit as described in the [README](../README.md).
