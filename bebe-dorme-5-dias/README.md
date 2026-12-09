# Bebê Dorme em 5 Dias · Rotina 0 a 12 Meses

Pacote completo de produto low ticket (PDF) para mães de bebês de 0 a 12 meses.

| Item | Valor |
|---|---|
| Produto | Guia em PDF, 12 páginas + 3 bônus |
| Preço | **R$29,90** (âncora R$67 riscado) |
| Order bump | **R$9,90**: áudios de ruído branco offline, sem anúncio no meio da noite |
| Garantia | 7 dias |
| Checkout | Cakto (link a configurar) |

## Estrutura da pasta

```
bebe-dorme-5-dias/
├── README.md                         ← este arquivo (plano de teste)
├── pdf/
│   ├── Bebe-Dorme-em-5-Dias.pdf      ← PDF final para entregar na Cakto
│   └── fonte/guia.html               ← fonte editável do PDF
├── pagina-de-vendas/
│   └── index.html                    ← página de vendas mobile-first
├── anuncios/
│   ├── imagens/                      ← 6 PNGs: 3 criativos × (feed 4:5 + stories 9:16)
│   ├── criativos-imagem.md           ← textos dos anúncios em imagem (USAR NO TESTE)
│   ├── fonte/criativos.html          ← fonte editável das imagens
│   └── roteiros-meta-ads.md          ← 3 roteiros de vídeo UGC (opcional, para depois)
└── scripts/
    ├── gerar-pdf.js                  ← regera o PDF a partir do HTML
    └── gerar-criativos.js            ← regera as imagens dos anúncios
```

**Editar o PDF:** altere `pdf/fonte/guia.html` e rode `node scripts/gerar-pdf.js` (usa Playwright/Chromium). O script avisa se algum texto estourou a página.

**Antes de publicar a página:**
1. Trocar `#LINK-CHECKOUT-CAKTO` em `pagina-de-vendas/index.html` pelo link do produto.
2. Na Cakto: cadastrar o produto (R$29,90). Passo a passo completo em `cakto/cadastro-cakto.md`, subir o PDF, criar o order bump de R$9,90 com os áudios e ativar a garantia de 7 dias.
3. Instalar o Pixel da Meta na página e na Cakto (evento `Purchase` vindo da Cakto, de preferência com API de Conversões).
4. Substituir os placeholders de depoimento **apenas** por depoimentos reais e autorizados.
5. Preencher as páginas de Termos e Privacidade (links do rodapé).

### Como colocar a página no ar (grátis, ~5 minutos)

1. Na Cakto, copie o link do checkout do produto e troque `#LINK-CHECKOUT-CAKTO` no `index.html` por ele (pode editar no Bloco de Notas).
2. Acesse **app.netlify.com/drop** e crie uma conta grátis.
3. Arraste a pasta `pagina-de-vendas` inteira para a área indicada.
4. Em segundos sai um link do tipo `nome-aleatorio.netlify.app`. Em *Site configuration → Change site name* dá para trocar por algo como `bebedormeem5dias.netlify.app`.
5. (Opcional) Domínio próprio: compre em registro.br (~R$40/ano) e conecte em *Domain management* no Netlify.
6. Para atualizar a página depois, arraste a pasta de novo em *Deploys*.

---

## 1. Validação orgânica (antes de gastar R$1)

Objetivo: confirmar que a dor e o gancho chamam atenção, de graça, em 3 a 5 dias.

1. **Poste os 3 roteiros como Reels/TikTok** (perfil do produto ou da criadora), 1 por dia.
2. **Stories com enquete:** "Seu bebê acorda quantas vezes por noite? 1-2 / 3-4 / 5+". Quem responde 3-4 ou 5+ recebe o link por DM.
3. **Caixinha de perguntas:** "Qual sua maior dificuldade com o sono do bebê?" Use as respostas reais para ajustar headline e ganchos.
4. **Grupos de mães** (onde for permitido divulgar): compartilhe uma dica útil (a tabela de janelas, por exemplo) e ofereça o guia completo.

**Sinais verdes para ir para o pago:**
- Algum vídeo com retenção acima da média do perfil e muitos salvamentos/compartilhamentos.
- Comentários do tipo "o meu é assim", "preciso disso", pedidos de link.
- Pelo menos 1 a 3 vendas orgânicas, ou cliques no link com boa taxa.

Use o vídeo orgânico que mais performou como criativo principal no teste pago.

---

## 2. Conta de lucro

