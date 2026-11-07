/**
 * Instagram Bağlayıcısı
 * Instagram Reels, Post ve Hikayelerdeki doğrudan MP4 video ve JPEG resim bağlantılarını tespit eder.
 */

import { BaseConnector } from './base';
import type { MediaItem } from '../../shared/types';
import { urlToId, isSafeUrl, sanitizeFilename } from '../../shared/utils';

export class InstagramConnector extends BaseConnector {
  matches(url: string): boolean {
    return /^(https?:\/\/)?(www\.)?instagram\.com\//i.test(url);
  }

  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    for (const article of document.querySelectorAll('article')) {
      const link = article.querySelector<HTMLAnchorElement>('a[href*="/p/"], a[href*="/reel/"]');
      const postUrl = link ? new URL(link.href).href : pageUrl;
      const caption = article.querySelector('h1, [data-testid="post-caption"]')?.textContent?.trim() ||
        article.querySelector<HTMLImageElement>('img[alt^="Photo by"]')?.alt ||
        article.querySelector('h2')?.textContent?.trim() || pageTitle;
      const filename = sanitizeFilename(caption).slice(0, 100) || 'Instagram';
      let photoIndex = 0;
      for (const video of article.querySelectorAll('video')) {
        const direct = video.currentSrc || video.src;
        const url = isSafeUrl(direct) ? direct : postUrl;
        if (!isSafeUrl(url)) continue;
        items.push({
          id: urlToId(url), url, type: 'video', source: 'connector',
          filename: `${filename}.mp4`, mimeType: 'video/mp4',
          pageUrl: postUrl, pageTitle: caption, detectedAt: now,
          downloadable: isSafeUrl(direct), label: caption, thumbnailUrl: video.poster || undefined,
        });
      }
      for (const img of article.querySelectorAll<HTMLImageElement>('img')) {
        const src = img.currentSrc || img.src;
        const profile = img.closest('header') || /profile|avatar/i.test(img.alt + ' ' + src);
        if (profile || !isSafeUrl(src) || Math.max(img.naturalWidth, img.width) <= 150) continue;
        if (img.closest('[data-testid="videoPlayer"]')) continue;
        photoIndex++;
        items.push({
          id: urlToId(src), url: src, type: 'image', source: 'connector',
          filename: `${filename} (${photoIndex}).jpg`, mimeType: 'image/jpeg',
          width: img.naturalWidth || img.width, height: img.naturalHeight || img.height,
          pageUrl: postUrl, pageTitle: caption, detectedAt: now,
          downloadable: true, label: caption, thumbnailUrl: src,
        });
      }
    }

    return items;
  }
}
