<script>
  import IconTile from './IconTile.svelte';
  import Transcript from './Transcript.svelte';
  import { kindOf, placeholder } from './agent.js';
  import {
    agents, app, canChat, chatAgent, draft, openAgent, send, setDraft, showInfo, showList, stop, working,
  } from './agents.svelte.js';

  let agent = $derived(openAgent());
  let live = $derived(canChat(agent));
  // Kit views read these as attributes (the tests and the Kit's own markup); Svelte would set them as properties.
  const attributes = values => node => { for (const [name, value] of Object.entries(values)) node.setAttribute(name, value); };

  let title = $derived(app.open?.chat ? (app.chat?.title ?? '') : live ? 'New chat' : agent?.name ?? '');

  function keydown(event) {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      void send();
    }
  }
</script>

<section id="detail-pane" class="ui-workspace-detail ui-workspace-detail--plain ui-workspace-pane" aria-label="Agent detail" data-testid="agents-detail">
  {#if !app.open}
    {#if app.registry}
      <header class="ui-title-bar" aria-hidden="true" data-testid="agents-empty-toolbar"></header>
      <ui-content-unavailable-view class="empty" layout="compact" heading-level="2" data-testid="agents-empty"
        {@attach attributes({ text: 'No Chat Open', image: agents().length ? 'bubble.left.and.bubble.right' : 'cube' })}
        secondary-text={agents().length ? 'Choose an agent from the list.' : 'Add a remote agent to get started.'}></ui-content-unavailable-view>
    {/if}
  {:else}
    <header class="ui-title-bar ui-title-bar--centered" data-testid="agents-detail-toolbar">
      <button id="agents-back" class="ui-toolbar-icon ui-toolbar-icon--glass ui-workspace-detail-back" type="button" aria-label="Agents"
        data-testid="agents-back" onclick={showList}>
        <ui-image-view image="chevron.backward" point-size="17" symbol-weight="semibold" aria-hidden="true"></ui-image-view>
      </button>
      <h2 id="detail-title" class="ui-title-bar-title" tabindex="-1" data-testid="agents-detail-title">{title}</h2>
      {#if agent && !live}
        <div class="ui-title-bar-actions">
          <button id="agents-detail-info" class="ui-toolbar-icon" type="button" aria-label="Info for selected agent" aria-haspopup="dialog"
            data-testid="agents-detail-info" onclick={event => showInfo(agent.id, event.currentTarget)}>
            <ui-image-view image="info.circle" point-size="20" aria-hidden="true"></ui-image-view>
          </button>
        </div>
      {/if}
    </header>

    {#if agent && !live}
      <!-- The real provider today: the registration and why it can't chat (story 020). -->
      <div class="ui-workspace-scroll">
        <div class="ui-chat">
          <p class="ui-chat-author"><IconTile symbol={kindOf(agent).symbol} tone={kindOf(agent).tone} size={15} /><span>{agent.name}</span></p>
          <section class="ui-chat-card" aria-labelledby="availability-title" data-testid="agents-chat-unavailable">
            <h3 id="availability-title" class="ui-chat-card-title">
              <ui-image-view image="info.circle" point-size="17" aria-hidden="true"></ui-image-view><span>Chat unavailable</span>
            </h3>
            <p class="ui-section-footer">{app.registry.providers[agent.kind]?.reason || 'This node has no provider for this agent.'}</p>
          </section>
        </div>
      </div>
      <div class="ui-composer" data-testid="agents-composer">
        <textarea class="ui-composer-field" rows="1" disabled aria-label="Message unavailable" placeholder="Chat unavailable"
          data-testid="agents-message"></textarea>
        <button id="agents-send" class="ui-composer-send" type="button" disabled aria-label="Send unavailable" data-testid="agents-send">
          <ui-image-view image="arrow.up" point-size="17" symbol-weight="semibold" tint-color="currentColor" aria-hidden="true"></ui-image-view>
        </button>
      </div>
    {:else}
      {#if app.open.agent || !app.chat}
        {#if app.chatError}
          <ui-content-unavailable-view class="empty" layout="compact" heading-level="2" secondary-text={app.chatError}
            {@attach attributes({ text: 'Nothing to Show', image: 'exclamationmark.triangle' })} data-testid="agents-chat-error"></ui-content-unavailable-view>
        {:else if app.open.agent}
          <ui-content-unavailable-view class="empty" layout="compact" heading-level="2" data-testid="agents-blank"
            {@attach attributes({ text: 'Start a Chat', image: 'bubble.left.and.bubble.right' })}
            secondary-text={`Ask ${agent.name} a question or describe a task. The chat is saved when you send the first message.`}></ui-content-unavailable-view>
        {:else}
          <div class="empty" role="status"><ui-activity-indicator-view color="currentColor" aria-label="Loading the chat"></ui-activity-indicator-view></div>
        {/if}
      {:else}
        <div class="ui-workspace-scroll" data-testid="agents-transcript">
          <Transcript chat={app.chat} agent={chatAgent(app.chat)} />
        </div>
      {/if}
      {#if agent}
        <form class="ui-composer" data-testid="agents-composer" onsubmit={event => { event.preventDefault(); void send(); }}>
          {#if app.composerError}
            <p class="ui-section-footer ui-section-footer--error" role="alert" data-testid="agents-composer-error">{app.composerError}</p>
          {/if}
          <textarea class="ui-composer-field" rows="1" aria-label="Message" placeholder={placeholder(agent.name)} value={draft()}
            data-testid="agents-message" oninput={event => setDraft(event.currentTarget.value)} onkeydown={keydown}></textarea>
          {#if working()}
            <button id="agents-send" class="ui-composer-send" type="button" aria-label="Stop" data-testid="agents-stop" onclick={stop}>
              <ui-image-view image="stop.fill" point-size="15" tint-color="currentColor" aria-hidden="true"></ui-image-view>
            </button>
          {:else}
            <button id="agents-send" class="ui-composer-send" type="submit" aria-label="Send" data-testid="agents-send">
              <ui-image-view image="arrow.up" point-size="17" symbol-weight="semibold" tint-color="currentColor" aria-hidden="true"></ui-image-view>
            </button>
          {/if}
        </form>
      {/if}
    {/if}
  {/if}
</section>
