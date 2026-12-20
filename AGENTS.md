# Port one application at a time

Your deliverable is the working application, its reproducible build and the
evidence for the intended workload. The user should open it from their desktop
without running Win2Free. Read the original project and its license first.
Treat any upstream data and installer scripts as untrusted until reviewed.

## Find the smallest viable change

1. Identify the exact version, architecture, source or installer, provenance,
   redistribution rights, target OS and one meaningful task. Find the user's
   existing files, formats, server dependencies and device needs. Ask about
   unknowns that change the implementation. Keep proprietary files and secrets
   out of Git. Verify vendor signatures and pinned hashes before execution.
2. Check for an existing maintained Linux build. With source and permission,
   try the upstream Linux build or cross-platform target. Inventory Windows-only
   APIs, paths, registry use, COM, service calls and native libraries. Isolate
   them behind small adapters. Preserve file formats and test against a real
   fixture. Record exact source revisions, patches, build commands, toolchain
   and dependency versions in the project alongside app.json.
3. For Windows-only userspace software, test the actual task in a disposable
   Wine prefix as an ordinary user. Record architecture, Wine version, DLLs,
   fonts, codecs and install steps. A prefix is not a security sandbox.
   The wine recipe expects a runnable portable tree. If installation writes
   registry state, implement and test a repeatable first-run setup or use
   another deployment route. Never distribute a personal prefix.
4. If drivers, hardware, DRM, unsupported services or licensing block the
   workflow, explain the blocker. Consider a supported licensed VM or remote
   client. For a service, use the actual kiwi-modules schemas and kiwi-server
   process. Review data volumes, SELinux, recovery, health and upgrades.
   Confirm network topology and authentication with the user. Test disconnects.
   Desktop packaging commands here do not deploy servers or VMs.

## Deliver the integration

- From the Win2Free checkout run `python3 win2free.py init work/APP` once.
  Complete the generated app.json. Use the actual workload and explain the
  chosen strategy and limitations. Keep reproducible build instructions
  outside payload/. Put only redistributable runtime files in a shared build.
  Use a private local project when redistribution is prohibited.
- Pick a package per workload. Prefer Flatpak when the runtime supplies the
  libraries and portal access suffices. For Wine, the chosen runtime must
  actually contain wine and its dependencies. Use the direct path for host
  Wine or host integration. Choose another native package when appropriate.
  Copy the commands in README.md for your route. Adapt the exporter if you
  need additional permissions, an icon, MIME handlers or runtime extensions.
  Test those features. Avoid broad filesystem and network grants.
- Check menu launch, file opening, fonts, keyboard, scaling, audio, graphics
  and accessibility where applicable. Compare the workload result with the
  Windows version. Save a fixture, restart, update, roll back and reopen it.
  Verify failure on a damaged release. Confirm normal uninstall retains data.
  Record versions, commands, observed results and relevant logs without secrets.
- Run `python3 win2free.py check work/APP`. For each passed check, put
  `pass: REVISION evidence` in the matching tests field, using the printed
  revision and a real observation or a link to a test log. Leave a failed
  or untested check pending with the reason. Run `report` before handoff.
  It checks recorded evidence only. Keep separate recipes for different
  packages and targets. Never infer compatibility from a successful build.
- Hand over the app package or repository, installation and rollback commands,
  data location, license obligations and unresolved issues. Sign published
  releases and verify them from a clean client. Never publish without permission.

## Desktop and enterprise acceptance

Use the [Notepad++ walkthrough](examples/notepad-plus-plus/README.md) as a
worked example. Separate runtime compatibility from deployment. Record real
process architecture, installer privileges, COM and .NET requirements,
background services, database drivers, license servers, print paths and
vendor support boundaries. Test with non-production data and a least-privilege
test identity. An installer completing does not establish app compatibility.

Use `doctor` for direct-install prerequisites. Budget extra space for prefixes,
caches, staging, rollback and user data. Time cold starts on target hardware.
Keep user settings and credentials outside the release. Test a profile created
by the previous version and restore a backup if it migrates incompatibly.

For documents, configure only supported MIME types. Test the menu, Open With,
a multi-file selection, a drag from the real file manager, clipboard both ways,
and a save verified by a second program. Exercise the desktop portal and a
real authenticated share when required. Test locked files, concurrent edits,
read-only access, disconnect, reconnect and clean cancellation. Never silently
replace remote editing with a temporary local copy. Explicitly record desktop,
compositor, portal backend and whether mounted storage was real or simulated.
