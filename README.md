# Agents for NeoCloud

Register, browse, edit and remove the non-secret details of a remote WebSocket agent. Registration stores a display name, a WebSocket URL without credentials, query or fragment, and an absolute work-folder reference in the appâ€™s own Postgres schema. The window shows the real registry and a disabled composer when no operator-approved provider exists.

This prerelease does not connect to the registered URL, launch programs or containers, persist agent tokens, start chats, or invoke tools. The current node has no operator-approved ACP provider, restricted program runner, isolated Docker runner, or host credential adapter. Adding a provider requires an operator-owned endpoint policy, caller identity and scoped approval handling.

## Access

Open Agents to view and edit the registry. Changes from the browser use the app’s own origin. The app stores registration metadata in its NeoCloud database.

## Verification and releases

```sh
python3 -I scripts/check_links.py requirements
python3 -m unittest discover -s tests
npm ci --ignore-scripts
npm run build
node --check app/public/app.js
git diff --exit-code -- app/public/uikit.js app/public/uikit-notices.txt
python3 scripts/package_release.py v0.1.0-preview.1 dist
python3 scripts/package_sealed.py v0.1.0-preview.1 dist --neoc /path/to/neoc
```

[Requirements](requirements/index.md) Â· [Approved OS 27 design and verification](requirements/designs/approved.md) Â· [GitHub releases](https://github.com/flying-dice/neocloud-agents/releases)

The sealed Linux archive uses the release neoc CLI for runtime 0.4.0-alpha.2. Install the archive from GitHub through the NeoCloud catalog to a scratch node first. `GET /apps/agents/api/health` reports whether the preview is loaded and labels readiness as partial.
