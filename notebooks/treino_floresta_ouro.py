"""Prata + ouro -> ouro: scores_floresta.csv (um assinante × data de referência) + floresta.pkl (o modelo
treinado, para o app) + artefatos/analises/10_floresta.html.

Pergunta: entre todos os pagantes, quem deixa de ser assinante nos 60 dias seguintes? Uma random forest só
para a base, construída passo a passo em `_floresta.py` como nas aulas 6 (Gini) e 8 (bagging) de Tecnologia.

Regras (J1–J11 no decisoes.md):
  J1. Um modelo só. Base: os pagantes ativos na data de referência, inclusive quem já desligou a renovação
      (14.032 em 31/07/2026, a base das aulas 6 e 8). A persona entra como variável, não como recorte.
  J2. Alvo: `expirou_60d`, assinatura encerrada nos 60 dias após a data (1.469 até 29/09/2026, 10,5%). Alvo
      secundário, só para comparação: `saiu_60d` (L2, a decisão de sair) em quem não desligou a renovação.
  J3. 32 variáveis medidas até a data (`_base_modelo`): as 18 de comportamento, cobrança e cadastro, 5 do estado
      da renovação e 9 da persona (qual é e a distância aos quatro centros). Para quem já desligou, a persona
      vem dos mesmos centros e só serve ao modelo; a leitura de negócio continua "Já desligou". Fora: idade e
      sexo, que não são gatilho de ação; e o sorteio da campanha de 10/08, posterior à data.
  J4. Floresta: 300 árvores sem limite de profundidade, folha com pelo menos 20 assinantes; cada árvore num
      bootstrap do tamanho do treino, com reposição; a cada pergunta, um terço das variáveis sorteadas (11 de
      32; na aula 8, 2 de 6); corte de menor Gini ponderado. Sem peso de classe: o score é a fração de saídas.
  J5. Escolha de variáveis e do sorteio: validação cruzada de 5 dobras, repetida 2 vezes, só nos 70% de
      treino. Entre as configurações com persona, a de menos variáveis cuja AUC média fica a até um erro padrão
      da melhor. O notebook para se a regra deixar de escolher ESCOLHA.
  J6. Teste: 30% da base, estratificado pela saída, usado uma vez com a configuração fechada. Intervalo de 95% por
      reamostragem. Referências: regra fixa (renovação desligada ou não × plano × renova em até 60 dias) e uma
      floresta igual só com estado, plano e dias até renovar, que mede quanto o comportamento acrescenta.
  J7. Separação no tempo (enunciado, objetivo 4): floresta treinada em 31/05/2026 (saídas de 01/06 a 30/07), com
      padronização e centros das personas também de 31/05, e testada em 31/07/2026 (saídas de 01/08 a 29/09).
  J8. Cortes de 0,50, 0,25 e 0,10 no score ilustram a troca entre precisão e recall. O corte do plano
      depende da oferta e do efeito dela por persona.
  J9. Modelo final: floresta treinada na base inteira de 31/07. Em 31/07 o score da tabela é o out-of-bag (nunca
      o de uma árvore que viu o assinante); em 30/09, a previsão até 29/11/2026.
  J10. Importância por dois caminhos: queda do Gini somada nas árvores (aula 6) e queda da AUC no teste quando os
      valores são embaralhados, variável a variável e por grupo, porque variáveis parecidas se substituem.
  J11. O evento `periodo_carencia` fica fora: só é gravado quando a cobrança recusada termina em perda. No lugar
      dele, "última cobrança recusada".

Uso: .venv/bin/python notebooks/treino_floresta_ouro.py  (a partir da raiz, depois de saidas_ouro.py e
segmentos_personas_ouro.py; leva cerca de 3 minutos. O nome com "t" o põe depois das duas no laço do ouro)
"""
import pickle
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score as auc
from sklearn.model_selection import RepeatedStratifiedKFold, train_test_split

from _artefato import CORES, Pagina, layout_padrao
from _base_modelo import ESTADO, NOMES_KM, OUTRAS, PERSONA, TEXTO, VARIAVEIS, Personas, Prata
from _floresta import Floresta, confere_sklearn, cortes_da_variavel, cresce_arvore, gini, preve_arvore
from _ouro import OURO, RAIZ, ler_prata

SAIDA, MODELO = OURO / "scores_floresta.csv", OURO / "floresta.pkl"
REF_ANTES, REF, REF_ATUAL = "2026-05-31", "2026-07-31", "2026-09-30"
N_ARVORES, FOLHA_MIN, SEMENTE = 300, 20, 0
ORDEM = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos", "Já desligou"]
NOMES = {**VARIAVEIS, **ESTADO, **PERSONA, **TEXTO, **OUTRAS}
CALENDARIO = ["desligada", "pendente", "dias_ate_renovar", "plano_mensal"]
CONJUNTOS = {"Só calendário e estado": CALENDARIO, "18 variáveis": [*VARIAVEIS],
             "18 + estado": [*VARIAVEIS, *ESTADO], "18 + estado + persona": [*VARIAVEIS, *ESTADO, *PERSONA],
             "18 + estado + persona + texto": [*VARIAVEIS, *ESTADO, *PERSONA, *TEXTO],
             "18 + estado + persona + outras": [*VARIAVEIS, *ESTADO, *PERSONA, *OUTRAS], "Todas": [*NOMES]}
SORTEIO = {"raiz": lambda p: int(np.sqrt(p)), "um terço": lambda p: max(1, round(p / 3))}
ESCOLHA = ("18 + estado + persona", "um terço")            # resultado da regra J5, conferido a cada execução
CORTES = [0.50, 0.25, 0.10]


def br(x, d=1):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


def lista(itens):
    itens = list(itens)
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


# --- 1. base: a das aulas, conferida com as tabelas publicadas --------------------------------------
for arq in ("segmentos_personas.csv", "saidas.csv"):
    if not (OURO / arq).exists():
        sys.exit(f"falta dados/3.ouro/{arq}: rode notebooks/{arq[:-4]}_ouro.py antes")
