import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

const read = path => readFile(new URL(path, import.meta.url), 'utf8');
const sha256 = text => `'sha256-${createHash('sha256').update(text).digest('base64')}'`;

export default defineConfig({
  base: './',
  publicDir: false,
  plugins: [
    svelte(),
    {
      name: 'agents-release',
      apply: 'build',
      transformIndexHtml: {
        order: 'post',
        handler(html) {
          // Wait for the mount to have a trailing slash before the browser preloads relative assets.
          const tags = [];
          let entry = html.replace(/^ *<(?:script type="module"[^>]+><\/script|link rel="stylesheet"[^>]+)>/gm, tag => {
            tags.push(tag);
            return '';
          });
          if (tags.length !== 2) throw new Error('Expected the Agents module and stylesheet');
          entry = entry.replace('</body>', `  <template id="agents-assets">${tags.join('\n')}</template>
  <script>document.head.append(document.getElementById('agents-assets').content);</script>
</body>`);
          // Only the window's own inline scripts may run: hash each into the content security policy.
          const scripts = [...entry.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => sha256(match[1]));
          const policy = `default-src 'self'; script-src 'self' ${scripts.join(' ')}; img-src 'self' data:; `
            + `style-src 'self' 'unsafe-inline'; font-src 'self' data:; form-action 'none'; object-src 'none'; base-uri 'none'`;
          return entry.replace('<meta charset="utf-8">', `<meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="${policy}">`);
        },
      },
      async generateBundle() {
        const kit = './node_modules/uikit-lit/';
        const manifest = JSON.parse(await read('./package.json'));
        const fonts = (await readdir(new URL(kit + 'src/assets/fonts/', import.meta.url)))
          .filter(name => name.startsWith('OFL-')).sort();
        const files = [
          kit + 'THIRD_PARTY_NOTICES.md',
          ...fonts.map(name => kit + 'src/assets/fonts/' + name),
          ...['lit', 'lit-html', 'lit-element', '@lit/reactive-element', '@lit/context'].map(name => './node_modules/' + name + '/LICENSE'),
          './node_modules/kiwi.js/COPYING.txt',
          './node_modules/svelte/LICENSE.md',
        ];
        const texts = await Promise.all(files.map(async file => file.split('/').slice(2).join('/') + '\n\n' + await read(file)));
        this.emitFile({ type: 'asset', fileName: 'notices.txt',
          source: ['Fleet uikit-lit (MIT)\nSource: ' + manifest.devDependencies['uikit-lit'], ...texts,
            'The Agents window uses glyphs from @phosphor-icons/core 2.1.1 under the Phosphor Icons license above.'].join('\n\n') });
      },
    },
  ],
  build: {
    outDir: 'app/public',
    emptyOutDir: true,
    target: 'es2022',
    // Keep light-dark() native so each element resolves Kit tokens in its own color-scheme.
    cssTarget: ['chrome123', 'edge123', 'firefox120', 'safari17.5'],
    // NeoCloud's app source storage preserves UTF-8 assets. Inline binary font files into the build.
    assetsInlineLimit: file => file.endsWith('.woff2'),
  },
  server: {
    ...(process.env.AGENTS_API_ORIGIN && {
      proxy: { '/api': { target: process.env.AGENTS_API_ORIGIN,
        changeOrigin: true, rewrite: path => '/apps/agents' + path } },
    }),
  },
});
