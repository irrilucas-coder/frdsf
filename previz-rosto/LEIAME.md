# Previz cinza — 28 s, 9:16 (1080x1920), 30 fps

`previz_cinza_28s_9x16.mp4` é o **@Video 1** do prompt (`prompt_adaptado.txt`). A **@Image 1** é a foto da sua personagem.

- Cabeça base: MakeHuman base mesh (licença CC0) em `assets/`. Rig, expressões e animação feitos em `previz.py`.
- Cada expressão segue a tabela de tempos do prompt (sorriso de canto 0,3 s, piscada 2,6 s, risada 5,6 s,
  careta 7,4 s, rosnado 9,4 s, olhos arregalados 10,6 s, ombros 13,3 s, grito 14,7 s, tronco 15,5 s,
  língua 17,2–20,7 s, relaxa 22,5 s, cabeça para trás 24,7 s, língua em espiral 26,0–27,2 s).
- Para mudar tempos: edite a "linha do tempo" em `previz.py` e rode `blender -b --python previz.py`,
  depois `blender -b previz.blend -o //render/frames/f_#### -F PNG -a`.
