# win2free
AI-driven actual freedom generator aka port Windows desktop and server software to run on Linux and be compatible with the Kiwi Network

## Direction for future agents

Help make individual Windows applications usable on Linux. Prefer a native Linux
port when source and licensing permit it; otherwise evaluate an existing
compatibility layer such as Wine, or a supported virtual machine when a native
port or compatibility layer is insufficient. Choose an approach per application
rather than assuming every Windows program can run in a container.

Build tools and repeatable workflows that make porting and integrating software
easier, using the existing Kiwi build and runtime foundations rather than
replacing them. The goal is for Linux clients to use Windows desktop software
seamlessly, including applications that depend on Windows server software
adapted to run on Linux.

Prioritize these environments:

- **Fedora CoreOS:** favor reproducible, non-interactive server deployments with
  Podman and systemd/Quadlet, using kiwi-modules as the basis and integrating
  with kiwi-server logic. Keep application data in persistent volumes and
  configuration outside the container image; account for immutable hosts,
  updates, restarts, and SELinux.
- **Fedora Silverblue and Bluefin:** favor desktop-friendly packaging and
  installation that respect the immutable base system and integrate desktop
  applications with kiwi-updater. Consider AppImage with Gear Lever or Appshelf,
  or a Flatpak repository, where appropriate. Consider GUI, audio, graphics,
  device access, and user data; do not assume a server container provides
  desktop integration.
- **Kiwi Network:** establish the actual topology, services, policies, and
  constraints with the user before designing integrations. Make endpoints and
  network settings configurable, and test the relevant DNS, connectivity,
  authentication, and intermittent-network behavior without assuming a
  particular architecture.

For each application, future agents should:

1. Record the target version, required Windows features, dependencies, license,
   expected workloads, and deployment environment. Ask for missing information
   rather than inventing requirements.
2. Select and explain the least invasive viable approach, including known
   limitations and any required Windows licenses or external components.
3. Produce reproducible build and deployment instructions or automation, with
   persistent data, configuration, automatic updates, and rollback considered.
   Integrate with the relevant Kiwi tools after checking their actual interfaces;
   do not invent integration APIs or duplicate existing functionality.
4. Use least privilege, preserve SELinux protections, avoid embedding secrets,
   and document any necessary host or network access. Plan signed releases and
   verification of provenance, signatures, and integrity for build inputs and
   distributed artifacts; use secure key management and fail closed on failed
   verification.
5. Test installation, startup, representative functionality, persistence,
   restart, automatic updates, rollback, and verification failures on the
   intended platform. Where a desktop application needs a server, test the
   complete client-server workflow under the relevant network conditions.
   Report what was tested and what remains unverified.

This is a direction for future work, not a claim that any particular application
or platform is already supported.