seg = pd.read_csv(OURO / "segmentos_personas.csv")
prata = Prata()
bruta = {r: prata.base(r, com_desligados=True) for r in (REF_ANTES, REF, REF_ATUAL)}
personas, personas_antes = Personas(bruta[REF]), Personas(bruta[REF_ANTES])


def com_persona(ref):
    s = seg[seg.data_ref == ref][["user_id", "segmento", "treinos_semana", "tempo_casa_dias", "saiu_60d"]]
    m = personas.aplica(bruta[ref]).merge(s, on="user_id", how="left", suffixes=("", "_pub"), indicator=True,
                                          validate="one_to_one")
    assert (m._merge == "both").all() and len(m) == len(s), f"base de {ref} difere de segmentos_personas.csv"
    assert ((m.renovacao == "desligada") == (m.segmento == "Já desligou")).all()
    lig = m.renovacao != "desligada"
    assert (m.persona == m.segmento)[lig].all(), f"persona de {ref} difere de segmentos_personas.csv"
    for c in ["treinos_semana", "tempo_casa_dias"]:
        assert np.allclose(m[c], m[f"{c}_pub"]), f"{c} difere de segmentos_personas.csv"
    assert np.allclose(m.saiu_60d[lig], m.saiu_60d_pub[lig], equal_nan=True), "saiu_60d difere"
    return m.drop(columns=["_merge", *[c for c in m if c.endswith("_pub")]])


b, atual = com_persona(REF), com_persona(REF_ATUAL)
antes = personas_antes.aplica(bruta[REF_ANTES])
assert (len(b), int(b.expirou_60d.sum())) == (14032, 1469), "a base ou o alvo deixou de ser o das aulas 6 e 8"
b["tratado"] = b.user_id.map(ler_prata("campanha_ago26.csv", ["user_id", "tratado"]).set_index("user_id").tratado)
print(f"31/07: {len(b)} · 30/09: {len(atual)} · 31/05: {len(antes)} ({antes.expirou_60d.sum()} saídas)")

# --- 2. escolha das variáveis: validação cruzada só no treino ------------------------------------------
tr, te = train_test_split(np.arange(len(b)), test_size=0.3, stratify=b.expirou_60d, random_state=SEMENTE)
T, E = b.iloc[tr].reset_index(drop=True), b.iloc[te].reset_index(drop=True)
dobras = list(RepeatedStratifiedKFold(n_splits=5, n_repeats=2, random_state=SEMENTE).split(T, T.expirou_60d))


def valida(modelo, variaveis):
    r = []
    for a, c in dobras:
        s = modelo().fit(T.loc[a, variaveis], T.expirou_60d[a]).predict_proba(T.loc[c, variaveis])[:, 1]
        y, lig = T.expirou_60d[c].to_numpy(), T.desligada[c].to_numpy() == 0
        men = lig & (T.plano_mensal[c].to_numpy() == 1)
        r.append([auc(y, s), auc(y[lig], s[lig]), auc(y[men], s[men])])
    return np.array(r)


cv, dob = [], {}
for nome, vs in CONJUNTOS.items():
    for sorteio, f in SORTEIO.items():
        if nome == "Só calendário e estado" and sorteio == "um terço":
            continue
        r = dob[nome, sorteio] = valida(lambda: RandomForestClassifier(
            N_ARVORES, min_samples_leaf=FOLHA_MIN, max_features=f(len(vs)), random_state=SEMENTE, n_jobs=-1), vs)
        cv.append({"variáveis": nome, "quantas": len(vs), "sorteio": sorteio, "sorteadas por pergunta": f(len(vs)),
                   "AUC": r[:, 0].mean(), "desvio entre dobras": r[:, 0].std(ddof=1),
                   "AUC, renovação ligada": r[:, 1].mean(), "AUC, ligada mensal": r[:, 2].mean()})
cv = pd.DataFrame(cv)
melhor = cv.loc[cv.AUC.idxmax()]
LIMITE = melhor.AUC - melhor["desvio entre dobras"] / np.sqrt(len(dobras))
ok = cv[(cv.AUC >= LIMITE) & cv["variáveis"].map(lambda n: "p_0" in CONJUNTOS[n])]
venc = ok.sort_values(["quantas", "AUC"], ascending=[True, False]).iloc[0]
print(cv.round(4).to_string(index=False), "\nlimite", round(LIMITE, 4), "->", venc["variáveis"], venc.sorteio)
if (venc["variáveis"], venc.sorteio) != ESCOLHA:
    sys.exit(f"a regra J5 agora escolhe {venc['variáveis']}, {venc.sorteio}: reveja ESCOLHA, textos e decisão J5")
V = CONJUNTOS[ESCOLHA[0]]
N_VARS = SORTEIO[ESCOLHA[1]](len(V))
boost = valida(lambda: HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=150,
                                                      random_state=SEMENTE), V)
# quanto a persona muda, dobra a dobra, com o mesmo sorteio
dif_persona = (dob[ESCOLHA] - dob["18 + estado", ESCOLHA[1]])[:, :2]
print("boosting", boost.mean(0).round(4), "· persona menos sem persona", dif_persona.mean(0).round(4), dif_persona.std(0, ddof=1).round(4))

# --- 3. teste, uma vez ---------------------------------------------------------------------------------
rng = np.random.default_rng(SEMENTE)


def floresta(d, alvo="expirou_60d", vs=V, n_vars=N_VARS):
    return Floresta(N_ARVORES, FOLHA_MIN, n_vars, SEMENTE).treina(d[vs], d[alvo])


def celulas(d):
    return d.desligada * 4 + d.plano_mensal * 2 + (d.dias_ate_renovar <= 60)


def regra_fixa(treino, d):
    return celulas(d).map(treino.expirou_60d.groupby(celulas(treino)).mean()).fillna(treino.expirou_60d.mean()).to_numpy()


def recortes(d):
    lig, men, perto = d.desligada == 0, d.plano_mensal == 1, d.dias_ate_renovar <= 60
    return {"Base inteira": lig | ~lig, "Já desligou a renovação": ~lig, "Renovação ligada": lig,
            "Ligada, mensal": lig & men, "Ligada, anual": lig & ~men, "Ligada, anual, renova em 60 dias": lig & ~men & perto}


