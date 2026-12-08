# Spec — "Apagar meus dados" (item 12 da avaliação /ceo)
Data: 2026-12-07 · Estado: **aprovada pelo dono ("Pode sim", 08/12) e feita na 2.7.14**

## Problema
- O app guarda dados pessoais só no celular, e hoje não há como apagar tudo de uma vez sem desinstalar o app, o que leva o mapa junto.
- Esses dados são: favoritos do telefone (nome e número), contatos do SOS, pessoas do WhatsApp escolhidas, destinos recentes e favoritos, última posição, trilhas, notas e fotos.
- A LGPD pede um jeito simples de a pessoa apagar os próprios dados.

## Solução recomendada
Em Ajustes, uma seção **"Meus dados"** com dois botões:

1. **"Apagar meus dados pessoais"** (uma confirmação). Apaga:
   - `tn_phFav` (favoritos do telefone)
   - `tn_sosC` (contatos do SOS)
   - `tn_waSel` (pessoas do WhatsApp)
   - `tn_navRecent` (destinos recentes e favoritos)
   - `tn_lastPos` (última posição)
   - as mensagens do WhatsApp e o Diagnóstico da voz que estão na memória

   Fica no celular: o mapa offline, os radares, os ajustes e as trilhas.
2. **"Apagar trilhas, notas e fotos"** (duas confirmações: "Tem certeza?" e depois digitar APAGAR). Apaga as pastas `gpx/` e `notas/` do armazenamento do app, inclusive `gpx/Gravações/`.

Antes de apagar, o app mostra quanto vai sumir (quantos favoritos, quantas trilhas…). Depois, fala "Dados apagados".

### Alternativa descartada
Um botão só, que apaga tudo. É mais simples, mas leva junto as trilhas, que a pessoa pode querer guardar.

## Fora de escopo
- O mapa offline e os radares (não são dados pessoais).
- O que já saiu do celular: SMS mandados, buscas feitas no Photon/Valhalla. O app não tem como apagar isso, e o texto diz.
- Backup na nuvem (o app não faz; `allowBackup=false`).

## Arquivos afetados
- `index.html`: seção em Ajustes, funções de apagar e contagem antes de apagar.
- `dev/t35.py` (novo).

## Como saber que deu certo
- Teste: com favoritos, SOS, WhatsApp, recentes e trilhas gravados, o 1º botão zera só os dados pessoais e mantém mapa, radares, ajustes e trilhas.
- Teste: o 2º botão só apaga depois das duas confirmações, e "Cancelar" em qualquer uma não apaga nada.
- Teste: nenhum pedido de rede.

## Risco e volta atrás
- **Apagar sem volta é o risco.** Por isso: contagem antes, confirmação (duas no caso das trilhas) e as trilhas em botão separado.
- Código: reverter o commit. Os dados apagados não voltam; a sugestão é exportar as trilhas (ZIP) antes, e o texto do botão diz isso.

Estimativa: uns 40 min com testes.
