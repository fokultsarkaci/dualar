# veri/dualar.json (kitaptaki ve Günlük Gelişim'deki son düzeltilmiş metin) -> public/index.html
import json, hashlib, re
D = json.load(open('veri/dualar.json', encoding='utf-8'))
beklenen = {'Pazartesi': 62, 'Salı': 81, 'Çarşamba': 62, 'Perşembe': 46, 'Cuma': 76, 'Cumartesi': 62, 'Pazar': 63}
for g, n in beklenen.items():
    say = sum(1 for d in D[g] if d.get('t'))
    assert say == n, (g, say, n)
veri = json.dumps({g: D[g] for g in beklenen}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
s = open('src/sablon.html', encoding='utf-8').read().replace('__VERI__', veri).replace('__ISTIHARE__', json.dumps(json.load(open('veri/istihare.json', encoding='utf-8')), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'))
open('public/index.html', 'w', encoding='utf-8').write(s)
surum = hashlib.sha256(s.encode()).hexdigest()[:8]
sw = open('src/sw.js', encoding='utf-8').read().replace('__SURUM__', surum)
open('public/sw.js', 'w', encoding='utf-8').write(sw)
print('tamam', sum(beklenen.values()), 'dua, sürüm', surum, len(s), 'bayt')