def compara(d, s, cal, fixa, filtro=None, n=1000):
    """AUC da floresta, da floresta só de calendário e da regra fixa, por recorte, com intervalo de 95%."""
    linhas = []
    for nome, q in recortes(d).items():
        i = np.flatnonzero(q if filtro is None else q & filtro)
        y, a, c = d.expirou_60d.to_numpy()[i], s[i], cal[i]
        r = []
        while len(r) < n:
            k = rng.integers(0, len(i), len(i))
            if 0 < y[k].sum() < len(k):
                r.append((auc(y[k], a[k]), auc(y[k], c[k])))
        r = np.array(r)
        lo, hi = np.percentile(r[:, 0], [2.5, 97.5])
        dlo, dhi = np.percentile(r[:, 0] - r[:, 1], [2.5, 97.5])
        linhas.append({"recorte": nome, "assinantes": len(i), "saídas": int(y.sum()), "floresta": auc(y, a), "lo": lo, "hi": hi,
                       "só calendário": auc(y, c), "regra fixa": auc(y, fixa[i]), "ganho": auc(y, a) - auc(y, c), "dlo": dlo, "dhi": dhi})
    return pd.DataFrame(linhas).set_index("recorte")


y_tr, y_te = T.expirou_60d.to_numpy(float), E.expirou_60d.to_numpy(float)
f_tr, cal_tr = floresta(T), floresta(T, vs=CALENDARIO, n_vars=2)
s_te = f_tr.preve(E[V])
res = compara(E, s_te, cal_tr.preve(E[CALENDARIO]), regra_fixa(T, E))
funda = cresce_arvore(T[V].to_numpy(float), y_tr, 1, len(V), np.random.default_rng(SEMENTE))
rasa = cresce_arvore(T[V].to_numpy(float), y_tr, FOLHA_MIN, len(V), np.random.default_rng(SEMENTE), prof_max=3)
sk = confere_sklearn(T[V], y_tr, E[V], f_tr)
hg = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=150, random_state=SEMENTE).fit(T[V], y_tr)
modelos = pd.DataFrame([
    {"modelo": n, "treino": auc(y_tr, a), "teste": auc(y_te, c)} for n, a, c in [
        ("Regra fixa", regra_fixa(T, T), regra_fixa(T, E)),
        ("Árvore funda sozinha", preve_arvore(funda, T[V].to_numpy(float)), preve_arvore(funda, E[V].to_numpy(float))),
        ("Árvore rasa (3 níveis)", preve_arvore(rasa, T[V].to_numpy(float)), preve_arvore(rasa, E[V].to_numpy(float))),
        ("Floresta só com calendário e estado", cal_tr.preve(T[CALENDARIO]), cal_tr.preve(E[CALENDARIO])),
        ("Random forest", f_tr.preve(T[V]), s_te),
        ("Gradient boosting", hg.predict_proba(T[V])[:, 1], hg.predict_proba(E[V])[:, 1])]]).set_index("modelo")
dif_sk, cor_sk = abs(auc(y_te, sk) - auc(y_te, s_te)), np.corrcoef(sk, s_te)[0, 1]
assert cor_sk > 0.97, "a floresta do script divergiu da do scikit-learn"
print(res.round(3).to_string()); print(modelos.round(3).to_string()); print("sklearn", dif_sk, cor_sk)
marcos = [1, 2, 5, 10, 25, 50, 100, 200, N_ARVORES]
crescer = [auc(y_te, f_tr.preve(E[V], k)) for k in marcos]

# --- 4. cortes e erros -----------------------------------------------------------------------------------


def mede(y, marca):
    vp, fp, fn = int((y * marca).sum()), int(((1 - y) * marca).sum()), int((y * ~marca).sum())
    pr, rc = vp / (vp + fp) if vp + fp else np.nan, vp / max(vp + fn, 1)
    return {"marcados": vp + fp, "VP": vp, "FP": fp, "FN": fn, "VN": len(y) - vp - fp - fn, "precisão (%)": 100 * pr,
            "recall (%)": 100 * rc, "F1": 2 * vp / (2 * vp + fp + fn)}


lig_te = (E.desligada == 0).to_numpy()
conf = pd.DataFrame([{"grupo": g, "corte": c, **mede(y_te[q], s_te[q] >= c)} for g, q in
                     [("Base inteira", lig_te | ~lig_te), ("Renovação ligada", lig_te)] for c in CORTES])


def topo(q):
    i = np.flatnonzero(q)
    t = i[np.argsort(-s_te[i], kind="stable")[:round(0.10 * len(i))]]
    return {"marcados": len(t), "saída no grupo (%)": 100 * y_te[t].mean(), "saída média (%)": 100 * y_te[i].mean(),
            "recall (%)": 100 * y_te[t].sum() / y_te[i].sum(), "já tinham desligado (%)": 100 * (~lig_te[t]).mean()}


top = pd.DataFrame({"Base inteira": topo(lig_te | ~lig_te), "Renovação ligada": topo(lig_te)}).T
print(conf.round(3).to_string(index=False)); print(top.round(1).to_string())
sd = pd.read_csv(OURO / "saidas.csv", usecols=["user_id", "tipo_saida", "desligou_em"])
E = E.merge(sd, on="user_id", how="left", validate="one_to_one").assign(score=s_te)
onde = []
for nome, q in {"Já desligou, acaba em 60 dias": ~lig_te & (E.dias_ate_renovar <= 60), "Já desligou, acaba depois": ~lig_te & (E.dias_ate_renovar > 60),
                "Ligada, mensal": lig_te & (E.plano_mensal == 1), "Ligada, anual, renova em 60 dias": lig_te & (E.plano_mensal == 0) & (E.dias_ate_renovar <= 60),
                "Ligada, anual, renova depois": lig_te & (E.plano_mensal == 0) & (E.dias_ate_renovar > 60)}.items():
    d = E[q]
    onde.append({"situação em 31/07": nome, "assinantes": len(d), "saíram": int(d.expirou_60d.sum()), "score médio (%)": 100 * d.score.mean(),
                 "saída real (%)": 100 * d.expirou_60d.mean(), **{f"achados com {br(c, 2)}": int(((d.score >= c) & (d.expirou_60d == 1)).sum()) for c in CORTES}})
