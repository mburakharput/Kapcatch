/**
 * Vimeo Bağlayıcısı
 * Vimeo video oynatıcı yapılandırmasındaki doğrudan progressive MP4 veya HLS akışlarını arar.
 */

import { BaseConnector } from './base';
import type { MediaItem } from '../../shared/types';
import { urlToId, isSafeUrl, sanitizeFilename } from '../../shared/utils';

export class VimeoConnector extends BaseConnector {
  matches(url: string): boolean {
    return /^(https?:\/\/)?(www\.|player\.)?vimeo\.com\//i.test(url);
  }

  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    // 1. DOM'daki video öğeleri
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
            ? 'Vimeo oynatıcı HLS/DASH akışını blob olarak yüklüyor.'
            : undefined,
          label: title,
          thumbnailUrl: video.poster || undefined,
        });
      }
    });

    return items;
  }
}