| | Valor |
|---|---|
| Preço | R$29,90 |
| Líquido por venda (após taxas Cakto, estimativa) | **≈ R$25** |
| Bump médio por venda (R$9,90 × ~25-30% de conversão, líquido) | **≈ R$2** |
| **Receita líquida média por cliente** | **≈ R$27** |
| **Teto de CPA (empate)** | **R$27** |
| **CPA alvo** | **abaixo de R$15** (lucro ≥ R$12 por venda) |

> Confira a taxa exata da Cakto no seu painel e refaça a conta: líquido do produto + ~R$2 do bump = teto de CPA.

Com R$180 de teste, o empate é com **7 vendas** (7 × R$27 = R$189). Abaixo de R$15 de CPA significa 12 ou mais vendas.

---

## 3. Plano de teste pago (3 dias · R$180)

**Campanha:** 1 campanha de **Vendas Advantage+**, otimizando para **Compra**.
**Conjuntos:** 3 conjuntos, **R$20/dia cada**, orçamento no conjunto. Um criativo por conjunto, para ler cada ângulo separado:

| Conjunto | Criativo | Orçamento |
|---|---|---|
| CJ1 · Dor | Imagem 1 ("03:12 · Ele acordou de novo.") | R$20/dia |
| CJ2 · Janela | Imagem 2 ("Pode estar indo dormir cansado demais" + tabela bloqueada) | R$20/dia |
| CJ3 · Colo | Imagem 3 ("Só dorme no colo e acorda no berço?") | R$20/dia |

**Total:** 3 × R$20 × 3 dias = **R$180**.

Os anúncios **não mostram preço**: vendem só o clique e mandam sempre para a página de vendas.

> Se a sua conta não permitir 3 conjuntos com orçamento próprio no Advantage+, use uma campanha de **Vendas manual** com orçamento por conjunto (ABO) e a mesma divisão.

**Público (os 3 conjuntos):**
- Mulheres, 22 a 38 anos
- Brasil
- Amplo: sem interesses, deixe o algoritmo achar as mães pelo criativo
- Posicionamentos Advantage+ (automáticos)

**Configuração:**
- Destino: página de vendas → checkout Cakto
- Evento de conversão: Compra (Purchase)
- Não mexa nos anúncios nas primeiras 24 h (fase de aprendizado)

---

## 4. Regras de decisão

Avalie **1 vez por dia**, sempre no mesmo horário, olhando os dados de cada conjunto.

| Métrica | Quando avaliar | Regra |
|---|---|---|
| CTR (link) | após ~1.000 impressões | **abaixo de 0,8% → mata** |
| CPC (link) | após ~R$10 gastos | **acima de R$2,00 → mata** |
| CPA | após gastar ~R$30 no conjunto | **acima de R$30 → mata** (gastou R$30 sem venda também mata) |
| CPA | a partir de 2 vendas | **abaixo de R$15 → escala** |
| CPA | entre R$15 e R$30 | mantém e observa mais 1 dia; troque o gancho se não melhorar |

Diagnóstico rápido:
- **CTR baixo** → o gancho não para o dedo. Regrave os 3 primeiros segundos.
- **CTR bom, mas CPC alto** → público caro ou criativo fraco no meio. Teste outra versão.
- **Clique bom, mas sem venda** → problema na página ou no checkout. Confira velocidade, link e preço visível.

---

## 5. Como escalar o vencedor

Escale só o conjunto com **CPA abaixo de R$15** e pelo menos 2 vendas.

**Opção A · Escala vertical (+20% ao dia)**
- Aumente o orçamento em 20% por dia: R$20 → R$24 → R$29 → R$35 → R$42…
- Aumentos pequenos não reiniciam a fase de aprendizado.
- Se o CPA passar de R$27 por 2 dias seguidos, volte ao orçamento anterior.

**Opção B · Duplicar o vencedor**
- Duplique o conjunto vencedor com orçamento maior (ex.: R$40 a R$60/dia) e mantenha o original rodando.
- Se a cópia segurar o CPA, mantenha. Se não, desligue a cópia e fique com o original.

**Próximos passos depois de validar:**
- Gravar 2 a 3 variações do gancho vencedor (mesma ideia, primeira frase diferente).
- Testar a página com a headline do criativo vencedor.
- Acompanhar a taxa do order bump. Se ficar abaixo de 20%, melhore a descrição no checkout.

---

## Cuidados de conformidade

- Sem promessa de "dormir a noite toda em 1 noite" em anúncio, página ou PDF.
- Sem bebê chorando nos vídeos. Sem imagem de sono inseguro.
- Depoimentos apenas reais, com autorização por escrito.
- Aviso "material educativo, não substitui o pediatra" no PDF, na página e no fim dos vídeos.
