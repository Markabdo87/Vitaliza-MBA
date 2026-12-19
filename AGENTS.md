# AGENTS.md — Case Vitaliza · Grupo 07

Contexto para agentes de IA (Claude Code, Codex, Cursor…) que trabalharem neste repositório.
Este é o arquivo-fonte: o `CLAUDE.md` só importa este aqui. **Edite apenas o AGENTS.md.**

Conversas e textos de entrega em pt-BR; código, nomes de arquivo e commits em inglês ou pt-BR
sem acento, como já está no repo.

## O case

Inteli MBA · Módulo 2 (Inteligência de Mercado e Modelagem Preditiva). A Vitaliza é um app
brasileiro (fictício) de assinatura para quem treina. O churn mensal subiu de 5,6% (2025) para
6,6% (jan–set/2026). O case percorre descritiva → diagnóstica → preditiva → prescritiva:
medir a base, explicar a subida, segmentar, prever quem sai em 60 dias (até 29/11/2026),
extrair variáveis de texto/imagem com IA, decidir quem contatar (uplift, campanha de ago/26),
calcular o retorno em R$ e escrever a mensagem.

Fontes oficiais, em `documentos/`:
- `Vitaliza - Enunciado do case.pdf` — objetivos (seção 02) e premissas de negócio (seção 03:
  preços, taxas, custos, CAC, limites do CRM). Toda conta de R$ parte da seção 03.
- `Vitaliza - Dicionário de dados.pdf` — colunas de cada arquivo. Corte dos dados: 30/09/2026.
- `[Inteli MBA] Guia Aluno - Entrega de Artefatos - Módulo 2 (2026.2B).pdf` — o que se
  entrega, quando e a rubrica (resumo abaixo).

Na dúvida sobre um número ou regra de negócio, confira no PDF; não invente premissa.

`estudos-analises/` guarda estudos do grupo que **não são fonte oficial**. Hoje há o
`Vitaliza - Relatorio final do case.pdf` (25/10/2026, Marcos), uma primeira versão das
respostas aos oito objetivos. Os números dele ainda não são gerados pelos notebooks do repo:
use como hipótese a conferir, não como referência.

## Entregas (guia do Módulo 2)

Duas entregas, cada uma com um artefato de **Negócios** e um de **Tecnologia**. O formato é
livre (PDF, PPT, planilha, documento…). Entrega-se uma pasta no Google Drive **com
compartilhamento público** (pasta e arquivos), e o link vai na Adalove: turma Módulo 2 →
"Atividades por unidade" → semana da entrega. **A submissão é individual**: cada um dos quatro
envia o link.

| Semana | Prazo | Negócios | Tecnologia |
|---|---|---|---|
| 5 | **15/11/2026, 23:59** | **Customer Segmentation Report**: relatório executivo com 3–4 segmentos em cartões de persona; hipóteses de driver de churn por segmento; priorização preliminar (ação imediata × monitoramento); visualizações vindas da EDA; seção de limitações | **EDA** em código + visualizações: carrega, limpa e visualiza a base; acha padrões e correlações com churn; gera os gráficos do relatório; sustenta a segmentação; conta a história num **mini deck** |
| 10 | **20/12/2026, 23:59** | **Plano de Intervenção de Risco (Churn)**: quais segmentos de risco (vindos do modelo) recebem intervenção, a oferta/comunicação de cada um e o ROI esperado | **App web preditivo-generativo**: protótipo que (1) roda o modelo de churn treinado em Python e mostra o risco de um usuário e (2) chama uma API de IA generativa para escrever um texto de retenção personalizado |

Ferramentas sugeridas: Python (EDA, modelo e integração), **Marimo** (protótipo do app) e uma
API generativa (Gemini, GPT, Claude).

A semana 5 **não tem nota**: só um feedback do professor/mentor para orientar a semana 10.
Correção da semana 10 em até 2 semanas após o prazo, com devolutiva na Adalove.

Rubrica da semana 10 (proficiente 7–8,9 · excepcional 9–10 · abaixo de 7):

