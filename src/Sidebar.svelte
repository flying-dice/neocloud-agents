<script>
  import { middle } from './truncate.js';
  import { ago, kindOf, rowLabel, subtitle } from './agent.js';
  import { agentById, agents, app, chats, chooseAgent, chooseChat, chooseType, load, showInfo } from './agents.svelte.js';

  // The selection shows while the detail is beside the list.
  const current = open => !app.compact && !!open;
</script>

<aside class="ui-workspace-list ui-workspace-pane" aria-labelledby="agents-title" data-testid="agents-sidebar">
  <header class="ui-title-bar" aria-hidden="true" data-testid="agents-sidebar-toolbar"></header>
  <header class="ui-title-bar">
    <h1 id="agents-title" class="ui-title-bar-title" data-testid="agents-title">Agents</h1>
  </header>
  <div class="ui-workspace-scroll ui-sidebar-content sidebar">
    {#if app.failed && !app.registry}
      <section class="ui-section registry-status" aria-labelledby="registry-status-title">
        <h2 id="registry-status-title" class="ui-section-header">Agents unavailable</h2>
        <p class="ui-section-footer ui-section-footer--error" role="alert">{app.loadError}</p>
        <div>
          <button id="agents-retry" class="ui-toolbar-back" type="button" aria-disabled={app.loading ? 'true' : undefined}
            data-testid="agents-retry" onclick={load}>Retry</button>
        </div>
      </section>
    {:else if !app.registry}
      <!-- While the registry loads: the agents' rows, Add Agent and the chats as placeholders in the real rows' boxes. -->
      <div class="ui-skeleton" aria-busy="true" data-testid="agents-loading">
        <p class="ui-visually-hidden" role="status">Loading agents</p>
        <ul class="ui-list ui-list--plain ui-list--spaced" aria-hidden="true">
          {#each [[60, 45], [45, 80], [55, 40]] as [title, footnote], index (index)}
            <li class="agent">
              <div class="ui-list-row ui-list-row--media" data-testid="agents-skeleton-row">
                <span class="ui-list-icon-tile ui-skeleton-tile"></span>
                <span class="ui-list-content">
                  <span class="ui-list-title"><span class="ui-skeleton-text" style:--ui-skeleton-width="{title}%"></span></span>
                  <span class="ui-list-footnote"><span class="ui-skeleton-text" style:--ui-skeleton-width="{footnote}%"></span></span>
                </span>
              </div>
              <span class="ui-toolbar-icon"><span class="ui-skeleton-glyph"></span></span>
            </li>
          {/each}
        </ul>
        <div class="ui-toolbar-back add-agent" aria-hidden="true"><i class="ui-skeleton-text" style:--ui-skeleton-width="7em"></i></div>
        <section class="ui-section chats" aria-hidden="true">
          <p class="ui-section-header"><span class="ui-skeleton-text" style:--ui-skeleton-width="3em"></span></p>
          <ul class="ui-list ui-list--plain ui-list--spaced">
            {#each [[70, 50], [55, 45]] as [title, footnote], index (index)}
              <li>
                <div class="ui-list-row ui-list-row--media">
                  <span class="ui-list-content">
                    <span class="ui-list-title"><span class="ui-skeleton-text" style:--ui-skeleton-width="{title}%"></span></span>
                    <span class="ui-list-footnote"><span class="ui-skeleton-text" style:--ui-skeleton-width="{footnote}%"></span></span>
                  </span>
                </div>
              </li>
            {/each}
          </ul>
        </section>
      </div>
    {:else}
      <ul class="ui-list ui-list--plain ui-list--spaced" aria-label="Registered agents" data-testid="agents-list">
        {#each agents() as agent (agent.id)}
          <li class="agent">
            <button id={'agent-' + agent.id} class="ui-list-row ui-list-row--media" type="button" aria-label={rowLabel(agent)}
              aria-current={current(app.open?.agent === agent.id)} data-testid={'agents-row-' + agent.id} onclick={() => chooseAgent(agent.id)}>
              <ui-icon-tile image={kindOf(agent).symbol} data-tone={kindOf(agent).tone}></ui-icon-tile>
              <span class="ui-list-content">
                <span class="ui-list-title">{agent.name}</span>
                <span class="ui-list-footnote ui-list-secondary" aria-hidden="true"><span use:middle={subtitle(agent)}></span></span>
              </span>
            </button>
            <button class="ui-toolbar-icon" type="button" aria-label={'Info for ' + agent.name} aria-haspopup="dialog"
              aria-expanded={app.info?.id === agent.id} data-testid={'agents-info-' + agent.id}
              onclick={event => showInfo(agent.id, event.currentTarget)}>
              <ui-image-view image="info.circle" point-size="20" aria-hidden="true"></ui-image-view>
            </button>
          </li>
        {/each}
      </ul>
      <button id="agents-add" class="ui-toolbar-back add-agent" type="button" data-testid="agents-add"
        onclick={event => chooseType(event.currentTarget)}>
        <ui-image-view image="plus.circle" point-size="17" aria-hidden="true"></ui-image-view><span>Add Agent</span>
      </button>
      <section class="ui-section chats" aria-labelledby="chats-title">
        <h2 id="chats-title" class="ui-section-header">Chats</h2>
        {#if chats().length}
          <ul class="ui-list ui-list--plain ui-list--spaced" data-testid="agents-chats">
            {#each chats() as chat (chat.id)}
              {@const name = agentById(chat.agent)?.name || 'Removed agent'}
              <li>
                <button id={'chat-' + chat.id} class="ui-list-row ui-list-row--media" type="button"
                  aria-label={`${chat.title}, ${name}, ${ago(chat.updated)}`} aria-current={current(app.open?.chat === chat.id)}
                  data-testid={'agents-chat-' + chat.id} onclick={() => chooseChat(chat.id)}>
                  <span class="ui-list-content">
                    <span class="ui-list-title">{chat.title}</span>
                    <span class="ui-list-footnote ui-list-secondary" aria-hidden="true"><span>{name} · {ago(chat.updated)}</span></span>
                  </span>
                </button>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="ui-list-secondary no-chats" data-testid="agents-no-chats">No Chats</p>
        {/if}
      </section>
    {/if}
  </div>
</aside>
