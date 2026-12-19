"""Ouro + prata -> ouro: segmentos_personas.csv (um assinante pagante ativo × data de referência) +
artefatos/analises/09_personas.html.

A segmentação em uso no Artefato 2. Substitui, para o plano da semana 10, as duas segmentações do
Artefato 1 (L, segmentos.csv; N, segmentos_kmeans.csv), que continuam no repo como foram entregues.

Pergunta: tratadas a ausência de treino e a cauda longa, em quantos grupos os pagantes se dividem, e
quem são essas pessoas?

Regras (decisões Y1–Y7 no decisoes.md):
  1. Base: a de L1 (segmentos.csv), nas duas datas, 31/07 e 30/09/2026. Quem já desligou a renovação
     é lista à parte ("Já desligou"), não persona.
  2. `Parados` por regra: nenhum treino nas 12 semanas até a data de referência (V2).
  3. Os demais entram no k-means com quatro variáveis: treinos por semana desde o cadastro (até 12
     semanas, V3), dias sem treino, tempo de casa e % ao ar livre. Log nas duas primeiras, raiz ou log
     em tempo de casa (regra 4), % só padronizada.
  4. Transformação de tempo de casa e k escolhidos sem olhar a saída nem o plano: entre as
     combinações com Rand mínimo >= 0,90 em 30 reamostras, a de maior silhueta, com k de 3 a 5
     (k = 2 só separa ar livre de ambiente fechado). O notebook para se a escolha deixar de ser
     ESCOLHA, para que nomes e textos não descrevam outros grupos.
  5. Nomes por regra sobre as medianas: menor % ao ar livre = Regulares em ambiente fechado; maior tempo de casa
     entre os demais = Veteranos; dos dois restantes, mais treinos por semana = Regulares ao ar
     livre e menos = Irregulares (que misturam os dois tipos de treino).
  6. 30/09 é classificado com a padronização e os centros de 31/07.
  7. `recusa_180d` = 1 se houve cobrança recusada nos 180 dias até a data (lista operacional de
     cobrança; substitui o grupo "Cobrança falhando" de N). Atravessa as personas.
  8. `saiu_60d` (L2, só em 31/07) descreve os grupos depois de prontos. O perfil de cadastro (idade,
     sexo, cidade, aquisição, relógio, nível, dias por semana planejados) descreve e não agrupa.

Uso: .venv/bin/python notebooks/segmentos_personas_ouro.py  (a partir da raiz do repo, depois de
segmentos_ouro.py e segmentos_kmeans_ouro.py; o laço do ouro já roda nessa ordem)
"""
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.metrics import adjusted_rand_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler

from _artefato import CORES, Pagina, layout_padrao
from _metricas_segmentacao import LIMIAR_RAND, agrupa, estabilidade, indices_reamostras, silhueta
from _ouro import OURO, RAIZ, ler_prata

SAIDA = OURO / "segmentos_personas.csv"
REF, REF_ATUAL = "2026-07-31", "2026-09-30"
JANELA, REAMOSTRAS = 84, 30
K_FAIXA = (3, 4, 5)
TEMPO = {"raiz": np.sqrt, "log": np.log1p}
ESCOLHA = ("raiz", 4)                              # resultado da regra 4, conferido a cada execução
ORDEM = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos"]
COR = dict(zip(ORDEM, [CORES[7], CORES[1], CORES[3], CORES[0], CORES[2]]))


def le_ouro(arquivo, colunas):
    caminho = OURO / arquivo
    if not caminho.exists():
        sys.exit(f"falta {caminho.relative_to(RAIZ)}: rode notebooks/{caminho.stem}_ouro.py antes")
    return pd.read_csv(caminho, usecols=colunas)


def br(x, d=1):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


# --- 1. base ----------------------------------------------------------------------------------
s = le_ouro("segmentos.csv", ["data_ref", "user_id", "plano", "canal", "metodo", "sistema", "renovacao",
                              "treinos_12s", "dias_sem_treino", "tempo_casa_dias", "pct_ar_livre",
                              "saiu_60d", "segmento"]).rename(columns={"segmento": "segmento_artefato1"})
n = le_ouro("segmentos_kmeans.csv", ["data_ref", "user_id", "recusas_180d", "idade", "relogio_conectado"])
b = s.merge(n, on=["data_ref", "user_id"], how="left", validate="one_to_one")
assert b.recusas_180d.notna().all(), "assinante de segmentos.csv fora de segmentos_kmeans.csv"
cad = ler_prata("usuarios.csv", ["user_id", "data_cadastro", "sexo", "cidade", "canal_aquisicao"],
                datas=["data_cadastro"])
