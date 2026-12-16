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
  ],
  themeConfig: {
    logo: { light: '/assets/img/ct-logo.svg', dark: '/assets/img/ct-logo-white.svg' },
    nav: [{ text: 'Home', link: '/' }],
    socialLinks: [{ icon: 'github', link: 'https://github.com/control-toolbox' }],
    footer: { message: 'Julia tools for optimal control', copyright: '© Copyright 2026 control-toolbox.' },
  },
})
