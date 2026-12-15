"""RASCUNHO DESCONTINUADO (15/12/2026). O app da entrega da semana 10 é `app/app.py` (Marimo, com `app/vitaliza.py` e
`notebooks/vitrine_app_ouro.py`, AP1–AP10) e a versão de navegador em `app/web/`. Este arquivo fica no repositório
como referência do PR #4 (decisões AW1–AW8, riscadas no decisoes.md): o corte do cupom (AW4, 482 pessoas), o câmbio
e os tokens (AW8) divergem do Board Deck. Não use os números daqui.

Prata + ouro -> ouro: app_clientes.csv, um assinante pagante ativo em 30/09/2026 com as variáveis do modelo, o
score e a decisão do plano de retenção. É a tabela que o app da semana 10 (`app/app_retencao.py`) lê.

Fica fora do laço do ouro (não termina em `_ouro.py`), como `conciliacao_segmentos.py`: precisa do
`floresta.pkl` e do `scores_floresta.csv`, que `treino_floresta_ouro.py` gera no fim do laço.

A regra de contato mora em `_plano.py`, que o app também usa. Regras (AW1–AW6 no decisoes.md):
  AW1. Base e variáveis: as de `_base_modelo` em 30/09/2026, com quem já desligou a renovação, e a persona pelos
       centros ajustados em 31/07 (os mesmos de J9). O score é refeito aqui com as árvores do `floresta.pkl` e tem
       de ser igual ao de `scores_floresta.csv`: o app roda o mesmo modelo, não uma cópia da nota.
  AW2. Segmento de ação: "Já desligou" quando a renovação está desligada; senão, a persona (Y). "Cobrança
       recusada" é uma marca à parte (`lista_cobranca`, recusa em 180 dias, Y5), não um segmento (B3).
  AW3. Decisão por segmento, do Board Deck (B9–B12):
         Parados ............................. não contatar (B9)
         Regulares (ar livre e fechado) mensal  desafio por push + e-mail para todos; cupom de 30% × 3 meses
                                               para quem tem score >= corte do cupom (B10)
         Regulares anual ..................... monitorar: a campanha não mostrou efeito claro (I3)
         Irregulares ......................... teste: metade sorteada recebe o plano de treino personalizado
                                               por push + e-mail, a outra metade é o controle (deck, slide 5)
         Veteranos ........................... monitorar
         Já desligou ......................... CS com a pausa de até 60 dias, pelo maior score, até o teto de 300
                                               atendimentos por mês (enunciado, seção 03); o resto fica na fila
  AW4. Corte do cupom: o percentil 90 do score entre os Regulares mensais com renovação não desligada (os 10% de
       maior risco, B10). Calculado aqui, não fixado; o notebook avisa se sair de 0,188.
  AW5. Sorteio do teste dos Irregulares: pelo hash do `user_id` (md5, par = contato), para ser o mesmo a cada
       execução e qualquer pessoa conseguir refazer.
  AW6. Só quem tem `gera_mensagem = 1` recebe texto da IA generativa (contato por push + e-mail). CS é conversa
       humana; Parados, monitorados, controle do teste e fila não recebem nada.

Uso: .venv/bin/python notebooks/app_clientes.py  (a partir da raiz, depois do laço do ouro; ~1 minuto)
"""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _base_modelo import Personas, Prata  # noqa: E402
from _floresta import preve_arvore  # noqa: E402
from _plano import REGULARES, braco_teste, decide  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
OURO = RAIZ / "dados" / "3.ouro"
SAIDA = OURO / "app_clientes.csv"
REF_TREINO, REF = "2026-07-31", "2026-09-30"
CORTE_DECK = 0.188                  # o do Board Deck (B10), só para conferir

for arq in ("floresta.pkl", "scores_floresta.csv"):
    if not (OURO / arq).exists():
        sys.exit(f"falta dados/3.ouro/{arq}: rode notebooks/treino_floresta_ouro.py antes")

with open(OURO / "floresta.pkl", "rb") as f:
    modelo = pickle.load(f)
V = modelo["variaveis"]

# --- AW1. base de 30/09 e score refeito ---------------------------------------------------------------------
prata = Prata()
personas = Personas(prata.base(REF_TREINO, com_desligados=True))
b = personas.aplica(prata.base(REF, com_desligados=True))
b["score"] = np.mean([preve_arvore(t, b[V].to_numpy(float)) for t in modelo["arvores"]], axis=0)

pub = pd.read_csv(OURO / "scores_floresta.csv")
pub = pub[pub.data_ref == REF].set_index("user_id")
assert set(b.user_id) == set(pub.index), "a base de 30/09 difere de scores_floresta.csv"
dif = (b.set_index("user_id").score - pub.score).abs().max()
assert dif < 1e-9, f"score refeito difere de scores_floresta.csv em {dif}"

# --- AW2. segmento de ação ---------------------------------------------------------------------------------
b["segmento"] = np.where(b.renovacao == "desligada", "Já desligou", b.persona)
assert (b.set_index("user_id").segmento == pub.segmento).all(), "segmento difere de scores_floresta.csv"
b["lista_cobranca"] = (b.recusas_180d > 0).astype(int)

# --- AW4. corte do cupom ----------------------------------------------------------------------------------------
reg_mensal = b.segmento.isin(REGULARES) & (b.plano == "mensal")
corte = float(np.quantile(b.loc[reg_mensal, "score"], 0.9))
if abs(corte - CORTE_DECK) > 0.005:
    print(f"AVISO: corte do cupom {corte:.3f} difere do 0,188 do Board Deck (B10)")

# --- AW3, AW5, AW6. decisão ----------------------------------------------------------------------------------------
b["braco_teste"] = np.where(b.segmento == "Irregulares", b.user_id.map(braco_teste), "")
deslig = b[b.segmento == "Já desligou"].sort_values("score", ascending=False)
b["fila_cs"] = b.user_id.map({u: i + 1 for i, u in enumerate(deslig.user_id)}).fillna(0).astype(int)

b[["acao", "canal_contato", "oferta", "custo_mes", "gera_mensagem"]] = pd.DataFrame(
    [decide(r.segmento, r.plano, r.score, corte, r.braco_teste, r.fila_cs) for r in b.itertuples()], index=b.index)

cols = ["user_id", "segmento", "persona", "plano", "canal", "sistema", "renovacao", "lista_cobranca", "score",
        "acao", "canal_contato", "oferta", "custo_mes", "gera_mensagem", "braco_teste", "fila_cs",
        "treinos_12s", *V]
b[cols].sort_values("score", ascending=False).to_csv(SAIDA, index=False)

# --- resumo -----------------------------------------------------------------------------------------------------------
r = b.groupby(["segmento", "acao"]).agg(assinantes=("user_id", "size"), custo=("custo_mes", "sum"),
                                         score_medio=("score", "mean"))
print(r.round(3).to_string())
print(f"\ncorte do cupom (p90 dos Regulares mensais): {corte:.4f} · {int((reg_mensal & (b.score >= corte)).sum())} "
      f"de {int(reg_mensal.sum())} com cupom")
print(f"mensagens da IA: {int(b.gera_mensagem.sum())} · custo de canal + oferta: R$ {b.custo_mes.sum():,.2f}/mês")
print(f"{SAIDA.relative_to(RAIZ)}: {len(b)} assinantes · score igual ao do modelo (dif. máx. {dif:.1e})")