onb = ler_prata("onboarding.csv", ["user_id", "nivel", "dias_por_semana"])
b = (b.merge(cad, on="user_id", how="left", validate="many_to_one")
      .merge(onb, on="user_id", how="left", validate="many_to_one"))
dias = (pd.to_datetime(b.data_ref) - b.data_cadastro.dt.normalize()).dt.days + 1
assert dias.notna().all() and (dias >= 1).all(), "cadastro vazio ou depois da data de referência"
b["treinos_semana"] = b.treinos_12s / (dias.clip(upper=JANELA) / 7)
b["recusa_180d"] = (b.recusas_180d > 0).astype(int)
desligou, treina = b.renovacao == "desligada", b.treinos_12s > 0
assert (desligou == (b.segmento_artefato1 == "Já desligou")).all()

# --- 2. k-means em quem treinou --------------------------------------------------------------------
NO_KM = ~desligou & treina
a = b[NO_KM & (b.data_ref == REF)]


def matriz(d, tempo):
    return pd.DataFrame({"treinos": np.log1p(d.treinos_semana), "sem_treino": np.log1p(d.dias_sem_treino),
                         "tempo": TEMPO[tempo](d.tempo_casa_dias), "ar_livre": d.pct_ar_livre})


amostras = indices_reamostras(len(a), 0, REAMOSTRAS)
linhas = []
for tempo in TEMPO:
    X = StandardScaler().fit_transform(matriz(a, tempo))
    for k in K_FAIXA:
        rot = agrupa(X, k).labels_
        e = estabilidade(X, rot, amostras, k)
        linhas.append({"tempo de casa": tempo, "k": k, "silhueta": silhueta(X, rot), "Rand mínimo": e["minimo"],
                       "Rand médio": e["medio"], "outra semente": e["outra"]})
grade = pd.DataFrame(linhas)
print(grade.round(3).to_string(index=False))
ok = grade[grade["Rand mínimo"] >= LIMIAR_RAND]
if ok.empty:
    sys.exit("nenhuma combinação é estável nas reamostras: rever variáveis")
venc = ok.loc[ok.silhueta.idxmax()]
if (venc["tempo de casa"], int(venc.k)) != ESCOLHA:
    sys.exit(f"a regra 4 agora escolhe {venc['tempo de casa']}, k = {int(venc.k)}, e não {ESCOLHA}: "
             "reveja nomes, textos e decisão Y3 antes de publicar")
TEMPO_ESC, K = ESCOLHA
esc = StandardScaler().fit(matriz(a, TEMPO_ESC))
km = agrupa(esc.transform(matriz(a, TEMPO_ESC)), K)
grupo = pd.Series(km.labels_, index=a.index)
med = a.groupby(grupo)[["treinos_semana", "tempo_casa_dias", "pct_ar_livre"]].median()
nomes = {med.pct_ar_livre.idxmin(): "Regulares em ambiente fechado"}
nomes[med.drop(index=list(nomes)).tempo_casa_dias.idxmax()] = "Veteranos"
resto = med.drop(index=list(nomes)).treinos_semana
nomes[resto.idxmax()], nomes[resto.idxmin()] = "Regulares ao ar livre", "Irregulares"
assert sorted(nomes.values()) == sorted(set(ORDEM) - {"Parados"}), "a regra de nomes não separou os grupos"

b["segmento"] = "Parados"
b.loc[desligou, "segmento"] = "Já desligou"
b.loc[NO_KM, "segmento"] = pd.Series(km.predict(esc.transform(matriz(b[NO_KM], TEMPO_ESC))), index=b.index[NO_KM]).map(nomes)
assert (b.loc[a.index, "segmento"] == grupo.map(nomes)).all()
b[["data_ref", "user_id", "segmento", "segmento_artefato1", "treinos_semana", "dias_sem_treino", "tempo_casa_dias",
   "pct_ar_livre", "treinos_12s", "recusa_180d", "plano", "canal", "metodo", "sistema", "renovacao",
   "saiu_60d"]].to_csv(SAIDA, index=False)

# --- 3. perfil --------------------------------------------------------------------------------------


