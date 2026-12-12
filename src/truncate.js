/**
 * Truncate a one-line address in the middle, as the card does ("wss://docs….test/acp"), so both ends stay readable
 * (decision 013). The element holds only the text; its title keeps the whole value. (From Keychain's truncate.js.)
 */
const canvas = document.createElement('canvas').getContext('2d');

function fit(element, text) {
  element.textContent = text;
  element.title = text;
  const width = element.clientWidth;
  if (!width || element.scrollWidth <= width) return;
  const style = getComputedStyle(element);
  canvas.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const measure = value => canvas.measureText(value).width;
  let keep = text.length;
  let shown = text;
  while (keep > 1 && measure(shown) > width) {
    keep--;
    const head = Math.ceil(keep / 2);
    shown = text.slice(0, head) + '…' + text.slice(text.length - (keep - head));
  }
  element.textContent = shown;
}

/** Svelte action: `<span use:middle={name}>`. */
export function middle(element, text) {
  let current = text;
  let frame;
  const update = () => fit(element, current);
  // Fitting changes the element's own width: watch its container, a frame later, so a resize never loops.
  const observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(update);
  });
  observer.observe(element.parentElement || element);
  void document.fonts.ready.then(update);
  update();
  return {
    update(next) { current = next; update(); },
    destroy() { observer.disconnect(); cancelAnimationFrame(frame); },
  };
}