| Trilha | Critério | Peso | O que separa o excepcional | O que derruba |
|---|---|---|---|---|
| Negócios | Segmentação e estratégia de intervenção | 40% | Estratégia personalizada por segmento, hipótese clara de driver e teste/aprendizado embutido | Segmentos genéricos ou desconectados do modelo; oferta única para todos |
| Negócios | Racional financeiro (ROI da retenção) | 40% | Modelo realista com LTV, custo da intervenção, conversão esperada, **custo de IA (tokens, infraestrutura)** e KPIs (taxa de retenção, uplift, payback) | ROI vago, sem premissas, conversão de 100% ou sem custo da intervenção |
| Negócios | Alinhamento ambidestro | 20% | Os segmentos alimentam o briefing da GenAI e a leitura do modelo | Plano desconectado do modelo e do app |
| Tecnologia | Modelo preditivo de churn | 40% | Interpretação crítica (importância de variáveis, análise de erros) e escolha justificada entre precisão e recall para retenção | Modelo sem avaliação, ou métricas sem interpretação |
| Tecnologia | Integração preditivo-generativa | 40% | O prompt usa dinamicamente segmento, score de risco e variáveis do cliente | Integração quebrada ou texto genérico que ignora o modelo |
| Tecnologia | Adequação ao problema | 20% | Código organizado e documentado; interface que mostra viabilidade de escala (UX, desempenho, manutenção) | App desconectado do churn ou que não navega |

Consequências para o trabalho no repo:
- O que entra no relatório e no deck da semana 5 sai de notebooks que rodam do zero (a rubrica
  pede "código + visualizações").
- Segmentos, modelo, plano e mensagem precisam ser **a mesma linha**: segmento → risco →
  oferta → prompt. A rubrica pune peças desconectadas em três critérios.
- A conta de ROI usa as premissas da seção 03 do enunciado **mais** o custo de tokens da API.

## Como o grupo trabalha

Quatro pessoas, um repo (`origin` = `github.com/Markabdo87/Vitaliza-MBA`), ramo `main`.
A palavra-chave é **verificável**: qualquer número tem que poder ser refeito por outra
pessoa a partir da bronze, rodando os notebooks e lendo o `decisoes.md`.

Quatro peças, cada uma com uma skill em `.claude/skills/` (outros agentes: leiam o `SKILL.md`
correspondente quando a situação aparecer):

| Peça | Regra curta | Skill |
|---|---|---|
| **Git** | Ao abrir a sessão, puxe o que o grupo subiu. Ao fechar, commit + `pull --rebase` + push (com confirmação) + handoff na seção "Em aberto" do `decisoes.md` | `git-do-grupo` |
| **`decisoes.md`** | Log de toda decisão e premissa que muda um número: limpeza, premissa de negócio, definição de métrica, escolha de análise. ID, motivo e efeito numérico. Não se apaga linha antiga, risca e aponta para a nova | `registrar-decisao` |
| **Camadas** | bronze (imutável) → prata (limpa, mesmo grão) → ouro (cruzada/agregada). Cada tabela tem um notebook que a gera do zero | `camadas-de-dados` |
| **Análise** | Uma etapa por vez: confere a métrica no glossário, gera ouro + página em `artefatos/analises/`, confere com o enunciado, mostra, discute, registra e só então segue. Cada etapa atualiza também o `memorial.md` (conceitos, ferramentas e pontos em debate) | `etapa-de-analise` |

Ciclo de uma limpeza: perfila a bronze → decide cada problema → escreve
`notebooks/<arquivo>_prata.py` com as regras na docstring → roda e mede → registra no
`decisoes.md` → cadastra a tabela abaixo → sobe tudo no mesmo commit.

O `.claude/settings.json` bloqueia edição da bronze, leitura de `.env`, `push --force`,
`reset --hard` e `git clean`, e roda um hook no início da sessão que compara o repo com o
`origin`.

## Estrutura

```
documentos/        # fontes oficiais do curso em PDF: enunciado, dicionário, guia de entregas
estudos-analises/  # relatório de segmentação (Camila) e memorial técnico (gerado por notebooks/memorial_tecnico.py)
artefatos/
├── entrega/    # ★ o que se entrega na semana 10: tecnologia/ (resumo) e negocios/ (deck e ROI); o app fica em app/
└── analises/   # material de trabalho: páginas HTML do ouro, geradas pelos notebooks (vão para o git)
dados/
├── 1.bronze/   # arquivos como vieram do curso. NUNCA editar.
├── 2.prata/    # bronze limpa, uma tabela por arquivo de origem, mesma granularidade
└── 3.ouro/     # tabelas de análise (cruzamentos, agregados, base de modelagem, scores)
notebooks/      # um notebook por tabela gerada: <tabela>_<camada>.py
decisoes.md     # ★ fonte da verdade: decisões, premissas e pendências ("Em aberto")
memorial.md     # memorial descritivo: conceitos e debate de método, etapa por etapa
.claude/        # settings do projeto, hook de início de sessão e skills
```

