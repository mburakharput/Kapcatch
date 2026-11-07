/**
 * Bağlayıcı kayıt defteri — sitelere özel bağlayıcıları eşleştirir.
 */

import type { BaseConnector } from './base';
import { GenericConnector } from './generic';
import { YouTubeConnector } from './youtube';
import { InstagramConnector } from './instagram';
import { TikTokConnector } from './tiktok';
import { FacebookConnector } from './facebook';
import { TwitterConnector } from './twitter';
import { VimeoConnector } from './vimeo';
import { DailymotionConnector } from './dailymotion';

export class ConnectorRegistry {
  private connectors: BaseConnector[] = [
    new YouTubeConnector(),
    new InstagramConnector(),
    new TikTokConnector(),
    new FacebookConnector(),
    new TwitterConnector(),
    new VimeoConnector(),
    new DailymotionConnector(),
    new GenericConnector(), // En son genel fallback
  ];

  getConnector(pageUrl: string): BaseConnector | null {
    for (const c of this.connectors) {
      if (c.matches(pageUrl)) return c;
    }
    return null;
  }
}
