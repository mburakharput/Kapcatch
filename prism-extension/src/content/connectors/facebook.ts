/**
 * Facebook Bağlayıcısı
 * Facebook gönderi ve video öğelerindeki doğrudan MP4 kaynaklarını tespit eder.
 */

import { BaseConnector } from './base';
import type { MediaItem } from '../../shared/types';
import { urlToId, isSafeUrl, sanitizeFilename } from '../../shared/utils';

export class FacebookConnector extends BaseConnector {
  matches(url: string): boolean {
    return /^(https?:\/\/)?(www\.|m\.)?facebook\.com\//i.test(url);
  }

  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    // 1. Facebook Video öğeleri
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
            ? 'Facebook video akışı dinamik blob olarak yüklenmiş.'
            : undefined,
          label: title,
          thumbnailUrl: video.poster || undefined,
        });
      }
    });

    return items;
  }
}
