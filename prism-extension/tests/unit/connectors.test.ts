/**
 * Site Bağlayıcıları Birim Testleri
 */

import { describe, it, expect } from 'vitest';
import { ConnectorRegistry } from '../../src/content/connectors/registry';
import { YouTubeConnector } from '../../src/content/connectors/youtube';
import { InstagramConnector } from '../../src/content/connectors/instagram';
import { TikTokConnector } from '../../src/content/connectors/tiktok';
import { FacebookConnector } from '../../src/content/connectors/facebook';
import { TwitterConnector } from '../../src/content/connectors/twitter';
import { pageVideo } from '../../src/content/connectors/pageVideo';
import { directMediaExtension } from '../../src/shared/utils';
import { presentMedia } from '../../src/shared/mediaPresentation';
import { VimeoConnector } from '../../src/content/connectors/vimeo';
import { DailymotionConnector } from '../../src/content/connectors/dailymotion';
import { GenericConnector } from '../../src/content/connectors/generic';

describe('Sosyal medya sayfa adayları', () => {
  it('Google ve YouTube görsellerini eler, X gönderi fotoğraflarını korur', () => {
    const candidate = pageVideo('https://x.com/author/status/123', 'Gönderi')!;
    const image = {...candidate, type: 'image' as const, url: 'https://pbs.twimg.com/media/photo.jpg'};
    expect(presentMedia([image], 'https://www.google.com/')).toEqual([]);
    expect(presentMedia([image], 'https://www.youtube.com/')).toEqual([]);
    expect(presentMedia([image], 'https://x.com/home')).toEqual([image]);
    expect(presentMedia([{...image, source: 'dom'}], 'https://x.com/home')).toEqual([]);
  });

  it('YouTube ana akışında her videonun kendi adını ve kapağını kullanır', async () => {
    document.body.innerHTML = '<ytd-rich-item-renderer><a id="video-title-link" href="https://www.youtube.com/watch?v=dQw4w9WgXcQ" title="Video başlığı">Video başlığı</a><img src="https://example.org/avatar.jpg"></ytd-rich-item-renderer>';
    try {
      const items = await new YouTubeConnector().detect('https://www.youtube.com/', 'YouTube');
      expect(items).toHaveLength(1);
      expect(items[0]).toMatchObject({type:'video', label:'Video başlığı', thumbnailUrl:'https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg'});
    } finally {
      document.body.innerHTML = '';
    }
  });
  it('oynatılmamış kartları birleştirmez ve süreyi başlık yapmaz', async () => {
    document.body.innerHTML = [
      '<yt-lockup-view-model><a href="https://www.youtube.com/watch?v=dQw4w9WgXcQ">2:14:15</a>',
      '<h3><a href="https://www.youtube.com/watch?v=dQw4w9WgXcQ">Birinci video</a></h3></yt-lockup-view-model>',
      '<ytd-rich-item-renderer><a id="video-title-link" href="https://www.youtube.com/watch?v=abcdefghijk">İkinci video</a></ytd-rich-item-renderer>',
      '<ytm-shorts-lockup-view-model><a href="https://www.youtube.com/shorts/12345678901"><h3>Kısa video</h3></a></ytm-shorts-lockup-view-model>',
    ].join('');
    try {
      const items = presentMedia(await new YouTubeConnector().detect('https://www.youtube.com/', 'YouTube'), 'https://www.youtube.com/');
      expect(items.map(item=>item.label)).toEqual(['Birinci video','İkinci video','Kısa video']);
      expect(items.filter(item=>item.isShort)).toHaveLength(1);
      expect(items.every(item=>item.type==='video')).toBe(true);
    } finally {document.body.innerHTML='';}
  });
  it.each([true,false])('X alıntı videosunu algılar (kaynak bağlantısı %s)',async hasLink=>{
    document.body.innerHTML=[
      '<article><a href="https://x.com/sharer/status/100"><time>Şimdi</time></a>',
      '<div data-testid="tweetText">Paylaşan kişinin yorumu</div>',
      '<div role="link">',
      hasLink ? '<a href="https://x.com/original/status/200"><time>Önce</time></a>' : '',
      '<div data-testid="tweetText">Asıl videonun gönderi başlığı</div>',
      '<video poster="https://pbs.twimg.com/ext_tw_video_thumb/200/cover.jpg"></video></div></article>',
    ].join('');
    try {
      const items=await new TwitterConnector().detect('https://x.com/sharer/status/100','Gönderi');
      expect(items).toHaveLength(1);
      expect(items[0]).toMatchObject({
        type:'video',label:'Asıl videonun gönderi başlığı',
        pageUrl:hasLink ? 'https://x.com/original/status/200' : 'https://x.com/sharer/status/100',
        thumbnailUrl:'https://pbs.twimg.com/ext_tw_video_thumb/200/cover.jpg',
      });
    } finally {document.body.innerHTML='';}
  });
  it('YouTube Shorts kartına video başlığı ve kapağını ekler', async () => {
    const items = await new YouTubeConnector().detect(
      'https://www.youtube.com/shorts/dQw4w9WgXcQ', 'Örnek kısa video - YouTube'
    );
    expect(items.find(item => item.type === 'video')).toMatchObject({
      label: 'Örnek kısa video',
      thumbnailUrl: 'https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg',
    });
  });

  it.each([
    'https://www.instagram.com/reel/example/',
    'https://vm.tiktok.com/example/',
    'https://fb.watch/example/',
    'https://www.reddit.com/r/videos/comments/example/title/',
    'https://www.pinterest.com/pin/12345/',
    'https://clips.twitch.tv/example',
    'https://kick.com/example/clips/12345',
    'https://bsky.app/profile/example.bsky.social/post/example',
    'https://www.snapchat.com/spotlight/example',
    'https://t.me/example/12345',
    'https://www.bilibili.com/video/BVexample',
  ])('kalıcı gönderi bağlantısını aktarır: %s', url => {
    expect(pageVideo(url, 'Medya başlığı')).toMatchObject({pageUrl: url, type: 'video', pageTitle: 'Medya başlığı'});
  });

  it('SoundCloud parçasını ses olarak tanır', () => {
    expect(pageVideo('https://soundcloud.com/artist/track', 'Parça')?.type).toBe('audio');
    expect(pageVideo('https://soundcloud.com/artist', 'Profil')).toBeNull();
  });

  it('doğrudan medya dosyasını akış adresinden ayırır', () => {
    const item = pageVideo('https://bsky.app/profile/example.bsky.social/post/example', 'Başlık')!;
    const direct = {...item, downloadable: true};
    expect(directMediaExtension({...direct, url: 'https://cdn.example.org/media.mp4?token=example'})).toBe('mp4');
    expect(directMediaExtension({...direct, url: 'https://cdn.example.org/master.m3u8'})).toBeUndefined();
    expect(directMediaExtension({...direct, url: 'blob:https://example.org/example'})).toBeUndefined();
    expect(directMediaExtension(direct)).toBeUndefined();
  });

  it('X akışında video ve başlığı zaman damgasındaki gönderiye bağlar', async () => {
    document.body.innerHTML = `
      <article data-testid="tweet">
        <div role="link"><a href="https://x.com/quote/status/2"><time>Alıntı</time></a></div>
        <a role="link" href="https://x.com/author/status/123"><time>Şimdi</time></a>
        <div data-testid="tweetText">Akış videosunun başlığı</div>
        <video poster="https://pbs.twimg.com/ext_tw_video_thumb/123/pu/img/preview.jpg"></video>
        <img src="https://pbs.twimg.com/profile_images/123/avatar_normal.jpg">
        <img src="https://pbs.twimg.com/media/photo?format=png&amp;name=small">
      </article>`;
    try {
      const items = await new TwitterConnector().detect('https://x.com/home', 'Ana akış');
      expect(items).toHaveLength(2);
      expect(items[0]).toMatchObject({
        pageUrl: 'https://x.com/author/status/123', pageTitle: 'Akış videosunun başlığı',
        thumbnailUrl: 'https://pbs.twimg.com/ext_tw_video_thumb/123/pu/img/preview.jpg',
      });
      expect(items[1]).toMatchObject({
        type: 'image', label: 'Akış videosunun başlığı', filename: 'Akış videosunun başlığı.png',
        url: 'https://pbs.twimg.com/media/photo?format=png&name=orig',
        thumbnailUrl: 'https://pbs.twimg.com/media/photo?format=png&name=small',
      });
    } finally {
      document.body.innerHTML = '';
    }
  });
});