def wilson(k, n_, z=1.96):
    p_ = k / n_
    c = (p_ + z * z / (2 * n_)) / (1 + z * z / n_)
    m = z * np.sqrt(p_ * (1 - p_) / n_ + z * z / (4 * n_ * n_)) / (1 + z * z / n_)
    return 100 * (c - m), 100 * (c + m)


h = b[(b.data_ref == REF) & ~desligou].copy()
hoje = b[b.data_ref == REF_ATUAL]
n_hoje = hoje.segmento.value_counts()
media = 100 * h.saiu_60d.mean()
g = h.groupby("segmento")
pf = pd.DataFrame({
    "assinantes": g.size(), "em 30/09": n_hoje.reindex(ORDEM), "% da base": 100 * g.size() / len(h),
    "treinos/semana": g.treinos_semana.median(), "treinos/semana (média)": g.treinos_semana.mean(), "dias sem treino": g.dias_sem_treino.median(),
    "meses de casa": g.tempo_casa_dias.median() / 30.4375, "% ao ar livre": g.pct_ar_livre.median(),
    "% anual": 100 * g.plano.apply(lambda x: (x == "anual").mean()),
    "saída 60 dias (%)": 100 * g.saiu_60d.mean()}).loc[ORDEM]
pf.loc["Parados", "% ao ar livre"] = np.nan        # sem treino não há percentual
ic = {sg: wilson(h[h.segmento == sg].saiu_60d.sum(), (h.segmento == sg).sum()) for sg in ORDEM}


def fatia(col, valor):
    """% de `valor` entre quem tem o campo preenchido."""
    x = h[h[col].notna()]
    return 100 * (x[col] == valor).groupby(x.segmento).mean()


top_cid = h.cidade.value_counts().index[0]
cadastro = pd.DataFrame({
    "idade (mediana)": g.idade.median(), "% mulheres": fatia("sexo", "F"), f"% {top_cid}": fatia("cidade", top_cid),
    "% com relógio": 100 * g.relogio_conectado.apply(lambda x: (x != "nenhum").mean()),
    "% android": fatia("sistema", "android"), "% aquisição orgânica": fatia("canal_aquisicao", "organico"),
    "% influenciador": fatia("canal_aquisicao", "influenciador"), "% iniciante": fatia("nivel", "iniciante"),
    "dias/semana planejados": g.dias_por_semana.mean()}).loc[ORDEM]
amp = (cadastro.max() - cadastro.min())
planos = h.groupby(["segmento", "plano"]).saiu_60d.agg(["size", "mean"])
cruza = pd.crosstab(h.segmento, h.segmento_artefato1).reindex(ORDEM)
rand_ant = adjusted_rand_score(h.segmento, h.segmento_artefato1)

# comparação com o Artefato 1, na mesma base e com as mesmas reamostras
E_ANT = StandardScaler().fit_transform(h[["treinos_12s", "dias_sem_treino", "tempo_casa_dias", "pct_ar_livre"]])
E_NOVO = esc.transform(matriz(a, TEMPO_ESC))
curva = pd.DataFrame([{"k": k, "dispersão interna": m.inertia_, "silhueta": silhueta(E_NOVO, m.labels_) if k > 1 else np.nan}
                      for k in range(1, 9) for m in [agrupa(E_NOVO, k)]])
curva["dispersão interna"] *= 100 / curva["dispersão interna"].iloc[0]
disp = curva["dispersão interna"]
curva["distância à reta"] = 1 - (curva.k - 1) / 7 - (disp - disp.min()) / (disp.max() - disp.min())
K_COTOVELO, K_SIL = int(curva.k[curva["distância à reta"].idxmax()]), int(curva.k[curva.silhueta.idxmax()])
assert K_COTOVELO == K_SIL == K, "cotovelo e silhueta deixaram de apontar o mesmo k"
h["controle"] = h.user_id.isin(ler_prata("campanha_ago26.csv", ["user_id", "tratado"]).query("tratado == 0").user_id)


def auc_grupo(d, col):
    """AUC da taxa de saída do grupo, em validação cruzada de 5 partes: quanto só o nome do grupo ordena o risco."""
    y, pr = d.saiu_60d.to_numpy(), np.zeros(len(d))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(pr, y):
        pr[te] = d.iloc[te][col].map(d.iloc[tr].groupby(col).saiu_60d.mean())
    return roc_auc_score(y, pr)


