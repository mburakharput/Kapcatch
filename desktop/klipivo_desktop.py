"""KLIPIVO Windows desktop shell and user-approved browser extension pairing.

No browser changes are made automatically: the user explicitly chooses browsers,
loads the included unpacked extension, and supplies each browser's resulting ID.
"""
import json
import os
import re
import subprocess
import sys
import threading
from urllib.parse import urlsplit
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.request import Request, urlopen
from urllib.error import HTTPError

X_HOSTS = {'x.com', 'www.x.com', 'mobile.x.com', 'twitter.com', 'www.twitter.com', 'mobile.twitter.com'}
TASK_STATES = {
    'awaiting_confirmation': 'Onay bekliyor', 'pending': 'Sırada', 'downloading': 'İndiriliyor',
    'processing': 'İşleniyor', 'completed': 'Tamamlandı', 'failed': 'Başarısız', 'cancelled': 'İptal edildi',
}
HOST = 'com.prism.manager'
HOST_RE = re.compile(r'^[a-p]{32}$')
PORT = int(os.environ.get('KLIPIVO_PORT', '9999'))
BASE = f'http://127.0.0.1:{PORT}'
TOKEN = Path(os.environ.get('KLIPIVO_HOME', str(Path.home() / '.prism'))) / 'engine-token'
ROOT = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent
EXT = ROOT / 'extension'
MOTOR = ROOT / 'prism-motor.exe'
NATIVE = ROOT / 'prism-native-host.exe'
BRAND_ICON = Path(getattr(sys, '_MEIPASS', ROOT)) / 'branding' / 'kapcatch.png'
SETTINGS_PATH = Path(os.environ.get('APPDATA', str(Path.home()))) / 'KLIPIVO' / 'desktop.json'


def read_settings():
    try:
        return json.loads(SETTINGS_PATH.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def write_settings(data):
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')


def api(route, payload=None):
    if not route.startswith('/api/'):
        raise ValueError('Geçersiz API adresi')
    token = TOKEN.read_text(encoding='ascii').strip()
    body = json.dumps(payload).encode('utf-8') if payload is not None else None
    req = Request(BASE + route, data=body, headers={'X-Prism-Token': token, 'Content-Type': 'application/json'}, method='POST' if body is not None else 'GET')
    try:
        with urlopen(req, timeout=65 if route == '/api/formats' else 8) as result:
            return json.load(result)
    except HTTPError as exc:
        if route == '/api/formats' and exc.code == 404:
            raise RuntimeError('Çalışan motor eski. Eski motoru kapatıp güncel uygulamayı açın.') from exc
        try:
            detail = json.loads(exc.read(4096)).get('detail')
        except (ValueError, AttributeError):
            detail = None
        raise RuntimeError(detail if isinstance(detail, str) else f'Motor hatası ({exc.code})') from exc


def pair_browser(browser, extension_id):
    """Registers only user-requested browser origin; no force-install policy."""
    if browser not in ('Chrome', 'Edge'):
        raise ValueError('Desteklenmeyen tarayıcı')
    if not HOST_RE.fullmatch(extension_id):
        raise ValueError('Eklenti kimliği 32 küçük harften (a-p) oluşmalı')
    if not NATIVE.is_file():
        raise FileNotFoundError('prism-native-host.exe kurulmamış')
    import winreg  # Windows only
    current = {}
    manifest_path = ROOT / (HOST + '.json')
    if manifest_path.is_file():
        try:
            current = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError):
            pass
    origins = set(current.get('allowed_origins', []))
    origins.add(f'chrome-extension://{extension_id}/')
    new_data = {
        'name': HOST, 'description': 'Kapcatch native messaging host', 'type': 'stdio',
        'path': str(NATIVE), 'allowed_origins': sorted(origins)
    }
    manifest_path.write_text(json.dumps(new_data, ensure_ascii=False, indent=2), encoding='utf-8')
    reg_path = f'Software\\{ "Google\\Chrome" if browser == "Chrome" else "Microsoft\\Edge"}\\NativeMessagingHosts\\{HOST}'
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, '', 0, winreg.REG_SZ, str(manifest_path))
    return manifest_path


