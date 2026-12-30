# veri/*.json (kitaptaki son düzeltilmiş metin, istihare, dini günler, Nevruz, tarihte bugün) -> public/index.html
import json, hashlib
D = json.load(open('veri/dualar.json', encoding='utf-8'))
beklenen = {'Pazartesi': 62, 'Salı': 81, 'Çarşamba': 62, 'Perşembe': 46, 'Cuma': 76, 'Cumartesi': 62, 'Pazar': 63}
for g, n in beklenen.items():
    say = sum(1 for d in D[g] if d.get('t'))
    assert say == n, (g, say, n)
js = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
oku = lambda y: json.load(open(y, encoding='utf-8'))
s = open('src/sablon.html', encoding='utf-8').read()
for ad, deger in {'__VERI__': {g: D[g] for g in beklenen}, '__ISTIHARE__': oku('veri/istihare.json'), '__DINI__': oku('veri/dinigunler.json'),
                  '__NEVRUZ__': oku('veri/nevruz.json'), '__TARIHTE__': oku('veri/tarihte.json'), '__HICRI__': oku('veri/hicri.json')}.items():
    assert s.count(ad) == 1, ad
    s = s.replace(ad, js(deger))
open('public/index.html', 'w', encoding='utf-8').write(s)
surum = hashlib.sha256(s.encode()).hexdigest()[:8]
sw = open('src/sw.js', encoding='utf-8').read().replace('__SURUM__', surum)
open('public/sw.js', 'w', encoding='utf-8').write(sw)
print('tamam', sum(beklenen.values()), 'dua, sürüm', surum, len(s), 'bayt')