TREINOU = h.treinos_12s.to_numpy() > 0
am = indices_reamostras(len(h), 0, REAMOSTRAS)
lados = {"segmento_artefato1": "Artefato 1", "segmento": "corrigido"}
rand_min = {"segmento_artefato1": estabilidade(E_ANT, agrupa(E_ANT, 4).labels_, am, 4)["minimo"], "segmento": venc["Rand mínimo"]}
comp = pd.DataFrame({nome: {
    "maior valor, em desvios da média": np.abs(E_ANT if c == "segmento_artefato1" else E_NOVO).max(),
    "silhueta nas próprias variáveis": silhueta(E_ANT, h[c]) if c == "segmento_artefato1" else venc.silhueta,
    "silhueta em quem treinou, variáveis corrigidas": silhueta(E_NOVO, h[c][TREINOU]),
    "silhueta em quem treinou, variáveis originais": silhueta(E_ANT[TREINOU], h[c][TREINOU]),
    "Rand mínimo em reamostras": rand_min[c],
    "AUC do grupo para a saída": auc_grupo(h, c),
    "AUC só no controle da campanha": auc_grupo(h[h.controle], c)} for c, nome in lados.items()})
print(curva.round(3).to_string(index=False)); print(comp.round(3).to_string())
print(pf.round(2).to_string())
print("rand com o artefato 1", round(rand_ant, 3), "· média", round(media, 2), "· ic", {k: np.round(v, 1) for k, v in ic.items()})
print("recusa 180d", b.groupby("data_ref").recusa_180d.sum().to_dict(), "· 30/09", n_hoje.to_dict())

# --- 4. página ---------------------------------------------------------------------------------------
IRR, AR, FE, VE, PA = "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos", "Parados"
pv = venc
irr_fechado = 100 * (h[h.segmento == IRR].pct_ar_livre < 50).mean()
n_desl = {r: int((b[b.data_ref == r].segmento == "Já desligou").sum()) for r in (REF, REF_ATUAL)}
p = Pagina("09 · Quem são os assinantes: cinco personas",
           "Em quantos grupos os pagantes se dividem quando a ausência de treino e a cauda longa são tratadas, e "
           "quem são essas pessoas.",
           "fonte: `dados/3.ouro/segmentos_personas.csv`, gerada por `notebooks/segmentos_personas_ouro.py` "
           "(decisões Y1–Y7)")
p.texto(f"""
**Base.** {br(len(h), 0)} pagantes ativos em 31/07/2026 com a renovação não desligada; tamanhos atuais em 30/09/2026.
Quem já desligou ({br(n_desl[REF_ATUAL], 0)} em 30/09) é uma lista à parte, porque a decisão foi tomada.

**Como os grupos se formam.** Quem não treinou em 12 semanas é Parado, por regra. Os demais passam por um k-means com
frequência de treino, dias sem treino, tempo de casa e % ao ar livre, transformados conforme a página
[03b · As variáveis antes de agrupar](03b_variaveis.html). Plano, cadastro e saída não entram no agrupamento.
""")

p.secao("1. As cinco personas")


def linhas_persona(sg, quem, cadastro_txt):
    d = pf.loc[sg]
    return {"titulo": sg, "cor": COR[sg],
            "destaque": f"{br(d['em 30/09'], 0)} em 30/09 · {br(d['assinantes'], 0)} em 31/07 ({br(d['% da base'], 0)}%)",
            "linhas": [("Quem é", quem), ("O que planejou no cadastro", cadastro_txt),
                       ("Plano", f"{br(d['% anual'], 0)}% anual"),
                       ("Saída em 60 dias", f"**{br(d['saída 60 dias (%)'])}%** (média {br(media)}%)")]}


def plano_txt(sg):
    pl, real = cadastro.loc[sg, "dias/semana planejados"], pf.loc[sg, "treinos/semana (média)"]
    return f"Treinar {br(pl)} dias por semana; faz {br(real)} treinos (médias)."


def rotina(sg):
    d = pf.loc[sg]
    return (f"Treina {br(d['treinos/semana'])} vezes por semana, {br(d['% ao ar livre'], 0)}% ao ar livre, com "
            f"{br(d['meses de casa'], 0)} meses de casa.")


