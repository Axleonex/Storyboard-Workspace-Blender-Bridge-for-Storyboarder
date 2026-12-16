import starlight from '@astrojs/starlight';
import { defineConfig } from 'astro/config';

export default defineConfig({
  integrations: [
    starlight({
      title: 'Storyboard Workspace',
      description: 'The user manual for the Storyboard Workspace add-on.',
      customCss: ['./src/styles/manual.css'],
      sidebar: [
        { label: 'Start', items: [{ label: 'Manual home', link: '/' }, { slug: 'start-here' }] },
        { label: 'Make and review boards', items: [
          { slug: 'boards' }, { slug: 'drawing' }, { slug: 'playback' },
        ] },
        { label: 'Exchange and reference', items: [
          { slug: 'storyboarder-and-saving' }, { slug: 'tracing' },
          { slug: 'animation-reference' }, { slug: 'camera-capture' },
        ] },
        { label: 'Help', items: [{ slug: 'troubleshooting' }, { slug: 'before-after' }] },
      ],
    }),
  ],
});
