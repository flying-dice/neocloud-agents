<script>
  import IconTile from './IconTile.svelte';
  import { KINDS, kindOf, source } from './agent.js';
  import {
    agentById, app, askRemove, canSave, cancelEditor, chats, closeConfirm, closeInfo, confirm, editAgent, editorErrors, write,
  } from './agents.svelte.js';

  let editor = $state();
  let confirmation = $state();
  let information = $state();
  let editorTitle = $state();
  let infoAgent = $derived(app.info ? agentById(app.info.id) : undefined);
  let errors = $derived(editorErrors());

  // Native modal dialogs keep platform focus, Escape and modal accessibility (fleet-dialog).
  $effect(() => {
    if (app.editor && !editor.open) editor.showModal();
    if (!app.editor && editor.open) editor.close();
  });
  $effect(() => {
    void app.editor?.step;
    if (app.editor && editorTitle) editorTitle.focus();
  });
  $effect(() => {
    if (app.confirm && !confirmation.open) { confirmation.showModal(); confirmation.querySelector('[data-testid=agents-keep-editing]').focus(); }
    if (!app.confirm && confirmation.open) confirmation.close();
  });
  $effect(() => {
    if (infoAgent && !information.open) { information.showModal(); (information.querySelector('[data-testid=agents-edit]') || information.querySelector('button')).focus(); }
    if (!infoAgent && information.open) information.close();
  });

  const fields = [
    ['name', 'Name', { required: true }],
    ['endpoint', 'Address', { required: true, inputmode: 'url', autocapitalize: 'none', spellcheck: 'false', placeholder: 'wss://agents.example.test/acp' }],
    ['folder', 'Work folder', { autocapitalize: 'none', spellcheck: 'false' }],
  ];
  const kinds = ['remote', 'container', 'program'];

  function edit() {
    const agent = infoAgent;
    const trigger = app.info?.trigger;
    app.info = null;
    editAgent(agent, trigger);
  }
</script>

