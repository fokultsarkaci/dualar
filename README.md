# Günlük Dualar

Aliyyü'l-Kârî'nin *El-Hizbü'l-A'zam*'ından haftanın yedi günü için dualar; telefonun ana ekranına eklenen uygulama.

- `veri/dualar.json`: dua metinleri (basılı kitaptaki son düzeltilmiş metin)
- `src/sablon.html`: uygulama; `python3 src/derle.py` metni içine koyup `public/index.html`'i üretir
- `src/test.py`: tarayıcı testleri (Playwright)
- Yayın: Cloudflare Workers (`wrangler.jsonc`)
