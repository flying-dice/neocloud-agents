import 'uikit-lit/styles/fleet-base';
import 'uikit-lit/styles/fleet-list';
import 'uikit-lit/styles/fleet-toolbar';
import 'uikit-lit/styles/fleet-workspace';
import 'uikit-lit/styles/fleet-dialog';
import 'uikit-lit/styles/fleet-chat';
import '../node_modules/uikit-lit/dist/foundation/system-fonts.js';
import '../node_modules/uikit-lit/dist/components/templates/window.js';
import '../node_modules/uikit-lit/dist/components/atoms/image-view.js';
import '../node_modules/uikit-lit/dist/components/atoms/activity-indicator-view.js';
import '../node_modules/uikit-lit/dist/components/molecules/content-unavailable-view.js';
import { UIImage } from '../node_modules/uikit-lit/dist/foundation/image.js';

// SF Symbols the approved card uses that the kit's open set does not bundle.
const files = import.meta.glob('../node_modules/@phosphor-icons/core/assets/{regular/cube,regular/article,regular/chats,fill/stop-fill,fill/radio-button-fill}.svg', {
  eager: true, query: '?raw', import: 'default',
});
const icons = {
  'cube': 'regular/cube',
  'list.bullet.rectangle': 'regular/article',
  'bubble.left.and.bubble.right': 'regular/chats',
  'stop.fill': 'fill/stop-fill',
  'largecircle.fill.circle': 'fill/radio-button-fill',
};
UIImage.registerBundledSvgSymbols(Object.fromEntries(
  Object.entries(icons).map(([name, file]) => [name, files['../node_modules/@phosphor-icons/core/assets/' + file + '.svg']]),
));
