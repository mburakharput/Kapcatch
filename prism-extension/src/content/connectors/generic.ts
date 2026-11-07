/**
 * Genel bağlayıcı — özel bağlayıcısı olmayan siteler için.
 * Open Graph ve Twitter Card meta etiketlerini tarar.
 */

import { BaseConnector } from './base';
import type { MediaItem } from '../../shared/types';
import {
  urlToId,
  filenameFromUrl,
  mimeToMediaType,
  extensionToMediaType,
  isSafeUrl,
} from '../../shared/utils';

export class GenericConnector extends BaseConnector {
  matches(_url: string): boolean {
    // Her URL için çalışır — en düşük öncelik
    return true;
  }

  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    const og = this.getMetaContent('og:video') ?? this.getMetaContent('og:video:url');
    if (og && isSafeUrl(og)) {
      const mime =
        this.getMetaContent('og:video:type') ?? '';
      const type =
        mimeToMediaType(mime) ?? extensionToMediaType(og) ?? 'video';
      items.push(this.build(og, type, mime, pageUrl, pageTitle, now));
    }

    const ogImage = this.getMetaContent('og:image') ?? this.getMetaContent('og:image:url');
    if (ogImage && isSafeUrl(ogImage)) {
      const mime = this.getMetaContent('og:image:type') ?? '';
      items.push(this.build(ogImage, 'image', mime, pageUrl, pageTitle, now));
    }

    const twitterPlayer = this.getMetaContent('twitter:player:stream');
    if (twitterPlayer && isSafeUrl(twitterPlayer)) {
      const type = extensionToMediaType(twitterPlayer) ?? 'video';
      items.push(this.build(twitterPlayer, type, '', pageUrl, pageTitle, now));
    }

    return items;
  }

  private getMetaContent(property: string): string | null {
    return (
      document
        .querySelector<HTMLMetaElement>(`meta[property="${property}"]`)
        ?.content ??
      document
        .querySelector<HTMLMetaElement>(`meta[name="${property}"]`)
        ?.content ??
      null
    );
  }

  private build(
    url: string,
    type: MediaItem['type'],
    mimeType: string,
    pageUrl: string,
    pageTitle: string,
    now: number
  ): MediaItem {
    const id = urlToId(url);
    return {
      id,
      url,
      type,
      source: 'connector',
      filename: filenameFromUrl(url, `media_${id}`),
      mimeType,
      pageUrl,
      pageTitle,
      detectedAt: now,
      downloadable: true,
      label: 'Open Graph',
    };
  }
}
