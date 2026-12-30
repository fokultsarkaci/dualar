# Bildirim sunucusunun uçtan uca testi: wrangler dev + sahte bildirim servisi (gelen iletiyi çözer).
import base64, json, os, re, socket, subprocess, sys, threading, time, http.server, urllib.request
from datetime import datetime, timedelta, timezone
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API, SAHTE = 'http://127.0.0.1:8787', 'http://127.0.0.1:8790/'
b64u = lambda b: base64.urlsafe_b64encode(b).rstrip(b'=').decode()
cozu = lambda s: base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))
def hkdf(salt, ikm, info, n): return HKDF(hashes.SHA256(), n, salt, info).derive(ikm)

class Telefon:
    def __init__(self, ad):
        self.ad, self.oz = ad, ec.generate_private_key(ec.SECP256R1())
        self.pub = self.oz.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        self.auth = os.urandom(16)
        self.kimlik = b64u(os.urandom(32))
        self.abone = {'uc': SAHTE + ad, 'p256dh': b64u(self.pub), 'auth': b64u(self.auth)}
    def coz(self, govde):
        tuz, idlen = govde[:16], govde[20]
        as_pub = govde[21:21 + idlen]; c = govde[21 + idlen:]
        ortak = self.oz.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))
        ikm = hkdf(self.auth, ortak, b'WebPush: info\0' + self.pub + as_pub, 32)
        cek, iv = hkdf(tuz, ikm, b'Content-Encoding: aes128gcm\0', 16), hkdf(tuz, ikm, b'Content-Encoding: nonce\0', 12)
        d = AESGCM(cek).decrypt(iv, c, None)
        return json.loads(d.rstrip(b'\0')[:-1])

TELEFONLAR, GELEN = {}, []
class Sahte(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        govde = self.rfile.read(int(self.headers['Content-Length']))
        t = TELEFONLAR[self.path.strip('/')]
        GELEN.append({'tel': t.ad, 'zaman': time.time(), 'ileti': t.coz(govde), 'auth': self.headers.get('Authorization'), 'ttl': self.headers.get('TTL')})
        self.send_response(201); self.end_headers()
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8790), Sahte); threading.Thread(target=srv.serve_forever, daemon=True).start()

