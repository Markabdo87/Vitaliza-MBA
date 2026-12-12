"""Ouro + prata -> ouro: variaveis.csv (uma variável × base × transformação) +
artefatos/03b_variaveis.html.

Pergunta: como se distribuem as variáveis candidatas à segmentação e quais pedem transformação
antes de um método que mede distância (k-means)?

Regras (decisões V1–V4 no decisoes.md):
  1. Base: a do agrupamento L1 (pagantes ativos em 31/07/2026 com a renovação não desligada),
     lida de segmentos.csv; as demais variáveis vêm de segmentos_kmeans.csv, mesma data. Só
     informação até 31/07. A saída não entra na escolha da transformação.
  2. `treinos_semana` divide por 12 mesmo quem chegou há menos de 12 semanas.
     `treinos_semana_exp` divide pelas semanas desde o cadastro, até 12: exposição =
     min(84, dias do cadastro a 31/07, inclusive) ÷ 7. O cadastro, e não o início da assinatura,
     porque os treinos do período de teste já estão em `atividades`.
  3. Cada variável é medida sem transformação, em raiz quadrada, em log (log1p = log(1 + x)) e
     em Yeo-Johnson (referência: a melhor potência ajustada à amostra). Medidas: assimetria,
     maior |z| e % com |z| > 3, depois de padronizar. Raiz e log só em variável sem negativos.
  4. Duas bases: `todos` e `com treino` (ao menos um treino nas 12 semanas). Nas variáveis que
     não têm sentido sem treino (SEM_TREINO), a proposta usa a base `com treino`.
  5. Proposta, por regra (LIMIAR_ASSIM = 1, regra de bolso; LIMIAR_ZEROS = 50%):
       zeros em pelo menos metade da base -> indicador (tem / não tem), fora da distância;
       |assimetria| <= 1                  -> só padronizar;
       senão, log se |assimetria| <= 1 depois dele; senão raiz, com o mesmo critério;
       senão                              -> rever.
     Variável em % (limitada a 0–100) não recebe raiz nem log.
  6. Sensibilidade: o k-means de L (k = 4, mesma semente) refeito com cada mudança, comparado ao
     publicado pelo Rand ajustado. Mede o quanto os grupos dependem da escala; não é segmentação
     nova e não altera segmentos.csv.

O nome do arquivo o deixa depois de segmentos*_ouro.py no laço do ouro, porque lê as duas tabelas.

Uso: .venv/bin/python notebooks/variaveis_ouro.py  (a partir da raiz do repo)
"""
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import PowerTransformer, StandardScaler

from _artefato import CORES, GRADE, Pagina, layout_padrao
from _metricas_segmentacao import K, VARS_L, agrupa
from _ouro import OURO, RAIZ, ler_prata

SAIDA = OURO / "variaveis.csv"
REF = pd.Timestamp("2026-07-31")
JANELA = 84                                    # 12 semanas, a janela de treinos da L3
LIMIAR_ASSIM, LIMIAR_ZEROS = 1.0, 0.5

NOMES = {
    "treinos_semana": "treinos por semana (÷ 12)",
    "treinos_semana_exp": "treinos por semana (desde o cadastro)",
    "dias_sem_treino": "dias sem treino",
    "tempo_casa_dias": "tempo de casa (dias)",
    "pct_ar_livre": "% ao ar livre",
    "km_treino": "km por treino ao ar livre",
    "pct_gps_falho": "% de treinos com GPS falho",
    "treinos_30d": "treinos em 30 dias",
    "tendencia_treino": "tendência de treino",
    "sessoes_app": "sessões no app por mês",
    "conexoes": "conexões recíprocas",
    "posts_90d": "posts em 90 dias",
    "problemas_90d": "chamados + GPS falho em 90 dias",
    "recusas_180d": "recusas em 180 dias",
    "idade": "idade",
}
PERCENTUAIS = {"pct_ar_livre", "pct_gps_falho"}
SEM_TREINO = {"dias_sem_treino", "pct_ar_livre", "km_treino", "pct_gps_falho"}
TRANSF = ["nenhuma", "raiz", "log", "yeo-johnson"]


def le_ouro(arquivo, colunas):
    caminho = OURO / arquivo
    if not caminho.exists():
        sys.exit(f"falta {caminho.relative_to(RAIZ)}: rode notebooks/{caminho.stem}_ouro.py antes")
    return pd.read_csv(caminho, usecols=colunas)


def br(x, d=1):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