onde = pd.DataFrame(onde)
assert onde.assinantes.sum() == len(E)
m = E[lig_te & (E.plano_mensal == 1)].copy()
m["situação"] = np.select([(m.expirou_60d == 1) & (m.score >= 0.10), m.expirou_60d == 1, m.score >= 0.10],
                          ["Saiu e foi marcado", "Saiu e escapou", "Ficou e foi marcado"], "Ficou e não foi marcado")
perfil = m.groupby("situação").agg(assinantes=("score", "size"), score=("score", "mean"), treinos=("treinos_semana", "median"),
                                   parado=("dias_sem_treino", "median"), casa=("tempo_casa_dias", "median"), sessoes=("sessoes_app", "median"),
                                   invol=("tipo_saida", lambda s: 100 * (s == "involuntária").mean()))
print(onde.round(1).to_string(index=False)); print(perfil.round(2).to_string()); print(E[lig_te].tipo_saida.value_counts())

# --- 5. importância --------------------------------------------------------------------------------------
GRUPOS = {"Estado da renovação e calendário": [*ESTADO, "dias_ate_renovar", "plano_mensal"],
          "Treino": ["treinos_semana", "treinos_30d", "tendencia_treino", "dias_sem_treino", "pct_ar_livre", "km_treino"],
          "Persona e distâncias": [*PERSONA], "Tempo de casa": ["tempo_casa_dias"],
          "App, amigos e feed": ["sessoes_app", "conexoes", "posts_90d"],
          "GPS, chamados e recusas": ["pct_gps_falho", "problemas_90d", "recusas_180d"],
          "Canal e aparelho": ["canal_loja", "android", "tem_relogio"]}
assert sorted(sum(GRUPOS.values(), [])) == sorted(V)
GRUPOS["Treino, tempo de casa e persona juntos"] = GRUPOS["Treino"] + GRUPOS["Persona e distâncias"] + GRUPOS["Tempo de casa"]
X_te, ref_auc = E[V].to_numpy(float), (auc(y_te, s_te), auc(y_te[lig_te], s_te[lig_te]))


def embaralha(colunas, vezes=5):
    j, q = [V.index(c) for c in colunas], []
    for _ in range(vezes):
        X = X_te.copy()
        X[:, j] = X[rng.permutation(len(X))][:, j]
        s = f_tr.preve(X)
        q.append((ref_auc[0] - auc(y_te, s), ref_auc[1] - auc(y_te[lig_te], s[lig_te])))
    return np.mean(q, axis=0)


imp = pd.DataFrame([[*embaralha([v])] for v in V], index=V, columns=["base", "ligada"]).assign(gini=100 * f_tr.importancia)
grp = pd.DataFrame([[*embaralha(c)] for c in GRUPOS.values()], index=list(GRUPOS), columns=["base", "ligada"])
grp["gini"] = [100 * f_tr.importancia[[V.index(v) for v in c]].sum() for c in GRUPOS.values()]
print(imp.sort_values("base", ascending=False).round(4).to_string()); print(grp.round(4).to_string())

# --- 6. separação no tempo ---------------------------------------------------------------------------------
b5 = personas_antes.aplica(b.drop(columns=[c for c in b if c in PERSONA or c == "persona"]))
f5, cal5 = floresta(antes), floresta(antes, vs=CALENDARIO, n_vars=2)
s5, c5, r5 = f5.preve(b5[V]), cal5.preve(b5[CALENDARIO]), regra_fixa(antes, b5)
tempo = compara(b5, s5, c5, r5)
controle = compara(b5, s5, c5, r5, filtro=b5.tratado == 0)
sem_camp = b5.tratado.isna()
print("no tempo\n", tempo.round(3).to_string(), "\ncontrole\n", controle.round(3).to_string())
print("fora da campanha", int(sem_camp.sum()), "saídas", int(b5[sem_camp].expirou_60d.sum()), "· previsto no tempo", s5.mean(), "real", b5.expirou_60d.mean())

# --- 7. alvo secundário: decidir sair ------------------------------------------------------------------------
L, Le = T[T.desligada == 0], E[lig_te]
f_dec = floresta(L, "saiu_60d")
dec = {"teste": auc(Le.saiu_60d, f_dec.preve(Le[V])), "principal": auc(Le.saiu_60d, s_te[lig_te]), "base": 100 * b[b.desligada == 0].saiu_60d.mean()}
a5 = antes[antes.desligada == 0]
lig5 = (b5.desligada == 0).to_numpy()
dec["tempo"] = auc(b5[lig5].saiu_60d, floresta(a5, "saiu_60d").preve(b5.loc[lig5, V]))
print("decidir sair", dec)

# --- 8. modelo final e scores ----------------------------------------------------------------------------------
final = floresta(b)
b["score"], atual["score"] = final.oob, final.preve(atual[V])
oob = auc(b.expirou_60d, b.score)
sai = pd.concat([b, atual], ignore_index=True)
assert not sai.duplicated(["data_ref", "user_id"]).any() and sai.score.between(0, 1).all() and len(atual) == 14753
sai[["data_ref", "user_id", "segmento", "renovacao", "plano", "score", "expirou_60d", "saiu_60d"]].to_csv(SAIDA, index=False)
with open(MODELO, "wb") as arq:
    pickle.dump({"variaveis": V, "nomes": {v: NOMES[v] for v in V}, "data_treino": REF, "alvo": "expirou_60d", "arvores": final.arvores,
                 "personas": {"nomes": NOMES_KM, "media": personas.esc.mean_, "desvio": personas.esc.scale_,
                              "centros": personas.km.cluster_centers_[[personas.grupo[n] for n in NOMES_KM]]}}, arq)
b["faixa"] = pd.cut(b.score, [-1, .02, .05, .10, .20, .40, .70, 1.01], labels=False)
cal = b.groupby("faixa").agg(previsto=("score", "mean"), real=("expirou_60d", "mean"), n=("score", "size"))
hoje = pd.DataFrame({"n": atual.groupby("segmento").size(), "medio": 100 * atual.groupby("segmento").score.mean(),
                     **{f"c{c}": atual[atual.score >= c].groupby("segmento").size() for c in CORTES},
                     "oob": 100 * b.groupby("segmento").score.mean(), "real": 100 * b.groupby("segmento").expirou_60d.mean()}).reindex(ORDEM).fillna(0)
