// Gera as imagens dos anúncios (PNG) a partir de anuncios/fonte/criativos.html.
// Uso: node scripts/gerar-criativos.js
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const raiz = path.resolve(__dirname, '..');
  const fonte = 'file://' + path.join(raiz, 'anuncios', 'fonte', 'criativos.html');
  const pasta = path.join(raiz, 'anuncios', 'imagens');

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 2000 }, deviceScaleFactor: 1 });
  await page.goto(fonte, { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);

  // Confere se algum texto passou da área útil
  const problemas = await page.$$eval('.ad', (ads) => ads.map((ad) => {
    const r = ad.getBoundingClientRect();
    const st = getComputedStyle(ad);
    const limite = r.bottom - parseFloat(st.paddingBottom) + 40;
    let maior = 0;
    ad.querySelectorAll(':scope > *:not(.aviso):not(.lua)').forEach((el) => {
      maior = Math.max(maior, el.getBoundingClientRect().bottom);
    });
    return { nome: ad.dataset.nome, sobra: Math.round(limite - maior) };
  }).filter((x) => x.sobra < 0));
  if (problemas.length) { console.error('Estourou a área útil:', problemas); process.exitCode = 1; }

  const fs = require('fs');
  fs.mkdirSync(pasta, { recursive: true });
  for (const el of await page.$$('.ad')) {
    const nome = await el.getAttribute('data-nome');
    await el.screenshot({ path: path.join(pasta, nome + '.png') });
    console.log('ok', nome);
  }
  await browser.close();
})();
