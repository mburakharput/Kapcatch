import type { DownloadTask } from '../shared/types';
import { formatBytes } from '../shared/utils';

export function toolbarSummary(tasks: DownloadTask[], history: DownloadTask[]) {
  const active=tasks.filter(task=>['in_progress','pending','paused'].includes(task.status));
  if (!active.length) {
    const last=history[0];
    const status=last?.status==='completed' ? 'Tamamlandı' : last?.status==='failed' ? 'Başarısız' : 'İndirme bitti';
    return {
      title:last ? ['Kapcatch',status+' · '+last.filename,
        last.status==='completed' && last.bytesReceived>0 ? formatBytes(last.bytesReceived) : last.error || ''].filter(Boolean).join('\n') :
        'Kapcatch\nAktif indirme yok',
      badge:'',active:false,
    };
  }
  const lines=['Kapcatch · '+active.length+' aktif indirme'];
  for (const task of active.slice(0,3)) {
    const state=task.status==='paused' ? 'Devam onayı bekliyor' : task.status==='pending' ? 'Sırada' :
      task.phase==='processing' ? 'Birleştiriliyor / hazırlanıyor' : 'İndiriliyor';
    const percent=task.progressPercent != null ? Math.max(0,Math.min(100,task.progressPercent)) :
      task.totalBytes>0 ? Math.min(100,task.bytesReceived/task.totalBytes*100) : undefined;
    lines.push(task.filename.length>90 ? task.filename.slice(0,87)+'…' : task.filename);
    const details=[state];
    if(percent!=null)details.push('%'+Math.floor(percent));
    if(task.bytesReceived>0 || task.totalBytes>0)details.push(formatBytes(task.bytesReceived)+
      (task.totalBytes>0 ? ' / '+formatBytes(task.totalBytes) : ' indirildi'));
    if(task.speed && task.status==='in_progress')details.push(task.speed);
    if(task.eta && task.status==='in_progress' && task.phase!=='processing')details.push('Kalan '+task.eta);
    lines.push(details.join(' · '));
  }
  if(active.length>3)lines.push('+'+(active.length-3)+' indirme daha');
  const first=active[0];
  const progress=first.progressPercent;
  return {
    title:lines.join('\n'),
    badge:active.length===1 && progress!=null && first.status==='in_progress' ?
      Math.floor(Math.max(0,Math.min(100,progress)))+'%' : active.length>99 ? '99+' : String(active.length),
    active:true,
  };
}