por_persona = {sg: auc(d.expirou_60d, d.score) for sg, d in b.groupby("segmento")}
print("oob", oob, por_persona); print(cal.round(3).to_string()); print(hoje.round(1).to_string())

# --- 9. página ---------------------------------------------------------------------------------------------------
R0, RD, RL, RM, RA, RP = list(res.index)
COR_MOD, COR_CAL = CORES[0], CORES[1]


def ic(d, r):
    return f"{br(d.lo[r], 2)} a {br(d.hi[r], 2)}"


p = Pagina("10 · Random forest: quem deixa de ser assinante em 60 dias",
           "Um modelo só para toda a base, construído passo a passo: o corte pelo Gini, a amostra sorteada de cada árvore e "
           "a média das árvores.",
           "fonte: `dados/3.ouro/scores_floresta.csv`, gerada por `notebooks/treino_floresta_ouro.py` (decisões J1–J11) com o "
           "algoritmo de `notebooks/_floresta.py`")
p.texto(f"""
**Base e alvo.** {br(len(b), 0)} pagantes ativos em 31/07/2026, inclusive quem já desligou a renovação. O modelo prevê quem tem a
assinatura encerrada até 29/09/2026: {br(b.expirou_60d.sum(), 0)} pessoas, {br(100 * b.expirou_60d.mean())}%. É a base e o alvo das aulas 6 e 8.
As {len(V)} variáveis só usam informação até 31/07.

**Resultado.** AUC de **{br(res.floresta[R0], 2)}** no teste (intervalo de 95%: {ic(res, R0)}); 0,50 é acaso. No teste em outro período, {br(tempo.floresta[R0], 2)}.

**De onde vem.** A maior parte é calendário: uma floresta só com estado da renovação, última cobrança, plano e dias até renovar já faz
{br(res['só calendário'][R0], 2)}. Entre quem está com a renovação ligada, a AUC é {br(res.floresta[RL], 2)}, e entre os mensais com
renovação ligada, {br(res.floresta[RM], 2)}. É nesse último grupo que o calendário não ajuda ({br(res['só calendário'][RM], 2)}) e a
ordem vem da rotina de treino, do tempo de casa e do histórico da assinatura.
""")

p.secao("1. Que informação melhora a previsão")
p.texto(f"""
**Regra.** Validação cruzada de 5 dobras, repetida 2 vezes, só nos {br(len(T), 0)} assinantes de treino. Fica a configuração com persona de menos
variáveis cuja AUC média está a até um erro padrão da melhor (limite de {br(LIMITE, 3)}). Escolha: **{ESCOLHA[0]}**, com {N_VARS} das {len(V)}
variáveis sorteadas a cada pergunta, a mesma proporção da aula 8 (2 de 6).
""")
com_texto = cv[(cv["variáveis"] == "18 + estado + persona + texto") & (cv.sorteio == ESCOLHA[1])].iloc[0]
t = cv.copy()
t["variáveis"] = np.where((cv["variáveis"] == ESCOLHA[0]) & (cv.sorteio == ESCOLHA[1]), cv["variáveis"] + " (escolhida)", cv["variáveis"])
p.tabela(t.drop(columns="sorteio"), "AUC média nas 10 dobras, por conjunto de variáveis",
         {"AUC": "{:.3f}", "desvio entre dobras": "{:.3f}", "AUC, renovação ligada": "{:.3f}", "AUC, ligada mensal": "{:.3f}"})
p.texto(f"""
- **Estado da renovação** é o grupo que mais acrescenta às 18 variáveis: já desligou, última cobrança recusada, quantas vezes desligou e religou.
- **Persona e distâncias** somam {br(dif_persona[:, 0].mean(), 3)} de AUC na base e {br(dif_persona[:, 1].mean(), 3)} em quem tem a renovação ligada, dentro do
  desvio entre dobras. Elas resumem treino e tempo de casa, que o modelo já tem. Ficam porque ligam o score à persona da mensagem.
- **O texto do objetivo** (prazo da prova ou da viagem escrito no cadastro) leva a AUC a {br(com_texto.AUC, 3)} na base e a
  {br(com_texto['AUC, ligada mensal'], 3)} nos mensais com renovação ligada, contra {br(venc.AUC, 3)} e {br(venc['AUC, ligada mensal'], 3)} da escolhida. A
  diferença na base é menor que um erro padrão, e a regra fica com a configuração mais simples.
- **Gradient boosting**, só para comparação, com as mesmas variáveis: {br(boost[:, 0].mean(), 3)}.
""")

p.secao("2. Da pergunta à floresta")
Xt = T[V].to_numpy(float)
g0, primeiras = gini(y_tr.sum(), len(y_tr)), []
for j, v in enumerate(V):
    c, pond = cortes_da_variavel(Xt[:, j], y_tr, FOLHA_MIN)
    if len(c):
        i = int(np.argmin(pond))
        sim = Xt[:, j] <= c[i]
        primeiras.append({"variável": NOMES[v], "melhor corte (≤)": c[i], "cortes testados": len(c), "Gini ponderado": pond[i],
                          "queda do Gini": g0 - pond[i], "saída se sim (%)": 100 * y_tr[sim].mean(), "saída se não (%)": 100 * y_tr[~sim].mean()})
primeiras = pd.DataFrame(primeiras).sort_values("queda do Gini", ascending=False)
p.texto(f"""
**O Gini** mede a mistura de um grupo: 1 − p(sai)² − p(fica)². Vale 0 quando todos são iguais e 0,5 quando é metade e metade. A árvore
testa um corte entre cada par de valores de cada variável e fica com o de menor Gini ponderado pelos dois lados. Depois repete a pergunta
em cada ramo. No treino, o Gini inicial é {br(g0, 4)}.
""")
p.tabela(primeiras.head(6), "O melhor corte de cada variável na primeira pergunta (6 maiores quedas)",
         {"melhor corte (≤)": "{:,.1f}", "cortes testados": "{:,.0f}", "Gini ponderado": "{:.4f}", "queda do Gini": "{:.4f}",
          "saída se sim (%)": "{:.1f}", "saída se não (%)": "{:.1f}"})
