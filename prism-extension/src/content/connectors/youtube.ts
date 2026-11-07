/**
 * YouTube Bağlayıcısı
 * 
 * 1. Sayfa içi HTML scriptlerinden ytInitialPlayerResponse / streamingData ayrıştırır.
 * 2. Ses (M4A/WebM) ve Video formatlarını doğrudan indirilebilir olarak sunar.
 * 3. Kullanıcıyı yanıltan ham 'blob:' uyarısını kaldırır veya indirilebilir seçenekleri öne çıkarır.
 */

import { BaseConnector } from './base';
import { pageVideo } from './pageVideo';
import type { MediaItem } from '../../shared/types';
import { urlToId, sanitizeFilename, isSafeUrl } from '../../shared/utils';

export const YOUTUBE_CARD_SELECTOR = 'ytd-rich-item-renderer, ytd-video-renderer, ytd-grid-video-renderer, ' +
      'ytd-compact-video-renderer, ytd-playlist-video-renderer, ytd-reel-item-renderer, yt-lockup-view-model, ' +
      'ytm-shorts-lockup-view-model, yt-shorts-lockup-view-model';

export class YouTubeConnector extends BaseConnector {
  matches(url: string): boolean {
    return /^(https?:\/\/)?(www\.|m\.)?(youtube\.com|youtu\.be)\//i.test(url);
  }

  async detect(pageUrl: string, pageTitle: string): Promise<MediaItem[]> {
    const items: MediaItem[] = [];
    const now = Date.now();

    const url = new URL(pageUrl);
    const videoId = url.hostname === 'youtu.be'
      ? url.pathname.split('/')[1]
      : url.searchParams.get('v') || /^\/(?:shorts|live|embed)\/([\w-]+)/.exec(url.pathname)?.[1];
    const extracted = this.extractFromHtml();
    const title = document.querySelector('ytd-watch-metadata h1, ytd-video-primary-info-renderer h1')
      ?.textContent?.replace(/\s+/g, ' ').trim() ||
      document.querySelector('ytd-reel-video-renderer[is-active] #video-title')
        ?.textContent?.trim() ||
      extracted?.title ||
      document.querySelector<HTMLMetaElement>('meta[property="og:title"]')?.content ||
      pageTitle.replace(/\s+- YouTube$/, '');
    const thumbUrl = videoId && /^[\w-]{11}$/.test(videoId)
      ? `https://i.ytimg.com/vi/${videoId}/hqdefault.jpg` : undefined;
    const candidate = pageVideo(pageUrl, title);
    if (candidate) items.push({ ...candidate, thumbnailUrl: thumbUrl });

    // Card links exist before playback. Inspect all cards, including Shorts shelves.
    const cleanTitle = (value: string | null | undefined) => {
      const text = value?.replace(/\s+/g, ' ').trim();
      return text && !/^(?:[0-9]+:)*[0-9]{1,2}$/.test(text) ? text : undefined;
    };
    for (const link of document.querySelectorAll<HTMLAnchorElement>('a[href*="/watch?"], a[href*="/shorts/"]')) {
      const href = new URL(link.href);
      if (!['www.youtube.com', 'youtube.com', 'm.youtube.com'].includes(href.hostname)) continue;
      const shortId = /^\/shorts\/([\w-]{11})/.exec(href.pathname)?.[1];
      const id = href.searchParams.get('v') || shortId;
      if (!id || !/^[\w-]{11}$/.test(id)) continue;
      const card = link.closest(YOUTUBE_CARD_SELECTOR) || link.closest('h3')?.parentElement || link.parentElement;
      const heading = card?.querySelector('h3, [role="heading"], #video-title, #video-title-link, ' +
        '.yt-lockup-metadata-view-model__title, .shortsLockupViewModelHostMetadataTitle');
      const cardTitle = cleanTitle(heading?.getAttribute('title')) || cleanTitle(heading?.textContent) ||
        cleanTitle(link.getAttribute('title')) || cleanTitle(link.textContent) ||
        cleanTitle(link.getAttribute('aria-label'));
      if (!cardTitle) continue;
      const address = shortId ? `https://www.youtube.com/shorts/${id}` : `https://www.youtube.com/watch?v=${id}`;
      const entry = pageVideo(address, cardTitle);
      if (entry && !items.some(item => item.type === 'video' &&
          (item.id === entry.id || item.pageUrl.includes(id)))) {
        items.push({...entry, isShort:!!shortId, thumbnailUrl: `https://i.ytimg.com/vi/${id}/hqdefault.jpg`});
      }
    }

    // 3. Sayfa HTML'indeki <script> etiketlerinden streamingData çıkarma
    if (extracted) {

      // A. Birleşik Formatlar (Ses + Video bir arada)
      for (const fmt of extracted.formats) {
        const directUrl = this.getFormatUrl(fmt);
        if (directUrl && isSafeUrl(directUrl)) {
          const quality = fmt.qualityLabel || `${fmt.height}p` || '360p';
          items.push({
            id: urlToId(directUrl),
            url: directUrl,
            type: 'video',
            source: 'connector',
            filename: `${sanitizeFilename(title)}_${quality}.mp4`,
            mimeType: 'video/mp4',
            sizeBytes: fmt.contentLength ? parseInt(fmt.contentLength, 10) : undefined,
            width: fmt.width,
            height: fmt.height,
            pageUrl,
            pageTitle: title,
            detectedAt: now,
            downloadable: true,
            label: title,
            thumbnailUrl: thumbUrl,
          });
        }
      }

      // B. Ses Akışları (Kullanıcının özellikle istediği SES indirme)
      for (const fmt of extracted.adaptiveFormats) {
        const isAudio = fmt.mimeType && fmt.mimeType.startsWith('audio/');
        if (!isAudio) continue;

        const directUrl = this.getFormatUrl(fmt);
        if (directUrl && isSafeUrl(directUrl)) {
          const isM4a = fmt.mimeType.includes('mp4');
          const ext = isM4a ? 'm4a' : 'opus';
          const audioQuality = fmt.audioQuality ? fmt.audioQuality.replace('AUDIO_QUALITY_', '') : 'HQ';

          items.push({
            id: urlToId(directUrl),
            url: directUrl,
            type: 'audio',
            source: 'connector',
            filename: `${sanitizeFilename(title)}_${audioQuality}.${ext}`,
            mimeType: isM4a ? 'audio/mp4' : 'audio/webm',
            sizeBytes: fmt.contentLength ? parseInt(fmt.contentLength, 10) : undefined,
            pageUrl,
            pageTitle: title,
            detectedAt: now,
            downloadable: true,
            label: title,
            thumbnailUrl: thumbUrl,
          });
        }
      }

      // C. Yüksek Çözünürlüklü Video Akışları (1080p, 720p vs.)
      for (const fmt of extracted.adaptiveFormats) {
        const isVideo = fmt.mimeType && fmt.mimeType.startsWith('video/mp4');
        if (!isVideo) continue;

        const directUrl = this.getFormatUrl(fmt);
        if (directUrl && isSafeUrl(directUrl)) {
          const quality = fmt.qualityLabel || `${fmt.height}p` || 'HD';
          items.push({
            id: urlToId(directUrl),
            url: directUrl,
            type: 'video',
            source: 'connector',
            filename: `${sanitizeFilename(title)}_${quality}.mp4`,
            mimeType: 'video/mp4',
            sizeBytes: fmt.contentLength ? parseInt(fmt.contentLength, 10) : undefined,
            width: fmt.width,
            height: fmt.height,
            pageUrl,
            pageTitle: title,
            detectedAt: now,
            downloadable: true,
            label: title,
            thumbnailUrl: thumbUrl,
          });
        }
      }
    }

    return items;
  }

