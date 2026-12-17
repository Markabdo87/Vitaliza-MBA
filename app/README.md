# App de retenção da Vitaliza (Tecnologia, semana 10)

Protótipo preditivo-generativo: escolhe-se um assinante, o app roda a random forest de churn treinada em Python,
mostra a chance de a assinatura acabar em 60 dias, a ação do plano de retenção e escreve a mensagem com IA
(pelo OpenRouter, `z-ai/glm-5.3:free`, ou pelo Claude Sonnet 5.5; AP12), usando o segmento, o score e as variáveis do cliente.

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

Abrir o app:

```bash
.venv/bin/marimo run app/app.py
```

## Gerar a mensagem com IA: passo a passo

O score, a decisão e a simulação funcionam sem nada disso. A chave só liga o botão **Gerar mensagem com IA**.
Cada pessoa do grupo faz uma vez, na própria máquina.

**1. Escolha o provedor.** Os dois usam o mesmo briefing, o mesmo prompt e a mesma revisão do texto (AP12).

| Provedor | Custo | Modelo que o app usa | Onde criar a chave |
|---|---|---|---|
| **OpenRouter** (recomendado para o grupo) | grátis, sem cartão | `z-ai/glm-5.3:free` | https://openrouter.ai/keys |
| Anthropic | pago (precisa de crédito na conta) | `claude-sonnet-5-5` | https://console.anthropic.com/settings/keys |

**2. Crie a chave.** No OpenRouter: entre com Google ou GitHub, vá em **Keys → Create Key**, dê um nome
(ex.: `vitaliza`) e copie a chave, que começa com `sk-or-v1-`. Ela só aparece uma vez; se perder, crie outra. Na
Anthropic, o caminho é **API Keys → Create Key**, e a chave começa com `sk-ant-`.

**3. Ponha a chave no `.env`, na raiz do repositório** (a mesma pasta do `AGENTS.md`):

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

Abra o `.env` num editor e cole a chave logo depois do `=` da linha do seu provedor, sem aspas e sem espaço:

```
OPENROUTER_API_KEY=sk-or-v1-...
ANTHROPIC_API_KEY=
```

Preencha só uma. Se as duas estiverem preenchidas, vale o OpenRouter. Salve o arquivo.

**4. Confira** (mostra o provedor e o modelo, nunca a chave):

```bash
.venv/bin/python -c "import sys; sys.path.insert(0, 'app'); import vitaliza as vz; print(vz.PROVEDOR, vz.MODELO_IA, 'chave ok' if vz.tem_chave() else 'SEM CHAVE')"
```

O esperado é `openrouter z-ai/glm-5.3:free chave ok`.

**5. Abra o app**, escolha um assinante que recebe contato (por exemplo o **Cliente 1** dos exemplos do Board
Deck) e clique em **Gerar mensagem com IA**. Leva uns 10 segundos.

### Se der errado

| O que aparece | O que fazer |
|---|---|
| Botão desligado e aviso para criar o `.env` | O app não achou a chave: confira o passo 4. Se mexeu no `.env` com o app aberto, feche (Ctrl+C no terminal) e abra de novo |
| Botão desligado e "Sem mensagem para este assinante" | Normal: o plano não contata esse assinante (Parados, controle do teste, anual, Veteranos) |
| `OpenRouter respondeu 401` | Chave errada ou apagada: copie de novo ou crie outra |
| `OpenRouter respondeu 429` | Limite do modelo grátis (por minuto e por dia): espere um pouco e tente de novo |
| `OpenRouter respondeu 402` | O modelo escolhido não é grátis: confira `VITALIZA_MODELO_IA` no `.env` |
| "fora do formato JSON" ou "veio sem ..." | O modelo errou o formato: clique de novo |
| Aviso amarelo de revisão humana | A mensagem saiu, mas fere uma regra do briefing (ex.: fala de desconto sem cupom); leia antes de usar |

### Segurança da chave

- **Nunca** coloque a chave no `.env.example`, em notebook, no código ou em mensagem do grupo. O repositório é
  **público**: chave que sobe para o GitHub é chave de todo mundo. Mesmo sem crédito, uma chave do OpenRouter
  funciona nos modelos grátis e gasta o seu limite.
- Antes de commitar, `git status` não pode mostrar o `.env`. O `.gitignore` já barra, mas não force (`git add -f`).
- Se uma chave vazar, apague no site (**Keys → Delete**) e crie outra.
- Para usar outro modelo, acrescente `VITALIZA_MODELO_IA=...` no `.env` e o preço dele em `PRECOS`, em `vitaliza.py`.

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
  O cupom também é sorteado entre os 10% de maior score (B25): metade recebe desafio + cupom, a outra metade só o
  desafio, para medir o que o cupom soma.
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
