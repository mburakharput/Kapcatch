import type { MediaItem } from './types';
import { isSameMedia } from './utils';

const photoSites = ['x.com', 'twitter.com', 'instagram.com', 'pinterest.com',
  'facebook.com', 'reddit.com', 'bsky.app', 'tumblr.com', 'vk.com', 'vkvideo.ru'];

/** Photos must come from a post-aware connector, not a page-wide image scan. */
export function presentMedia(items: MediaItem[], pageUrl: string): MediaItem[] {
  const host = new URL(pageUrl).hostname;
  const photosAllowed = photoSites.some(domain => host === domain || host.endsWith('.' + domain));
  const postAware = ['youtube.com', 'youtu.be', 'x.com', 'twitter.com', 'instagram.com']
    .some(domain => host === domain || host.endsWith('.' + domain));
  const result: MediaItem[] = [];
  for (const item of items) {
    if (postAware && item.source !== 'connector') continue;
    if (item.type === 'image' && (!photosAllowed || item.source !== 'connector')) continue;
    if (result.some(previous => isSameMedia(previous, item))) continue;
    result.push(item);
  }
  return result;
}
