// Gera o PDF do guia a partir de pdf/fonte/guia.html usando o Chromium do Playwright.
// Uso: node scripts/gerar-pdf.js
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const raiz = path.resolve(__dirname, '..');
  const fonte = 'file://' + path.join(raiz, 'pdf', 'fonte', 'guia.html');
  const saida = path.join(raiz, 'pdf', 'Bebe-Dorme-em-5-Dias.pdf');

  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(fonte, { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);

  // Confere se algum conteúdo passou do tamanho da página
  const estouros = await page.$$eval('.page', (pgs) =>
    pgs.map((p, i) => {
      const limite = p.getBoundingClientRect().bottom - 12; // área acima do rodapé
      let maior = 0;
      p.querySelectorAll(':scope > *:not(.rodape)').forEach((el) => {
        maior = Math.max(maior, el.getBoundingClientRect().bottom);
      });
      return { pagina: i + 1, sobra: Math.round(limite - maior) };
    }).filter((x) => x.sobra < 18)
  );
  if (estouros.length) {
    console.error('Conteúdo encostando/estourando o rodapé:', estouros);
    process.exitCode = 1;
  }

  await page.pdf({ path: saida, preferCSSPageSize: true, printBackground: true });
  await browser.close();
  console.log('PDF gerado em', saida);
})();
