// Günlük hatırlatma bildirimi. Hesap yok: her telefon kendi rastgele kimliğini üretir,
// sunucu bu kimliğin yalnız özetini, bildirim adresini ve saatini bilir. Telefonlar birbirinden bağımsızdır.
import { DurableObject } from 'cloudflare:workers';
import { anahtarUret, gonder, cozu } from './bildirim.js';

const DK = 60e3, GUN = 864e5, EN_FAZLA = 20;
const GUNLER = ['Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi'];
const SERVIS = /^https:\/\/([a-z0-9-]+\.)*(push\.apple\.com|fcm\.googleapis\.com|push\.services\.mozilla\.com|notify\.windows\.com)\//;
const cevap = (o, status = 200) => Response.json(o, { status, headers: { 'Cache-Control': 'no-store' } });
const kimlikMi = (k) => typeof k === 'string' && /^[A-Za-z0-9_-]{43}$/.test(k);
const saatMi = (m) => Number.isInteger(m) && m >= 0 && m <= 1439;
const farkMi = (f) => Number.isInteger(f) && Math.abs(f) <= 900;
const uzunluk = (m, n) => { try { return typeof m === 'string' && m.length < 200 && cozu(m).length === n; } catch { return false; } };
async function ozet(t) { return new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t))); }

// "after" anından sonraki ilk yerel saat:dakika (fark: telefonun UTC'den dakika farkı)
export function sonraki(saat, fark, after) {
  const yerel = after + fark * DK;
  let t = Math.floor(yerel / GUN) * GUN + saat * DK - fark * DK;
  if (t <= after) t += GUN;
  return t;
}
export function gunAdi(t, fark) { return GUNLER[new Date(t + fark * DK).getUTCDay()]; }

