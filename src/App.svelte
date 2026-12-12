<script>
  import { onMount } from 'svelte';
  import { app, start } from './agents.svelte.js';
  import Sidebar from './Sidebar.svelte';
  import Detail from './Detail.svelte';
  import Dialogs from './Dialogs.svelte';

  onMount(start);
</script>

<ui-window draws-system-chrome="false" tint-color="light-dark(#6155f5, #b8aefc)">
  <main id="workspace" class="ui-workspace ui-workspace--two-pane" class:show-detail={app.showDetail} data-testid="agents-workspace">
    <Sidebar />
    <Detail />
  </main>
  <Dialogs />
  <div class="ui-visually-hidden" role="status">{app.announcement}</div>
</ui-window>