p.cartoes([
    linhas_persona(PA, f"Não treina há 12 semanas ou mais: {br(pf.loc[PA, 'dias sem treino'], 0)} dias desde o último treino "
                       f"registrado e {br(pf.loc[PA, 'meses de casa'], 0)} meses de casa.",
                   f"Treinar {br(cadastro.loc[PA, 'dias/semana planejados'])} dias por semana (média)."),
    linhas_persona(IRR, rotina(IRR) + f" O último treino foi há {br(pf.loc[IRR, 'dias sem treino'], 0)} dias. "
                        f"{br(irr_fechado, 0)}% treinam mais em ambiente fechado.", plano_txt(IRR)),
    linhas_persona(AR, rotina(AR) + " Corre, caminha ou pedala.", plano_txt(AR)),
    linhas_persona(FE, rotina(FE) + " Força, funcional ou yoga.", plano_txt(FE)),
    linhas_persona(VE, f"Está há {br(pf.loc[VE, 'meses de casa'] / 12)} anos na Vitaliza e treina "
                       f"{br(pf.loc[VE, 'treinos/semana'])} vezes por semana.", plano_txt(VE)),
])
p.texto("Em \"Quem é\", treino, dias e tempo de casa são medianas em 31/07/2026.")
f = go.Figure()
for nome, col, cor in [("planejados no cadastro (média)", None, CORES[1]), ("feitos (média)", "treinos/semana (média)", CORES[0])]:
    y = cadastro["dias/semana planejados"] if col is None else pf[col]
    f.add_trace(go.Bar(x=ORDEM, y=y[ORDEM], name=nome, marker_color=cor, text=[br(v) for v in y[ORDEM]],
                       textposition="outside", hovertemplate="%{x}: %{y:.1f}<extra>" + nome + "</extra>"))
layout_padrao(f, "por semana", altura=320)
f.update_layout(barmode="group", margin=dict(t=48), separators=",.")
f.update_yaxes(range=[0, float(cadastro["dias/semana planejados"].max()) * 1.2])
p.figura(f, "Dias de treino por semana planejados no cadastro e treinos por semana feitos. Quem não respondeu o cadastro "
            "fica fora da primeira barra.")

p.secao("2. O cadastro quase não distingue os grupos")
p.tabela(cadastro.reset_index().rename(columns={"segmento": "persona"}), "Perfil de cadastro em 31/07/2026",
         {c: "{:.1f}" if c == "dias/semana planejados" else "{:.0f}" for c in cadastro.columns})
p.texto(f"""
- A idade mediana varia {br(amp['idade (mediana)'], 0)} ano entre as personas, e a fatia de mulheres,
  {br(amp['% mulheres'])} p.p. Uma mensagem por idade ou sexo não falaria com uma persona específica.
- O que distingue as pessoas é a rotina: com que frequência treinam, onde e há quanto tempo estão no app.
- Percentuais sobre quem tem o campo preenchido. O objetivo escrito no cadastro é texto livre e ainda não está aqui.
""")

