import { describe, it, expect } from 'vitest';
import { toolbarSummary } from '../../src/background/toolbarPreview';
import type { DownloadTask } from '../../src/shared/types';

const active: DownloadTask={
 id:'task',mediaId:'media',url:'https://example.org/video',
 filename:'Gönderi başlığı.mp4',status:'in_progress',startedAt:1,
 bytesReceived:1024*1024*50,totalBytes:1024*1024*100,
 progressPercent:50,speed:'10 MiB/s',eta:'00:05',phase:'video',
};

describe('Simge üzerindeki indirme özeti',()=>{
 it('ad, boyut, yüzde, hız ve kalan süreyi gösterir',()=>{
   const summary=toolbarSummary([active],[]);
   expect(summary.title).toContain('Gönderi başlığı.mp4');
   expect(summary.title).toContain('50.0 MB / 100.0 MB');
   expect(summary.title).toContain('%50');
   expect(summary.title).toContain('Kalan 00:05');
   expect(summary.badge).toBe('50%');
 });
 it('indirme bitince yüzde rozetini kaldırır ve sonucu gösterir',()=>{
   const summary=toolbarSummary([],[{...active,status:'completed'}]);
   expect(summary.title).toContain('Tamamlandı');
   expect(summary.badge).toBe('');
   expect(summary.active).toBe(false);
 });
 it('birden fazla indirmeyi sayar ve listeyi sınırlar',()=>{
   const summary=toolbarSummary([active,{...active,id:'2'},{...active,id:'3'},{...active,id:'4'}],[]);
   expect(summary.badge).toBe('4');
   expect(summary.title).toContain('+1 indirme daha');
 });
});
