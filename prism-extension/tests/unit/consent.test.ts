import { describe, it, expect, vi } from 'vitest';
import { pageVideo } from '../../src/content/connectors/pageVideo';
import { DownloadManager } from '../../src/background/downloadManager';
import { StorageService } from '../../src/background/storageService';
import { nativeMessenger } from '../../src/background/nativeMessenger';
import { DEFAULT_SETTINGS } from '../../src/shared/types';

describe('Passive page detection and explicit download consent',()=>{
 it.each(['https://www.youtube.com/watch?v=abc','https://youtube.com/shorts/abc','https://youtu.be/abc','https://x.com/user/status/123456','https://twitter.com/user/status/123456','https://vimeo.com/123'])('lists video page %s', url=>{
   const fetchSpy=vi.spyOn(globalThis,'fetch');
   expect(pageVideo(url,'Title')?.type).toBe('video');
   expect(fetchSpy).not.toHaveBeenCalled();fetchSpy.mockRestore();
 });
 it.each(['https://x.com/home','https://youtube.com/','https://notyoutube.com/watch?v=a'])('ignores non-video page %s',url=>expect(pageVideo(url,'Title')).toBeNull());
 it('rejects download without user confirmation before any side effect',async()=>{
   const storage=new StorageService();const save=vi.spyOn(storage,'saveDownload');
   const manager=new DownloadManager(storage);
   await expect(manager.startDownload({mediaItem:pageVideo('https://x.com/u/status/123','Title')!})).rejects.toThrow('İndir onayı');
   expect(save).not.toHaveBeenCalled();
 });
 it('uses the saved default folder without asking for an output directory', async () => {
   const storage = new StorageService();
   const folder = 'C:\\Downloads\\Kapcatch';
   vi.spyOn(storage, 'getSettings').mockResolvedValue({...DEFAULT_SETTINGS, folderMode: 'default', defaultFolder: folder});
   vi.spyOn(storage, 'saveDownload').mockResolvedValue(undefined);
   const validate = vi.spyOn(nativeMessenger, 'validateFolder').mockResolvedValue({path: folder});
   const start = vi.spyOn(nativeMessenger, 'startDownload').mockResolvedValue({id: 'motor-task'});
   try {
     const task = await new DownloadManager(storage).startDownload({
       mediaItem: pageVideo('https://x.com/u/status/123', 'Title')!, userConfirmed: true,
     });
     expect(validate).toHaveBeenCalledWith(folder);
     expect(start).toHaveBeenCalledWith(expect.objectContaining({outputDir: folder}));
     expect(task.motorTaskId).toBe('motor-task');
   } finally {
     validate.mockRestore();
     start.mockRestore();
   }
 });
});