describe('ConnectorRegistry ve URL Eşleştirme', () => {
  const registry = new ConnectorRegistry();

  it('YouTube URL lerini doğru eşleştirir', () => {
    const c1 = registry.getConnector('https://www.youtube.com/watch?v=dQw4w9WgXcQ');
    const c2 = registry.getConnector('https://youtu.be/dQw4w9WgXcQ');
    expect(c1).toBeInstanceOf(YouTubeConnector);
    expect(c2).toBeInstanceOf(YouTubeConnector);
  });

  it('Instagram URL lerini doğru eşleştirir', () => {
    const c = registry.getConnector('https://www.instagram.com/p/C-example/');
    expect(c).toBeInstanceOf(InstagramConnector);
  });

  it('TikTok URL lerini doğru eşleştirir', () => {
    const c = registry.getConnector('https://www.tiktok.com/@user/video/123456789');
    expect(c).toBeInstanceOf(TikTokConnector);
  });

  it('Facebook URL lerini doğru eşleştirir', () => {
    const c = registry.getConnector('https://www.facebook.com/watch/?v=123456');
    expect(c).toBeInstanceOf(FacebookConnector);
  });

  it('X / Twitter URL lerini doğru eşleştirir', () => {
    const c1 = registry.getConnector('https://twitter.com/user/status/123456');
    const c2 = registry.getConnector('https://x.com/user/status/123456');
    expect(c1).toBeInstanceOf(TwitterConnector);
    expect(c2).toBeInstanceOf(TwitterConnector);
  });

  it('Vimeo URL lerini doğru eşleştirir', () => {
    const c = registry.getConnector('https://vimeo.com/123456789');
    expect(c).toBeInstanceOf(VimeoConnector);
  });

  it('Dailymotion URL lerini doğru eşleştirir', () => {
    const c = registry.getConnector('https://www.dailymotion.com/video/x8example');
    expect(c).toBeInstanceOf(DailymotionConnector);
  });

  it('Bilinmeyen siteler için GenericConnector a düşer', () => {
    const c = registry.getConnector('https://blog.ornek-site.com/yazi-1');
    expect(c).toBeInstanceOf(GenericConnector);
  });
});

describe('YouTubeConnector Tespit Davranışı', () => {
  const yt = new YouTubeConnector();

  it('Video kapağını ayrı görsel yerine video kartında gösterir', async () => {
    const items = await yt.detect('https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'Never Gonna Give You Up');
    expect(items.some(item => item.type === 'image')).toBe(false);
    expect(items.find(item => item.type === 'video')).toMatchObject({
      label: 'Never Gonna Give You Up',
      thumbnailUrl: 'https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg',
    });
  });
});