p.texto(f"""
- **Amostra de cada árvore.** {br(len(T), 0)} sorteios com reposição. Em média {br(np.mean(f_tr.pct_na_amostra), 0)}% dos assinantes entram em cada árvore; os demais
  a testam (out-of-bag).
- **Árvores profundas.** Sem limite de profundidade (mediana de {br(np.median([a['prof'].max() for a in f_tr.arvores]), 0)} níveis e
  {br(np.median([(a['variavel'] < 0).sum() for a in f_tr.arvores]), 0)} folhas), com pelo menos {FOLHA_MIN} assinantes por folha.
- **Previsão.** A média das {N_ARVORES} árvores. Cada uma decora parte do treino; a média cancela os erros que elas não têm em comum.
""")
fig = go.Figure(go.Scatter(x=[str(k) for k in marcos], y=crescer, mode="lines+markers", line=dict(color=COR_MOD, width=2),
                           hovertemplate="%{x} árvores: %{y:.3f}<extra></extra>"))
layout_padrao(fig, "AUC no teste", altura=300)
fig.update_layout(separators=",.", hovermode="closest", margin=dict(b=50))
fig.update_xaxes(title_text="árvores na floresta", type="category")
fig.update_yaxes(tickformat=".2f")
p.figura(fig, "AUC no teste conforme a floresta cresce.")

p.secao("3. O resultado no teste")
t = modelos.reset_index()
p.tabela(t.rename(columns={"treino": "AUC no treino", "teste": "AUC no teste"}), f"{br(len(E), 0)} assinantes que o modelo não viu, {br(y_te.sum(), 0)} saídas",
         {"AUC no treino": "{:.3f}", "AUC no teste": "{:.3f}"})
p.texto(f"""
- **Regra fixa:** a taxa de saída de cada combinação de renovação desligada ou não, plano e renovação em até 60 dias. Sem aprendizado de
  máquina, chega a {br(modelos.teste['Regra fixa'], 2)}.
- **Uma árvore funda sozinha** acerta tudo no treino ({br(modelos.treino['Árvore funda sozinha'], 2)}) e cai para {br(modelos.teste['Árvore funda sozinha'], 2)} no teste. A
  floresta faz {br(modelos.teste['Random forest'], 2)}.
- **Conferência.** O `RandomForestClassifier` do scikit-learn, com os mesmos parâmetros, tem AUC a {br(dif_sk, 3)} da nossa e scores com correlação de
  {br(cor_sk, 3)}.
- **Aula 8:** 0,87 com seis variáveis. As nossas incluem o estado da renovação e os dias até renovar.
""")

p.secao("4. Quanto é calendário e quanto é comportamento")
ordem_r = list(res.index)[::-1]
fig = go.Figure()
for nome, col, cor in [("só calendário e estado", "só calendário", COR_CAL), ("modelo completo", "floresta", COR_MOD)]:
    eb = dict(type="data", symmetric=False, array=(res.hi - res.floresta)[ordem_r], arrayminus=(res.floresta - res.lo)[ordem_r], color="#52514e",
              thickness=1.2) if col == "floresta" else None
    fig.add_trace(go.Scatter(x=res[col][ordem_r], y=ordem_r, name=nome, mode="markers", marker=dict(size=12, color=cor), error_x=eb,
                             hovertemplate="%{y}: %{x:.3f}<extra>" + nome + "</extra>"))
fig.add_vline(x=0.5, line=dict(color="#52514e", width=1, dash="dot"), annotation_text="acaso", annotation_position="bottom right")
layout_padrao(fig, altura=380)
fig.update_layout(hovermode="closest", separators=",.", margin=dict(l=230, t=48, b=50))
fig.update_xaxes(title_text="AUC no teste", tickformat=".1f")
p.figura(fig, "AUC dentro de cada recorte do teste. Barra: intervalo de 95% do modelo completo.")


def formata(d):
    t = d.reset_index()
    t["IC 95%"] = [f"{br(a, 2)}–{br(c, 2)}" for a, c in zip(t.lo, t.hi)]
    t["IC do ganho"] = [f"{br(a, 3)} a {br(c, 3)}" for a, c in zip(t.dlo, t.dhi)]
    return t[["recorte", "assinantes", "saídas", "floresta", "IC 95%", "só calendário", "regra fixa", "ganho", "IC do ganho"]].rename(
        columns={"floresta": "modelo", "ganho": "ganho sobre o calendário"})


FMT = {"assinantes": "{:,.0f}", "saídas": "{:,.0f}", "modelo": "{:.3f}", "só calendário": "{:.3f}", "regra fixa": "{:.3f}", "ganho sobre o calendário": "{:+.3f}"}
p.tabela(formata(res), "AUC no teste, por recorte", FMT)
desl60 = onde.iloc[0]
p.texto(f"""
- **Quem já desligou** sai no fim do ciclo pago, então a data decide quase tudo ({br(res.floresta[RD], 2)}). Esse grupo é
  {br(100 * (b.desligada == 1).mean(), 0)}% da base e {br(100 * b[b.desligada == 1].expirou_60d.sum() / b.expirou_60d.sum(), 0)}% das saídas.
- **Anual com renovação ligada** quase só sai perto da renovação. Saber quem renova em 60 dias já separa a maioria; dentro dessa janela a AUC é
  {br(res.floresta[RP], 2)}, com {br(res['saídas'][RP], 0)} saídas no teste e intervalo largo ({ic(res, RP)}).
- **Mensal com renovação ligada** renova todo mês, e a data não distingue ninguém. A AUC de {br(res.floresta[RM], 2)} vem da rotina de treino, do tempo de casa e do
  histórico de desligamentos.
""")
p.tabela(pd.DataFrame([{"persona": sg, "assinantes": len(d), "saídas": int(d.expirou_60d.sum()), "% anual": 100 * (d.plano == "anual").mean(),
                        "AUC out-of-bag": por_persona[sg]} for sg, d in ((x, b[b.segmento == x]) for x in ORDEM)]),
         "O mesmo modelo dentro de cada persona, em 31/07/2026", {"assinantes": "{:,.0f}", "saídas": "{:,.0f}", "% anual": "{:.0f}", "AUC out-of-bag": "{:.2f}"})
