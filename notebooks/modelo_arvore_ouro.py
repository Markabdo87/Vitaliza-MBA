"""Ouro -> ouro: scores_arvore.csv (um assinante da persona × data de referência) +
artefatos/analises/08_modelo_arvore.html.

Pergunta: dentro da persona "Ativos ao ar livre", quem decide sair nos próximos 60 dias, e
que corte de score a Vitaliza usa para intervir?

Regras (decisões M1–M6 no decisoes.md):
  1. Persona: segmento "Ativos ao ar livre" de segmentos.csv (L1–L8). Maior grupo da base
     com renovação ligada em 31/07/2026 e o de maior LTV em risco em número absoluto.
  2. Alvo: saiu_60d de segmentos.csv (L2): desligou a renovação, cancelou no site ou expirou
     entre 01/08 e 29/09/2026. Mede a decisão de sair, não a data da perda.
  3. Variáveis, todas medidas até a data de referência: as de segmentos.csv (treino,
     tempo de casa, GPS falho, km, conexões, plano, canal, sistema) mais as de
     segmentos_kmeans.csv (treinos em 30 dias, tendência, sessões no app, posts, problemas
     de suporte, recusas de cobrança, relógio conectado), casadas por user_id e data_ref.
     Idade e gênero ficam de fora: descrevem a persona, não disparam ação.
  4. Modelo: árvore de decisão (scikit-learn), sem peso de classe, então a folha devolve a
     taxa real de saída e o score se lê como probabilidade. Treino em 70% de 31/07
     (estratificado, random_state = 0), teste nos 30% restantes. Profundidade escolhida por
     validação cruzada de 5 dobras no treino (AUC), entre 2 e 6; folha com pelo menos
     40 assinantes.
  5. Corte proposto (para discussão, não decisão do grupo): o de custo, intervir quando
     score × LTV > custo do contato × (1 − score), ou seja score >= 50 / (50 + 287) = 0,148
     (LTV de R$ 287, case v2; R$ 50 por contato, premissa ilustrativa da aula 7). Supõe que
     o contato segura todo mundo; com taxa de reversão r o corte sobe para 50 / (287 r).
     A página mostra também os cortes 0,40, 0,55 e 0,70 da aula.
  6. Score atual: a mesma árvore pontua a persona em 30/09/2026 (saída ainda não aconteceu).

Uso: .venv/bin/python notebooks/modelo_arvore_ouro.py  (a partir da raiz do repo)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.metrics import (average_precision_score, confusion_matrix, fbeta_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text

from _artefato import CORES, Pagina, layout_padrao

RAIZ = Path(__file__).resolve().parent.parent
OURO = RAIZ / "dados" / "3.ouro"
SAIDA = OURO / "scores_arvore.csv"

PERSONA = "Ativos ao ar livre"
REF_TREINO, REF_ATUAL = "2026-07-31", "2026-09-30"
LTV, CUSTO_CONTATO = 287, 50          # case v2 · premissa ilustrativa da aula 7
CORTES_AULA = [0.40, 0.55, 0.70]
SEMENTE = 0

NUM_L = ["treinos_semana", "dias_sem_treino", "tempo_casa_dias", "pct_ar_livre",
         "pct_gps_falho", "km_treino", "conexoes"]
NUM_N = ["treinos_30d", "tendencia_treino", "sessoes_app", "posts_90d", "problemas_90d",
         "recusas_180d"]
CAT = ["plano", "canal", "sistema", "relogio_conectado"]
ROTULOS = {
    "treinos_semana": "treinos por semana (12 sem.)", "dias_sem_treino": "dias sem treinar",
    "tempo_casa_dias": "dias de casa", "pct_ar_livre": "% treinos ao ar livre",
    "pct_gps_falho": "% treinos com GPS falho", "km_treino": "km por treino",
    "conexoes": "conexões recíprocas", "treinos_30d": "treinos em 30 dias",
    "tendencia_treino": "tendência de treino", "sessoes_app": "sessões no app",
    "posts_90d": "posts em 90 dias", "problemas_90d": "chamados de problema (90 d)",
    "recusas_180d": "recusas de cobrança (180 d)",
}


def le(arquivo, colunas):
    caminho = OURO / arquivo
    if not caminho.exists():
        sys.exit(f"falta {caminho.relative_to(RAIZ)}: rode notebooks/{caminho.stem}_ouro.py antes")
    faltam = set(colunas) - set(pd.read_csv(caminho, nrows=0).columns)
    if faltam:
        sys.exit(f"{caminho.relative_to(RAIZ)} não tem {sorted(faltam)}")
    return pd.read_csv(caminho, usecols=colunas)


L = le("segmentos.csv", ["data_ref", "user_id", "segmento", "saiu_60d", *NUM_L,
                         "plano", "canal", "sistema"])
N = le("segmentos_kmeans.csv", ["data_ref", "user_id", *NUM_N, "relogio_conectado"])
base = L[L.segmento == PERSONA].merge(N, on=["data_ref", "user_id"], how="left")
if base[NUM_N].isna().all(axis=1).any():
    sem = base[NUM_N].isna().all(axis=1).sum()
    print(f"aviso: {sem} assinantes da persona sem linha em segmentos_kmeans (ficam com NaN)")
base["relogio_conectado"] = base["relogio_conectado"].fillna("nenhum")

X_all = pd.get_dummies(base[NUM_L + NUM_N + CAT], columns=CAT, dtype=float)
treino_mask = base.data_ref == REF_TREINO
X, y = X_all[treino_mask], base.loc[treino_mask, "saiu_60d"].astype(int)
assert len(X) > 0 and y.notna().all(), "persona vazia ou sem alvo em 31/07"

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, stratify=y, random_state=SEMENTE)

cv = StratifiedKFold(5, shuffle=True, random_state=SEMENTE)
auc_cv = {d: cross_val_score(DecisionTreeClassifier(max_depth=d, min_samples_leaf=40,
                                                    random_state=SEMENTE),
                             X_tr, y_tr, cv=cv, scoring="roc_auc").mean() for d in range(2, 7)}
prof = max(auc_cv, key=auc_cv.get)
arvore = DecisionTreeClassifier(max_depth=prof, min_samples_leaf=40, random_state=SEMENTE)
arvore.fit(X_tr, y_tr)

p_te = arvore.predict_proba(X_te)[:, 1]
auc, pr_auc = roc_auc_score(y_te, p_te), average_precision_score(y_te, p_te)
taxa_base = y_te.mean()

# tabela de cortes: cada valor distinto de score (folha) é um corte possível
linhas = []
for c in sorted(set(np.round(p_te, 3)) | set(CORTES_AULA)):
    pred = (p_te >= c).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_te, pred, labels=[0, 1]).ravel()
    linhas.append({"corte": c, "alcançados": tp + fp, "% da persona": (tp + fp) / len(y_te) * 100,
                   "precisão": precision_score(y_te, pred, zero_division=0) * 100,
                   "recall": recall_score(y_te, pred, zero_division=0) * 100,
                   "F2": fbeta_score(y_te, pred, beta=2, zero_division=0),
                   "VP": tp, "FP": fp, "FN": fn,
                   "custo contatos (R$)": (tp + fp) * CUSTO_CONTATO,
                   "LTV de quem escapa (R$)": fn * LTV})
cortes = pd.DataFrame(linhas)
cortes = cortes[cortes["alcançados"] > 0].reset_index(drop=True)
corte_f2 = CUSTO_CONTATO / (CUSTO_CONTATO + LTV)   # corte de custo (regra 5)

imp = (pd.Series(arvore.feature_importances_, index=X.columns)
       .loc[lambda s: s > 0].sort_values())

# score de todos (31/07 para conferência e 30/09 para ação)
base["score"] = arvore.predict_proba(X_all)[:, 1]
base["no_teste"] = 0
base.loc[X_te.index, "no_teste"] = 1
base["acima_corte"] = (base.score >= corte_f2).astype(int)
base[["data_ref", "user_id", "segmento", "plano", "canal", "score", "acima_corte",
      "no_teste", "saiu_60d"]].to_csv(SAIDA, index=False)

# a árvore dá o mesmo score a todos da folha: desempate pelo user_id, para os exemplos não mudarem a cada execução
atual = base[base.data_ref == REF_ATUAL].sort_values(["score", "user_id"], ascending=[False, True], kind="stable")
alvo_atual = atual.acima_corte.sum()

# três clientes reais de 30/09: o de maior score, o logo abaixo do corte, o de menor score
abaixo = atual[atual.score < corte_f2]
exemplos = pd.concat([atual.head(1), abaixo.head(1), atual.tail(1)])
exemplos = exemplos[["user_id", "plano", "score", "acima_corte", "dias_sem_treino",
                     "treinos_30d", "tendencia_treino", "pct_gps_falho", "tempo_casa_dias"]]

# ---------- página ----------
p = Pagina("08 · Árvore de decisão: Ativos ao ar livre",
           "Dentro da maior persona, quem decide sair em 60 dias e onde cortar para intervir?",
           "fonte: `dados/3.ouro/scores_arvore.csv` (decisões M1–M6), a partir de "
           "`segmentos.csv` e `segmentos_kmeans.csv`")
p.texto(
    f"**Regra.** Persona *{PERSONA}* de `segmentos.csv`, assinantes pagantes com renovação "
    f"ligada em 31/07/2026 ({treino_mask.sum():,} pessoas). Alvo: decidiu sair entre 01/08 e "
    f"29/09 (desligou a renovação, cancelou ou expirou). Variáveis medidas até 31/07. Árvore "
    f"treinada em 70% e avaliada nos {len(y_te):,} assinantes restantes; profundidade {prof} "
    f"escolhida por validação cruzada; folha com pelo menos 40 pessoas, então cada score é a "
    f"taxa real de saída de um grupo de clientes parecidos.".replace(",", "."))
br = lambda v, f="{:.2f}": f.format(v).replace(".", ",")
p.cartoes([{"titulo": PERSONA, "cor": CORES[1],
            "destaque": f"ROC-AUC {br(auc)} · corte proposto {br(corte_f2)}",
            "linhas": [("Saída em 60 dias (teste)", br(taxa_base * 100, "{:.1f}%")),
                       ("PR-AUC", f"{br(pr_auc)} (acaso: {br(taxa_base)})"),
                       ("Profundidade", str(prof)),
                       ("Acima do corte em 30/09", f"{alvo_atual} de {len(atual)}")]}])

p.secao("Que variáveis a árvore usa")
fig = go.Figure(go.Bar(x=imp.values, y=[ROTULOS.get(i, i) for i in imp.index],
                       orientation="h", marker_color=CORES[0]))
layout_padrao(fig, "", altura=max(260, 34 * len(imp)))
fig.update_layout(xaxis_title="importância (redução de impureza)")
p.figura(fig, "Importância das variáveis na árvore. Mostra onde a árvore corta, não causa.")
p.texto("**As regras, como a árvore as lê** (cada folha mostra [ficaram, saíram] no treino; score = saíram ÷ total):")
regras = export_text(arvore, feature_names=[ROTULOS.get(c, c) for c in X.columns],
                     show_weights=True, decimals=1)
p.texto("```\n" + regras + "\n```")

p.secao("Precisão × recall em cada corte")
fig = go.Figure()
fig.add_scatter(x=cortes.corte, y=cortes["precisão"], name="precisão", mode="lines+markers",
                line_color=CORES[0])
fig.add_scatter(x=cortes.corte, y=cortes["recall"], name="recall", mode="lines+markers",
                line_color=CORES[1])
fig.add_vline(x=corte_f2, line_dash="dot", annotation_text="corte proposto")
layout_padrao(fig, "%")
fig.update_layout(xaxis_title="corte de score")
p.figura(fig, "Subir o corte aumenta a precisão e derruba o recall.")
p.tabela(cortes.round({"corte": 3}),
         "Cada corte no grupo de teste (custo e LTV ilustrativos: R$ 50 por contato, R$ 287 de LTV)",
         {"corte": "{:.3f}", "% da persona": "{:.1f}", "precisão": "{:.1f}",
          "recall": "{:.1f}", "F2": "{:.2f}", "custo contatos (R$)": "{:,.0f}",
          "LTV de quem escapa (R$)": "{:,.0f}"})
maior_score = cortes.corte.max()
p.texto(
    f"- O maior score que a árvore dá é {maior_score:.2f}: os cortes da aula (0,40, 0,55 e "
    f"0,70) só fazem sentido se houver folha acima deles. Numa persona que sai "
    f"{taxa_base*100:.0f}% em 60 dias, o score é probabilidade calibrada e fica baixo.\n"
    f"- Corte de custo: intervir vale a pena quando score × R$ {LTV} supera R$ {CUSTO_CONTATO} × "
    f"(1 − score), ou seja score ≥ {corte_f2:.3f}. Isso supõe que o contato segura todo mundo; "
    f"com reversão de 20% o corte iria a {CUSTO_CONTATO/(LTV*0.2):.2f}, acima de qualquer folha.\n"
    f"- Em 30/09, o corte proposto ({corte_f2:.2f}) alcança {alvo_atual} dos "
    f"{len(atual)} assinantes da persona.")

p.secao("Três clientes reais (30/09/2026)")
p.tabela(exemplos, "Maior score, logo abaixo do corte, menor score",
         {"score": "{:.3f}", "tendencia_treino": "{:.2f}", "pct_gps_falho": "{:.0f}"})
p.texto("**Limites.**\n"
        "- Uma única data de treino (31/07): sem validação em outra janela de tempo.\n"
        "- O alvo junta desligar a renovação e expirar: o anual decide meses antes de perder.\n"
        "- R$ 287 e R$ 50 são do case v2 e da aula, não da nossa base.\n"
        "- Árvore rasa por escolha: perde AUC frente a modelos de conjunto, ganha regra legível.")
p.texto("**Perguntas para a próxima etapa.**\n"
        "- O grupo fica com o corte proposto ou com outro? Quem fica de fora e aceitamos isso?\n"
        "- A mesma árvore vale para as outras personas ou cada uma precisa da sua?\n"
        "- Vale comparar com regressão logística e random forest antes da quinta (26/11)?")
p.salvar("08_modelo_arvore.html")

print(f"persona {PERSONA}: treino {len(X_tr)}, teste {len(X_te)}, saída {taxa_base:.3f}")
print("AUC por profundidade (CV):", {k: round(v, 3) for k, v in auc_cv.items()})
print(f"profundidade {prof} · ROC-AUC {auc:.3f} · PR-AUC {pr_auc:.3f} · corte de custo {corte_f2:.3f}")
print(cortes.to_string(index=False))
print("importância:\n", imp.sort_values(ascending=False).round(3).to_string())
print(regras)
print(f"30/09: {alvo_atual} de {len(atual)} acima do corte")
print(exemplos.to_string(index=False))
