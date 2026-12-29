import json, sys, re, threading, http.server, functools, socketserver
from playwright.sync_api import sync_playwright
KOK = '/home/claude/dualar-repo/public'
class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True
class Sessiz(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
h = functools.partial(Sessiz, directory=KOK)

srv = S(('127.0.0.1', 8765), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:8765/'
D = json.load(open('veri/dualar.json', encoding='utf-8'))
hatalar, sonuc = [], []
def ok(ad, kosul):
    sonuc.append(('GEÇTİ' if kosul else 'KALDI') + '  ' + ad)
def sayfa_ac(b, tarih, sema='light', ayar=None):
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, color_scheme=sema, locale='tr-TR', timezone_id='Europe/Istanbul', service_workers='block')
    p = ctx.new_page()
    p.on('console', lambda m: m.type == 'error' and hatalar.append(m.text))
    p.on('pageerror', lambda e: hatalar.append(str(e)))
    p.clock.install(time=tarih)
    if ayar is not None: p.add_init_script(f"localStorage.setItem('dualar-ayar', {json.dumps(json.dumps(ayar))})")
    p.goto(URL); p.wait_for_selector('.kart')
    return ctx, p
with sync_playwright() as pw:
    b = pw.chromium.launch()
    # 1) Pazartesi 28 Aralık 2026
    ctx, p = sayfa_ac(b, '2026-12-28T08:00:00+03:00')
    ok('Pazartesi günü Pazartesi açılıyor', p.locator('.gunler [aria-current="true"]').inner_text().strip() == 'Pazartesi')
    ok('Başlık "Günün duaları", tarih "28 Aralık Pazartesi"', p.locator('h1').inner_text() == 'Günün duaları' and p.locator('.ust').inner_text() == '28 Aralık Pazartesi')
    ok('Sayfada "null" ya da "undefined" yazısı yok', not re.search(r'\b(null|undefined)\b', p.locator('body').inner_text()))
    ok('Pazartesi 62 dua', p.locator('.kart .no').count() == 62)
    ok('İlk dua metni doğru', p.locator('.kart[data-no] p').first.inner_text() == D['Pazartesi'][0]['t'])
    ok('Pazartesi 13 düzeltilmiş hali', 'siper ediniyor' in p.locator('.kart[data-no] p').nth(12).inner_text())
    p.screenshot(path='/tmp/t1_pzt.png')
    # gün gezme ve sayılar
    beklenen = {'Pazartesi': 62, 'Salı': 81, 'Çarşamba': 62, 'Perşembe': 46, 'Cuma': 76, 'Cumartesi': 62, 'Pazar': 63}
    for g, n in beklenen.items():
        p.locator('.gunler button').filter(has_text=re.compile('^' + g + '$')).click()
        ad = p.locator('.gunler [aria-current="true"]').inner_text().strip()
        ok(f'{g}: {n} dua, şeritte "{g} · {n} dua"', ad == g and p.locator('.kart .no').count() == n and p.locator('.serit .konum').inner_text() == f'{g} · {n} dua')
        ok(f'{g}: "null" yazısı yok', not re.search(r'\b(null|undefined)\b', p.locator('body').inner_text()))
        if g != 'Pazartesi': ok(f'{g}: "Bugüne dön" tek satır', p.evaluate("document.querySelector('.don button').getBoundingClientRect().height") <= 37)
        if g != 'Pazartesi': ok(f'{g}: "Bugüne dön" görünüyor', p.locator('.don').count() == 1 and p.locator('h1').inner_text() == f'{g} duaları')
    p.locator('.gunler button').filter(has_text=re.compile('^Perşembe$')).click()
    ok('Perşembe: açıklama notu numarasız kart', p.locator('.kart.not').count() == 1)
    ok('Perşembe 7: nefes alıp verişte', 'nefes alıp verişte' in p.locator('.kart[data-no] p').nth(6).inner_text())
    p.locator('.gunler button').filter(has_text=re.compile('^Cumartesi$')).click()
    ok('Cumartesi: istiâze ve besmele girişi', p.locator('.kart.giris p').count() == 2)
    ok('Cumartesi: 62 ayet kaynağı', p.locator('.kart .kay').count() == 62 and p.locator('.kart .kay').first.inner_text() == '(Fâtiha: 1-7)')
    ok('Cumartesi: alt başlık', p.locator('.alt').inner_text() == 'Kur’ân-ı Kerîm’den dualar')
    p.screenshot(path='/tmp/t2_cmt.png')
    ok('Her günün sonunda salavat ve Âmîn', p.locator('.kart.son .amin').inner_text() == 'Âmîn')
    p.locator('.don button').click()
    ok('"Bugüne dön" Pazartesi’ye götürüyor', p.locator('.gunler [aria-current="true"]').inner_text().strip() == 'Pazartesi' and p.locator('.don').count() == 0)
    # istihare kartı
    for g in beklenen:
        p.locator('.gunler button').filter(has_text=re.compile('^' + g + '$')).click()
        ilk = p.locator('.liste > *').first
        ok(f'{g}: ilk kart kapalı "İstihare Duası ve Önemi"', ilk.evaluate("e => e.matches('details.kart.ist') && !e.open") and ilk.locator('summary').inner_text() == 'İstihare Duası ve Önemi')
    p.locator('.don button').click()
    ok('İstihare kapalıyken içeriği görünmüyor', p.locator('.kart.ist .ar').first.is_hidden())
    p.locator('.kart.ist > summary').click(); p.wait_for_timeout(300)
    ok('Dokununca açılıyor: Arapça, okunuş, neden önemli', p.locator('.kart.ist .ar').count() == 4 and p.locator('.kart.ist .ar').first.is_visible() and 'Neden önemli' in p.locator('.kart.ist').inner_text() and 'Kâle: ve yüsemmî hâcetehû.' in p.locator('.kart.ist').inner_text())
    ok('Arapça yazı tipi yüklü', p.evaluate("document.fonts.check('20px Amiri', 'اللَّهُمَّ')"))
    ok('İstihare açıkken yatay taşma yok', p.evaluate('document.documentElement.scrollWidth') <= 390)
    ok('Dua numaraları istihareden etkilenmedi (ilk numaralı kart Dua 1)', p.locator('.kart[data-no]').first.get_attribute('data-no') == '1')
    p.locator('.kart.ist > summary').click()
    ok('Tekrar dokununca kapanıyor', p.locator('.kart.ist').evaluate('e => !e.open'))
    # alt şerit ve yapışkan üst bölüm
    ok('Alttaki şerit artık düğme değil (ayarları açmıyor)', p.locator('.serit').evaluate('e => e.tagName') == 'DIV')
    p.locator('.serit').click(position={'x': 60, 'y': 26})
    ok('Şeride dokununca ayarlar açılmıyor', p.locator('h1').inner_text() == 'Günün duaları')
    ok('Başta "Başa dön" gizli', p.locator('.yukari').is_hidden())
    p.locator('.kart[data-no="20"]').scroll_into_view_if_needed(); p.mouse.wheel(0, 1); p.wait_for_timeout(300)
    konum = p.locator('.serit .konum').inner_text()
    ok('Aşağı inince şeritte okunan yer: ' + konum, re.fullmatch(r'Dua (19|20|21|22) / 62', konum) is not None)
    ok('Aşağı inince "Başa dön" görünüyor', p.locator('.yukari').is_visible())
    ust = p.locator('.gunler').bounding_box()
    ok('Gün düğmeleri aşağıdayken de ekranın üstünde', ust is not None and 0 <= ust['y'] < 70 and p.locator('.yapiskan button[aria-label="Ayarlar"]').is_visible())
    p.screenshot(path='/tmp/t6_asagi.png')
    p.locator('.gunler button').filter(has_text=re.compile('^Salı$')).click(); p.wait_for_timeout(200)
    ok('Aşağıdayken başka güne geçince en üstten başlıyor', p.evaluate('scrollY') == 0 and p.locator('h1').inner_text() == 'Salı duaları')
    p.locator('.don button').click()
    p.locator('.kart[data-no="40"]').scroll_into_view_if_needed(); p.mouse.wheel(0, 1); p.wait_for_timeout(300)
    p.emulate_media(reduced_motion='reduce'); p.locator('.yukari').click(); p.wait_for_timeout(400); p.emulate_media(reduced_motion='no-preference')
    ok('"Başa dön" en üste götürüyor', p.evaluate('scrollY') == 0 and p.locator('.yukari').is_hidden())
    # ayarlar
    p.locator('button[aria-label="Ayarlar"]').click()
    ok('Ayarlar ekranı açılıyor', p.locator('h1').inner_text() == 'Ayarlar')
    p.locator('button[aria-label="Yazıyı büyüt"]').click(); p.locator('button[aria-label="Yazıyı büyüt"]').click()
    ok('Yazı büyüdü (18 → 22 px)', p.evaluate("getComputedStyle(document.querySelector('.ornek')).fontSize") == '22px')
    p.locator('.temalar button', has_text='Koyu').click()
    ok('Koyu tema uygulandı', p.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(15, 22, 34)')
    p.screenshot(path='/tmp/t3_ayar_koyu.png')
    p.locator('button[aria-label="Geri"]').click()
    ok('Geri dönünce gün ekranı; bildirim kapalıyken şeritte yalnız gün', p.locator('h1').inner_text() == 'Günün duaları' and p.locator('.serit .sag').is_hidden())
    ok('Dua yazısı 22 px', p.evaluate("getComputedStyle(document.querySelector('.kart[data-no] p')).fontSize") == '22px')
    p.screenshot(path='/tmp/t4_pzt_koyu_buyuk.png')
    p.reload(); p.wait_for_selector('.kart')
    ok('Yeniden açınca ayarlar duruyor', p.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(15, 22, 34)' and p.evaluate("getComputedStyle(document.querySelector('.kart[data-no] p')).fontSize") == '22px')
    # gece yarısı geçişi: uygulama açıkken Salı'ya dönüyor
    p.clock.fast_forward('16:30:00')  # 08:00 -> 00:30 ertesi gün
    p.clock.run_for(61000)
    ok('Gece yarısından sonra kendiliğinden Salı', p.locator('.gunler [aria-current="true"]').inner_text().strip() == 'Salı' and p.locator('h1').inner_text() == 'Günün duaları')
    ctx.close()
    # 2) Pazar günü + telefon koyu modda, tema otomatik
    ctx, p = sayfa_ac(b, '2027-01-03T21:00:00+03:00', sema='dark')
    ok('Pazar günü Pazar açılıyor', p.locator('.gunler [aria-current="true"]').inner_text().strip() == 'Pazar')
    ok('Otomatik tema, telefon koyuyken koyu', p.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(15, 22, 34)')
    p.screenshot(path='/tmp/t5_pazar_oto_koyu.png')
    ctx.close()
    # 3) dar ekran (iPhone SE) ve en büyük yazı: taşma var mı
    ctx = b.new_context(viewport={'width': 320, 'height': 568}, locale='tr-TR', timezone_id='Europe/Istanbul', service_workers='block')
    p = ctx.new_page(); p.on('pageerror', lambda e: hatalar.append(str(e)))
    p.add_init_script("localStorage.setItem('dualar-ayar', JSON.stringify({boyut:5}))")
    p.goto(URL); p.wait_for_selector('.kart')
    for g in beklenen:
        p.locator('.gunler button').filter(has_text=re.compile('^' + g + '$')).click()
        tas = p.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        if g == 'Pazartesi': p.locator('.kart.ist > summary').click(); p.wait_for_timeout(200)
        ok(f'320 px ekran, en büyük yazı, {g}: yatay taşma yok', not tas and p.evaluate("document.documentElement.scrollWidth > window.innerWidth") is False)
    ctx.close()
    # 4) çevrimdışı: service worker kurulduktan sonra internetsiz açılış
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='tr-TR')
    p = ctx.new_page(); p.goto(URL); p.wait_for_selector('.kart')
    p.evaluate("navigator.serviceWorker.ready.then(() => true)")
    p.wait_for_timeout(1500); p.reload(); p.wait_for_selector('.kart'); p.wait_for_timeout(800)
    ctx.set_offline(True); p.reload(); p.wait_for_selector('.kart', timeout=8000)
    ok('İnternet yokken de açılıyor (dua sayısı ' + str(p.locator('.kart .no').count()) + ')', p.locator('.kart .no').count() > 40)
    font = p.evaluate("document.fonts.check('16px Manrope')")
    ok('İnternet yokken yazı tipi yüklü', font)
    p.locator('.kart.ist > summary').click(); p.wait_for_timeout(500)
    ok('İnternet yokken Arapça yazı tipi yüklü', p.evaluate("document.fonts.load('20px Amiri', 'الله').then(f => f.length > 0)"))
    ctx.close(); b.close()
srv.shutdown()
print('\n'.join(sonuc)); print('Hatalar:', hatalar or 'yok')
print(sum(s.startswith('GEÇTİ') for s in sonuc), '/', len(sonuc))