<dialog bind:this={editor} class="ui-sheet ui-sheet--form" aria-labelledby="editor-title" data-testid="agents-editor"
  oncancel={event => { event.preventDefault(); cancelEditor(); }}>
  {#if app.editor}
    <form id="registration-form" class="ui-sheet-form editor" novalidate data-testid={app.editor.step === 'form' ? 'agents-registration' : undefined}
      onsubmit={event => { event.preventDefault(); void write(); }}>
      <header class="ui-title-bar ui-title-bar--centered">
        <button class="ui-toolbar-back" type="button" data-testid="agents-cancel" onclick={event => cancelEditor(event.currentTarget)}>Cancel</button>
        <h2 id="editor-title" class="ui-title-bar-title" tabindex="-1" bind:this={editorTitle}>
          {app.editor.step === 'type' ? 'Add Agent' : app.editor.id ? 'Edit Agent' : 'New Remote Agent'}
        </h2>
        {#if app.editor.step === 'form'}
          <div class="ui-title-bar-actions">
            <button class="ui-toolbar-back" type="submit" disabled={!canSave()} data-testid="agents-save"><strong>Save</strong></button>
          </div>
        {/if}
      </header>
      {#if app.editor.step === 'type'}
        <section class="ui-section">
          <p class="ui-section-footer">The agent type stays the same after you add it.</p>
          <ul class="ui-list ui-list--inset-grouped">
            {#each kinds as kind (kind)}
              <li>
                <button class="ui-list-row ui-list-row--media" type="button" aria-label={KINDS[kind].title} disabled={kind !== 'remote'}
                  data-testid={'agents-kind-' + kind} onclick={() => editAgent()}>
                  <IconTile symbol={KINDS[kind].symbol} tone={KINDS[kind].tone} />
                  <span class="ui-list-content">
                    <span class="ui-list-title">{KINDS[kind].title}</span>
                    <span class="ui-list-subtitle ui-list-secondary">{kind === 'remote' ? 'Register a running agent’s WebSocket address.'
                      : app.registry?.providers?.[kind]?.reason || 'This release registers remote agents only.'}</span>
                  </span>
                  {#if kind === 'remote'}
                    <ui-image-view class="ui-list-chevron" image="chevron.forward" point-size="13" symbol-weight="semibold"
                      tint-color="currentColor" aria-hidden="true"></ui-image-view>
                  {/if}
                </button>
              </li>
            {/each}
          </ul>
        </section>
      {:else}
        {#each fields as [key, label, attributes] (key)}
          <label class="ui-section">
            <span class="ui-section-header">{label}</span>
            <input id={'agent-' + key} name={key} {...attributes} value={app.editor.fields[key]} readonly={app.editor.pending}
              aria-invalid={errors[key] ? 'true' : undefined} aria-describedby={'error-' + key} data-testid={'agents-field-' + key}
              oninput={event => { app.editor.fields[key] = event.currentTarget.value; app.editor.error = ''; }}>
            <span class="ui-section-footer ui-section-footer--error" id={'error-' + key} role="alert">{errors[key] || ''}</span>
          </label>
        {/each}
        <p class="ui-section-footer">Agent tokens and pictures are unavailable on this node.</p>
        <p class="ui-section-footer ui-section-footer--error" role="alert" data-testid="agents-form-error">{app.editor.error}</p>
        {#if app.editor.id}
          <div class="ui-action-bar">
            <button class="ui-action-button ui-action-button--danger" type="button" disabled={app.editor.pending} data-testid="agents-remove"
              onclick={event => askRemove(event.currentTarget)}>Remove Agent</button>
          </div>
        {/if}
      {/if}
    </form>
  {/if}
</dialog>

<dialog bind:this={confirmation} class="ui-sheet" aria-labelledby="confirmation-title" aria-describedby="confirmation-copy"
  data-testid="agents-confirmation" oncancel={event => { event.preventDefault(); closeConfirm(); }}>
  {#if app.confirm}
    <h2 id="confirmation-title">{app.confirm.kind === 'discard' ? 'Discard changes?' : `Remove “${app.confirm.agent?.name}”?`}</h2>
    <p id="confirmation-copy" class="ui-section-footer">
      {app.confirm.kind === 'discard' ? 'Your unsaved changes will be lost.' : 'This removes the remote registration from Agents.'}
    </p>
    <div class="ui-sheet-actions">
      <button class="ui-action-button" type="button" data-testid="agents-keep-editing" onclick={closeConfirm}>
        {app.confirm.kind === 'discard' ? 'Keep Editing' : 'Cancel'}</button>
      <button class="ui-action-button ui-action-button--danger" type="button" data-testid="agents-confirm-action" onclick={confirm}>
        {app.confirm.kind === 'discard' ? 'Discard Changes' : 'Remove Agent'}</button>
    </div>
  {/if}
</dialog>

<dialog bind:this={information} class="ui-sheet" aria-labelledby="information-title" data-testid="agents-information"
  oncancel={event => { event.preventDefault(); closeInfo(); }}>
  {#if infoAgent}
    {@const [sourceLabel, sourceValue] = source(infoAgent)}
    <h2 id="information-title" title={infoAgent.name}>{infoAgent.name}</h2>
    <dl class="ui-list ui-list--inset-grouped">
      <div class="ui-list-row ui-list-row--value"><dt class="ui-list-key">Type</dt><dd class="ui-list-value">{kindOf(infoAgent).title}</dd></div>
      <div class="ui-list-row ui-list-row--value"><dt class="ui-list-key">{sourceLabel}</dt><dd class="ui-list-value">{sourceValue}</dd></div>
      <div class="ui-list-row ui-list-row--value"><dt class="ui-list-key">Work folder</dt><dd class="ui-list-value">{infoAgent.folder}</dd></div>
      <div class="ui-list-row ui-list-row--value"><dt class="ui-list-key">Chats</dt>
        <dd class="ui-list-value">{chats().filter(chat => chat.agent === infoAgent.id).length}</dd></div>
    </dl>
    <div class="ui-sheet-actions">
      <button class="ui-action-button" type="button" data-testid="agents-info-done" onclick={closeInfo}>Done</button>
      {#if infoAgent.kind === 'remote'}
        <button class="ui-action-button ui-action-button--prominent" type="button" data-testid="agents-edit" onclick={edit}>Edit Agent</button>
      {/if}
    </div>
  {/if}
</dialog>
