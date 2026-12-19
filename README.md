# Case Vitaliza · Módulo 2 · Grupo 07

Case do MBA em IA e Dados para Negócios (Inteli), Módulo 2 — Inteligência de Mercado e
Modelagem Preditiva para Crescimento.

A Vitaliza é um app brasileiro de assinatura para quem treina (corrida com GPS, treinos em
vídeo e rede social). O churn mensal subiu de 5,6% em 2025 para 6,6% em jan–set/2026. O case
pede para medir a base, explicar a subida, segmentar os assinantes, prever quem sai nos 60
dias seguintes ao corte, decidir quem contatar e com qual mensagem, e calcular quanto a ação
rende em reais.

O enunciado, o dicionário de dados e o guia de entregas estão em `documentos/`, em PDF.
Corte dos dados: 30/09/2026.

## ★ Entrega final (semana 10)

| Trilha | O que abrir | O que é |
|---|---|---|
| **Tecnologia** | [**Aplicativo**](https://claude.ai/artifact/3pEwGSZPPYxnfrfTw6DM8R) | Mostra o risco de saída de cada assinante, a decisão de contato e a mensagem escrita por IA. Código em [`app/`](app/) |
| **Tecnologia** | [**Resumo executivo (PDF, 2 páginas)**](artefatos/entrega/tecnologia/resumo_tecnico.pdf) | O que foi feito, por quê, o desempenho do modelo e as escolhas técnicas |
| **Negócios** | [**Plano de intervenção (PDF)**](artefatos/entrega/negocios/board_deck.pdf) | Board Deck: quem contatar, com qual oferta e qual o retorno |
| **Negócios** | [**Planilha de ROI**](artefatos/entrega/negocios/ROI_plano_retencao.xlsx) | A conta do retorno, com as fórmulas abertas |

Comece pelo resumo executivo e depois abra o aplicativo. Tudo o que vale como entrega está em
[`artefatos/entrega/`](artefatos/entrega/); [`artefatos/analises/`](artefatos/analises/) guarda o material de trabalho que a sustenta.

## Onde está cada critério da rubrica

| Critério | Onde está |
|---|---|
| Segmentação e estratégia de intervenção | Board Deck `artefatos/entrega/negocios/board_deck.html` (perguntas 2 a 4); personas em `artefatos/analises/09_personas.html`; efeito da campanha de ago/26 por persona e oferta em `artefatos/analises/11_campanha_personas.html` |
| Racional financeiro (ROI) | pergunta 5 do deck e `artefatos/entrega/negocios/ROI_plano_retencao.xlsx` (fórmulas abertas: LTV, custo da oferta, conversão pelo uplift medido, custo de tokens da IA, payback), gerada por `notebooks/roi_retencao.py` |
| Alinhamento ambidestro | a mesma regra persona → score → oferta em `notebooks/vitrine_app_ouro.py`, no deck e no prompt do app (`app/vitaliza.py`, `contexto` e `prompt`) |
| Modelo preditivo de churn | `artefatos/analises/10_floresta.html`: AUC, importância das variáveis (§8), quem o modelo erra (§7) e a escolha entre precisão e recall (§6) |
| Integração preditivo-generativa | `app/vitaliza.py`: o prompt leva persona, score, oferta e variáveis do cliente; `revisa` confere a mensagem; custo por mensagem e por ciclo em `custo_rs` e `resumo_ciclo` |
| Adequação ao problema | `app/app.py` (Marimo) e a versão de navegador `app/web/`, conferida contra o Python por `node app/web/confere.js` |

Rodar o app (depois do pipeline de "Como rodar", ou só dos três notebooks do `app/README.md`):

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python notebooks/vitrine_app_ouro.py
```

```bash
.venv/bin/marimo run app/app.py
```

O deck em PDF (um slide por página) sai de `.venv/bin/python notebooks/exporta_deck_pdf.py`, que pede o
`playwright` à parte; sem ele, abra o deck no Chrome e tecle "p". Cada decisão e premissa que muda um número está em
[`decisoes.md`](decisoes.md), com ID, motivo e efeito.

## Entregas

| Semana | Prazo | Negócios | Tecnologia |
|---|---|---|---|
| 5 | **15/11/2026, 23:59** (sem nota, só feedback) | Customer Segmentation Report: 3–4 segmentos em cartões de persona, hipóteses de driver de churn, priorização (imediata × monitoramento), gráficos da EDA, limitações | EDA em código + visualizações, com um mini deck contando a história |
| 10 | **20/12/2026, 23:59** (com nota) | Plano de Intervenção de Risco: segmentos de risco do modelo, oferta/comunicação de cada um, ROI esperado | App web (sugestão: Marimo) que mostra o risco de churn de um usuário e gera com IA um texto de retenção personalizado |

Formato livre. Cada um entrega na Adalove o link de uma pasta do Google Drive pública (a
submissão é individual). A rubrica da semana 10 está resumida no [`AGENTS.md`](AGENTS.md#entregas-guia-do-módulo-2)
e completa no guia em `documentos/`.

## Estrutura

```
├── documentos/          # PDFs oficiais: enunciado, dicionário de dados, guia de entregas do M2
├── estudos-analises/    # estudos e relatórios do grupo (não oficiais)
├── artefatos/
│   ├── entrega/         # ★ entrega final: tecnologia/ e negocios/
│   └── analises/        # material de trabalho: EDA, personas, modelo, campanha
├── dados/
│   ├── 1.bronze/   # arquivos originais do curso (não editar)
│   ├── 2.prata/    # bronze limpo — gerado pelos notebooks, fora do git
│   └── 3.ouro/     # tabelas de análise — gerado pelos notebooks, fora do git
├── notebooks/        # um notebook por tabela: <arquivo>_<camada>.py
├── app/              # app da semana 10 (Marimo): score, decisão e mensagem com IA
├── decisoes.md       # decisões e premissas que mudam números
└── memorial.md       # memorial descritivo: conceitos e métodos de cada etapa
```

## Como rodar

Requer Python 3.11 ou mais novo e as bibliotecas de `requirements.txt` (pyarrow, pandas, scikit-learn, plotly, scipy, openpyxl; anthropic e marimo para o app). A partir da raiz:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # uma vez

# prata: um notebook por arquivo; visao_prata.py fica de fora do laço (precisa da prata e do ouro)
for n in notebooks/*_prata.py; do
  case "$n" in */visao_prata.py) continue ;; esac
  .venv/bin/python "$n"
done

.venv/bin/python notebooks/churn_mensal_ouro.py                       # antes do laço: assinantes_30jun26 lê o churn_mensal

# ouro: um notebook por tabela; _ouro.py é helper (ler_prata), não notebook
for n in notebooks/*_ouro.py; do
  case "$n" in */_ouro.py) continue ;; esac
  .venv/bin/python "$n"
done

.venv/bin/python notebooks/conciliacao_segmentos.py                   # cruza os dois k-means (lê o ouro)
.venv/bin/python notebooks/eda_historia.py                            # página-resumo da EDA (00)
.venv/bin/python notebooks/relatorio_segmentacao.py                    # gera o relatório a partir do ouro

# visões: bronze só lê a bronze; prata só depois do ouro, porque compara com o churn_mensal
.venv/bin/python notebooks/visao_bronze.py                            # opcional: perfil da bronze (00a)
.venv/bin/python notebooks/visao_prata.py                             # primeiro olhar da prata (00b)

.venv/bin/python notebooks/conferencias.py                             # confere contagens e números de referência
.venv/bin/python notebooks/confere_relatorio.py                       # confere o relatório contra o ouro
.venv/bin/python notebooks/memorial_tecnico.py                        # memorial técnico (estudos-analises/)
```

A ordem importa: `visao_prata.py` compara a prata com `dados/3.ouro/churn_mensal.csv`, então roda
fora do laço da prata e só depois do ouro completo; `visao_bronze.py` lê apenas a bronze e pode
rodar a qualquer momento. Os laços pulam esses dois arquivos (`visao_prata.py` e o helper
`_ouro.py`) para não rodar notebook de apoio no lugar errado.

Prata e ouro não são versionados: depois de clonar ou de atualizar um notebook, rode os notebooks
para gerar as tabelas. Para editar a redação do relatório, altere o modelo
`estudos-analises/customer_segmentation_report.template.html`, não o HTML gerado; depois execute
`notebooks/relatorio_segmentacao.py`. O resultado fica em `artefatos/analises/customer_segmentation_report.html`;
algumas afirmações exigem revisão humana quando os dados mudam; consulte `estudos-analises/README.md`.

## App de retenção (semana 10)

`app/app.py` é o protótipo preditivo-generativo: escolhe um assinante, roda a random forest
(`dados/3.ouro/floresta.pkl`), mostra score, segmento, decisão do plano e o que pesa no score, simula
mudanças de comportamento e pede a um LLM a mensagem de retenção (push, e-mail ou roteiro de CS), pelo OpenRouter
(grátis) ou pela Anthropic (AP12).
A lógica fica em `app/vitaliza.py` e a regra de contato em `notebooks/vitrine_app_ouro.py` (AP1–AP11 no
`decisoes.md`), a mesma do Board Deck. Detalhes em `app/README.md`.

```bash
.venv/bin/python notebooks/vitrine_app_ouro.py    # depois do pipeline acima: gera dados/3.ouro/vitrine_app.csv
.venv/bin/marimo run app/app.py                   # abre o app
```

Para gerar a mensagem, cada pessoa põe a própria chave (OpenRouter grátis ou Anthropic) num `.env` na raiz, a partir
do `.env.example`: passo a passo em `app/README.md`, seção "Gerar a mensagem com IA". A chave nunca vai para o git.

Versão de navegador (AP10): `app/web/index.html` + `app/web/motor.js` rodam a mesma floresta, a mesma regra e o
mesmo prompt no navegador, com os dados de `app/exporta_web.py` (em `dados/3.ouro/app_web/`, fora do git);
`node app/web/confere.js` confere que score, persona, decisão, prompt e explicação saem iguais aos do Python.

`app/app_retencao.py` e `app/motor.py` são o rascunho descontinuado de um segundo app (PR #4, decisões AW riscadas).

## Tabelas

| Tabela | Notebook | O que tem |
|---|---|---|
| `dados/2.prata/usuarios.csv` | `notebooks/usuarios_prata.py` | contas sem duplicatas, cidade/sexo/sistema padronizados, idade no corte, contas de teste marcadas |
| `dados/2.prata/assinaturas.csv` | `notebooks/assinaturas_prata.py` | retrato de cada assinatura no corte, com `canal`/`metodo` nos rótulos de pagamentos e cortesias marcadas |
| `dados/2.prata/eventos_assinatura.csv` | `notebooks/eventos_assinatura_prata.py` | log de eventos em horário de Brasília, ordenado por usuário, com fase trial/assinatura e sequências estranhas marcadas |
| `dados/2.prata/pagamentos.csv` | `notebooks/pagamentos_prata.py` | cobranças sem duplicatas, em horário de Brasília, valor numérico, devoluções pelo valor cobrado, recusados com valor zero, tentativa reconstruída, taxa e valor líquido |
| `dados/2.prata/uso_mensal.csv` | `notebooks/uso_mensal_prata.py` | uso por usuário e mês, valores intactos, com flags para mês sem treino e mudança de contagem de sessões |
| `dados/2.prata/atividades.parquet` | `notebooks/atividades_prata.py` | treinos em horário de Brasília (Garmin corrigido), tipo em português, sem cópias relógio+app e um só registro por minuto de início, distância e duração corrigidas |
| `dados/2.prata/amizades.csv` | `notebooks/amizades_prata.py` | relações de seguir com `reciproco` e relações depois do corte marcadas |
| `dados/2.prata/campanha_ago26.csv` | `notebooks/campanha_ago26_prata.py` | experimento de ago/26 com `tratado` (1/0) e booleanos em 1/0 |
| `dados/2.prata/onboarding.csv` | `notebooks/onboarding_prata.py` | respostas do onboarding com `dias_por_semana` inteiro e respostas sem conteúdo marcadas |
| `dados/2.prata/feed_posts.csv` | `notebooks/feed_posts_prata.py` | posts com texto limpo, posts removidos e posts depois do corte marcados |
| `dados/2.prata/pesquisa_saida.csv` | `notebooks/pesquisa_saida_prata.py` | respostas de saída com comentário bruto para a extração com IA |
| `dados/2.prata/tickets_suporte.csv` | `notebooks/tickets_suporte_prata.py` | chamados com tempo de resolução, resolvidos depois do corte e abandonados marcados |
| `dados/3.ouro/churn_mensal.csv` | `notebooks/churn_mensal_ouro.py` | churn mensal por plano, canal e método, ago/24–set/26, conferido com o enunciado · gráficos em `artefatos/analises/01_churn_mensal.html` |
| `dados/3.ouro/assinantes_30jun26.csv` | `notebooks/assinantes_30jun26_ouro.py` | um assinante pagante ativo em 30/06/2026, com a saída em jul–set/26 e as variáveis até 30/06 · gráficos em `artefatos/analises/02_quem_saiu.html` |
| `dados/3.ouro/saidas.csv` | `notebooks/saidas_ouro.py` | uma assinatura paga encerrada, com o tipo de saída, a antecedência do aviso e a pesquisa de saída · gráficos em `artefatos/analises/03_por_que_saem.html` |
| `dados/3.ouro/segmentos.csv` | `notebooks/segmentos_ouro.py` | um assinante pagante ativo em 31/07 ou 30/09/2026, com as variáveis do k-means e o segmento · gráficos e personas em `artefatos/analises/04_segmentos.html` |
| `dados/3.ouro/pagamentos_mensal.csv` | `notebooks/pagamentos_mensal_ouro.py` | volume de pagamentos por mês e meio, jul/24–set/26 |
| `dados/3.ouro/variaveis.csv` | `notebooks/variaveis_ouro.py` | distribuição e transformação proposta das variáveis antes de agrupar · `artefatos/analises/03b_variaveis.html` |
| `dados/3.ouro/segmentos_personas.csv` | `notebooks/segmentos_personas_ouro.py` | personas em uso no Artefato 2 (Parados por regra + k-means) · `artefatos/analises/09_personas.html` |
| `dados/3.ouro/scores_floresta.csv` | `notebooks/treino_floresta_ouro.py` | risco de saída em 60 dias por assinante, random forest única · `artefatos/analises/10_floresta.html` |
| `dados/3.ouro/uplift_personas.csv` | `notebooks/uplift_personas_ouro.py` | efeito da campanha de ago/26 por persona, plano e oferta · `artefatos/analises/11_campanha_personas.html` |
| `dados/3.ouro/segmentos_kmeans.csv` | `notebooks/segmentos_kmeans_ouro.py` | 4 segmentos k-means da base paga (31/07 e 30/09/26) com saída em 60 dias · `artefatos/analises/05_segmentos_kmeans.html` |
| `dados/3.ouro/segmentos_plano.csv` | `notebooks/segmentos_plano_ouro.py` | personas L × plano; sinal de saída e término na mesma base · `artefatos/analises/07_segmentos_por_plano.html` |
| `dados/3.ouro/recusas_cobranca.csv` (+ `.xlsx`) | `notebooks/recusas_cobranca_ouro.py` | histórico de cada cobrança recusada e seu desfecho (recuperada, perdida, em aberto), jul/24–set/26 · gráficos em `artefatos/analises/06_recusas_cobranca.html` |

As regras de limpeza de cada tabela estão no cabeçalho do notebook correspondente. O porquê de
cada uma, com o efeito na contagem, está em [`decisoes.md`](decisoes.md).

## Para agentes de IA

O contexto para Claude Code, Codex, Cursor e afins está em [`AGENTS.md`](AGENTS.md)
(o `CLAUDE.md` só importa esse arquivo). Armadilhas novas dos dados e tabelas novas devem ser
registradas lá.
