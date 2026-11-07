/**
 * DOM Dedektörü
 * Sayfadaki video, audio, img, picture, source öğelerini tarar.
 */

import type { MediaItem } from '../../shared/types';
import {
  urlToId,
  filenameFromUrl,
  mimeToMediaType,
  extensionToMediaType,
  bestFromSrcset,
  isSafeUrl,
} from '../../shared/utils';

export class DomDetector {
  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    // --- VIDEO ---
    document.querySelectorAll('video').forEach((el) => {
      const src = this.resolveSrc(el.src, el.currentSrc);
      if (src) {
        items.push(
          this.buildItem({
            url: src,
            type: 'video',
            mimeType: '',
            pageUrl,
            pageTitle,
            now,
            thumbnailUrl: isSafeUrl(el.poster) ? el.poster : undefined,
            width: el.videoWidth || undefined,
            height: el.videoHeight || undefined,
          })
        );
      }
      // <source> içindeki kaynaklar
      el.querySelectorAll('source').forEach((s) => {
        const ssrc = this.resolveSrc(s.src);
        if (ssrc) {
          items.push(
            this.buildItem({
              url: ssrc,
              type: 'video',
              mimeType: s.type,
              thumbnailUrl: isSafeUrl(el.poster) ? el.poster : undefined,
              pageUrl,
              pageTitle,
              now,
            })
          );
        }
      });
    });

    // --- AUDIO ---
    document.querySelectorAll('audio').forEach((el) => {
      const src = this.resolveSrc(el.src, el.currentSrc);
      if (src) {
        items.push(
          this.buildItem({
            url: src,
            type: 'audio',
            mimeType: '',
            pageUrl,
            pageTitle,
            now,
          })
        );
      }
      el.querySelectorAll('source').forEach((s) => {
        const ssrc = this.resolveSrc(s.src);
        if (ssrc) {
          items.push(
            this.buildItem({
              url: ssrc,
              type: 'audio',
              mimeType: s.type,
              pageUrl,
              pageTitle,
              now,
            })
          );
        }
      });
    });

    // --- IMG ---
    document.querySelectorAll('img').forEach((el) => {
      // En yüksek çözünürlüğü seç: srcset > src
      let best: string | null = null;
      if (el.srcset) {
        best = bestFromSrcset(el.srcset);
      }
      const src = best ?? this.resolveSrc(el.src, el.currentSrc);
      if (src) {
        items.push(
          this.buildItem({
            url: src,
            type: 'image',
            mimeType: '',
            pageUrl,
            pageTitle,
            now,
            width: el.naturalWidth || el.width || undefined,
            height: el.naturalHeight || el.height || undefined,
            thumbnailUrl: el.src || undefined,
          })
        );
      }
    });

    // --- PICTURE ---
    document.querySelectorAll('picture source').forEach((el) => {
      const s = el as HTMLSourceElement;
      let src: string | null = null;
      if (s.srcset) {
        src = bestFromSrcset(s.srcset);
      } else if (s.src) {
        src = this.resolveSrc(s.src);
      }
      if (src) {
        items.push(
          this.buildItem({
            url: src,
            type: 'image',
            mimeType: s.type,
            pageUrl,
            pageTitle,
            now,
          })
        );
      }
    });

    // --- data-src (lazy loading) ---
    document.querySelectorAll('[data-src]').forEach((el) => {
      const dataSrc = el.getAttribute('data-src');
      if (!dataSrc) return;
      const resolved = this.resolveSrc(dataSrc);
      if (!resolved) return;
      const mediaType =
        extensionToMediaType(resolved) ??
        (el.tagName === 'VIDEO' ? 'video' : 'image');
      items.push(
        this.buildItem({
          url: resolved,
          type: mediaType,
          mimeType: '',
          pageUrl,
          pageTitle,
          now,
        })
      );
    });

    // --- data-srcset (lazy loading) ---
    document.querySelectorAll('[data-srcset]').forEach((el) => {
      const ds = el.getAttribute('data-srcset');
      if (!ds) return;
      const src = bestFromSrcset(ds);
      if (!src) return;
      const resolved = this.resolveSrc(src);
      if (!resolved) return;
      items.push(
        this.buildItem({
          url: resolved,
          type: 'image',
          mimeType: '',
          pageUrl,
          pageTitle,
          now,
        })
      );
    });

    return items.filter((item) => isSafeUrl(item.url));
  }

  private resolveSrc(...candidates: (string | undefined | null)[]): string | null {
    for (const c of candidates) {
      if (!c) continue;
      // blob: URL'leri doğrudan indirilemez, DOM dedektöründen çıkar
      if (c.startsWith('blob:')) continue;
      if (c.startsWith('http')) return c;
      if (c.startsWith('//')) return 'https:' + c;
    }
    return null;
  }

  private buildItem(opts: {
    url: string;
    type: MediaItem['type'];
    mimeType: string;
    pageUrl: string;
    pageTitle: string;
    now: number;
    width?: number;
    height?: number;
    thumbnailUrl?: string;
  }): MediaItem {
    const { url, type, mimeType, pageUrl, pageTitle, now, width, height, thumbnailUrl } = opts;
    const id = urlToId(url);
    const detectedType = type ?? mimeToMediaType(mimeType) ?? extensionToMediaType(url) ?? type;
    return {
      id,
      url,
      type: detectedType,
      source: 'dom',
      filename: filenameFromUrl(url, `media_${id}`),
      mimeType,
      width: width && width > 0 ? width : undefined,
      height: height && height > 0 ? height : undefined,
      thumbnailUrl,
      pageUrl,
      pageTitle,
      detectedAt: now,
      downloadable: true,
    };
  }
}