class Desktop(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Kapcatch — İndirme Merkezi')
        self.geometry('1060x690')
        self.minsize(800, 615)
        self.configure(bg='#f3f5f9')
        self.settings = read_settings()
        self.tasks = {}
        self.detected_media = {}
        self._ui()
        self.after(300, self.refresh)
        self.after(500, self.start_motor)
        self.after(2500, self.refresh_tasks)

    def _ui(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        self.option_add('*Font', 'SegoeUI 10')
        style.configure('.', font=('Segoe UI', 10), background='#f1f5f9', foreground='#17233a')
        style.configure('Card.TFrame', background='white')
        style.configure('Card.TLabel', background='white')
        style.configure('Muted.TLabel', foreground='#52627a')
        style.configure('TButton', padding=(12, 8), borderwidth=0)
        style.configure('Accent.TButton', background='#275ce7', foreground='white')
        style.map('Accent.TButton', background=[('disabled', '#64748b'), ('active', '#1947c2')])
        style.configure('Treeview', rowheight=32, fieldbackground='white', background='white')
        style.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'), padding=(8, 7))
        style.configure('TEntry', padding=7)
        style.configure('TCombobox', padding=6)

        rail = tk.Frame(self, bg='#111d34', width=180, padx=14, pady=24)
        rail.pack(side='left', fill='y')
        rail.pack_propagate(False)
        self.brand_icon = tk.PhotoImage(file=str(BRAND_ICON))
        self.iconphoto(True, self.brand_icon)
        self.sidebar_icon = self.brand_icon.subsample(8)
        tk.Label(rail, text='Kapcatch', image=self.sidebar_icon, compound='left',
                 bg='#111d34', fg='white', font=('Segoe UI', 17, 'bold')).pack(anchor='w')
        tk.Label(rail, text='WINDOWS', bg='#111d34', fg='#9ab4ec', font=('Segoe UI', 9, 'bold')).pack(anchor='w', pady=(0, 27))
        main = ttk.Frame(self, padding=(24, 18))
        main.pack(side='left', fill='both', expand=True)
        heading = ttk.Frame(main)
        heading.pack(fill='x', pady=(0, 14))
        self.page_title = ttk.Label(heading, font=('Segoe UI', 20, 'bold'))
        self.page_title.pack(side='left')
        self.state_label = ttk.Label(heading, text='Motor kontrol ediliyor', style='Muted.TLabel')
        self.state_label.pack(side='right')
        self.pages = {}
        self.nav = {}
        for title in ('İndirme Merkezi', 'Kuyruk', 'Geçmiş', 'Tarayıcılar'):
            self.pages[title] = ttk.Frame(main)
            button = tk.Button(rail, text=title, anchor='w', relief='flat', bd=0, padx=10, pady=9,
                               bg='#111d34', fg='white', activebackground='#28416c', activeforeground='white',
                               command=lambda name=title: self.show_page(name))
            button.pack(fill='x', pady=2)
            self.nav[title] = button
        ttk.Button(rail, text='Motoru başlat', command=self.start_motor).pack(side='bottom', fill='x')
        home = self.pages['İndirme Merkezi']
        ttk.Label(home, text='Bir medya bağlantısı ekleyin ve kaydetme seçeneklerini belirleyin.',
                  style='Muted.TLabel').pack(anchor='w', pady=(0, 14))
        card = ttk.Frame(home, style='Card.TFrame', padding=16)
        card.pack(fill='x', pady=(0, 12))
        ttk.Label(card, text='Medya bağlantısı', style='Card.TLabel', font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        line = ttk.Frame(card, style='Card.TFrame')
        line.pack(fill='x', pady=(8, 0))
        self.url_var = tk.StringVar()
        ttk.Entry(line, textvariable=self.url_var).pack(side='left', fill='x', expand=True)
        self.inspect_button = ttk.Button(line, text='Biçimleri bul', command=self.inspect_formats)
        self.inspect_button.pack(side='left', padx=(8, 0))

        ttk.Label(home, text='Algılanan medya', font=('Segoe UI', 11, 'bold')).pack(anchor='w', pady=(0, 5))
        self.detected = ttk.Combobox(home, state='disabled', width=25)
        self.detected.set('Bağlantı incelendiğinde medya başlığı burada görünür.')
        self.detected.pack(fill='x', pady=(0, 12))
        self.detected.bind('<<ComboboxSelected>>', self.select_detected)
        options = ttk.Frame(home)
        options.pack(fill='x')
        self.media_var = tk.StringVar(value='Video')
        self.format_var = tk.StringVar(value='MP4')
        self.quality_var = tk.StringVar(value='Otomatik')
        self.heights = {}
        self.formats_url = None
        self.submitting = False
        for column, (label, var, values) in enumerate((
            ('Medya', self.media_var, ('Video', 'Ses', 'Görsel', 'Galeri')),
            ('Dosya biçimi', self.format_var, ('MP4', 'MKV', 'WEBM')),
            ('Çözünürlük', self.quality_var, ('Otomatik',))
        )):
            options.columnconfigure(column, weight=1, uniform='options')
            ttk.Label(options, text=label).grid(row=0, column=column, sticky='w', padx=(0, 8))
            box = ttk.Combobox(options, textvariable=var, values=values, state='readonly', width=12)
            box.grid(row=1, column=column, sticky='ew', padx=(0, 8), pady=(4, 0))
            if column == 1:
                self.format_box = box
            if column == 2:
                self.quality_box = box

        ttk.Label(home, text='Kayıt klasörü', font=('Segoe UI', 11, 'bold')).pack(anchor='w', pady=(16, 5))
        folder = ttk.Frame(home)
        folder.pack(fill='x')
        self.folder_var = tk.StringVar(value=self.settings.get('download_dir', str(Path.home() / 'Downloads')))
        ttk.Entry(folder, textvariable=self.folder_var).pack(side='left', fill='x', expand=True)
        ttk.Button(folder, text='Klasör seç…', command=self.pick_folder).pack(side='left', padx=(8, 0))
        actions = ttk.Frame(home)
        actions.pack(fill='x', pady=(16, 6))
        self.download_button = ttk.Button(actions, text='İndir', style='Accent.TButton', command=self.download_url)
        self.download_button.pack(side='right')
        self.download_status = ttk.Label(home, text='İndirme, İndir düğmesine bastığınızda başlar.', style='Muted.TLabel')
        self.download_status.pack(fill='x')
        self.download_status.bind('<Configure>', lambda event: self.download_status.configure(wraplength=event.width))
        self.url_var.trace_add('write', self.clear_formats)
        self.media_var.trace_add('write', self.update_options)
        self.update_options()

        self.tables = {}
        for title in ('Kuyruk', 'Geçmiş'):
            page = self.pages[title]
            description = ('Tarayıcı ve masaüstünden başlatılan etkin indirmeler.' if title == 'Kuyruk'
                           else 'Tamamlanan, iptal edilen ve başarısız indirmeler.')
            ttk.Label(page, text=description, style='Muted.TLabel').pack(anchor='w', pady=(0, 10))
            frame = ttk.Frame(page)
            frame.pack(fill='both', expand=True)
            table = ttk.Treeview(frame, columns=('status', 'progress', 'name'), show='headings')
            for key, label, width in (('status', 'Durum', 125), ('progress', 'İlerleme', 75),
                                      ('name', 'Dosya / bağlantı', 240)):
                table.heading(key, text=label)
                table.column(key, width=width, minwidth=70, stretch=key == 'name')
            scroll = ttk.Scrollbar(frame, orient='vertical', command=table.yview)
            table.configure(yscrollcommand=scroll.set)
            scroll.pack(side='right', fill='y')
            table.pack(fill='both', expand=True)
            table.bind('<<TreeviewSelect>>', lambda event, t=table: self.task_detail(t))
            self.tables[title] = table
        self.queue_status = ttk.Label(self.pages['Kuyruk'], style='Muted.TLabel')
        self.queue_status.pack(anchor='w', pady=(8, 0))
        for title, table in self.tables.items():
            detail = ttk.Label(self.pages[title], style='Muted.TLabel')
            detail.pack(fill='x', pady=(6, 0))
            detail.bind('<Configure>', lambda event, w=detail: w.configure(wraplength=event.width))
            table.detail = detail

        browsers = self.pages['Tarayıcılar']
        guide = ttk.Label(browsers, text='Eklentiler sayfasını açın. Geliştirici modunu açıp '
                          'Paketlenmemiş öğe yükle ile Kapcatch eklenti klasörünü seçin. '
                          'Ardından tarayıcının gösterdiği kimliği aşağıya yapıştırın.', style='Muted.TLabel')
        guide.pack(fill='x', pady=(0, 10))
        guide.bind('<Configure>', lambda event: guide.configure(wraplength=event.width))
        for browser, uri in [('Chrome', 'chrome://extensions'), ('Edge', 'edge://extensions')]:
            frame = ttk.Frame(browsers, style='Card.TFrame', padding=13)
            frame.pack(fill='x', pady=(0, 10))
            ttk.Label(frame, text=browser, style='Card.TLabel', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
            line = ttk.Frame(frame, style='Card.TFrame')
            line.pack(fill='x', pady=6)
            ttk.Button(line, text='Eklentileri aç', command=lambda b=browser, u=uri: self.open_browser(b, u)).pack(side='left')
            ttk.Button(line, text='Klasör yolunu kopyala', command=self.copy_extension_path).pack(side='left', padx=8)
            v = tk.StringVar(value=self.settings.get(f'{browser.lower()}_id', ''))
            line = ttk.Frame(frame, style='Card.TFrame')
            line.pack(fill='x')
            ttk.Label(line, text='Eklenti kimliği', style='Card.TLabel').pack(side='left', padx=(0, 8))
            ttk.Entry(line, textvariable=v, width=22).pack(side='left', fill='x', expand=True)
            ttk.Button(line, text='Bağla', style='Accent.TButton',
                       command=lambda b=browser, var=v: self.connect(b, var.get())).pack(side='left', padx=(8, 0))
        self.browser_status = ttk.Label(browsers, text='Bağlantıyı eklenti panelindeki motor göstergesinden kontrol edin.',
                                        style='Muted.TLabel')
        self.browser_status.pack(fill='x')
        self.browser_status.bind('<Configure>', lambda event: self.browser_status.configure(wraplength=event.width))
        self.show_page('İndirme Merkezi')

    def show_page(self, title):
        for name, page in self.pages.items():
            page.pack_forget()
            self.nav[name].configure(bg='#28416c' if name == title else '#111d34')
        self.page_title.configure(text=title)
        self.pages[title].pack(fill='both', expand=True)

    def clear_formats(self, *_):
        self.formats_url = None
        self.heights = {}
        self.quality_var.set('Otomatik')
        self.quality_box.configure(values=('Otomatik',))
        self.update_options()

    def select_detected(self, _event):
        url = list(self.detected_media)[self.detected.current()]
        self.url_var.set(url)
        self.show_formats(url, self.detected_media[url])

    def show_formats(self, url, data):
        self.formats_url = url
        for item in data.get('formats', []):
            label = f"{item['height']}p"
            if item.get('directMp4'):
                label += ' · MP4'
            self.heights[label] = item['height']
        self.quality_box.configure(values=('Otomatik', *self.heights))
        self.download_status.configure(text=f'{len(self.heights)} çözünürlük bulundu.' if self.heights
                                       else 'Kaynak video çözünürlüğü bildirmedi.')
        self.update_options()

    def update_options(self, *_):
        media = self.media_var.get()
        choices = {'Video': ('MP4', 'MKV', 'WEBM'), 'Ses': ('MP3', 'M4A')}.get(media, ())
        self.format_box.configure(values=choices, state='readonly' if choices else 'disabled')
        if self.format_var.get() not in choices:
            self.format_var.set(choices[0] if choices else '')
        self.quality_box.configure(state='readonly' if media == 'Video' and self.heights else 'disabled')
        url = self.url_var.get().strip()
        ready = url.startswith(('https://', 'http://')) and not self.submitting
        try:
            host = urlsplit(url).hostname
        except ValueError:
            ready, host = False, None
        if media == 'Video' and host in X_HOSTS:
            ready = ready and self.formats_url == url and bool(self.heights)
        self.download_button.configure(state='normal' if ready else 'disabled')

    def copy_extension_path(self):
        if not (EXT / 'manifest.json').is_file():
            self.browser_status.configure(text='Eklenti klasörü eksik. Tam Windows paketini kurun.')
            return
        self.clipboard_clear()
        self.clipboard_append(str(EXT))
        self.browser_status.configure(text='Klasör yolu kopyalandı. Tarayıcının klasör seçicisine yapıştırın.')

    def _on_ui(self, callback):
        self.after(0, callback)

    def _work(self, fn, callback):
        def runner():
            try:
                result = fn()
                self._on_ui(lambda: callback(result, None))
            except Exception as exc:
                msg = str(exc)
                self._on_ui(lambda: callback(None, msg))
        threading.Thread(target=runner, daemon=True).start()

    def inspect_formats(self):
        url = self.url_var.get().strip()
        if not url.startswith(('https://', 'http://')):
            self.download_status.configure(text='Geçerli bir video bağlantısı girin.')
            return
        self.clear_formats()
        self.inspect_button.configure(state='disabled')
        self.download_status.configure(text='Kaynağın sunduğu biçimler sorgulanıyor…')

        def done(data, error):
            self.inspect_button.configure(state='normal')
            if url != self.url_var.get().strip():
                self.download_status.configure(text='Yeni bağlantıyı inceleyebilirsiniz.')
                return
            if error:
                self.download_status.configure(text='Biçim bilgisi alınamadı. ' + error[:300])
                return
            self.detected_media[url] = data
            self.detected.configure(state='readonly', values=tuple(
                item.get('title') or address for address, item in self.detected_media.items()))
            self.detected.current(list(self.detected_media).index(url))
            self.show_formats(url, data)

        self._work(lambda: api('/api/formats', {'url': url}), done)

    def download_url(self):
        if self.download_button.instate(['disabled']):
            return
        url = self.url_var.get().strip()
        folder = Path(self.folder_var.get()).expanduser()
        if not self.folder_var.get().strip() or not folder.is_dir():
            self.download_status.configure(text='Geçerli bir kayıt klasörü seçin.')
            return
        media = {'Video': 'video', 'Ses': 'audio', 'Görsel': 'image', 'Galeri': 'carousel'}[self.media_var.get()]
        payload = {'url': url, 'page_url': url, 'user_confirmed': True, 'media_type': media,
                   'output_format': self.format_var.get().lower() or 'mp4', 'output_dir': str(folder.resolve()),
                   'max_height': self.heights.get(self.quality_var.get()) if media == 'video' else None}
        self.submitting = True
        self.update_options()
        self.download_status.configure(text='İndirme isteği gönderiliyor…')

        def done(result, error):
            self.submitting = False
            self.update_options()
            self.download_status.configure(text='İndirme başlatılamadı. ' + error[:300] if error
                                           else 'İndirme kuyruğa eklendi. İlerlemeyi Kuyruk ekranında görebilirsiniz.')

        self._work(lambda: api('/api/task', payload), done)

    def task_detail(self, table):
        selected = table.selection()
        task = self.tasks.get(selected[0], {}) if selected else {}
        table.detail.configure(text=task.get('error') or task.get('message') or task.get('output_file') or '')

    def refresh_tasks(self):
        def done(result, error):
            if error:
                self.queue_status.configure(text='Kuyruk bilgisi alınamadı. Motor bağlantısını kontrol edin.')
            elif isinstance(result, list):
                self.queue_status.configure(text='')
                self.tasks = {task['id']: task for task in result}
                for title, table in self.tables.items():
                    selected = table.selection()
                    table.delete(*table.get_children())
                    for task in reversed(result):
                        state = task.get('status')
                        if (title == 'Geçmiş') != (state in ('completed', 'failed', 'cancelled')):
                            continue
                        name = Path(task['output_file']).name if task.get('output_file') else task.get('url')
                        table.insert('', 'end', iid=task['id'], values=(
                            TASK_STATES.get(state, state), f"%{float(task.get('progress') or 0):.0f}", name))
                    for task_id in selected:
                        if table.exists(task_id):
                            table.selection_add(task_id)
                    self.task_detail(table)
            self.after(2000, self.refresh_tasks)

        self._work(lambda: api('/api/tasks'), done)

    def open_browser(self, browser, uri):
        try:
            if browser == 'Chrome':
                candidates = [Path(os.environ.get('PROGRAMFILES', '')) / 'Google/Chrome/Application/chrome.exe',
                              Path(os.environ.get('PROGRAMFILES(X86)', '')) / 'Google/Chrome/Application/chrome.exe',
                              Path(os.environ.get('LOCALAPPDATA', '')) / 'Google/Chrome/Application/chrome.exe']
            else:
                candidates = [Path(os.environ.get('PROGRAMFILES(X86)', '')) / 'Microsoft/Edge/Application/msedge.exe',
                              Path(os.environ.get('PROGRAMFILES', '')) / 'Microsoft/Edge/Application/msedge.exe']
            binary = next((str(p) for p in candidates if p.is_file()), None)
            if not binary:
                messagebox.showwarning('Tarayıcı yok', f'{browser} bulunamadı. Tarayıcıyı açıp {uri} adresine git.')
                return
            subprocess.Popen([binary, uri])
        except OSError as e:
            messagebox.showerror('Tarayıcı açılamadı', str(e))

    def open_extension(self):
        if EXT.is_dir():
            os.startfile(str(EXT))
        else:
            messagebox.showerror('Dosya eksik', 'Kurulum içindeki extension klasörü bulunamadı.')

    def connect(self, browser, extension_id):
        try:
            pair_browser(browser, extension_id.strip())
            self.settings[browser.lower() + '_id'] = extension_id.strip()
            write_settings(self.settings)
            self.browser_status.configure(text=f'{browser} bağlantısı kaydedildi. Eklenti panelini açıp motor durumunu kontrol edin.')
        except (OSError, ValueError) as exc:
            messagebox.showerror('Bağlantı kurulamadı', str(exc))

    def pick_folder(self):
        target = filedialog.askdirectory(initialdir=self.folder_var.get(), title='İndirme klasörünü seç')
        if target:
            self.folder_var.set(target)
            self.settings['download_dir'] = target
            write_settings(self.settings)

    def start_motor(self):
        if not MOTOR.is_file():
            messagebox.showerror('Motor yok', 'prism-motor.exe bulunamadı. Tam Windows paketi kurulmalı.')
            return
        try:
            try:
                api('/api/health')
                self.state_label.configure(text='Motor bağlı ✓')
                return
            except Exception:
                pass
            subprocess.Popen([str(MOTOR), '--host', '127.0.0.1', '--port', str(PORT), '--download-dir', self.folder_var.get()],
                             cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.state_label.configure(text='Motor başlatılıyor...')
            self.after(1600, self.refresh)
        except OSError as exc:
            messagebox.showerror('Motor başlatılamadı', str(exc))

    def refresh(self):
        def check():
            try:
                result = api('/api/health')
                info = 'Motor bağlı ✓' if result else 'Motor yanıtı boş'
            except Exception:
                info = 'Motor kapalı / erişilemiyor'
            self.after(0, lambda: self.state_label.configure(text=info) if self.winfo_exists() else None)
        threading.Thread(target=check, daemon=True).start()


if __name__ == '__main__':
    Desktop().mainloop()