ortam = dict(os.environ, NO_PROXY='127.0.0.1,localhost', no_proxy='127.0.0.1,localhost')
for k in ('HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy'): ortam.pop(k, None)
BUGUN = datetime.now(timezone(timedelta(hours=3))).strftime('%Y-%m-%d')
DENEME_DINI = json.dumps([{'t': BUGUN, 'ad': 'Deneme Kandili', 'baslik': 'Bu akşam Deneme Kandili', 'hicri': '-', 'tur': 'kandil'}], ensure_ascii=False)
wr = subprocess.Popen(['npx', 'wrangler', 'dev', '--port', '8787', '--ip', '127.0.0.1', '--var', 'DENEME_UC:' + SAHTE, '--var', 'DENEME_DINI:' + DENEME_DINI, '--persist-to', '/tmp/dualar-wrangler'], cwd=KOK, env=ortam, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
gunluk = []
threading.Thread(target=lambda: [gunluk.append(l) for l in wr.stdout], daemon=True).start()
for _ in range(90):
    try: urllib.request.urlopen(API + '/', timeout=2); break
    except Exception: time.sleep(1)
else: print(''.join(gunluk)); sys.exit('wrangler başlamadı')

def istek(yol, metot='GET', govde=None, baslik=None):
    v = json.dumps(govde).encode() if govde is not None else None
    r = urllib.request.Request(API + '/api/' + yol, data=v, method=metot, headers={'Content-Type': 'application/json', **(baslik or {})})
    try:
        with urllib.request.urlopen(r, timeout=20) as y: return y.status, json.loads(y.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')

sonuc = []
def ok(ad, k): sonuc.append(('GEÇTİ' if k else 'KALDI') + '  ' + ad)
def bekle(kosul, sure):
    son = time.time() + sure
    while time.time() < son:
        if kosul(): return True
        time.sleep(0.5)
    return False

try:
    d, j = istek('anahtar'); anahtar = j.get('anahtar', '')
    ok('Sunucu anahtarı alınıyor (65 bayt)', d == 200 and len(cozu(anahtar)) == 65)
    d2, j2 = istek('anahtar'); ok('Anahtar her seferinde aynı', j2.get('anahtar') == anahtar)
    a, b = Telefon('burak'), Telefon('es'); TELEFONLAR.update(burak=a, es=b)
    simdi = datetime.now(timezone(timedelta(hours=3)))
    uzak = (simdi.hour * 60 + simdi.minute + 600) % 1440   # 10 saat sonra: test sırasında çalmasın
    d, j = istek('abone', 'PUT', {'kimlik': a.kimlik, 'abone': a.abone, 'saat': uzak, 'fark': 180})
    ok('Burak’ın telefonu kaydoldu', d == 200 and j.get('tamam'))
    d, j = istek('abone', 'PUT', {'kimlik': b.kimlik, 'abone': b.abone, 'saat': uzak, 'fark': 180})
    ok('Eşinin telefonu ayrıca kaydoldu', d == 200)
    # deneme bildirimi
    d, j = istek('deneme', 'POST', {'kimlik': a.kimlik})
    ok('Deneme bildirimi gönderildi (servis yanıtı 201)', d == 200 and j.get('kod') == 201)
    ok('Deneme yalnız Burak’ın telefonuna gitti', bekle(lambda: len(GELEN) >= 1, 5) and [g['tel'] for g in GELEN] == ['burak'])
    g = GELEN[-1]
    ok('Şifreli ileti telefonda çözülüyor: "Günlük Dualar / Bildirim çalışıyor."', g['ileti'].get('baslik') == 'Günlük Dualar' and g['ileti'].get('metin') == 'Bildirim çalışıyor.')
    m = re.match(r'vapid t=([^,]+), k=(\S+)', g['auth'] or '')
    imza_ok = False
    if m:
        bas, yuk, imz = m.group(1).split('.')
        pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), cozu(m.group(2)))
        ham = cozu(imz); r_, s_ = int.from_bytes(ham[:32], 'big'), int.from_bytes(ham[32:], 'big')
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        try: pub.verify(encode_dss_signature(r_, s_), (bas + '.' + yuk).encode(), ec.ECDSA(hashes.SHA256())); imza_ok = True
        except Exception: pass
        aud = json.loads(cozu(yuk)).get('aud')
    ok('Gönderen imzası geçerli ve sunucu anahtarıyla eşleşiyor', imza_ok and m.group(2) == anahtar and aud == 'http://127.0.0.1:8790')
    # zamanında bildirim: eşinin telefonu bir sonraki dakikaya
    simdi = datetime.now(timezone(timedelta(hours=3)))
    hedef = simdi.replace(second=0, microsecond=0) + timedelta(minutes=1)
    if (hedef - simdi).total_seconds() < 15: hedef += timedelta(minutes=1)
    hd = hedef.hour * 60 + hedef.minute
    d, j = istek('abone', 'PUT', {'kimlik': b.kimlik, 'saat': hd, 'fark': 180})
    beklenen_t = int(hedef.timestamp() * 1000)
    ok(f'Eşinin saati {hedef:%H:%M} yapıldı (eski sürüm isteği), sunucu doğru anı hesapladı', d == 200 and j.get('sonraki') == beklenen_t and j.get('sonraki_a') is None)
    # yeni ayarlar: akşam hatırlatması, okundu, kandil
    c_, e_, k_, f_ = Telefon('aksam'), Telefon('okudu'), Telefon('kandil'), Telefon('kandilsiz')
    TELEFONLAR.update(aksam=c_, okudu=e_, kandil=k_, kandilsiz=f_)
    d1 = istek('abone', 'PUT', {'kimlik': c_.kimlik, 'abone': c_.abone, 'saat': uzak, 'fark': 180, 'sabah': False, 'aksam': hd, 'kandil': False})
    ok('Akşam hatırlatması kuruldu, zamanı doğru', d1[0] == 200 and d1[1].get('sonraki_a') == beklenen_t)
    istek('abone', 'PUT', {'kimlik': e_.kimlik, 'abone': e_.abone, 'saat': uzak, 'fark': 180, 'sabah': False, 'aksam': hd, 'kandil': False})
    d2 = istek('okundu', 'PUT', {'kimlik': e_.kimlik, 'tarih': BUGUN})
    ok('"Okundu" kaydedildi', d2[0] == 200 and d2[1].get('kayit') is True)
    ok('Kayıtsız telefonun "okundu"su kabul edilir ama kayıt yok', istek('okundu', 'PUT', {'kimlik': b64u(os.urandom(32)), 'tarih': BUGUN})[1].get('kayit') is False)
    ok('Geçersiz tarih reddedildi', istek('okundu', 'PUT', {'kimlik': e_.kimlik, 'tarih': '30.12.2026'})[0] == 400)
    istek('abone', 'PUT', {'kimlik': k_.kimlik, 'abone': k_.abone, 'saat': hd, 'fark': 180, 'sabah': False, 'aksam': -1, 'kandil': True})
    istek('abone', 'PUT', {'kimlik': f_.kimlik, 'abone': f_.abone, 'saat': hd, 'fark': 180, 'sabah': True, 'aksam': -1, 'kandil': False})
    ok('Geçersiz akşam saati reddedildi', istek('abone', 'PUT', {'kimlik': f_.kimlik, 'saat': hd, 'fark': 180, 'aksam': 2000})[0] == 400)
    once = len(GELEN)
    geldi = bekle(lambda: len(GELEN) >= once + 4, (hedef - datetime.now(timezone(timedelta(hours=3)))).total_seconds() + 25)
    time.sleep(8)
    yeni = {g['tel']: g for g in GELEN[once:]}
    gun = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'][hedef.weekday()]
    son = yeni.get('es', {})
    ok(f'Saatinde bildirim geldi ({gun})', son and son['ileti'] == {'is': 'dua', 'etiket': son['ileti'].get('etiket'), 'baslik': 'Günün duaları', 'metin': gun + ' duaları seni bekliyor.'})
    if son: ok(f'Gecikme {son["zaman"] - hedef.timestamp():.1f} sn (60 sn içinde)', 0 <= son['zaman'] - hedef.timestamp() < 60)
    x = yeni.get('aksam', {}).get('ileti', {})
    ok('"Okudun mu?" hatırlatması geldi: ' + str(x.get('baslik')) + ' / ' + str(x.get('metin')), x.get('baslik') == 'Bugünkü duaları okudun mu?' and x.get('metin') == gun + ' dualarını henüz okumadın.')
    ok('O gün "okudum" diyen telefona hatırlatma gitmedi', 'okudu' not in yeni)
    x = yeni.get('kandil', {}).get('ileti', {})
    ok('Kandil günü: "Bu akşam Deneme Kandili" (sabah hatırlatması kapalıyken de)', x.get('baslik') == 'Bu akşam Deneme Kandili' and x.get('metin') == gun + ' duaları seni bekliyor.')
    x = yeni.get('kandilsiz', {}).get('ileti', {})
    ok('Kandil bildirimi kapalı telefona normal sabah hatırlatması', x.get('baslik') == 'Günün duaları')
    ok('Her telefona tek bildirim, Burak’a hiç', len(GELEN) - once == 4 and 'burak' not in yeni)
    for tl in (c_, e_, k_, f_): istek('abone', 'DELETE', {'kimlik': tl.kimlik})
    # doğrulamalar
    ok('Geçersiz kimlik reddedildi', istek('abone', 'PUT', {'kimlik': 'kisa', 'abone': a.abone, 'saat': 60, 'fark': 180})[0] == 400)
    yab = dict(a.abone, uc='https://saldirgan.example.com/x')
    ok('İzinsiz bildirim adresi reddedildi', istek('abone', 'PUT', {'kimlik': b64u(os.urandom(32)), 'abone': yab, 'saat': 60, 'fark': 180})[0] == 400)
    ok('Geçersiz saat reddedildi', istek('abone', 'PUT', {'kimlik': a.kimlik, 'saat': 1500, 'fark': 180})[0] == 400)
    ok('Başka siteden gelen istek reddedildi', istek('anahtar', baslik={'Sec-Fetch-Site': 'cross-site'})[0] == 403)
    ok('Kayıtsız telefonun saat değişikliği 404', istek('abone', 'PUT', {'kimlik': b64u(os.urandom(32)), 'saat': 60, 'fark': 180})[0] == 404)
    # silme
    ok('Burak bildirimi kapattı', istek('abone', 'DELETE', {'kimlik': a.kimlik})[0] == 200)
    ok('Kapatınca deneme 404 (kayıt silindi)', istek('deneme', 'POST', {'kimlik': a.kimlik})[0] == 404)
    d, j = istek('deneme', 'POST', {'kimlik': b.kimlik})
    ok('Eşinin bildirimi hâlâ çalışıyor', d == 200 and j.get('kod') == 201 and bekle(lambda: GELEN[-1]['tel'] == 'es' and GELEN[-1]['ileti'].get('metin') == 'Bildirim çalışıyor.', 5))
    istek('abone', 'DELETE', {'kimlik': b.kimlik})
finally:
    wr.terminate(); srv.shutdown()
print('\n'.join(sonuc)); print(sum(s.startswith('GEÇTİ') for s in sonuc), '/', len(sonuc))
hatalar = [l for l in gunluk if re.search(r'(?i)error|exception|uncaught', l)]
print('Sunucu hataları:', ''.join(hatalar[:10]) or 'yok')
