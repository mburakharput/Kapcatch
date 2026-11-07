import type { MediaItem } from '../../shared/types';
import { urlToId, sanitizeFilename } from '../../shared/utils';

const videoPages: [string, RegExp][] = [
  ['youtu.be', /^\/[^/]+/],
  ['x.com', /\/status\/\d+/], ['twitter.com', /\/status\/\d+/],
  ['vimeo.com', /\/\d+/],
  ['tiktok.com', /\/(video|live)\/|\/@[^/]+\/live$|^\/t\//],
  ['vm.tiktok.com', /^\/[^/]+/], ['vt.tiktok.com', /^\/[^/]+/],
  ['instagram.com', /^\/(reel|p|tv|stories)\//],
  ['dailymotion.com', /^\/video\//], ['dai.ly', /^\/[^/]+/],
  ['reddit.com', /\/comments\//], ['redd.it', /^\/[^/]+/],
  ['facebook.com', /\/(watch|reels?|videos|share)\b/], ['fb.watch', /^\/[^/]+/],
  ['pinterest.com', /^\/pin\//], ['pin.it', /^\/[^/]+/],
  ['twitch.tv', /\/(videos|clip)\/[^/]+/], ['clips.twitch.tv', /^\/[^/]+/],
  ['kick.com', /\/(videos|clips)\/[^/]+/],
  ['bsky.app', /^\/profile\/[^/]+\/post\/[^/]+/],
  ['snapchat.com', /^\/spotlight\/[^/]+/],
  ['linkedin.com', /^\/(events|learning)\/[^/]+/],
  ['t.me', /^\/(?:s\/)?[^/]+\/\d+/], ['telegram.me', /^\/[^/]+\/\d+/],
  ['tumblr.com', /\/post\/\d+|^\/[^/]+\/\d+/],
  ['bilibili.com', /^\/(video|bangumi\/play)\/[^/]+/],
  ['bilibili.tv', /\/video\/[^/]+/], ['b23.tv', /^\/[^/]+/],
  ['rumble.com', /^\/v[\w-]+\.html/],
  ['vk.com', /\/(video|clip|wall)-?\d+_\d+/],
  ['vkvideo.ru', /\/(video|clip)-?\d+_\d+/],
];

/** A page candidate needs no stream URL and makes no network request. */
export function pageVideo(pageUrl: string, pageTitle: string): MediaItem | null {
  const u = new URL(pageUrl);
  const host = u.hostname.replace(/^(www|m)\./, '');
  const path = u.pathname;
  const audio = (host === 'soundcloud.com' && /^\/[^/]+\/[^/]+/.test(path)) ||
    (host === 'on.soundcloud.com' && path.length > 1);
  const video = (host === 'youtube.com' && ((path === '/watch' && !!u.searchParams.get('v')) ||
    /^\/(shorts|live|embed)\/[^/]+/.test(path))) ||
    videoPages.some(([domain, pattern]) => (host === domain || host.endsWith('.' + domain)) && pattern.test(path));
  if ((!video && !audio) || u.protocol !== 'https:' || u.username || u.password || u.port) return null;
  return {id: urlToId(pageUrl),url:pageUrl,type:audio ? 'audio' : 'video',source:'connector',
    filename:sanitizeFilename(pageTitle)+(audio ? '.m4a' : '.mp4'),mimeType:'',pageUrl,pageTitle,
    detectedAt:Date.now(),downloadable:false,label:pageTitle || undefined,
    isShort:host==='youtube.com' && path.startsWith('/shorts/'),
    notDownloadableReason:'Kalite ve biçim seçerek yerel motorla kaydedin'};
}
