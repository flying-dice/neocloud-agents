---
type: story
importance: "Must have"
---

# Manage remote registrations in Fleet

As a NeoCloud operator, I want to manage my remote agent registrations from the Fleet window, so I can keep the registry current and understand what this deployment can do.

## Acceptance criteria

- The app opens at both `/apps/agents` and `/apps/agents/`. On VOS it opens the registry directly without a credential or pairing. In private-tailnet mode, reaching the app grants access to its registry. Loading, missing configuration and provider failures never prompt for an application token. On standalone deployments with explicit bearer access, Lock clears the code and closes the registry.
- With access, the approved Agents and Chats hierarchy has two columns from 700 CSS pixels and one pane at a time below. The agent row opens its detail, the info button shows registration details and an edit action, and the compact Agents back button returns to the list.
- The Chats section shows No Chats. The selected detail identifies the real remote registration and shows why chat is unavailable beside a disabled composer.
- The type picker explains that the agent type is fixed and shows Remote, Container and Program. Only Remote opens an editor. It stores a name, credential-free WebSocket address and absolute work folder. Rejected saves show the error and retain the draft.
- New or changed addresses fit in 2,000 characters after normalisation. An older registration with a longer stored address remains editable if the address stays unchanged.
- A clean Cancel closes the editor. Cancel or Escape with changes offers Keep Editing and Discard Changes. Keeping the draft retains every field. Removing a registration requires confirmation naming the agent.
- At 360 CSS pixels and above, keyboard and touch can reach every available action. Long fields stay within their pane, and focus returns to a relevant control after dialogs and compact navigation.
- Registry management is open to all clients of a deployment explicitly set to private-tailnet mode. Other deployments retain their configured standalone bearer. Agent credentials, live chats and execution require deployment capabilities beyond this release.

## Related

- [Approved OS 27 design](../designs/approved.md)
- [Browse agents and chats](001-browse-agents-and-chats.md)
- [Keep or discard unsaved form changes](008-keep-or-discard-form-changes.md)
- [Agents has no agent-facing tools](../decisions/001-no-agent-facing-tools.md)
