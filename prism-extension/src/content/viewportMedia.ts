import type { MediaItem } from '../shared/types';
import { YOUTUBE_CARD_SELECTOR } from './connectors/youtube';

function postKey(address: string): string | undefined {
  try {
    const url=new URL(address);
    const host=url.hostname.replace(/^(www|m|mobile)\./,'');
    if(host==='youtube.com' || host==='youtu.be') {
      const id=host==='youtu.be' ? url.pathname.split('/')[1] :
        url.searchParams.get('v') || /^\/(?:shorts|live|embed)\/([^/]+)/.exec(url.pathname)?.[1];
      return id ? 'youtube:'+id : undefined;
    }
    if(host==='x.com' || host==='twitter.com') {
      const id=/\/status\/([0-9]+)/.exec(url.pathname)?.[1];
      return id ? 'x:'+id : undefined;
    }
  } catch { /* A malformed page link is not a media identity. */ }
}

function visible(element: Element): boolean {
  const rect=element.getBoundingClientRect();
  return rect.width>0 && rect.height>0 && rect.bottom>0 && rect.right>0 &&
    rect.top<window.innerHeight && rect.left<window.innerWidth;
}

/** Home feeds follow the current viewport. Permalinks retain their full post collection. */
export function viewportMedia(items: MediaItem[], pageUrl: string): MediaItem[] {
  const url=new URL(pageUrl);
  const host=url.hostname.replace(/^(www|m|mobile)\./,'');
  const youtube=host==='youtube.com' && url.pathname==='/';
  const x=(host==='x.com' || host==='twitter.com') && /^\/(?:home)?\/?$/.test(url.pathname);
  if(!youtube && !x)return items;
  const keys=new Set<string>();
  const cards=document.querySelectorAll(x ? 'article' : YOUTUBE_CARD_SELECTOR);
  for(const card of cards) {
    if(!visible(card))continue;
    for(const link of card.querySelectorAll<HTMLAnchorElement>('a[href]')) {
      const key=postKey(link.href);
      if(key)keys.add(key);
    }
  }
  return items.filter(item=>{
    const key=postKey(item.pageUrl) || postKey(item.url);
    return !!key && keys.has(key);
  });
}
