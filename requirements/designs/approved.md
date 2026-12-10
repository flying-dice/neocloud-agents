# Agents approved OS 27 baseline

Approved in [NEOC-580](https://flying-dice.atlassian.net/browse/NEOC-580) against the [immutable migration review](https://github.com/flying-dice/neocloud-apps/blob/bfb6c0c06ed44d9dfe0c6b226ed6769508f802b2/design/2026-12-03-migration-review/README.md).

[Phone](approved/iphone.png) · [iPad](approved/ipad.png) · [Review card](https://github.com/flying-dice/neocloud-apps/blob/bfb6c0c06ed44d9dfe0c6b226ed6769508f802b2/design/2026-12-03-migration-review/08-agents.png)

Source requirements were transferred from the [NeoC Agents vault](https://github.com/flying-dice/neoc/tree/ff2d6793/apps/agents/requirements). The archived VOS design remains for requirements traceability. The approved OS 27 pictures govern the port.

## Fleet UIKit port

The Fleet release uses the approved two-pane hierarchy, with the registry and detail shown one at a time below 700 CSS pixels. Story 020 defines the remote registration workflow and the disabled composer shown while the ACP provider is unavailable. [Fleet acceptance criteria](../stories/020-manage-remote-registrations-in-fleet.md)

## Installed Fleet window

The installed Fleet app shows registered remote agents, their metadata and the provider state. Compare the sidebar and detail layout with the approved images. Live chat requires an operator-approved ACP provider.

| Fleet capture | Light | Dark |
| --- | --- | --- |
| iPad | [Registry and detail](images/agents-fleet-ipad-light.png) | [Registry and detail](images/agents-fleet-ipad-dark.png) |
| iPhone | [Compact window](images/agents-fleet-iphone-light.png) | [Compact window](images/agents-fleet-iphone-dark.png) |

## Prior Framework7 port verification

The package was deployed from its release-format archive to an isolated NeoCloud node. Chromium exercised the Framework7 9.4.0 window at 402 × 874 (3×) and 1032 × 1376 (2×), matching the original PNG dimensions.

[Compact web PNG](verification/iphone-web.png) · [iPad web PNG](verification/ipad-web.png)

- Verified fixed-size source addresses and refused credentials in the URL.
- Verified the browser registration form can save real remote metadata to Postgres. HTTP checks also updated and removed it.
- Verified an unauthenticated management request is refused and no execution or tool endpoint exists.
- The web renders show a genuine registered agent and the disabled composer. An approved image of a live chat is a different state, so a pixel comparison would not verify the intended workflow.