# --- 1. base ----------------------------------------------------------------------------------
s = le_ouro("segmentos.csv", ["data_ref", "user_id", "plano", "treinos_12s", *VARS_L, "km_treino",
                              "pct_gps_falho", "conexoes", "segmento"])
s = s[(s.data_ref == "2026-07-31") & (s.segmento != "Já desligou")].drop(columns="data_ref")
n = le_ouro("segmentos_kmeans.csv", ["data_ref", "user_id", "treinos_30d", "tendencia_treino",
                                     "sessoes_app", "posts_90d", "problemas_90d", "recusas_180d",
                                     "idade"])
n = n[n.data_ref == "2026-07-31"].drop(columns="data_ref")
cad = ler_prata("usuarios.csv", ["user_id", "data_cadastro"], datas=["data_cadastro"])
b = s.merge(n, on="user_id", how="left", validate="one_to_one", indicator=True)
assert (b._merge == "both").all(), "assinante de segmentos.csv fora de segmentos_kmeans.csv"
b = b.drop(columns="_merge").merge(cad, on="user_id", how="left", validate="one_to_one")
dias_cad = (REF - b.data_cadastro.dt.normalize()).dt.days + 1
assert dias_cad.notna().all() and (dias_cad >= 1).all(), "cadastro vazio ou depois de 31/07"
b["semanas_exp"] = dias_cad.clip(upper=JANELA) / 7
b["treinos_semana_exp"] = b.treinos_12s / b.semanas_exp
treina = b.treinos_12s > 0

# --- 2. medidas por variável × base × transformação ----------------------------------------------


def aplica(x, t):
    if t == "raiz":
        return np.sqrt(x)
    if t == "log":
        return np.log1p(x)
    if t == "yeo-johnson":
        return pd.Series(PowerTransformer().fit_transform(x.to_frame())[:, 0], index=x.index)
    return x


linhas = []
for v in NOMES:
    for base, m in [("todos", pd.Series(True, index=b.index)), ("com treino", treina)]:
        x = b.loc[m, v].dropna().astype(float)
        for t in TRANSF:
            if t in ("raiz", "log") and x.min() < 0:
                continue
            y = aplica(x, t)
            z = ((y - y.mean()) / y.std()).abs()
            linhas.append({"variavel": v, "base": base, "transformacao": t, "n": len(x),
                           "pct_zeros": 100 * (x == 0).mean(), "mediana": x.median(),
                           "p99": x.quantile(.99), "maximo": x.max(), "assimetria": y.skew(),
                           "z_max": z.max(), "pct_z_acima_3": 100 * (z > 3).mean()})
med = pd.DataFrame(linhas)
ix = med.set_index(["variavel", "base", "transformacao"]).sort_index()


def proposta(v):
    """Regra 5: devolve (proposta, base usada)."""
    base = "com treino" if v in SEM_TREINO else "todos"
    d = ix.loc[(v, base)]
    if d.pct_zeros.iloc[0] >= 100 * LIMIAR_ZEROS:
        return "indicador", base
    if abs(d.loc["nenhuma", "assimetria"]) <= LIMIAR_ASSIM:
        return "só padronizar", base
    if v not in PERCENTUAIS:
        for t in ("log", "raiz"):
            if t in d.index and abs(d.loc[t, "assimetria"]) <= LIMIAR_ASSIM:
                return t, base
    return "rever", base


prop = {v: proposta(v) for v in NOMES}
med["proposta"] = med.variavel.map(lambda v: prop[v][0])
med["base_da_proposta"] = med.variavel.map(lambda v: prop[v][1])
med.round(4).to_csv(SAIDA, index=False)
print(f"{SAIDA.relative_to(RAIZ)}: {len(med)} linhas · base {len(b)} · com treino {treina.sum()}")
print("\n".join(f"  {v:20s} {p} ({base})" for v, (p, base) in prop.items()))

# --- 3. sensibilidade do k-means de L -------------------------------------------------------------


def rotulos(cols, logs=(), raizes=()):
    x = b[cols].astype(float).copy()
    x[list(logs)] = np.log1p(x[list(logs)])
    x[list(raizes)] = np.sqrt(x[list(raizes)])
    return agrupa(StandardScaler().fit_transform(x), K).labels_


