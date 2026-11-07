/**
 * Dailymotion Bağlayıcısı
 * Dailymotion video oynatıcı ve meta etiketlerini tespit eder.
 */

import { BaseConnector } from './base';
import type { MediaItem } from '../../shared/types';
import { urlToId, isSafeUrl, sanitizeFilename } from '../../shared/utils';

export class DailymotionConnector extends BaseConnector {
  matches(url: string): boolean {
    return /^(https?:\/\/)?(www\.|geo\.)?dailymotion\.com\//i.test(url);
  }

  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    // 1. Video öğeleri
    const videos = document.querySelectorAll('video');
    videos.forEach((video) => {
      const src = video.currentSrc || video.src;
      const title = this.videoTitle(video, pageTitle);
      if (src && isSafeUrl(src)) {
        const isBlob = src.startsWith('blob:');
        items.push({
          id: urlToId(src),
          url: src,
          type: 'video',
          source: 'connector',
          filename: `${sanitizeFilename(title).slice(0, 100)}.mp4`,
          mimeType: 'video/mp4',
          pageUrl,
          pageTitle: title,
          detectedAt: now,
          downloadable: !isBlob,
          notDownloadableReason: isBlob
            ? 'Dailymotion adaptif akış (blob) kullanıyor.'
            : undefined,
          label: title,
          thumbnailUrl: video.poster || undefined,
        });
      }
    });

    return items;
  }
}
