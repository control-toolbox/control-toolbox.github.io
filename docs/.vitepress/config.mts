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
    // The blue banner (vitepress-documentation.js) holds the navigation of the ecosystem
    // and its logo leads home: the VitePress bar keeps only the light/dark switch.
    siteTitle: false,
    footer: { message: 'Julia tools for optimal control', copyright: '© Copyright 2026 control-toolbox.' },
  },
})
