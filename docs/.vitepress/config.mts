import { defineConfig } from 'vitepress'

// Site root: https://control-toolbox.org
export default defineConfig({
  title: 'control-toolbox',
  description: 'Julia tools for optimal control',
  cleanUrls: true,
  lastUpdated: false,
  head: [
    ['link', { rel: 'icon', href: '/assets/img/ct-logo.svg' }],
    // Same global banner as the documentation of every package
    ['link', { rel: 'stylesheet', href: '/assets/css/vitepress-documentation.css' }],
    ['script', { src: '/assets/js/vitepress-documentation.js' }],
    // Old addresses with a trailing slash (former Jekyll site, links in the package docs):
    // GitHub Pages answers them with 404.html, so send them to the clean URL.
    ['script', {}, "(function(){var m=location.pathname.match(/^\\/(contributors|citations)\\/(index\\.html)?$/);if(m)location.replace('/'+m[1]+location.search+location.hash)})()"],
  ],
  themeConfig: {
    logo: { light: '/assets/img/ct-logo.svg', dark: '/assets/img/ct-logo-white.svg' },
    // The blue banner (vitepress-documentation.js) holds the navigation of the ecosystem;
    // the VitePress bar keeps only the logo and the light/dark switch.
    footer: { message: 'Julia tools for optimal control', copyright: '© Copyright 2026 control-toolbox.' },
  },
})
