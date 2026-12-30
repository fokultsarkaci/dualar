# Ayarlar ekranındaki bildirim akışının testi: tarayıcının bildirim izni ve aboneliği taklit edilir,
# gerisi gerçek: uygulama -> wrangler dev (sunucu) -> sahte bildirim servisi (ileti çözülür).
import json, os, re, sys, time, threading, subprocess, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
from playwright.sync_api import sync_playwright
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# test_bildirim.py'deki yardımcıları çalıştırmadan al
kaynak = open(os.path.join(KOK, 'src/test_bildirim.py'), encoding='utf-8').read().split("ortam = dict")[0]
ns = {'__file__': os.path.join(KOK, 'src/test_bildirim.py')}; exec(kaynak, ns)
Telefon, TELEFONLAR, GELEN, srv, API = ns['Telefon'], ns['TELEFONLAR'], ns['GELEN'], ns['srv'], ns['API']
ortam = dict(os.environ, NO_PROXY='127.0.0.1,localhost', no_proxy='127.0.0.1,localhost')
for k in ('HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy'): ortam.pop(k, None)
wr = subprocess.Popen(['npx', 'wrangler', 'dev', '--port', '8787', '--ip', '127.0.0.1', '--var', 'DENEME_UC:http://127.0.0.1:8790/', '--persist-to', '/tmp/dualar-wrangler2'], cwd=KOK, env=ortam, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(90):
    try: urllib.request.urlopen(API + '/', timeout=2); break
    except Exception: time.sleep(1)
def istek(yol, metot='GET', govde=None):
    v = json.dumps(govde).encode() if govde is not None else None
    r = urllib.request.Request(API + '/api/' + yol, data=v, method=metot, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(r, timeout=20) as y: return y.status, json.loads(y.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
ns['istek'] = istek
sonuc, hatalar = [], []
def ok(ad, k): sonuc.append(('GEÇTİ' if k else 'KALDI') + '  ' + ad)
def bekle(f, s):
    son = time.time() + s
    while time.time() < son:
        if f(): return True
        time.sleep(0.3)
    return False
def taklit(t, standalone=None):
    return """
(() => {
  window.__abone = null; window.__izin = 'default';
  Object.defineProperty(Notification, 'permission', { get: () => window.__izin });
  Notification.requestPermission = async () => (window.__izin = 'granted');
  const abone = (anahtar) => ({ toJSON: () => ({ endpoint: %s, keys: { p256dh: %s, auth: %s } }), unsubscribe: async () => { window.__abone = null; return true; }, anahtarBoy: anahtar && anahtar.length });
  PushManager.prototype.getSubscription = async function () { return window.__abone; };
  PushManager.prototype.subscribe = async function (o) { window.__abone = abone(o.applicationServerKey); window.__anahtarBoy = o.applicationServerKey.length; return window.__abone; };
  %s
})();""" % (json.dumps(t.abone['uc']), json.dumps(t.abone['p256dh']), json.dumps(t.abone['auth']), ("Object.defineProperty(navigator, 'standalone', { get: () => %s });" % ('true' if standalone else 'false')) if standalone is not None else '')
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'
try:
  with sync_playwright() as pw:
    b = pw.chromium.launch()
    t = Telefon('arayuz'); TELEFONLAR['arayuz'] = t
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='tr-TR', timezone_id='Europe/Istanbul')
    p = ctx.new_page(); p.on('pageerror', lambda e: hatalar.append(str(e)))
    p.add_init_script(taklit(t))
    p.goto(API + '/'); p.wait_for_selector('.kart')
    p.evaluate("navigator.serviceWorker.ready.then(() => 1)")
    p.locator('button[aria-label="Ayarlar"]').click()
    ok('Bildirim başta kapalı, saat kutusu pasif', p.locator('#bil-sabah').get_attribute('aria-checked') == 'false' and p.locator('#saat').is_disabled())
    p.locator('#bil-sabah').click()
    ok('Açınca "Sabah hatırlatması açıldı. Her gün 07:00’de gelecek."', bekle(lambda: 'Sabah hatırlatması açıldı. Her gün 07:00’de gelecek.' in p.locator('.uyari').inner_text(), 10))
    ok('Anahtar açık, saat kutusu etkin', p.locator('#bil-sabah').get_attribute('aria-checked') == 'true' and not p.locator('#saat').is_disabled())
    ok('Sunucu anahtarı aboneliğe doğru verildi (65 bayt)', p.evaluate('window.__anahtarBoy') == 65)
    p.screenshot(path='/tmp/u1_acik.png')
    once = len(GELEN)
    p.get_by_role('button', name='Gönder').click()
    ok('Deneme düğmesi: bildirim sahte servise ulaştı ve çözüldü', bekle(lambda: len(GELEN) > once and GELEN[-1]['ileti'].get('metin') == 'Bildirim çalışıyor.', 10))
    ok('Ekranda "Gönderildi…" mesajı', bekle(lambda: p.locator('.uyari').inner_text().startswith('Gönderildi.'), 5))
    p.fill('#saat', '06:30'); p.locator('#saat').dispatch_event('change')
    ok('Saat 06:30 kaydedildi mesajı', bekle(lambda: 'Kaydedildi. Sabah hatırlatması her gün 06:30’de.' in p.locator('.uyari').inner_text(), 10))
    p.locator('#bil-aksam').click()
    ok('"Okudun mu?" açıldı, 21:00', bekle(lambda: '“Okudun mu?” hatırlatması açıldı. O gün okumadıysan 21:00’de gelecek.' in p.locator('.uyari').inner_text(), 10))
    p.locator('#bil-kandil').click()
    ok('Kandil bildirimi açıldı, sıradaki Miraç Kandili yazıyor', bekle(lambda: 'Kandil ve mübarek gün bildirimi açıldı. Sıradaki: Miraç Kandili.' in p.locator('.uyari').inner_text(), 10))
    p.fill('#aksam-saat', '22:15'); p.locator('#aksam-saat').dispatch_event('change')
    ok('Akşam saati 22:15 kaydedildi', bekle(lambda: 'her gün 22:15’de' in p.locator('.uyari').inner_text(), 10))
    kimlik = p.evaluate("localStorage.getItem('dualar-kimlik')")
    sunucu = ns['istek']('abone', 'PUT', {'kimlik': kimlik, 'saat': 390, 'fark': 180, 'sabah': True, 'aksam': 22 * 60 + 15, 'kandil': True})
    ok('Sunucu akşam hatırlatmasının zamanını hesapladı', sunucu[0] == 200 and sunucu[1].get('sonraki_a'))
    p.locator('button[aria-label="Geri"]').click()
    p.locator('.okudum').click()
    st, j = ns['istek']('okundu', 'PUT', {'kimlik': kimlik, 'tarih': p.evaluate("localStorage.getItem('dualar-okundu')").strip('"')})
    ok('"Okudum" sunucuya da yazıldı (kayıt var)', st == 200 and j.get('kayit') is True)
    p.get_by_role('button', name='Geri al').click()
    p.locator('button[aria-label="Ayarlar"]').click()
    for s in ('#bil-aksam', '#bil-kandil'):
        p.locator(s).click(); bekle(lambda: 'kapatıldı' in p.locator('.uyari').inner_text(), 10)
    ok('Akşam ve kandil kapatıldı, sabah açık kaldı', p.locator('#bil-sabah').get_attribute('aria-checked') == 'true' and p.locator('#bil-aksam').get_attribute('aria-checked') == 'false')
    st, _ = ns['istek']('abone', 'PUT', {'kimlik': kimlik, 'saat': 390, 'fark': 180})
    ok('Sunucuda bu telefonun kaydı var', st == 200)
    p.locator('button[aria-label="Geri"]').click()
    ok('Gün ekranındaki şeritte "Bildirim 06:30"', p.locator('.serit .sag').inner_text() == 'Bildirim 06:30')
    ok('Ekranda "null" yok', not re.search(r'\b(null|undefined)\b', p.locator('body').inner_text()))
    p.reload(); p.wait_for_selector('.kart'); p.wait_for_timeout(1500)
    ok('Yeniden açılışta ayar duruyor, kimlik aynı', p.locator('.serit .sag').inner_text() == 'Bildirim 06:30' and p.evaluate("localStorage.getItem('dualar-kimlik')") == kimlik)
    p.locator('button[aria-label="Ayarlar"]').click()
    p.locator('#bil-sabah').click()
    ok('Kapatınca "Sabah hatırlatması kapatıldı. Bütün bildirimler kapalı."', bekle(lambda: p.locator('.uyari').inner_text() == 'Sabah hatırlatması kapatıldı. Bütün bildirimler kapalı.', 10))
    ok('Kapatınca sunucudaki kayıt silindi', ns['istek']('deneme', 'POST', {'kimlik': kimlik})[0] == 404)
    ok('Kapatınca abonelik de kaldırıldı', p.evaluate('window.__abone') is None)
    ok('Deneme satırı gizlendi', p.get_by_role('button', name='Gönder').count() == 0)
    p.screenshot(path='/tmp/u2_kapali.png')
    ctx.close()
    # iPhone, ana ekrana eklenmemiş: uyarı vermeli, izin istememeli
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, user_agent=IPHONE, locale='tr-TR', timezone_id='Europe/Istanbul')
    p = ctx.new_page(); p.on('pageerror', lambda e: hatalar.append(str(e)))
    p.add_init_script(taklit(t, standalone=False))
    p.goto(API + '/#'); p.wait_for_selector('.kart')
    p.locator('button[aria-label="Ayarlar"]').click(); p.locator('#bil-sabah').click()
    ok('iPhone’da Safari’den açılınca "Ana Ekrana Ekle" uyarısı', bekle(lambda: 'Ana Ekrana Ekle' in p.locator('.uyari').inner_text(), 5))
    ok('… ve bildirim kapalı kaldı, izin istenmedi', p.locator('#bil-sabah').get_attribute('aria-checked') == 'false' and p.evaluate('window.__izin') == 'default')
    p.screenshot(path='/tmp/u3_iphone_safari.png')
    ctx.close()
    # iPhone, ana ekrandan açılmış: açılabilmeli
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, user_agent=IPHONE, locale='tr-TR', timezone_id='Europe/Istanbul')
    p = ctx.new_page(); p.on('pageerror', lambda e: hatalar.append(str(e)))
    p.add_init_script(taklit(t, standalone=True))
    p.goto(API + '/'); p.wait_for_selector('.kart'); p.evaluate("navigator.serviceWorker.ready.then(() => 1)")
    p.locator('button[aria-label="Ayarlar"]').click(); p.locator('#bil-sabah').click()
    ok('iPhone’da ana ekrandan açılınca bildirim açılıyor', bekle(lambda: 'Sabah hatırlatması açıldı' in p.locator('.uyari').inner_text(), 10))
    # izin reddedilirse
    ctx.close()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='tr-TR')
    p = ctx.new_page(); p.on('pageerror', lambda e: hatalar.append(str(e)))
    p.add_init_script(taklit(t) + "\nNotification.requestPermission = async () => (window.__izin = 'denied');")
    p.goto(API + '/'); p.wait_for_selector('.kart'); p.evaluate("navigator.serviceWorker.ready.then(() => 1)")
    p.locator('button[aria-label="Ayarlar"]').click(); p.locator('#bil-sabah').click()
    ok('İzin reddedilince yol gösteren mesaj, anahtar kapalı', bekle(lambda: 'Bildirim izni verilmedi' in p.locator('.uyari').inner_text(), 5) and p.locator('#bil-sabah').get_attribute('aria-checked') == 'false')
    ctx.close(); b.close()
finally:
    wr.terminate(); srv.shutdown()
print('\n'.join(sonuc)); print('Sayfa hataları:', hatalar or 'yok'); print(sum(s.startswith('GEÇTİ') for s in sonuc), '/', len(sonuc))