L = list(VARS_L)
EXP = ["treinos_semana_exp" if c == "treinos_semana" else c for c in L]
LOG = ["treinos_semana", "dias_sem_treino", "tempo_casa_dias"]
# a proposta da regra 5 nas quatro variáveis, com treinos por semana desde o cadastro
LOG_PROP = [c for c in EXP if prop[c][0] == "log"]
assert all(prop[c][0] in ("log", "só padronizar") for c in EXP), "proposta fora do teste de sensibilidade"
assert adjusted_rand_score(b.segmento, rotulos(L)) == 1.0, "k-means de L não reproduz segmentos.csv"
CASOS = [("log só em tempo de casa", L, ["tempo_casa_dias"]),
         ("raiz só em tempo de casa", L, [], ["tempo_casa_dias"]),
         ("log só em treinos por semana", L, ["treinos_semana"]),
         ("log só em dias sem treino", L, ["dias_sem_treino"]),
         ("só treinos por semana desde o cadastro", EXP, []),
         ("log nas três", L, LOG),
         ("a proposta da seção 4 nas quatro variáveis", EXP, LOG_PROP)]
sens = []
for nome, cols, *mud in CASOS:
    r = rotulos(cols, *mud)
    sens.append({"mudança": nome, "Rand ajustado com os grupos publicados": adjusted_rand_score(b.segmento, r)})
sens = pd.DataFrame(sens)
print(sens.round(3).to_string(index=False))

# --- 4. página ------------------------------------------------------------------------------------
p = Pagina("03b · As variáveis antes de agrupar",
           "Como se distribuem as variáveis candidatas à segmentação e quais pedem transformação "
           "antes do k-means.",
           "fonte: `dados/3.ouro/variaveis.csv`, gerada por `notebooks/variaveis_ouro.py` (decisões V1–V4)")
sem = int((~treina).sum())
nv = b[dias_cad < JANELA]
contagem = pd.Series([x[0] for x in prop.values()]).value_counts()
a = lambda v, t, base="todos": ix.loc[(v, base, t), "assimetria"]  # noqa: E731
p.texto(f"""
**Base.** {br(len(b), 0)} assinantes pagantes ativos em 31/07/2026 com a renovação não desligada, a
mesma base da página [04 · Segmentos](04_segmentos.html). Variáveis medidas até 31/07.

**Por que importa.** O k-means junta quem está perto. Numa variável com cauda longa, poucos
assinantes extremos ficam muito longe dos demais e puxam os centros. Padronizar iguala a escala das
variáveis, mas não encurta a cauda. O método não exige distribuição normal: o objetivo é
impedir que os extremos decidam os grupos.

**Assimetria** é zero numa distribuição equilibrada e positiva quando a cauda está à direita. Acima de 1
(regra de bolso), a variável é candidata a transformação.
""")

p.secao("1. Quais variáveis têm cauda longa, e o que o log resolve")
ordem = sorted(NOMES, key=lambda v: abs(a(v, "nenhuma", prop[v][1])))
f = go.Figure()
f.add_vrect(x0=-LIMIAR_ASSIM, x1=LIMIAR_ASSIM, fillcolor=GRADE, opacity=0.5, line_width=0, layer="below")
for t, cor, simb in [("nenhuma", CORES[1], "circle"), ("raiz", CORES[3], "diamond"), ("log", CORES[0], "square")]:
    vs = [v for v in ordem if (v, prop[v][1], t) in ix.index]
    f.add_trace(go.Scatter(y=[NOMES[v] for v in vs], x=[a(v, t, prop[v][1]) for v in vs], mode="markers",
                           name={"nenhuma": "sem transformação"}.get(t, t),
                           marker=dict(color=cor, size=10, symbol=simb),
                           hovertemplate="%{y}: %{x:.2f}<extra>" + t + "</extra>"))
layout_padrao(f, altura=520)
f.update_layout(hovermode="closest", margin=dict(l=250, t=40, b=60), separators=",.")
f.update_xaxes(title_text="assimetria (faixa cinza = entre −1 e 1)")
f.update_yaxes(categoryorder="array", categoryarray=[NOMES[v] for v in ordem])
p.figura(f, "Assimetria de cada variável, sem transformação e depois de raiz e log. Dias sem treino, % ao ar "
            "livre, km por treino e GPS falho: só quem treinou nas 12 semanas.")
