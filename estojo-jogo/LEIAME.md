# Estojo de jogo para impressão 3D — v1

Tamanho padrão de caixa de jogo/Blu-ray: 135 x 171 mm, 14 mm fechado. Design próprio, sem logos ou artes de marca:
a capa é um papel/adesivo do cliente (área útil 128 x 160 mm).

## Arquivos (pasta stl/)
| Arquivo | Imprimir |
|---|---|
| estojo_base.stl | metade de trás: encaixe do disco (6 pétalas), compartimento do chaveiro, 2 linguetas de trava |
| estojo_tampa.stl | metade da frente: 4 presilhas para o manual/pôster dobrado (até ~2,8 mm), covinhas da trava |
| estojo_inteiro.stl | as duas metades juntas, aberto (opcional, se couber na mesa: 271 x 171 mm) |
| chaveiro.stl | miniatura do estojo (21 x 31 x 3,5 mm) com argola; cabe no compartimento |

## Impressão (FDM)
- Face lisa para baixo, como os arquivos já estão. Sem suporte.
- PLA ou PETG, bico 0,4, camada 0,2 mm, 3 paredes, 15–20 % de preenchimento.
- Dobradiça: depois de imprimir, alinhe os nós e passe um pedaço de **filamento 1,75 mm** pelo furo (1,95 mm). Corte rente.
- Se o disco ficar justo ou solto no encaixe, ajuste o diâmetro do lábio em `estojo.py` (`labio`) e gere de novo.

## Gerar de novo / alterar medidas
```
pip install manifold3d trimesh
python3 estojo.py
blender -b --python render_vistas.py   # imagens de apresentação
```
