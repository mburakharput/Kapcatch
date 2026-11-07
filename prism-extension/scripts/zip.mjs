import AdmZip from 'adm-zip';
import { existsSync, mkdirSync } from 'fs';
import { resolve } from 'path';

const distDir = resolve(process.cwd(), 'dist');
const outDir = resolve(process.cwd(), 'release');

if (!existsSync(distDir)) {
  console.error('dist klasörü bulunamadı!');
  process.exit(1);
}

if (!existsSync(outDir)) {
  mkdirSync(outDir, { recursive: true });
}

const zip = new AdmZip();
zip.addLocalFolder(distDir);
const zipPath = resolve(outDir, 'prism-download-manager-v0.1.0.zip');
zip.writeZip(zipPath);

console.log(`Zip paketi başarıyla oluşturuldu: ${zipPath}`);
