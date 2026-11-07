import { useState } from 'react';
import type { MediaItem } from '../../shared/types';
import { isSafeUrl } from '../../shared/utils';

export function MediaPreview({ item, imageClass, fallbackClass }: {
  item: MediaItem;
  imageClass: string;
  fallbackClass: string;
}) {
  const source = item.thumbnailUrl || (item.type === 'image' ? item.url : '');
  const [failedSource, setFailedSource] = useState('');
  if (source && source !== failedSource && isSafeUrl(source)) {
    return <img src={source} className={imageClass} alt="" loading="lazy"
      decoding="async" referrerPolicy="no-referrer" onError={() => setFailedSource(source)} />;
  }
  return <span className={fallbackClass} aria-hidden="true">
    {item.type === 'video' ? '▶' : item.type === 'audio' ? '♪' : '🖼'}
  </span>;
}
