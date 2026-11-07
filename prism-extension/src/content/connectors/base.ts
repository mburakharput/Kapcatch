/**
 * Tüm bağlayıcıların uygulaması gereken temel arayüz.
 */

import type { MediaItem } from '../../shared/types';

export abstract class BaseConnector {
  protected videoTitle(video: HTMLVideoElement, pageTitle: string): string {
    const post = video.closest('article, [role="article"], [data-e2e="recommend-list-item-container"]');
    const caption = post?.querySelector(
      '[data-e2e="video-desc"], [data-ad-preview="message"], [data-testid="postText"], h1, h2'
    )?.textContent?.replace(/s+/g, ' ').trim();
    return caption || video.getAttribute('title') || video.getAttribute('aria-label') ||
      document.querySelector<HTMLMetaElement>('meta[property="og:title"]')?.content?.trim() ||
      document.querySelector('h1')?.textContent?.trim() || pageTitle;
  }

  /** Bu bağlayıcının ilgili URL'yi işleyip işlemeyeceğini döndürür */
  abstract matches(url: string): boolean;

  /** Sayfadan medya öğelerini döndürür */
  abstract detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]>;
}
