/**
 * Ağ İsteği ve Sayfa Verisi Gözlemcisi
 * YouTube, Twitter (X) gibi platformlardan çıkarılan zengin medya formatlarını toplar.
 */

import type { MediaItem } from '../../shared/types';
import {
  urlToId,
  filenameFromUrl,
  mimeToMediaType,
  extensionToMediaType,
  isSafeUrl,
  sanitizeFilename,
} from '../../shared/utils';

export class NetworkObserver {
  private collected: Map<string, MediaItem> = new Map();
  private started = false;

  start(): void {
    if (this.started) return;
    this.started = true;

    this.injectPageScript();

    // Sayfa içinden gelen özel medya mesajlarını dinle
    window.addEventListener('message', (event) => {
      if (event.source !== window || !event.data) return;

      // Temel XHR/fetch medya yakalama
      if (event.data.__prism === true) {
        this.handleCapturedUrl(event.data.url, event.data.mime ?? '');
      }

      // Sayfa içinden gelen gelişmiş veriler (YouTube, Twitter vb.)
      if (event.data.__prism_page_data === true) {
        this.handleAdvancedPageData(event.data.type, event.data.data);
      }
    });
  }

  getCollected(): MediaItem[] {
    return Array.from(this.collected.values());
  }

  private handleAdvancedPageData(type: string, data: any): void {
    const pageUrl = window.location.href;
    const pageTitle = document.title;
    const now = Date.now();

    // 1. YOUTUBE AKIŞLARI
    if (type === 'YOUTUBE_STREAMS' && data?.streams) {
      const videoTitle = data.title || pageTitle;

      for (const stream of data.streams) {
        let streamUrl = stream.url;

        // Cipher çözme denemesi (URLSearchParams)
        if (!streamUrl && (stream.signatureCipher || stream.cipher)) {
          try {
            const params = new URLSearchParams(stream.signatureCipher || stream.cipher);
            streamUrl = params.get('url') || undefined;
          } catch {}
        }

        if (!streamUrl || !isSafeUrl(streamUrl)) continue;

        const isAudio = stream.isAudioOnly;
        const quality = stream.qualityLabel || (stream.audioQuality ? stream.audioQuality.replace('AUDIO_QUALITY_', '') : '');
        const ext = isAudio ? (stream.mimeType.includes('mp4') ? 'm4a' : 'opus') : 'mp4';
        const typeLabel = isAudio ? 'Ses (M4A/Ses Dosyası)' : (stream.hasBoth ? `Video (${quality || 'Sesli'})` : `Video (${quality})`);

        const filename = `${sanitizeFilename(videoTitle)}_${quality || (isAudio ? 'audio' : 'video')}.${ext}`;
        const id = urlToId(streamUrl);

        this.collected.set(id, {
          id,
          url: streamUrl,
          type: isAudio ? 'audio' : 'video',
          source: 'connector',
          filename,
          mimeType: stream.mimeType?.split(';')[0] || (isAudio ? 'audio/mp4' : 'video/mp4'),
          sizeBytes: stream.contentLength ? parseInt(stream.contentLength, 10) : undefined,
          pageUrl,
          pageTitle,
          detectedAt: now,
          downloadable: true,
          label: `YouTube ${typeLabel}`,
        });
      }
    }

    // 2. TWITTER (X) VİDEOLARI
    if (type === 'TWITTER_VIDEO' && Array.isArray(data?.variants)) {
      data.variants.forEach((v: any, idx: number) => {
        if (!v.url || !isSafeUrl(v.url)) return;

        const bitrate = v.bitrate ? `${Math.round(v.bitrate / 1000)} kbps` : '';
        const id = urlToId(v.url);
        const filename = `${sanitizeFilename(pageTitle)}_twitter_${idx + 1}.mp4`;

        this.collected.set(id, {
          id,
          url: v.url,
          type: 'video',
          source: 'connector',
          filename,
          mimeType: 'video/mp4',
          pageUrl,
          pageTitle,
          detectedAt: now,
          downloadable: true,
          label: bitrate ? `X (Twitter) Video (${bitrate})` : 'X (Twitter) Video',
        });
      });
    }
  }

