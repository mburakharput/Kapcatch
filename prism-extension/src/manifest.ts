import type { ManifestV3Export } from '@crxjs/vite-plugin';

const manifest: ManifestV3Export = {
  manifest_version: 3,
  name: 'Kapcatch',
  version: process.env.KAPCATCH_BUILD_VERSION?.split('-')[0] || '0.4.0',
  description: 'Ziyaret ettiğiniz sayfalardaki video, ses ve görselleri algılar ve indirmenizi sağlar.',

  icons: {
    16: 'icons/icon16.png',
    32: 'icons/icon32.png',
    48: 'icons/icon48.png',
    128: 'icons/icon128.png',
  },

  action: {
    default_popup: 'src/popup/index.html',
    default_title: 'Kapcatch',
    default_icon: {
      16: 'icons/icon16.png',
      32: 'icons/icon32.png',
    },
  },

  background: {
    service_worker: 'src/background/index.ts',
    type: 'module',
  },

  content_scripts: [
    {
      matches: ['<all_urls>'],
      js: ['src/content/index.ts'],
      run_at: 'document_idle',
      all_frames: false,
    },
  ],

  permissions: [
    'downloads',
    'storage',
    'tabs',
    'activeTab',
    'webRequest',
    'scripting',
    'nativeMessaging',
    'alarms',
  ],

  host_permissions: ['<all_urls>'],

  web_accessible_resources: [
    {
      resources: ['icons/*'],
      matches: ['<all_urls>'],
    },
  ],
};

export default manifest;