p.secao("3. Saída em 60 dias por persona")
f = go.Figure(go.Bar(y=ORDEM[::-1], x=pf["saída 60 dias (%)"][ORDEM[::-1]], orientation="h",
                     marker_color=[COR[x] for x in ORDEM[::-1]],
                     text=[f"{br(pf.loc[x, 'saída 60 dias (%)'])}% ({br(ic[x][0])}–{br(ic[x][1])})" for x in ORDEM[::-1]],
                     textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
f.add_vline(x=media, line=dict(color="#52514e", width=1, dash="dot"), annotation_text=f"média {br(media)}%",
            annotation_position="top")
layout_padrao(f, altura=320)
f.update_layout(hovermode="closest", margin=dict(t=40, l=210, r=40, b=60), separators=",.")
f.update_xaxes(title_text="% que decidiu sair entre 01/08 e 29/09/2026", range=[0, pf["saída 60 dias (%)"].max() * 1.45])
p.figura(f, "Desligou a renovação, cancelou ou expirou. Entre parênteses, intervalo de Wilson de 95%.")
tp = planos.reset_index().rename(columns={"segmento": "persona", "size": "assinantes", "mean": "saída 60 dias (%)"})
tp["saída 60 dias (%)"] *= 100
tp["persona"] = pd.Categorical(tp.persona, ORDEM)
p.tabela(tp.sort_values(["persona", "plano"]), "Por plano", {"assinantes": "{:,.0f}", "saída 60 dias (%)": "{:.1f}"})
p.texto(f"""
- A saída só entra aqui, depois dos grupos prontos. É taxa histórica e descreve: não é previsão nem efeito de uma ação.
- Irregulares saem {br(pf.loc[IRR, 'saída 60 dias (%)'])}% e os Regulares ao ar livre, {br(pf.loc[AR, 'saída 60 dias (%)'])}%. Na
  segmentação do Artefato 1, a maior parte dos dois estava no mesmo grupo.
- A campanha de 10/08/2026 tratou parte desta base dentro da janela; as taxas incluem esse efeito.
""")

p.secao("4. Como a escolha foi feita")
p.tabela(grade, "K-means em quem treinou, por transformação de tempo de casa e número de grupos",
         {"silhueta": "{:.3f}", "Rand mínimo": "{:.3f}", "Rand médio": "{:.3f}", "outra semente": "{:.3f}"})
p.tabela(curva, "Cotovelo e silhueta, com a transformação escolhida (dispersão de k = 1 vale 100)",
         {"k": "{:.0f}", "dispersão interna": "{:.1f}", "silhueta": "{:.3f}", "distância à reta": "{:.3f}"})
p.texto(f"""
- **Critério.** Entre as combinações que se repetem em {REAMOSTRAS} reamostras (Rand mínimo de {br(LIMIAR_RAND, 2)} ou mais), a
  de maior silhueta. Resultado: {TEMPO_ESC} e k = {K}. A saída não participa da escolha.
- **Cotovelo e silhueta concordam.** De k = 1 a 8, o ponto mais distante da reta entre os extremos e a maior silhueta caem em
  k = {K}. Com os Parados, que entram por regra, são {K + 1} personas.
- **A separação é fraca** (silhueta {br(pv.silhueta, 2)}): os grupos são regiões de um contínuo, e quem está na fronteira muda
  de grupo com pouca mudança de rotina. A vantagem de {TEMPO_ESC} sobre a outra transformação é pequena.
- **Veteranos são, em parte, sobreviventes:** quem saiu antes de 31/07 não está na base, então a saída baixa deles não
  prova que tempo de casa retém.
""")

p.secao("5. O que muda em relação ao Artefato 1")
p.tabela(cruza.rename_axis(columns=None).reset_index().rename(columns={"segmento": "persona"}), "Assinantes de 31/07/2026: personas (linhas) × "
         "grupos do Artefato 1 (colunas)", {c: "{:,.0f}" for c in cruza.columns})
p.tabela(comp.rename_axis("medida").reset_index(), "As duas segmentações lado a lado", {"Artefato 1": "{:.3f}", "corrigido": "{:.3f}"})
c_ = comp.T
p.texto(f"""
- **O que melhora:** o maior valor padronizado cai de {br(c_.iloc[0, 0])} para {br(c_.iloc[1, 0])} desvios da média, então poucos casos
  extremos deixam de puxar os centros. Parado passa a ser quem não treinou, e os Irregulares aparecem.
- **O que não melhora:** nas próprias variáveis, a silhueta é {br(c_.iloc[0, 1], 2)} no Artefato 1 e {br(c_.iloc[1, 1], 2)} no corrigido. Cada
  segmentação ganha na sua escala, e a silhueta original sobe justamente por causa dos extremos.
- **Para prever saída, quase empatam:** AUC de {br(c_.iloc[0, 5], 2)} e {br(c_.iloc[1, 5], 2)} na base toda; só no controle da campanha,
  {br(c_.iloc[0, 6], 2)} e {br(c_.iloc[1, 6], 2)}. A correção vale pela leitura das pessoas, não por prever melhor.
""")
rec = b[(b.recusa_180d == 1)].groupby("data_ref").size()
p.texto(f"""
- Rand ajustado de {br(rand_ant, 2)} com os grupos do Artefato 1. A principal mudança são os {br(pf.loc[IRR, 'assinantes'], 0)}
  Irregulares, que vieram de dentro dos dois grupos de ativos.
- **Um só jogo de nomes.** A segunda segmentação deixa de ser usada no plano. O que ela mostrava de próprio, a cobrança
  recusada, vira uma lista por regra: {br(rec[REF_ATUAL], 0)} assinantes com recusa nos 180 dias até 30/09, em qualquer persona
  ou já com a renovação desligada.
""")

p.secao("Perguntas para a próxima etapa")
p.texto("""
- Como cada persona respondeu à campanha de agosto, oferta por oferta, contra o controle?
- Com essa resposta, qual é a prioridade que o grupo assume?
- A árvore de risco passa a usar qual persona?
""")
print(f"artefato: {p.salvar('09_personas.html').relative_to(RAIZ)}")
