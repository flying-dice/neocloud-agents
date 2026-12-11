import 'uikit-lit/styles/fleet-toolbar';
import 'uikit-lit/styles/fleet-workspace';
import '../node_modules/uikit-lit/dist/components/organisms/navigation-bar.js';
import '../node_modules/uikit-lit/dist/components/molecules/content-unavailable-view.js';
import '../node_modules/uikit-lit/dist/foundation/system-fonts.js';
import '../node_modules/uikit-lit/dist/components/templates/window.js';
import '../node_modules/uikit-lit/dist/components/atoms/button.js';
import { UIImage } from '../node_modules/uikit-lit/dist/foundation/image.js';

const files = import.meta.glob('../node_modules/@phosphor-icons/core/assets/regular/{arrow-up,caret-left,caret-right,chats,cube,globe,info,lock-simple,plus-circle,terminal-window,x,warning-circle}.svg', {
  eager: true, query: '?raw', import: 'default',
});
const symbols = Object.entries(files).map(([file, source]) => {
  const name = file.split('/').at(-1).replace('.svg', '');
  const svg = new DOMParser().parseFromString(source, 'image/svg+xml').documentElement;
  return [name, { viewBox: svg.getAttribute('viewBox'), svg: '<g fill="currentColor">' + svg.innerHTML + '</g>' }];
});
UIImage.registerSymbols(Object.fromEntries(symbols));
