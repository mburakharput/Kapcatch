import { describe, it, expect, vi } from 'vitest';
import { viewportMedia } from '../../src/content/viewportMedia';
import { pageVideo } from '../../src/content/connectors/pageVideo';

describe('Ana akış görünür medyaları',()=>{
 it('aşağı ve yukarı kaydırıldığında görünür YouTube kartlarına geçer',()=>{
   document.body.innerHTML='<ytd-rich-item-renderer id="first"><a href="https://www.youtube.com/watch?v=abcdefghijk">İlk</a></ytd-rich-item-renderer><ytd-rich-item-renderer id="second"><a href="https://www.youtube.com/watch?v=12345678901">Sonraki</a></ytd-rich-item-renderer>';
   const first=document.getElementById('first')!;
   const second=document.getElementById('second')!;
   let down=false;
   const rect=(top:number)=>({top,bottom:top+100,left:0,right:200,width:200,height:100,x:0,y:top,toJSON(){}});
   vi.spyOn(first,'getBoundingClientRect').mockImplementation(()=>rect(down?-200:10));
   vi.spyOn(second,'getBoundingClientRect').mockImplementation(()=>rect(down?10:2000));
   const items=[pageVideo('https://www.youtube.com/watch?v=abcdefghijk','İlk')!,
     pageVideo('https://www.youtube.com/watch?v=12345678901','Sonraki')!];
   try {
     expect(viewportMedia(items,'https://www.youtube.com/')).toEqual([items[0]]);
     down=true;
     expect(viewportMedia(items,'https://www.youtube.com/')).toEqual([items[1]]);
     down=false;
     expect(viewportMedia(items,'https://www.youtube.com/')).toEqual([items[0]]);
     expect(viewportMedia(items,'https://www.youtube.com/watch?v=abcdefghijk')).toEqual(items);
   } finally {document.body.innerHTML='';}
 });
 it('görünür X gönderisinin alıntı videosunu da korur',()=>{
   document.body.innerHTML='<article><a href="https://x.com/sharer/status/100"></a><a href="https://x.com/author/status/200"></a></article>';
   const article=document.querySelector('article')!;
   vi.spyOn(article,'getBoundingClientRect').mockReturnValue({top:20,bottom:400,left:0,right:300,width:300,height:380} as DOMRect);
   try {
     const quote=pageVideo('https://x.com/author/status/200','Alıntı')!;
     const offscreen=pageVideo('https://x.com/other/status/300','Diğer')!;
     expect(viewportMedia([quote,offscreen],'https://x.com/home')).toEqual([quote]);
   } finally {document.body.innerHTML='';}
 });
});
