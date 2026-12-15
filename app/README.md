# App de retenção da Vitaliza (Tecnologia, semana 10)

Protótipo preditivo-generativo: escolhe-se um assinante, o app roda a random forest de churn treinada em Python,
mostra a chance de a assinatura acabar em 60 dias, a ação do plano de retenção e escreve a mensagem com IA
(pelo OpenRouter, `meta/muse-ember-1.1:free`, ou pelo Claude Sonnet 5.5; AP12), usando o segmento, o score e as variáveis do cliente.

| Arquivo | O que faz |
|---|---|
| `app.py` | Interface em Marimo: escolha do assinante, risco e decisão, explicação do score, simulação, mensagem e resumo do ciclo |
| `vitaliza.py` | Lógica sem interface: carrega o modelo, calcula e explica o score, monta o prompt, chama a API, confere a mensagem e calcula o custo |
| `exporta_web.py` | Exporta para `dados/3.ouro/app_web/` os dados da versão de navegador (modelo, assinantes, briefing) |
| `web/` | Versão de navegador do mesmo app (`index.html` + `motor.js`), conferida contra o Python por `web/confere.js` (AP10) |
| `app_retencao.py`, `motor.py` | Rascunho descontinuado do PR #4 (AW riscadas no `decisoes.md`); não é o app da entrega |

## Como rodar

A partir da raiz do repositório, com Python 3.11 ou mais novo:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Gerar o ouro que o app lê (prata, depois o ouro inteiro; ver `AGENTS.md`). O mínimo, se a prata já existe:

```bash
.venv/bin/python notebooks/segmentos_personas_ouro.py
.venv/bin/python notebooks/treino_floresta_ouro.py     # ~3 min: floresta.pkl e scores_floresta.csv
.venv/bin/python notebooks/vitrine_app_ouro.py         # vitrine_app.csv: variáveis + regra de contato
```

Chave da API: crie na raiz um arquivo `.env` (fica fora do git) com **uma** destas linhas:

```
OPENROUTER_API_KEY=sua-chave      # grátis: crie em openrouter.ai/keys; o app usa meta/muse-ember-1.1:free
ANTHROPIC_API_KEY=sua-chave       # Claude Sonnet 5.5, pago
```

Cada pessoa usa a própria chave. **Não suba a chave para o git**: o repositório é público, e uma chave sem crédito
continua funcionando nos modelos grátis, em nome de quem a criou. Para trocar o modelo, defina `VITALIZA_MODELO_IA`
(o preço precisa estar em `vitaliza.PRECOS`).

Sem a chave, o app abre normalmente, mostra o prompt e desliga só o botão de gerar a mensagem.

Abrir o app:

```bash
.venv/bin/marimo run app/app.py
```

## O que entra no prompt

O briefing (instrução de sistema) é fixo: tom da Vitaliza, só as ofertas do case, nada sobre risco, saúde ou
resultado prometido, formato de push, e-mail e roteiro de CS. O contexto muda a cada assinante: segmento e descrição,
score e faixa de risco, plano, canal, oferta e condições, motivo da ação e as variáveis do briefing do slide 4 do Board
Deck (treinos por semana, dias sem treino, tempo de casa, % ao ar livre, dias até renovar). O objetivo de saúde do
cadastro não entra (B7).

Antes de exibir, o app confere a mensagem contra o briefing (palavras proibidas, desconto sem cupom, cupom sem os 30%, tamanho,
roteiro de CS só no canal CS) e pede
revisão humana se algo falhar. Também mostra os tokens usados e o custo da mensagem em reais.

## De onde vêm os números

- Modelo: `dados/3.ouro/floresta.pkl` (J1–J11). O app recalcula o score com as mesmas árvores, e
  `vitrine_app_ouro.py` para se o resultado não bater com `scores_floresta.csv`.
- Regra de contato: `vitrine_app_ouro.py` (AP1–AP6 e AP9), que segue o plano do Board Deck (B9–B11). O teste dos
  Irregulares sorteia metade para o grupo de controle (AP9): eles aparecem como "testar", sem oferta e sem mensagem.
- Custo: pelo preço do modelo que respondeu (`vitaliza.PRECOS`; zero no modelo grátis, com o custo da versão paga ao lado) e câmbio de R$ 5,70 da planilha de ROI. A conta do ROI (B20) usa o Claude Sonnet 5.5 (AP12).

## Versão de navegador (`web/`)

A mesma conta do app em JavaScript, sem servidor Python: score com as 300 árvores, persona, regra de contato,
prompt, explicação do score e revisão do texto. Na página publicada no claude.ai, a mensagem é escrita pela conta de
quem abre, sem chave dentro do arquivo.

```bash
.venv/bin/python app/exporta_web.py      # depois de vitrine_app_ouro.py: gera dados/3.ouro/app_web/*.json
node app/web/confere.js                  # JS × Python: score, persona e decisão nos 14.753; prompt e explicação em 403
```

Para abrir ou publicar, junte numa pasta `web/index.html`, `web/motor.js` e `apoio.json`, `modelo.json` e
`clientes.json` de `dados/3.ouro/app_web/` (o `python.json` só serve à conferência). Mudou a regra, o briefing ou o
prompt em `vitaliza.py` ou `vitrine_app_ouro.py`? Mude `web/motor.js` junto e rode o confere.
