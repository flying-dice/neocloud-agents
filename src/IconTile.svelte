<script>
  /** A pale tile in a tone with a glyph (the card's agent tiles). */
  let { symbol, tone = 'tint', size = 17 } = $props();
</script>

<span class="ui-list-icon-tile ui-list-icon-tile--tinted" data-tone={tone} aria-hidden="true">
  <ui-image-view image={symbol} point-size={size} tint-color="currentColor"></ui-image-view>
</span>
