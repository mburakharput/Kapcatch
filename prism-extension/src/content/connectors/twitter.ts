/**
 * X (Twitter) Bağlayıcısı
 * Tweetlerdeki video ve görselleri tespit eder.
 */

import { BaseConnector } from './base';
import type { MediaItem } from '../../shared/types';
import { urlToId, isSafeUrl, sanitizeFilename } from '../../shared/utils';

export class TwitterConnector extends BaseConnector {
  matches(url: string): boolean {
    return /^(https?:\/\/)?(www\.)?(twitter\.com|x\.com)\//i.test(url);
  }

  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    const handledPosts = new Set<string>();
    for (const article of document.querySelectorAll('article')) {
      const links = Array.from(article.querySelectorAll<HTMLAnchorElement>('a[href*="/status/"]'));
      const ownLinks = links.filter(a => a.closest('article') === article &&
        !a.parentElement?.closest('[role="link"]'));
      const link = ownLinks.find(a => a.querySelector('time')) || ownLinks[0];
      if (!link) continue;
      const status = new URL(link.href);
      const match = /^\/([^/]+)\/status\/(\d+)/.exec(status.pathname);
      if (!this.matches(status.href) || !match) continue;
      const postUrl = `https://x.com/${match[1]}/status/${match[2]}`;
      if (handledPosts.has(postUrl)) continue;
      handledPosts.add(postUrl);
      const title = Array.from(article.querySelectorAll('[data-testid="tweetText"]'))
        .find(node => node.closest('article') === article && !node.closest('[role="link"]'))
        ?.textContent?.replace(/\s+/g, ' ').trim() || `@${match[1]} · X gönderisi`;
      const filename = sanitizeFilename(title).slice(0, 100) || `X_${match[2]}`;
      const owns = (node: Element) => node.closest('article') === article && !node.closest('[role="link"]');
      const video = Array.from(article.querySelectorAll('video')).find(owns);
      const videoPoster = Array.from(article.querySelectorAll<HTMLImageElement>(
        'img[src*="video_thumb"], img[src*="tweet_video_thumb"], img[src*="amplify_video_thumb"]'
      )).find(owns);
      if (video || videoPoster) {
        const poster = video?.poster || videoPoster?.currentSrc || videoPoster?.src;
        items.push({
          id: urlToId(postUrl), url: postUrl, type: 'video', source: 'connector',
          filename: `${filename}.mp4`, mimeType: '', pageUrl: postUrl, pageTitle: title,
          detectedAt: now, downloadable: false, label: title,
          thumbnailUrl: poster && isSafeUrl(poster) ? poster : undefined,
          notDownloadableReason: 'Biçim ve çözünürlük indirme seçeneklerinde analiz edilir.',
        });
      }
      const quoteRegions = new Set<Element>();
      for (const media of article.querySelectorAll('video, img[src*="video_thumb"]')) {
        if (media.closest('article') !== article) continue;
        const region = media.closest('[role="link"]');
        if (region && article.contains(region)) quoteRegions.add(region);
      }
      for (const region of quoteRegions) {
        const quoteLinks = Array.from(region.querySelectorAll<HTMLAnchorElement>('a[href*="/status/"]'));
        const quoteLink = quoteLinks.find(anchor=>anchor.querySelector('time')) || quoteLinks[0];
        const quoteAddress = quoteLink ? new URL(quoteLink.href) : null;
        const quoteMatch = quoteAddress && this.matches(quoteAddress.href)
          ? /^\/([^/]+)\/status\/([0-9]+)/.exec(quoteAddress.pathname) : null;
        const address = quoteMatch ? `https://x.com/${quoteMatch[1]}/status/${quoteMatch[2]}` : postUrl;
        if (items.some(item=>item.type==='video' && item.pageUrl===address)) continue;
        const caption = region.querySelector('[data-testid="tweetText"]')?.textContent
          ?.replace(/\s+/g,' ').trim() || title;
        const player = region.querySelector('video');
        const image = region.querySelector<HTMLImageElement>('img[src*="video_thumb"]');
        const poster = player?.poster || image?.currentSrc || image?.src;
        items.push({
          id:urlToId(address),url:address,type:'video',source:'connector',
          filename:`${sanitizeFilename(caption).slice(0,100)}.mp4`,mimeType:'',
          pageUrl:address,pageTitle:caption,detectedAt:now,downloadable:false,label:caption,
          thumbnailUrl:poster && isSafeUrl(poster) ? poster : undefined,
          notDownloadableReason:'Biçim ve çözünürlük indirme seçeneklerinde analiz edilir.',
        });
      }

      const seen = new Set<string>();
      for (const img of article.querySelectorAll<HTMLImageElement>('img[src*="pbs.twimg.com/media/"]')) {
        // A photo link can itself carry role=link.
        if (img.closest('article') !== article || img.closest('[data-testid="videoPlayer"]')) continue;
        const quoteLink = img.closest('div[role="link"]');
        if (quoteLink && article.contains(quoteLink)) continue;
        const preview = img.currentSrc || img.src;
        if (!isSafeUrl(preview)) continue;
        const source = new URL(preview);
        if (source.hostname !== 'pbs.twimg.com' || !source.pathname.startsWith('/media/')) continue;
        const key = source.pathname.replace(/\.(?:jpe?g|png|webp)$/i, '');
        if (seen.has(key)) continue;
        seen.add(key);
        const format = source.searchParams.get('format') || source.pathname.split('.').pop() || '';
        const ext = /^(png|webp|gif)$/i.test(format) ? format.toLowerCase() : 'jpg';
        source.searchParams.set('name', 'orig');
        const url = source.toString();
        items.push({
          id: urlToId(url), url, type: 'image', source: 'connector',
          filename: `${filename}${seen.size > 1 ? ` (${seen.size})` : ''}.${ext}`,
          mimeType: `image/${ext === 'jpg' ? 'jpeg' : ext}`,
          pageUrl: postUrl, pageTitle: title, detectedAt: now,
          downloadable: true, label: title, thumbnailUrl: preview,
        });
      }
    }

    // The permalink page can expose a player outside the article.
    const match = /^\/([^/]+)\/status\/(\d+)/.exec(new URL(pageUrl).pathname);
    const video = document.querySelector('video');
    if (match && video && !video.closest('article') && !items.some(item => item.type === 'video' && item.pageUrl.endsWith(`/status/${match[2]}`))) {
      const postUrl = `https://x.com/${match[1]}/status/${match[2]}`;
      const title = document.querySelector('[data-testid="tweetText"]')?.textContent?.replace(/\s+/g, ' ').trim() || pageTitle;
      const poster = video.poster || document.querySelector<HTMLMetaElement>('meta[property="og:image"]')?.content;
      items.push({
        id: urlToId(postUrl), url: postUrl, type: 'video', source: 'connector',
        filename: `${sanitizeFilename(title).slice(0, 100)}.mp4`, mimeType: '',
        pageUrl: postUrl, pageTitle: title, detectedAt: now, downloadable: false, label: title,
        thumbnailUrl: poster && isSafeUrl(poster) ? poster : undefined,
      });
    }

    return items;
  }
}
