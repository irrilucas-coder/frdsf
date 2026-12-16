# AGENTS.md · estudio-3d

Esta pasta é a skill **estudio-3d**: vídeo 3D de verdade (Blender + Cycles, ou three.js), escrito em código,
com som sincronizado. Serve para qualquer agente que leia arquivos e rode comandos (Claude Code, Codex, OpenCode,
Gemini CLI, Cursor e outros).

**Antes de qualquer coisa, leia `SKILL.md` nesta mesma pasta e siga-o.** Ele diz o fluxo, os comandos e quais
arquivos de `references/` abrir em cada etapa. Os caminhos `<skill>` do SKILL.md são esta pasta.

Resumo do que nunca muda (detalhes no SKILL.md):

1. Pergunte antes de instalar, baixar ou gastar dinheiro (Blender, pacotes, modelos, texturas, música, voz, nuvem).
2. Nunca desenhe o logo de uma marca: peça o arquivo (SVG) e use `st.svg_logo`.
3. Construa tudo em código, sem modelos baixados, salvo download aprovado. Arquivos que o usuário mandar (modelo 3D,
   embalagem, rótulo, imagem, vídeo, fonte, áudio) têm prioridade: `estudio.py inspect` primeiro, depois use-os fielmente.
4. Espere o OK em cada portão: briefing → roteiro com tempo → teste → storyboard → prévia com som → final.
5. Olhe as folhas de contato que cada comando gera antes de mostrar qualquer coisa ao usuário.
6. O som sai do mesmo relógio da imagem (`st.cue(quadro, ...)`).
7. Textos, fatos e números do usuário são exatos: não invente nem "melhore".

Ponto de partida, sempre:
```
python <esta pasta>/scripts/estudio.py doctor
python <esta pasta>/scripts/estudio.py new meu_video --from mascote|produto|explicativo|vazio
```
(`python3` no Linux/macOS. A CLI só usa a biblioteca padrão do Python.)