Regras das camadas:
- Bronze é imutável. Toda correção vira código em `notebooks/`, nunca edição à mão de CSV.
- Prata: corrige formato, remove duplicata comprovada e **marca** suspeitas com colunas
  `flag_*` em vez de apagar. Guarde o valor original em `<coluna>_bronze` quando corrigir.
  Não agrega nem cruza tabelas.
- Ouro: lê só da prata; aqui se cruza por `user_id` e se agrega.
- Prata e ouro não vão para o git: são recriadas rodando os notebooks.
- Cada notebook gera sua tabela do zero, roda da raiz e documenta as regras na docstring.
  Pode ser `.py` ou Jupyter (`.ipynb`), a gosto de quem escreve: o que importa é rodar do zero.
- Ao criar uma tabela nova, registre-a em "Tabelas prontas" abaixo.
- `artefatos/analises/00_historia_da_eda.html` resume as páginas 01–04, 03b e 09 (EDA da semana 5, no lugar do
  mini deck); é gerada por `notebooks/eda_historia.py`, que lê o ouro e não cria tabela.
- `artefatos/entrega/negocios/ROI_plano_retencao.xlsx` é a conta única do ROI do slide 5 (B17–B20), gerada por
  `notebooks/roi_retencao.py` a partir do ouro, com as fórmulas abertas; edite o notebook, não a planilha.
- App da semana 10 (Tecnologia): **um só**, `app/app.py` (Marimo) com a lógica em `app/vitaliza.py` e a base
  `vitrine_app.csv` (AP1–AP11). `app/web/` é a versão de navegador do mesmo app: `app/exporta_web.py` gera os dados em
  `dados/3.ouro/app_web/` (fora do git) e `node app/web/confere.js` confere o JavaScript contra o Python; mudou regra,
  prompt ou briefing em `vitaliza.py`/`vitrine_app_ouro.py`, mude `app/web/motor.js` e rode o confere. `app/app_retencao.py`,
  `app/motor.py`, `notebooks/_plano.py`, `notebooks/app_clientes.py` e `artefatos/analises/12_app_retencao.html` são rascunho
  descontinuado do PR #4 (AW riscadas): não tire número deles.
- `artefatos/analises/artefato_1_corrigido.html` é a versão corrigida do Artefato 1 (D1–D4), gerada por
  `notebooks/artefato_1_corrigido.py` com as personas Y; o texto mora no próprio notebook.
- `artefatos/analises/customer_segmentation_report.html` (Artefato 1 original, mantido para comparação) é gerado por `notebooks/relatorio_segmentacao.py`
  a partir do ouro e de `estudos-analises/customer_segmentation_report.template.html`. Edite o
  template, não o HTML gerado; leia `estudos-analises/README.md` para as ressalvas e validações.
  Páginas de apoio intermediárias ficam em `artefatos/analises/`.
- `artefatos/entrega/tecnologia/resumo_tecnico.html` é o resumo executivo de Tecnologia, **editado à mão** (não há notebook):
  mudou um número do modelo, da campanha ou do ROI, atualize o HTML e gere o PDF de novo (A4, duas páginas, fundo ligado).
- Ouro lê a prata com `ler_prata` (`notebooks/_ouro.py`): para com mensagem clara se o
  arquivo ou uma coluna sumiu e avisa se a prata é mais velha que o notebook que a gera.
  Nenhum número da página fica fixo no código: texto e rótulos saem do cálculo, para o ouro
  continuar certo quando um colega atualizar a prata.
- Ouro com gráfico gera também uma página em `artefatos/analises/NN_<tabela>.html` (helper
  `notebooks/_artefato.py`). As páginas vão para o git, para o grupo abrir sem rodar nada;
  só têm agregados. A análise anda uma etapa por vez: gera, discute com o grupo, registra
  no `decisoes.md`, e só então parte para a próxima.