p.texto("Cada persona mistura mensais e anuais, então parte da AUC dentro dela também é calendário.")

p.secao("5. O mesmo modelo em outro período")
p.texto(f"""
**Regra.** Floresta treinada nos {br(len(antes), 0)} pagantes de 31/05/2026, com saídas de 01/06 a 30/07, e testada nos {br(len(b), 0)} de 31/07, com saídas de 01/08 a
29/09. As personas são ajustadas em 31/05. É a estimativa mais próxima do uso real, em que o modelo prevê meses que ainda não viu.
""")
p.tabela(formata(tempo), "AUC em 31/07 do modelo treinado em 31/05", FMT)
p.tabela(formata(controle), "O mesmo teste, só no grupo de controle da campanha de 10/08/2026", FMT)
p.texto(f"""
- A campanha de 10/08 caiu dentro da janela do alvo e contatou {br(100 * (b.tratado == 1).mean(), 0)}% da base. O controle mostra a ordenação em quem não foi
  contatado: {br(controle.floresta[R0], 2)} na base e {br(controle.floresta[RM], 2)} nos mensais com renovação ligada.
- O controle só tem quem ainda era assinante em 10/08. Dos {br(sem_camp.sum(), 0)} que ficaram fora da campanha,
  {br(100 * b5[sem_camp].expirou_60d.mean(), 0)}% saíram na janela.
- As variáveis foram escolhidas com dados de 31/07, então este teste não é totalmente independente da escolha.
- **O nível muda mais que a ordem.** O modelo de maio previa {br(100 * s5.mean())}% de saída; a real foi {br(100 * b5.expirou_60d.mean())}%.
""")

p.secao("6. Precisão e recall")
t = conf.copy()
p.tabela(t, "Três cortes do score no teste", {"corte": "{:.2f}", "precisão (%)": "{:.1f}", "recall (%)": "{:.1f}", "F1": "{:.2f}"})
tb, tl = top.loc["Base inteira"], top.loc["Renovação ligada"]
c50, c10 = conf.iloc[0], conf.iloc[2]
l10 = conf.iloc[5]
p.texto(f"""
- **Corte de 0,50:** de cada 100 marcados, {br(c50['precisão (%)'], 0)} saem, mas só {br(c50['recall (%)'], 0)}% das saídas são achadas. Com **0,10**, o recall sobe para
  {br(c10['recall (%)'], 0)}% e a precisão cai para {br(c10['precisão (%)'], 0)}%.
- **Com a renovação ligada o score é baixo:** o maior do teste é {br(s_te[lig_te].max(), 2)}, e o corte de 0,50 marca {br(conf.iloc[3].marcados, 0)} pessoas. Um corte único para a base marca quase só quem já
  desligou.
- **Os 10% de maior risco** têm {br(tb['saída no grupo (%)'])}% de saída, contra {br(tb['saída média (%)'])}% na média. Mas {br(tb['já tinham desligado (%)'], 0)}% deles já tinham
  desligado a renovação.
- **Só na renovação ligada,** os 10% de maior risco têm {br(tl['saída no grupo (%)'])}% de saída, contra {br(tl['saída média (%)'])}% na média, e reúnem {br(tl['recall (%)'], 0)}% das saídas
  do grupo. É a lista em que ainda dá para agir antes da decisão.
- **Falso negativo:** a Vitaliza perde o assinante e paga R$ 118 para repor. **Falso positivo:** gasta a oferta com quem ficaria. Com retenção barata vale o
  recall; com cupom, a precisão. O corte do plano depende do efeito de cada oferta em cada persona.
""")

p.secao("7. Quem o modelo erra")
p.tabela(onde, "Saídas no teste e quantas cada corte acha", {"assinantes": "{:,.0f}", "saíram": "{:,.0f}", "score médio (%)": "{:.1f}", "saída real (%)": "{:.1f}",
         **{f"achados com {br(c, 2)}": "{:,.0f}" for c in CORTES}})
pe = perfil.reset_index().rename(columns={"score": "score médio (%)", "treinos": "treinos por semana", "parado": "dias sem treino", "casa": "dias de casa",
                                          "sessoes": "sessões no app por mês", "invol": "saída por cobrança (%)"})
pe["score médio (%)"] *= 100
p.tabela(pe, "Mensais com renovação ligada, marcados com score de 0,10 ou mais (medianas)",
         {"assinantes": "{:,.0f}", "score médio (%)": "{:.1f}", "treinos por semana": "{:.1f}", "dias sem treino": "{:.0f}", "dias de casa": "{:,.0f}",
          "sessões no app por mês": "{:.0f}", "saída por cobrança (%)": "{:.0f}"})
men = onde[onde["situação em 31/07"] == "Ligada, mensal"].iloc[0]
es, ac, fp_ = (perfil.loc[k] for k in ("Saiu e escapou", "Saiu e foi marcado", "Ficou e foi marcado"))
tp = E[lig_te & (E.expirou_60d == 1)].tipo_saida.value_counts(normalize=True) * 100
p.texto(f"""
- **Os erros se concentram nos mensais com renovação ligada:** {br(100 * men['saíram'] / y_te.sum(), 0)}% das saídas do teste. Com corte de 0,50, o modelo acha
  {br(men['achados com 0,50'], 0)} das {br(men['saíram'], 0)}.
- **Quem escapa parece com quem fica.** Treinava {br(es.treinos)} vezes por semana (mediana), contra {br(ac.treinos)} de quem saiu e foi marcado, e o último treino
  foi há {br(es.parado, 0)} {'dia' if es.parado < 1.5 else 'dias'}, contra {br(ac.parado, 0)}. Tinha também mais tempo de casa: {br(es.casa, 0)} dias, contra {br(ac.casa, 0)}. Até 31/07 a rotina não dava sinal claro.
- **Os falsos alarmes têm a rotina de quem sai:** {br(fp_.treinos)} treinos por semana e {br(fp_.parado, 0)} dias sem treino. Com score médio
  de {br(100 * fp_.score, 0)}%, o esperado é mesmo que a maioria fique.
- **Parte da saída é cobrança.** {br(tp.get('involuntária', 0), 0)}% das saídas de quem tinha a renovação ligada são involuntárias. A recusa futura não aparece na rotina de
  treino.
- **Score baixo não é fidelidade.** Quem já desligou e tem o ciclo acabando depois de 60 dias recebe score perto de zero, porque a assinatura ainda
  vale. São {br(((atual.desligada == 1) & (atual.dias_ate_renovar > 60)).sum(), 0)} assinantes em 30/09, que seguem na lista "Já desligou".
""")