export class Merkez extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec('CREATE TABLE IF NOT EXISTS ayar (ad TEXT PRIMARY KEY, deger TEXT NOT NULL)');
    this.sql.exec('CREATE TABLE IF NOT EXISTS abone (kim BLOB PRIMARY KEY, uc TEXT NOT NULL, p256dh TEXT NOT NULL, auth TEXT NOT NULL, saat INTEGER NOT NULL, fark INTEGER NOT NULL, sonraki INTEGER NOT NULL)');
  }
  ayar(ad) { const x = this.sql.exec('SELECT deger FROM ayar WHERE ad = ?', ad).toArray()[0]; return x && JSON.parse(x.deger); }
  ayarYaz(ad, o) { this.sql.exec('INSERT INTO ayar VALUES (?, ?) ON CONFLICT(ad) DO UPDATE SET deger = excluded.deger', ad, JSON.stringify(o)); }
  async vapid(site) {
    let v = this.ayar('vapid');
    if (!v) { v = { ...(await anahtarUret()), kimden: site }; this.ayarYaz('vapid', v); }
    return v;
  }
  satir(kim) { return this.sql.exec('SELECT * FROM abone WHERE kim = ?', kim).toArray()[0]; }
  async kur() {
    const x = this.sql.exec('SELECT MIN(sonraki) AS t FROM abone').toArray()[0];
    if (x && x.t != null) await this.ctx.storage.setAlarm(x.t); else await this.ctx.storage.deleteAlarm();
  }
  async yolla(a, ileti) {
    const d = await gonder(a, this.ayar('vapid'), ileti);
    if (d === 404 || d === 410) this.sql.exec('DELETE FROM abone WHERE kim = ?', a.kim);
    return d;
  }
  async alarm() {
    const simdi = Date.now();
    const vadesi = this.sql.exec('SELECT * FROM abone WHERE sonraki <= ?', simdi).toArray();
    // Önce bir sonraki zaman yazılır: alarm yeniden çalışırsa aynı bildirim iki kez gitmez.
    for (const a of vadesi) this.sql.exec('UPDATE abone SET sonraki = ? WHERE kim = ?', sonraki(a.saat, a.fark, simdi), a.kim);
    await this.kur();
    await Promise.all(vadesi.filter((a) => simdi - a.sonraki < 60 * DK).map((a) => this.yolla(a, {
      is: 'dua', etiket: 'dua-' + Math.floor((a.sonraki + a.fark * DK) / GUN),
      baslik: 'Günün duaları', metin: gunAdi(a.sonraki, a.fark) + ' duaları seni bekliyor.'
    })));
  }
  async islem({ yol, metot, govde, site, deneme }) {
    if (yol === 'anahtar' && metot === 'GET') return [{ anahtar: (await this.vapid(site)).acik }];
    if (yol !== 'abone' && yol !== 'deneme') return [{ hata: 'yok' }, 404];
    if (!kimlikMi(govde?.kimlik)) return [{ hata: 'gecersiz' }, 400];
    const kim = await ozet(govde.kimlik);
    if (yol === 'deneme' && metot === 'POST') {
      const a = this.satir(kim); if (!a) return [{ hata: 'yok' }, 404];
      return [{ kod: await this.yolla(a, { is: 'dua', etiket: 'deneme', baslik: 'Günlük Dualar', metin: 'Bildirim çalışıyor.' }) }];
    }
    if (metot === 'DELETE') { this.sql.exec('DELETE FROM abone WHERE kim = ?', kim); await this.kur(); return [{ tamam: true }]; }
    if (metot !== 'PUT' || !saatMi(govde.saat) || !farkMi(govde.fark)) return [{ hata: 'gecersiz' }, 400];
    const s = sonraki(govde.saat, govde.fark, Date.now());
    if (govde.abone) {
      const a = govde.abone;
      if (typeof a.uc !== 'string' || a.uc.length > 1000 || !(SERVIS.test(a.uc) || (deneme && a.uc.startsWith(deneme))) || !uzunluk(a.p256dh, 65) || !uzunluk(a.auth, 16)) return [{ hata: 'gecersiz' }, 400];
      await this.vapid(site);
      this.sql.exec('INSERT INTO abone VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(kim) DO UPDATE SET uc = excluded.uc, p256dh = excluded.p256dh, auth = excluded.auth, saat = excluded.saat, fark = excluded.fark, sonraki = excluded.sonraki', kim, a.uc, a.p256dh, a.auth, govde.saat, govde.fark, s);
      this.sql.exec('DELETE FROM abone WHERE rowid NOT IN (SELECT rowid FROM abone ORDER BY rowid DESC LIMIT ?)', EN_FAZLA);
    } else {
      if (!this.satir(kim)) return [{ hata: 'yok' }, 404];
      this.sql.exec('UPDATE abone SET saat = ?, fark = ?, sonraki = ? WHERE kim = ?', govde.saat, govde.fark, s, kim);
    }
    await this.kur();
    return [{ tamam: true, sonraki: s }];
  }
}

export default {
  async fetch(istek, env) {
    const u = new URL(istek.url);
    if (!u.pathname.startsWith('/api/')) return env.ASSETS.fetch(istek);
    const site = istek.headers.get('Sec-Fetch-Site');
    if (site && site !== 'same-origin' && site !== 'none') return cevap({ hata: 'yasak' }, 403);
    let govde;
    if (['POST', 'PUT', 'DELETE'].includes(istek.method)) {
      const m = await istek.text();
      if (m.length > 4000) return cevap({ hata: 'buyuk' }, 413);
      try { govde = JSON.parse(m || '{}'); } catch { return cevap({ hata: 'gecersiz' }, 400); }
    }
    const nesne = env.MERKEZ.get(env.MERKEZ.idFromName('merkez-1'));
    const [o, d] = await nesne.islem({ yol: u.pathname.slice(5), metot: istek.method, govde, site: u.origin, deneme: env.DENEME_UC });
    return cevap(o, d);
  }
};
