<script>
  import IconTile from './IconTile.svelte';
  import { answered, kindOf, optionStyle, rows, toolSummary } from './agent.js';
  import { answer } from './agents.svelte.js';

  let { chat, agent } = $props();

  const glyph = { done: 'checkmark.circle.fill', active: 'largecircle.fill.circle', todo: 'circle' };
  const stateName = { done: 'done', active: 'in progress', todo: 'to do' };
</script>

<!-- The conversation (stories 010-012): the card's message, the agent's name, its words, plan and requests. -->
<div class="ui-chat" data-testid="agents-chat">
  {#each rows(chat.items) as row (row.id)}
    {#if row.kind === 'author'}
      <p class="ui-chat-author" data-testid="agents-author">
        <IconTile symbol={kindOf(agent).symbol} tone={kindOf(agent).tone} size={15} /><span>{agent?.name || 'Removed agent'}</span>
      </p>
    {:else if row.kind === 'user'}
      <p class="ui-chat-bubble" data-testid="agents-said"><span class="ui-visually-hidden">{'You: '}</span>{row.text}</p>
    {:else if row.kind === 'agent'}
      <p class="ui-chat-text" data-testid="agents-reply">{row.text}</p>
    {:else if row.kind === 'plan'}
      <section class="ui-chat-card" aria-labelledby={'plan-' + row.id} data-testid="agents-plan">
        <h3 id={'plan-' + row.id} class="ui-chat-card-title">
          <ui-image-view image="list.bullet.rectangle" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
          <span>{row.title || 'Plan'}</span>
        </h3>
        <ul class="ui-chat-steps">
          {#each row.steps as step, index (index)}
            <li data-state={step.state} data-testid={'agents-step-' + index}>
              <ui-image-view image={glyph[step.state] || 'circle'} point-size="15" tint-color="currentColor" aria-hidden="true"></ui-image-view>
              <span>{step.text}<span class="ui-visually-hidden">, {stateName[step.state]}</span></span>
            </li>
          {/each}
        </ul>
      </section>
    {:else if row.kind === 'permission'}
      <section class="ui-chat-card" data-tone="orange" aria-labelledby={'request-' + row.id} data-testid="agents-permission">
        <h3 id={'request-' + row.id} class="ui-chat-card-title">
          <ui-image-view image="hand.raised.fill" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
          <span>Permission request</span>
        </h3>
        <p>{row.title}</p>
        <!-- A command wider than the card scrolls inside it, so the keyboard must reach it (decision 013). -->
        <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
        <pre class="ui-chat-command" tabindex="0" role="region" aria-label="Command">{row.detail}</pre>
        {#if row.chosen}
          <p class="ui-section-footer" data-testid="agents-permission-answer">{answered(row)}</p>
        {:else}
          <div class="ui-action-bar">
            {#each row.options as option (option.id)}
              {@const look = optionStyle(row.options, option)}
              <button class="ui-action-button" class:ui-action-button--prominent={look === 'prominent'}
                class:ui-action-button--plain={look === 'plain'} data-tone={look === 'gray' ? 'gray' : undefined} type="button"
                data-testid={'agents-option-' + option.id} onclick={() => answer(row, option)}>{option.label}</button>
            {/each}
          </div>
        {/if}
      </section>
    {:else if row.kind === 'tools'}
      <p class="ui-chat-tools" data-testid="agents-tools">
        <ui-image-view image="wrench.and.screwdriver" point-size="13" tint-color="currentColor" aria-hidden="true"></ui-image-view>
        <span>{toolSummary(row.tools)}</span>
      </p>
    {:else if row.kind === 'note'}
      <p class="ui-chat-note" data-testid="agents-note">{row.text}</p>
    {/if}
  {/each}
  {#if chat.working}
    <p class="ui-chat-status" role="status" data-testid="agents-working">
      <ui-activity-indicator-view color="currentColor" aria-hidden="true"></ui-activity-indicator-view><span>Working…</span>
    </p>
  {/if}
</div>