p.texto(f"""
- **Tempo de casa:** assimetria de {br(a('tempo_casa_dias', 'nenhuma'), 2)}, que vai a
  {br(a('tempo_casa_dias', 'log'), 2)} em log. O log também muda o significado: a distância entre 1 e 3 meses
  passa a pesar parecido com a de 1 e 3 anos.
- **O log em tempo de casa tem um custo:** encurta a cauda dos antigos e estica a dos recém-chegados (o maior
  |z| vai de {br(ix.loc[('tempo_casa_dias', 'todos', 'nenhuma'), 'z_max'])} para
  {br(ix.loc[('tempo_casa_dias', 'todos', 'log'), 'z_max'])}). A raiz também cabe na faixa
  ({br(a('tempo_casa_dias', 'raiz'), 2)}) e é mais branda (maior |z| de
  {br(ix.loc[('tempo_casa_dias', 'todos', 'raiz'), 'z_max'])}).
- **Dias sem treino:** {br(a('dias_sem_treino', 'nenhuma'), 2)} na base toda e, mesmo em log,
  {br(a('dias_sem_treino', 'log'), 2)}. Entre quem treinou nas 12 semanas, o log leva a
  {br(a('dias_sem_treino', 'log', 'com treino'), 2)}: falta separar quem não treina (seção 2).
- **Recusas e problemas:** {br(ix.loc[('recusas_180d', 'todos', 'nenhuma'), 'pct_zeros'], 0)}% e
  {br(ix.loc[('problemas_90d', 'todos', 'nenhuma'), 'pct_zeros'], 0)}% da base têm zero. Nenhuma transformação
  espalha um bloco de zeros; a informação útil é "teve ou não teve".
""")

p.secao("2. Quem não treinou é outro público, não um valor extremo")
f = make_subplots(rows=1, cols=2, horizontal_spacing=0.12,
                  subplot_titles=("dias sem treino", "% dos treinos ao ar livre"))
for nome, m, cor in [("treinou nas 12 semanas", treina, CORES[0]), ("não treinou nas 12 semanas", ~treina, CORES[7])]:
    for c, (v, passo, fim) in enumerate([("dias_sem_treino", 10, 220), ("pct_ar_livre", 5, 105)], 1):
        h, bordas = np.histogram(b.loc[m, v], bins=np.arange(0, fim + passo, passo))
        f.add_trace(go.Bar(x=bordas[:-1] + passo / 2, y=h, name=nome, marker_color=cor,
                           showlegend=c == 1, hovertemplate="%{y:,} assinantes<extra>" + nome + "</extra>"), 1, c)
layout_padrao(f, "assinantes (escala log)", altura=340)
f.update_layout(barmode="group", bargap=.1, bargroupgap=0, hovermode="closest", margin=dict(t=64), legend=dict(y=1.2))
f.update_yaxes(type="log", dtick=1)
f.update_yaxes(title_text="", row=1, col=2)
p.figura(f, "Faixas de 10 dias e de 5 pontos percentuais. O eixo vertical é logarítmico, para as barras pequenas aparecerem.")
zero_fechado = int((treina & (b.pct_ar_livre == 0)).sum())
p.texto(f"""
- {br(sem, 0)} assinantes ({br(100 * sem / len(b))}%) não treinaram nas 12 semanas. Na segmentação atual eles
  recebem 0% ao ar livre, o mesmo valor de {br(zero_fechado, 0)} que treinaram só em ambiente fechado.
- Em dias sem treino, o valor deles é limitado pelo início do arquivo (01/01/2026) ou pela data de
  assinatura: o teto de {br(b.dias_sem_treino.max(), 0)} dias é do registro, não do comportamento.
- Transformação não corrige isso. Separar esse público por regra, antes do agrupamento, corrige.
""")

p.secao("3. Dividir por 12 semanas faz o novato parecer parado")
fx = pd.cut(dias_cad, [0, 14, 28, 56, JANELA - 1, 180, 10_000],
            labels=["até 2", "3–4", "5–8", "9–12", "13–26", "mais de 26"])
t_fx = b.groupby(fx, observed=True).agg(assinantes=("user_id", "size"), atual=("treinos_semana", "median"),
                                        corrigido=("treinos_semana_exp", "median"))
f = go.Figure()
for col, nome, cor in [("atual", "÷ 12 semanas (atual)", CORES[1]), ("corrigido", "÷ semanas desde o cadastro", CORES[0])]:
    f.add_trace(go.Bar(x=t_fx.index.astype(str), y=t_fx[col], name=nome, marker_color=cor,
                       text=[br(y) for y in t_fx[col]], textposition="outside", customdata=t_fx.assinantes,
                       hovertemplate="%{y:.2f} · %{customdata:,} assinantes<extra></extra>"))