Rodar (a partir da raiz do repo):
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
.venv/bin/python notebooks/eda_historia.py                            # página-resumo 00 (lê o ouro)
.venv/bin/python notebooks/relatorio_segmentacao.py                    # gera relatório a partir do ouro
.venv/bin/python notebooks/artefato_1_corrigido.py                    # Artefato 1 corrigido (lê ouro e prata)
.venv/bin/python notebooks/roi_retencao.py                           # planilha única do ROI do slide 5 (lê o ouro; B17–B20)

# visões: bronze só lê a bronze; prata só depois do ouro, porque compara com o churn_mensal
.venv/bin/python notebooks/visao_bronze.py                            # opcional: perfil da bronze (00a)
.venv/bin/python notebooks/visao_prata.py                             # primeiro olhar da prata (00b)

.venv/bin/python notebooks/conferencias.py                             # confere tudo
.venv/bin/python notebooks/confere_relatorio.py                       # confere o relatório contra o ouro
.venv/bin/python notebooks/memorial_tecnico.py                        # memorial técnico (estudos-analises/)
.venv/bin/marimo run app/app.py                                       # app de retenção (semana 10); OPENROUTER_API_KEY (grátis) ou ANTHROPIC_API_KEY no .env, ver app/README.md
.venv/bin/python app/exporta_web.py && node app/web/confere.js         # versão de navegador do app (AP10): dados + conferência JS × Python
.venv/bin/python notebooks/exporta_deck_pdf.py                         # opcional: Board Deck em PDF (pede playwright à parte; ou tecla "p" no Chrome)
```
Os dois laços pulam os notebooks de apoio: `visao_prata.py` lê a prata inteira e compara com o
`churn_mensal` do ouro (roda fora do laço da prata, depois do ouro completo e antes das
conferências); `_ouro.py` é helper e não é notebook. `visao_bronze.py` só lê a bronze, então pode
rodar a qualquer momento.
Os notebooks de prata usam a biblioteca padrão do Python 3, menos `atividades_prata.py`, que
lê parquet e precisa do `pyarrow`. Os de ouro usam `pandas` e `plotly` e rodam com o venv
(`.venv/bin/python notebooks/<tabela>_ouro.py`); planilha `.xlsx` usa `openpyxl`; todos em `requirements.txt`. Dependência nova entra no
`requirements.txt` com versão fixada.

## Armadilhas conhecidas dos dados

O dicionário avisa: ninguém limpou os dados, e formatos, fusos e nomes variam entre arquivos.
Já confirmado:

- **Fusos:** eventos das lojas (App Store / Google Play) vêm em UTC (`...Z`); o site grava em
  horário de Brasília. Converta tudo para Brasília antes de cortar por dia/mês.
- **Nomes de canal diferem entre arquivos:** `pagamentos` usa `cartao`/`pix_automatico`;
  `assinaturas` usa `web_cartao`/`web_pix` (e `interno` para cortesia).
- **pagamentos.csv** (detalhes no notebook `pagamentos_prata.py`):
  - 1.941 cobranças duplicadas (mesmo usuário, segundo, valor e status, IDs seguidos);
  - valor do site em `R$ 39,90` até jun/2025, depois `39.90`;
  - estornos/chargebacks lançados pelo preço de tabela, não pelo valor cobrado
    (−39,90 em quem pagou 34,90; −299,90 em quem pagou 239,90 com cupom);
  - a coluna `tentativa` não registra retentativa: recusa seguida de nova cobrança aparece
    como `tentativa = 1` de novo. Use `tentativa_real` da prata.
  - recusados vêm com o valor tentado em `valor`; na prata ficam com 0 (P12). Sem retentativa
    aprovada, a assinatura expira 7 dias depois da recusa no site e 16 dias na loja.
- Preço: mensal R$ 34,90 até 28/02/2026 e R$ 39,90 desde 01/03/2026; anual R$ 299,90
  (R$ 239,90 no 1º ano com cupom de influenciador).
- **Nem todo "loja" é UTC.** UTC com `Z`: `pagamentos` e `eventos_assinatura` (lojas).
  **UTC sem `Z`**: `atividades` com origem Garmin (mesmo formato do horário de Brasília, só
  a origem revela). Já em Brasília: `usuarios.data_cadastro`, `assinaturas` (só data, também
  na loja), `tickets_suporte` (inclusive canal `loja`), `feed_posts`, `campanha_ago26`.
- **Datas depois do corte** em arquivos que deveriam parar em 30/09/2026: `amizades.desde`
  (até 09/10), `feed_posts` (até 07/10), `tickets_suporte.resolvido_em`. Use os `flag_*` de
  corte da prata em toda variável de modelo.
- **usuarios.csv** tem 959 contas duplicadas (mesmo e-mail, cópia mais nova com maiúscula;
  inclui todos os cadastros "futuros", até 2027). Nenhum outro arquivo as usa: cruze sempre
  com a prata. Há 60 contas de teste da Vitaliza (`flag_conta_teste`), as mesmas 60
  assinaturas `cortesia`/`interno` (`flag_cortesia`), sem cobrança nem evento.
- **Histórico começa em 01/07/2024.** Assinaturas encerradas antes disso não existem no
  arquivo (churn anterior a jul/2024 não é calculável), e 5.200 assinaturas antigas entram
  no log já no meio, sem `assinatura_iniciada`.
- **Uma assinatura por `user_id`** em `assinaturas` e `eventos_assinatura` (o dicionário diz
  que pode haver mais): ninguém volta a assinar nos dados.
- **eventos_assinatura:** no site, cancelar gera `cancelamento_web` **e**
  `renovacao_automatica_desligada`, então não some os dois. Avisos de loja chegam até 1 dia depois
  da expiração (`flag_apos_fim`). `detalhe` (motivo do fim) só existe no site.
- **uso_mensal:** em 2025 só há linha em mês com treino; em 2026 também em mês sem treino
  (`flag_sem_treino`), então contar linhas entre os anos mistura populações. `sessoes_app` muda
  de escala em mar/2026 (−45% por treino). Em 2026 subconta treinos de relógio frente a
  `atividades`.
- **atividades:** o arquivo só cobre 01/01–30/09/2026 (não há treino de 2024–2025); desde 15/04/2026 o app grava `tipo` em inglês (`run`, `walk`…); treino de
  relógio chega duas vezes (relógio + app, removido pela T3); GPS falho (`gps_ok = False`) só na
  versão nova do app, com distância sem sentido.
- **Novato sem 12 semanas de histórico:** 1.948 pagantes de 31/07 têm menos de 12 semanas de cadastro. `treinos_semana`
  de `segmentos.csv` divide por 12 para todos e os faz parecer parados; use a de `segmentos_personas.csv` (V3).
- **Dois treinos do mesmo usuário no mesmo minuto** (tipo ou medidas diferentes) não são a cópia
  relógio + app da T3. A prata deixa **um** registro por (`user_id`, `inicio_brt`) — relógio antes
  de app, menor `atividade_id` no empate —, o que é **premissa** (um treino por minuto), não erro
  comprovado (T12): 1.467 linhas removidas, 1.350 usuários. Não existe mais
  `flag_inicio_repetido`, e L e N leem a mesma base (N9).
- **Incidente técnico em mai–jun/2026:** pico de tickets de GPS/percurso não gravado
  (~1.200 chamados), coerente com o GPS falho de `atividades`. Candidato a causa do churn.
- **`periodo_carencia` revela o desfecho:** o evento tem a data da recusa, mas só existe nas recusas que terminam em
  perda (1.321 de 1.321; nenhuma das 1.881 recuperadas). Não use como variável de modelo (J11).
- **Categorias preenchidas por pessoas divergem do texto livre**: `pesquisa_saida.motivo_principal`
  em ~metade dos casos (`preco` quase nunca fala de dinheiro) e
  `tickets_suporte.categoria_atendente` em ~1/3. Os textos são mensagens-base repetidas com
  variação de digitação; datas no texto são relativas ("daqui 17 semanas") e precisam ser
  ancoradas na data do registro.

Ao descobrir uma armadilha nova, acrescente aqui.

## Tabelas prontas

| Tabela | Notebook | Grão | Observações |
|---|---|---|---|
| `dados/2.prata/usuarios.csv` | `notebooks/usuarios_prata.py` | uma conta | 63.989 contas sem duplicatas; para análise de cliente filtre `flag_conta_teste = 0`; `idade_corte` vazia em 3.837 contas; hora de cadastro só vale com `flag_hora_cadastro_desconhecida = 0` |
| `dados/2.prata/assinaturas.csv` | `notebooks/assinaturas_prata.py` | uma assinatura (= um `user_id`), retrato de 01/10/2026 | situação atual, não histórico (para datas passadas use eventos); `canal`/`metodo` alinhados a pagamentos; filtre `flag_cortesia = 0` para base paga; `flag_inicio_antes_historico` = sem rastro nos logs |
| `dados/2.prata/eventos_assinatura.csv` | `notebooks/eventos_assinatura_prata.py` | um evento | ordenada por `user_id` e `seq_usuario`; horários em Brasília (`data_hora_brt`, `mes`); fim de assinatura = `assinatura_expirada`, fim de trial = `trial_expirado`; linhas com `flag_apos_fim = 1` não mudam o estado (contam como causa do fim, não como evento novo) e conte cancelamento por `renovacao_automatica_desligada` (não some `cancelamento_web`) |
| `dados/2.prata/pagamentos.csv` | `notebooks/pagamentos_prata.py` | uma cobrança | inclui recusados com `valor` e `valor_liquido` zerados (P12; valor tentado em `valor_bronze`); para faturamento some `valor` (bruto) ou `valor_liquido` (após taxas) |
| `dados/2.prata/uso_mensal.csv` | `notebooks/uso_mensal_prata.py` | um usuário e mês | jan/25–set/26; valores da bronze intactos. Para comparar 2025 com 2026 filtre `flag_sem_treino = 0`; não compare `sessoes_app` antes e depois de mar/26 (`flag_sessoes_nova_contagem`); em 2026 subconta treinos de relógio |
| `dados/2.prata/atividades.parquet` | `notebooks/atividades_prata.py` | um treino, e no máximo um por (`user_id`, `inicio_brt`) | 1.251.108 treinos (T3 e T12); `inicio_brt` em Brasília, `tipo` em português (6 tipos). Para minutos e km, ignore nulos em `duracao_min`/`distancia_km`; a base já conta uma vez os registros repetidos (premissa da T12, relógio antes de app). Set/2026: 150.742 treinos; 36.551 usuários no arquivo |
| `dados/2.prata/amizades.csv` | `notebooks/amizades_prata.py` | uma relação de seguir (mão única) | `seguidor_id` segue `seguido_id` desde `desde` (data, sem hora); `reciproco` marca conexão mútua; para variável de modelo filtre `flag_apos_corte = 0` |
| `dados/2.prata/campanha_ago26.csv` | `notebooks/campanha_ago26_prata.py` | um assinante sorteado em 10/08/2026 | `tratado` (1/0) é o tratamento do uplift; booleanos em 1/0; controle tem envio, canal, título e oferta vazios; abertura e clique medem atenção, não retenção |
| `dados/2.prata/onboarding.csv` | `notebooks/onboarding_prata.py` | uma conta (`user_id` único) | texto livre com original em `*_bronze`; para extração use `objetivo_texto` não nulo e `flag_objetivo_sem_conteudo = 0`; `dias_por_semana` já é inteiro 1–7 |
| `dados/2.prata/feed_posts.csv` | `notebooks/feed_posts_prata.py` | um post | texto original em `texto_bronze`; post removido tem `texto` nulo e `flag_post_removido = 1`; para modelo filtre `flag_apos_corte = 0` |
| `dados/2.prata/pesquisa_saida.csv` | `notebooks/pesquisa_saida_prata.py` | uma resposta | 643 respostas de 641 contas, só de quem cancelou pelo site, 01/06–30/09/2026; `comentario` é texto bruto para a extração com IA; `motivo_principal` diverge do comentário em 220 de 452 casos com tema (Q7); `flag_resposta_repetida` marca 2 contas com duas respostas |
| `dados/2.prata/tickets_suporte.csv` | `notebooks/tickets_suporte_prata.py` | um chamado | 4.422 chamados de 3.989 contas, 01/07/2025–30/09/2026, `aberto_em` em Brasília; `texto_cliente` é texto bruto para a extração com IA; `categoria_atendente` diverge do texto em 33,6% (S9); para variável de modelo trate `flag_resolvido_pos_corte = 1` como aberto; `flag_aberto_antigo` marca chamados abandonados |
| `dados/3.ouro/churn_mensal.csv` | `notebooks/churn_mensal_ouro.py` | mês × recorte × segmento | ago/24–set/26; churn = perdas ÷ ativos no dia 1 (G1), reproduz o enunciado; recortes total, plano, canal, plano_canal, metodo; gera `artefatos/analises/01_churn_mensal.html` |
| `dados/3.ouro/assinantes_30jun26.csv` | `notebooks/assinantes_30jun26_ouro.py` | um assinante pagante ativo em 30/06/2026 | 14.059 assinantes, `saiu` = fim entre 01/07 e 30/09/2026 (2.343, 16,7%) (K1); variáveis medidas até 30/06; compare dentro de `plano` e, no anual, só `vence_jul_set = 1` (K6); `renovacao_30jun` = renovação ligada/desligada em 30/06 (K7); gera `artefatos/analises/02_quem_saiu.html` |
| `dados/3.ouro/saidas.csv` | `notebooks/saidas_ouro.py` | uma assinatura paga encerrada (= um `user_id`) | 17.830 saídas de 07/07/2024 a 30/09/2026; `tipo_saida` voluntária/involuntária/devolução pelo `motivo_fim` (W2), a soma por mês = perdas do `churn_mensal` (W3); `antecedencia_dias` só nas voluntárias, pelo último desligamento (W4); `pesquisa_*` só para quem respondeu (site, jun–set/26); gera `artefatos/analises/03_por_que_saem.html` |
| `dados/3.ouro/segmentos.csv` | `notebooks/segmentos_ouro.py` | um assinante pagante ativo × `data_ref` (2026-07-31 ou 2026-09-30) | `segmento` = Parados, Ativos ao ar livre, Ativos em ambiente fechado, Veteranos (k-means k = 4 nas quatro variáveis da aula, ajustado em 31/07, L1–L5) ou Já desligou (renovação desligada, fora do agrupamento); `saiu_60d` só em 31/07 e fora de Já desligou (L2); 30/09 classificado com os mesmos centros (L8), 14.753 ativos; gera `artefatos/analises/04_segmentos.html` |
| `dados/3.ouro/segmentos_personas.csv` | `notebooks/segmentos_personas_ouro.py` | um assinante pagante ativo × `data_ref` (2026-07-31 ou 2026-09-30) | **segmentação em uso no Artefato 2** (Y1–Y7): `segmento` = Parados (regra), Irregulares, Regulares ao ar livre, Regulares em ambiente fechado, Veteranos (k-means) ou Já desligou; `segmento_artefato1` = grupo de L; `recusa_180d` = lista de cobrança; `treinos_semana` conta desde o cadastro (difere da coluna de mesmo nome em `segmentos.csv`); gera `artefatos/analises/09_personas.html` |
| `dados/3.ouro/scores_floresta.csv` | `notebooks/treino_floresta_ouro.py` | assinante × data de referência (31/07 e 30/09/26) | **modelo de churn em uso** (J1–J11), random forest única: `score` = chance de a assinatura encerrar em 60 dias (31/07 out-of-bag; 30/09 até 29/11/2026), inclui "Já desligou"; para lista de ação, ordene dentro da renovação ligada; AUC 0,925 no teste, 0,68 nos mensais de renovação ligada; gera `floresta.pkl` e `artefatos/analises/10_floresta.html`; ~3 min |
| `dados/3.ouro/uplift_personas.csv` | `notebooks/uplift_personas_ouro.py` | quadro × persona × plano × oferta | efeito da campanha de 10/08/2026 contra o controle, em p.p. (I1–I6): `efeito_pp` negativo = menos saídas; `leitura` firme, indício ou sem efeito claro; **Parados saem mais quando contatados**; gera também `uplift_faixas.csv` (efeito por faixa de risco nos Regulares mensais, I6, com os cortes do score) e `artefatos/analises/11_campanha_personas.html` |
| `dados/3.ouro/vitrine_app.csv` | `notebooks/vitrine_app_ouro.py` | um assinante pagante ativo em 30/09/2026 | **base do app** (`app/`, AP1–AP9): variáveis do modelo, `score` (confere com `scores_floresta.csv`), `segmento`, `acao`/`canal_contato`/`oferta`/`motivo` do plano do deck e `corte_cupom` (0,188, 479 elegíveis; cupom sorteado para 243, B25); gera também `vitrine_app_medianas.csv`; rode depois de `treino_floresta_ouro.py` |
| `dados/3.ouro/variaveis.csv` | `notebooks/variaveis_ouro.py` | variável × base × transformação | 15 variáveis candidatas à segmentação em 31/07/2026: assimetria, zeros e extremos sem transformação, em raiz, log e Yeo-Johnson, com a proposta por regra (V1–V4); gera `artefatos/analises/03b_variaveis.html` |
| `dados/3.ouro/pagamentos_mensal.csv` | `notebooks/pagamentos_mensal_ouro.py` | mês × meio de pagamento | jul/24–set/26; aprovadas, devoluções (no mês do lançamento) e recusadas; `valor_bruto` = aprovado − devolvido; soma set/26 = referência abaixo |
| `dados/3.ouro/segmentos_kmeans.csv` | `notebooks/segmentos_kmeans_ouro.py` | assinante × data de referência (31/07 e 30/09/26) | k-means k = 4 em 9 variáveis de comportamento (N1–N7); `segmento`, variáveis, plano/canal/sistema e `saiu_60d` (só em 31/07); gera `artefatos/analises/05_segmentos_kmeans.html` |
| `dados/3.ouro/conciliacao_segmentos.csv` | `notebooks/conciliacao_segmentos.py` | segmento L × segmento N × data de referência | cruza `segmentos.csv` (L1–L8) com `segmentos_kmeans.csv` (N1–N7); assinantes e saída em 60 dias pelas duas réguas (decisão e fim); alimenta o Customer Segmentation Report (X1) |
| `dados/3.ouro/segmentos_plano.csv` | `notebooks/segmentos_plano_ouro.py` | persona L × plano em 31/07/2026 | base comum de 11.688 assinantes com renovação não desligada; sinal L e término N em 60 dias, sem priorização (X2); gera `artefatos/analises/07_segmentos_por_plano.html` |

| `dados/3.ouro/recusas_cobranca.csv` | `notebooks/recusas_cobranca_ouro.py` | uma cobrança recusada | jul/24–set/26, 3.250 recusas com desfecho `recuperada`/`perdida`/`em_aberto` (R1–R5); gera também `recusas_cobranca.xlsx` e `artefatos/analises/06_recusas_cobranca.html` |
| `dados/3.ouro/validacao_arvore.csv` | `notebooks/validacao_arvore_ouro.py` | um corte de score | árvore de decisão na persona Ativos ao ar livre · mensal (31/07/26, H1–H7): precisão, recall, VP/FP/FN e valor líquido por oferta, com o retido valendo o CAC de R$ 118 (desafio, cupom com dois aceites); reversão medida na campanha de ago/26; gera `artefatos/analises/08_validacao_arvore.html` |
| ~~`dados/3.ouro/app_clientes.csv`~~ | `notebooks/app_clientes.py` | um assinante pagante ativo em 30/09/2026 | **Rascunho descontinuado (15/12/2026): use `vitrine_app.csv`.** Era a tabela do app paralelo do PR #4 (AW1–AW8, riscadas): variáveis do modelo, `score` refeito com o `floresta.pkl` (igual ao `scores_floresta.csv`), `segmento` (persona ou Já desligou), `lista_cobranca` e a decisão do plano (`acao`, `oferta`, `canal_contato`, `custo_mes`, `gera_mensagem`); regra em `notebooks/_plano.py`; roda fora do laço do ouro, depois dele; o app é `app/app_retencao.py` (Marimo) |

Número de referência para conferir a prata: faturamento de set/2026 = R$ 489.873,50 bruto,
R$ 434.056,93 líquido de taxas. `notebooks/conferencias.py` confere esse e os demais números
de referência e cruzamentos de uma vez; rode depois de mexer em qualquer notebook.

## Regras de trabalho

- Números das entregas saem sempre dos nossos dados (ouro). Os do enunciado, dos slides e das
  aulas são referência para conferir: podem variar um pouco conforme a limpeza (B1).
- Mostre a regra junto com o número: a mesma conta dá resultados diferentes conforme o
  arquivo e a regra (o próprio enunciado avisa). Diga qual arquivo, filtro e corte usou.
- Não use informação posterior ao corte (30/09/2026) em variáveis de modelo.
- Textos de entrega descrevem o produto, não o processo ("corrigimos", "primeiro tentamos…").
- Não commite credenciais nem chaves de API (extração com IA e app). Use `.env`, fora do git; o app lê o `.env` da raiz.
- Não faça push sem a pessoa confirmar: o repo é do grupo inteiro.
