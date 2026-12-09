# Cadastro na Cakto · Bebê Dorme em 5 Dias

Tudo pronto para copiar e colar. Os nomes dos menus podem mudar um pouco conforme a Cakto atualiza o painel.

**Arquivos que você vai usar:**
- `pdf/Bebe-Dorme-em-5-Dias.pdf`: o produto (guia + 3 bônus no mesmo PDF)
- `cakto/capa-produto-1000x1000.png`: imagem do produto e do checkout

---

## Passo 1 · Conta
1. Crie a conta em **cakto.com.br** e complete o cadastro (CPF/CNPJ e conta bancária para receber).
2. Espere a aprovação da conta, se a Cakto pedir.

## Passo 2 · Criar o produto principal
Menu **Produtos → Criar produto** (tipo: produto digital / infoproduto / e-book).

| Campo | O que colocar |
|---|---|
| Nome | `Bebê Dorme em 5 Dias - Rotina 0 a 12 Meses` |
| Categoria | Saúde e bem-estar / Família / Maternidade (a mais próxima) |
| Preço | **R$ 29,90** |
| Pagamento | Pagamento único · Pix, cartão e boleto |
| Parcelamento | Pode deixar em até 2x ou desligar (valor baixo) |
| Imagem | `capa-produto-1000x1000.png` |
| Garantia | **7 dias** |
| E-mail de suporte | Um e-mail seu só para o produto (ex.: Gmail novo) |
| Página de vendas | O link da página (Netlify ou Lovable) |

**Descrição curta:**
> Rotina gentil em 5 dias para bebês de 0 a 12 meses que acordam várias vezes por noite. Sem deixar chorar. Guia em PDF + 3 bônus.

**Descrição completa:**
> Guia prático em PDF para mães de bebês de 0 a 12 meses. Em 5 dias, um passo por dia, você monta uma rotina de sono gentil, sem método de deixar chorar:
> • Dia 1: sinais de sono e janelas por idade
> • Dia 2: ritual noturno em 5 passos
> • Dia 3: quebra gentil do "só dorme mamando ou no colo"
> • Dia 4: sonecas e despertares noturnos
> • Dia 5: regressões, dentição e como manter a rotina
> Bônus: checklist do quarto com sono seguro, diário do sono de 7 dias e tabela de janelas mês a mês.
> Material educativo. Não substitui o pediatra.

## Passo 3 · Entrega do PDF
Escolha uma das opções (a que o painel oferecer):
- **Área de membros da Cakto (recomendado):** crie um curso/conteúdo "Bebê Dorme em 5 Dias", adicione uma aula "Seu guia" e anexe o PDF. A compradora recebe o acesso por e-mail automaticamente.
- **Arquivo/link de entrega:** suba o PDF direto no produto, ou cole um link do Google Drive com permissão "qualquer pessoa com o link pode ver".

**Mensagem de boas-vindas (e-mail de entrega):**
> Oi! Que bom ter você aqui 💜
> Seu guia **Bebê Dorme em 5 Dias** já está liberado. Comece hoje pelo Dia 1: ele leva só alguns minutos e já ajuda na hora de dormir.
> Faça um dia de cada vez e tenha paciência: os resultados aparecem aos poucos, com constância.
> Qualquer dúvida, é só responder este e-mail.

## Passo 4 · Order bump (R$ 9,90)
> ⚠️ **Você ainda precisa ter os áudios de ruído branco** antes de ativar o bump. Use áudios próprios ou com licença para revenda. Sugestão: 3 faixas de 1 hora em MP3 (ruído branco, ruído rosa e "chuva suave"), em um ZIP.

1. Crie **outro produto**: `Áudios de Ruído Branco Offline` · **R$ 9,90** · entrega do ZIP pelo mesmo método do Passo 3.
2. No produto principal, vá em **Checkout → Order bump** (ou "Ofertas adicionais") e adicione esse produto.

**Texto da caixinha do bump:**
> **SIM, quero os áudios de ruído branco por só R$ 9,90!**
> 3 áudios para baixar e tocar **offline**, sem anúncio aparecendo no meio da noite e acordando o bebê. Ajudam a abafar barulhos da casa nas sonecas e à noite.

## Passo 5 · Checkout
- Coloque a capa e o nome do produto no topo.
- Deixe só os campos essenciais (nome, e-mail, CPF se a Cakto exigir, telefone opcional). Menos campos = mais vendas.
- Ative **Pix** em destaque (é o que mais converte no low ticket).
- Se tiver opção de "recuperação de carrinho/Pix pendente" por e-mail ou WhatsApp, ative.

## Passo 6 · Pixel da Meta
1. No Gerenciador de Eventos do Meta, copie o **ID do Pixel**.
2. Na Cakto: **Integrações → Facebook/Meta Pixel**, cole o ID. Se tiver campo de **token da API de Conversões**, preencha também.
3. Instale o mesmo Pixel na página de vendas (Netlify: colar o código no `<head>` do `index.html`; Lovable: pedir no chat "adicione o Pixel da Meta com o ID ...").
4. Faça uma compra teste (ou use o modo teste) e veja se o evento **Purchase** aparece no Gerenciador de Eventos.

## Passo 7 · Link do checkout
Copie o **link do checkout** do produto e:
- me mande, para eu colocar na página, **ou**
- troque `#LINK-CHECKOUT-CAKTO` no `index.html` (ou o `CHECKOUT_URL` no Lovable).

## Checklist final
- [ ] Produto R$ 29,90 criado, com capa e garantia de 7 dias
- [ ] PDF chegando por e-mail após a compra (teste com seu próprio e-mail)
- [ ] Bump R$ 9,90 com os áudios (ou desligado até ter os áudios)
- [ ] Pixel instalado na Cakto e na página, Purchase disparando
- [ ] Link do checkout colocado na página
- [ ] Página publicada e abrindo bem no celular