layout_padrao(f, "treinos por semana (mediana)", altura=340)
f.update_layout(barmode="group", margin=dict(t=48, b=60), separators=",.")
f.update_yaxes(range=[0, t_fx[["atual", "corrigido"]].max().max() * 1.2])
f.update_xaxes(title_text="semanas desde o cadastro, em 31/07/2026")
p.figura(f, "Mediana de treinos por semana com os dois denominadores. Quem tem 12 semanas ou mais não muda.")
p.texto(f"""
- {br(len(nv), 0)} assinantes ({br(100 * len(nv) / len(b))}%) têm menos de 12 semanas de cadastro. A mediana deles
  passa de {br(nv.treinos_semana.median())} para {br(nv.treinos_semana_exp.median())} treinos por semana; a de quem está há
  mais tempo é {br(b[dias_cad >= JANELA].treinos_semana.median())}.
- Com o denominador corrigido, a assimetria é {br(a('treinos_semana_exp', 'nenhuma'), 2)}, contra
  {br(a('treinos_semana', 'nenhuma'), 2)} com a divisão por 12. A diferença é pequena e fica em torno do limite da
  regra: o ganho aqui é medir certo, não a forma da distribuição.
- O começo alto é medido em poucos dias e inclui o entusiasmo da chegada: não indica que o novato vá manter o ritmo.
""")

p.secao("4. Transformação proposta por variável")
TXT = {"log": "log, depois padronizar", "raiz": "raiz, depois padronizar", "indicador": "indicador tem / não tem"}
tab = []
for v in NOMES:
    pr, base = prop[v]
    d = ix.loc[(v, base)]
    alvo = pr if pr in ("log", "raiz") else None
    tab.append({"variável": NOMES[v], "% zeros": d.pct_zeros.iloc[0], "mediana": d.mediana.iloc[0],
                "máximo": d.maximo.iloc[0], "assimetria": d.loc["nenhuma", "assimetria"],
                "assimetria depois": d.loc[alvo, "assimetria"] if alvo else np.nan,
                "maior |z|": d.loc["nenhuma", "z_max"], "maior |z| depois": d.loc[alvo, "z_max"] if alvo else np.nan,
                "proposta": TXT.get(pr, pr), "medida em": base})
p.tabela(pd.DataFrame(tab), "", {"% zeros": "{:.0f}", "mediana": "{:,.1f}", "máximo": "{:,.1f}", "assimetria": "{:.2f}",
                                 "assimetria depois": "{:.2f}", "maior |z|": "{:.1f}", "maior |z| depois": "{:.1f}"})
p.texto(f"""
- **Regra.** Zeros em metade da base ou mais: indicador. Assimetria entre −1 e 1: só padronizar. Acima
  disso: log; se o log passar do ponto, raiz. Percentual não recebe raiz nem log, porque é limitado a 0–100.
- **Vale para métodos de distância.** Árvore de decisão separa por cortes e dá o mesmo resultado com ou
  sem log; o modelo de risco da página 08 não precisa dessas transformações.
- **Leitura.** As medianas dos grupos continuam mostradas em dias e treinos; o log fica só no cálculo.
""")

p.secao("5. Quanto os grupos atuais dependem da escala")
p.tabela(sens, "K-means de quatro variáveis refeito com cada mudança",
         {"Rand ajustado com os grupos publicados": "{:.2f}"})
pior = sens.iloc[:5].set_index("mudança").iloc[:, 0]
p.texto(f"""
- Rand ajustado de 1 quer dizer os mesmos grupos; perto de 0, grupos sem relação. A mudança isolada que mais
  mexe é "{pior.idxmin()}" ({br(pior.min(), 2)}).
- É um teste de sensibilidade, não uma segmentação nova: ainda mantém k = 4 e mistura quem treina com quem não treina.
""")

p.secao("Perguntas para a próxima etapa")
p.texto(f"""
- Quem não treinou nas 12 semanas sai do k-means e vira grupo por regra?
- Treinos por semana passa a contar desde o cadastro?
- O log entra em {" e em ".join(NOMES[c] for c in LOG_PROP)}, como na proposta?
- Em tempo de casa, log (separa melhor os primeiros meses) ou raiz (mexe menos nos extremos)?
- Com o novato medido direito, ele se separa sozinho no agrupamento ou precisa de regra própria?
""")
print(f"artefato: {p.salvar('03b_variaveis.html').relative_to(RAIZ)}")