p.secao("8. O que pesa na previsão")
g = grp.iloc[:-1].sort_values("base")
fig = go.Figure()
for nome, col, cor in [("renovação ligada", "ligada", CORES[2]), ("base inteira", "base", COR_MOD)]:
    fig.add_trace(go.Bar(y=g.index, x=g[col], name=nome, orientation="h", marker_color=cor, text=[br(v, 3) for v in g[col]], textposition="outside",
                         cliponaxis=False, hovertemplate="%{y}: %{x:.3f}<extra>" + nome + "</extra>"))
layout_padrao(fig, altura=440)
fig.update_layout(barmode="group", hovermode="closest", separators=",.", margin=dict(l=240, t=48, b=50, r=50), legend=dict(traceorder="reversed"))
fig.update_xaxes(title_text="queda da AUC no teste", tickformat=".2f")
p.figura(fig, "Queda da AUC quando os valores do grupo de variáveis são embaralhados. Perto de zero: o modelo se vira sem ele.")
ti = imp.sort_values("base", ascending=False).head(12)
ti = pd.DataFrame({"variável": [NOMES[v] for v in ti.index], "queda do Gini (%)": ti.gini, "queda da AUC, base": ti.base, "queda da AUC, renovação ligada": ti.ligada})
p.tabela(ti, "As 12 variáveis de maior queda da AUC", {"queda do Gini (%)": "{:.1f}", "queda da AUC, base": "{:.3f}", "queda da AUC, renovação ligada": "{:.3f}"})
jt = grp.iloc[-1]
cal_g = grp.loc["Estado da renovação e calendário"]
p.texto(f"""
- **Estado da renovação e calendário** concentram {br(cal_g.gini, 0)}% da queda do Gini e {br(cal_g.base, 2)} de AUC na base.
- **Treino, tempo de casa e persona dizem quase a mesma coisa.** Embaralhar um só custa pouco, porque o modelo usa os outros. Os três juntos custam {br(jt.ligada, 3)}
  de AUC na renovação ligada.
- O Gini favorece variável contínua, com muitos cortes possíveis; o embaralhamento não. Nenhum dos dois diz o que **causa** a saída.
- **% ao ar livre igual a zero tem dois sentidos:** não treinou ou só treinou em ambiente fechado. O modelo separa os dois pela persona
  "Parados" e pelos dias sem treino; sozinha, a variável não indica preferência.
""")

p.secao("9. Limites")
p.texto(f"""
- **Expirar não é decidir.** O alvo é o fim da assinatura, que segue a data de renovação. Com o alvo "decidir sair" (desligar, cancelar ou expirar) e só
  quem tem a renovação ligada, a mesma floresta, treinada para esse alvo, faz {br(dec['teste'], 2)} no teste e {br(dec['tempo'], 2)} no outro período. O score desta página ordena essa decisão
  com AUC de {br(dec['principal'], 2)}: um anual que desliga hoje e vence daqui a oito meses fica com score baixo.
- **Associação, não efeito.** O score diz quem tende a sair, não quem muda de ideia com uma oferta. Isso vem da comparação com o controle da campanha.
- **Uma variável ficou fora por revelar o desfecho.** O log marca "período de carência" no dia da recusa, mas só nas recusas que terminaram em perda. O modelo
  usa "última cobrança recusada", que se sabe no dia.
- **O mesmo assinante pode estar em 31/05 e em 31/07,** com outra janela de saída. O teste no tempo mede outro período, não outras pessoas.
""")

p.secao("10. Scores atuais: até 29/11/2026")
h = hoje.reset_index().rename(columns={"segmento": "persona", "n": "assinantes em 30/09", "medio": "score médio (%)", **{f"c{c}": f"score ≥ {br(c, 2)}" for c in CORTES}})
p.tabela(h.drop(columns=["oob", "real"]), "Assinantes de 30/09/2026", {"assinantes em 30/09": "{:,.0f}", "score médio (%)": "{:.1f}",
         **{f"score ≥ {br(c, 2)}": "{:,.0f}" for c in CORTES}})
fig = go.Figure()
mx = 100
fig.add_trace(go.Scatter(x=[0, mx], y=[0, mx], mode="lines", line=dict(color="#52514e", width=1, dash="dot"), name="previsto = real", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=100 * cal.previsto, y=100 * cal.real, name="faixas de score", mode="lines+markers", line=dict(color=COR_MOD, width=2), customdata=cal.n,
                         hovertemplate="previsto %{x:.1f}% · real %{y:.1f}% · %{customdata:,.0f} assinantes<extra></extra>"))
layout_padrao(fig, "saída real (%)", altura=360)
fig.update_layout(hovermode="closest", separators=",.", margin=dict(b=50, t=48))
fig.update_xaxes(title_text="score médio da faixa (%)")
p.figura(fig, f"Score × saída real em 31/07, out-of-bag (AUC de {br(oob, 2)}). Sobre a linha, o score se lê como probabilidade.")

p.secao("Perguntas para a próxima etapa")
p.texto("""
- Qual corte o plano usa em cada persona, dado o efeito de cada oferta?
- A lista de ação sai só de quem tem a renovação ligada, ou inclui quem já desligou e ainda está no ciclo pago?
- O app mostra ao lado do score se o risco vem da data de renovação ou do comportamento?
""")
print(f"artefato: {p.salvar('10_floresta.html').relative_to(RAIZ)}")
