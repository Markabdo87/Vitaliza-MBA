# App de retenção da Vitaliza (Tecnologia, semana 10)

Protótipo preditivo-generativo: escolhe-se um assinante, o app roda a random forest de churn treinada em Python,
mostra a chance de a assinatura acabar em 60 dias, a ação do plano de retenção e escreve a mensagem com IA
(Claude Sonnet 5.5), usando o segmento, o score e as variáveis do cliente.

| Arquivo | O que faz |
|---|---|
| `app.py` | Interface em Marimo: escolha do assinante, risco e decisão, explicação do score, simulação, mensagem e resumo do ciclo |
| `vitaliza.py` | Lógica sem interface: carrega o modelo, calcula e explica o score, monta o prompt, chama a API, confere a mensagem e calcula o custo |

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

Chave da API: crie na raiz um arquivo `.env` (fica fora do git) com a linha

```
ANTHROPIC_API_KEY=sua-chave
```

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
- Custo: preço do Claude Sonnet 5.5 (US$ 2 e US$ 10 por milhão de tokens) e câmbio de R$ 5,70 da planilha de ROI.