  private handleCapturedUrl(url: string, mime: string): void {
    if (!isSafeUrl(url)) return;

    // YouTube canlı akış URL'si (videoplayback)
    if (url.includes('googlevideo.com/videoplayback')) {
      try {
        const u = new URL(url);
        u.searchParams.delete('range'); // Tüm dosyayı tek parça indirmek için range'i temizle
        const cleanUrl = u.toString();
        const mimeParam = decodeURIComponent(u.searchParams.get('mime') || mime || '');
        const isAudio = mimeParam.startsWith('audio/');
        const id = urlToId(cleanUrl);

        if (!this.collected.has(id)) {
          const pageTitle = sanitizeFilename(document.title) || 'youtube_media';
          const ext = isAudio ? 'm4a' : 'mp4';
          this.collected.set(id, {
            id,
            url: cleanUrl,
            type: isAudio ? 'audio' : 'video',
            source: 'network',
            filename: `${pageTitle}_${isAudio ? 'audio' : 'video'}.${ext}`,
            mimeType: isAudio ? 'audio/mp4' : 'video/mp4',
            pageUrl: window.location.href,
            pageTitle: document.title,
            detectedAt: Date.now(),
            downloadable: true,
            label: isAudio ? 'YouTube Canlı Ses Akışı' : 'YouTube Video Akışı',
          });
        }
      } catch {}
      return;
    }

    if (this.collected.has(url)) return;

    const mediaType = mimeToMediaType(mime) ?? extensionToMediaType(url);
    if (!mediaType) return;

    const id = urlToId(url);
    const item: MediaItem = {
      id,
      url,
      type: mediaType,
      source: 'network',
      filename: filenameFromUrl(url, `media_${id}`),
      mimeType: mime,
      pageUrl: window.location.href,
      pageTitle: document.title,
      detectedAt: Date.now(),
      downloadable: true,
    };
    this.collected.set(id, item);
  }

  private injectPageScript(): void {
    const script = document.createElement('script');
    script.textContent = `(function() {
  function sendToExt(type, data) {
    window.postMessage({ __prism_page_data: true, type: type, data: data }, '*');
  }

  // 1. YouTube Oynatıcı Verisi
  function checkYouTube() {
    try {
      var player = document.getElementById('movie_player') || window.movie_player;
      var resp = player && player.getPlayerResponse ? player.getPlayerResponse() : window.ytInitialPlayerResponse;
      if (resp && resp.streamingData) {
        var streams = [];
        if (Array.isArray(resp.streamingData.formats)) {
          resp.streamingData.formats.forEach(function(f) {
            f.hasBoth = true;
            streams.push(f);
          });
        }
        if (Array.isArray(resp.streamingData.adaptiveFormats)) {
          resp.streamingData.adaptiveFormats.forEach(function(f) {
            if (f.mimeType && f.mimeType.indexOf('audio/') === 0) f.isAudioOnly = true;
            if (f.mimeType && f.mimeType.indexOf('video/') === 0) f.isVideoOnly = true;
            streams.push(f);
          });
        }
        if (streams.length > 0) {
          sendToExt('YOUTUBE_STREAMS', {
            title: (resp.videoDetails && resp.videoDetails.title) || document.title,
            streams: streams
          });
        }
      }
    } catch(e) {}
  }

  // 2. Twitter / X ve Genel JSON İsteklerini İnceleme
  function findTwitterVideos(obj) {
    if (!obj || typeof obj !== 'object') return;
    if (obj.video_info && Array.isArray(obj.video_info.variants)) {
      var mp4s = obj.video_info.variants.filter(function(v) {
        return v.content_type === 'video/mp4' && v.url;
      });
      if (mp4s.length > 0) {
        sendToExt('TWITTER_VIDEO', { variants: mp4s });
      }
    }
    for (var k in obj) {
      if (obj.hasOwnProperty(k) && typeof obj[k] === 'object') {
        findTwitterVideos(obj[k]);
      }
    }
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var args = arguments;
    return origFetch.apply(this, args).then(function(resp) {
      try {
        var ct = resp.headers.get('content-type') || '';
        if (ct.indexOf('application/json') !== -1) {
          resp.clone().json().then(function(data) {
            findTwitterVideos(data);
          }).catch(function() {});
        }
      } catch(e) {}
      return resp;
    });
  };

  // Temel XHR/fetch medya URL yakalama
  var MEDIA_MIME = /^(video|audio|image)\\//;
  var MEDIA_EXT = /\\.(mp4|webm|mkv|mov|mp3|ogg|wav|flac|aac|m4a|jpg|jpeg|png|gif|webp|avif|m3u8|mpd|ts)(\\?|$)/i;

  function report(url, mime) {
    if (!url) return;
    var isVideoPlayback = url.indexOf('googlevideo.com/videoplayback') !== -1;
    var isTwitterVideo = url.indexOf('video.twimg.com') !== -1;
    if (!isVideoPlayback && !isTwitterVideo && !MEDIA_MIME.test(mime) && !MEDIA_EXT.test(url.split('?')[0])) return;
    window.postMessage({ __prism: true, url: url, mime: mime }, '*');
  }

  var origOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function(method, url) {
    this.__prismUrl = url;
    return origOpen.apply(this, arguments);
  };
  var origSend = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.send = function() {
    this.addEventListener('readystatechange', function() {
      if (this.readyState === 4) {
        var mime = this.getResponseHeader('Content-Type') || '';
        report(this.__prismUrl, mime);
      }
    });
    return origSend.apply(this, arguments);
  };

  setInterval(checkYouTube, 2000);
  setTimeout(checkYouTube, 500);
})();`;
    (document.head || document.documentElement).appendChild(script);
    script.remove();
  }
}