  private getFormatUrl(fmt: any): string | null {
    // Sadece doğrudan geçerli URL içeren formatları döndür
    // signatureCipher içeren formatlar deşifre edilmediğinde 403 Forbidden verir
    if (fmt.url) {
      try {
        const u = new URL(fmt.url);
        u.searchParams.delete('range');
        return u.toString();
      } catch {
        return fmt.url;
      }
    }
    return null;
  }

  private extractFromHtml(): { title: string; formats: any[]; adaptiveFormats: any[] } | null {
    try {
      const scripts = document.querySelectorAll('script');
      for (let i = 0; i < scripts.length; i++) {
        const text = scripts[i].textContent || '';
        if (text.includes('ytInitialPlayerResponse') && text.includes('streamingData')) {
          // JSON objesini yakala
          const startIdx = text.indexOf('ytInitialPlayerResponse');
          const braceIdx = text.indexOf('{', startIdx);
          if (braceIdx !== -1) {
            // Dengeli süslü parantez ayrıştırıcı
            let depth = 0;
            let endIdx = -1;
            for (let j = braceIdx; j < text.length; j++) {
              if (text[j] === '{') depth++;
              else if (text[j] === '}') {
                depth--;
                if (depth === 0) {
                  endIdx = j;
                  break;
                }
              }
            }
            if (endIdx !== -1) {
              const jsonStr = text.substring(braceIdx, endIdx + 1);
              const data = JSON.parse(jsonStr);
              if (data && data.streamingData) {
                return {
                  title: data.videoDetails?.title || document.title,
                  formats: data.streamingData.formats || [],
                  adaptiveFormats: data.streamingData.adaptiveFormats || [],
                };
              }
            }
          }
        }
      }
    } catch (e) {
      // Sessizce devam et
    }
    return null;
  }
}
