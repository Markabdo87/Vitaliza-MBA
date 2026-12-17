"""Prata + ouro -> ouro: vitrine_app.csv (a vitrine do app), um assinante pagante ativo em 30/09/2026, com as variáveis do modelo, o score e a
regra de contato. É o que o app (`app/`) lê: o app roda a floresta de novo sobre estas variáveis e chama a IA para
escrever a mensagem.

Regras (AP1–AP6 no decisoes.md):
  AP1. Base e variáveis: as mesmas de `treino_floresta_ouro.py` em 30/09/2026 (14.753 pagantes, inclusive quem já
       desligou), montadas por `_base_modelo.Prata` e com a persona dos centros ajustados em 31/07 (Y7, J9).
  AP2. Conferência: a floresta salva em `floresta.pkl`, aplicada a estas variáveis, devolve o mesmo score de
       `scores_floresta.csv` (diferença máxima de 1e-9). Se não devolver, o notebook para.
  AP3. Segmento de negócio: "Já desligou" quando a renovação está desligada; senão, a persona (Y). `cobranca_recusada`
       marca a lista de cobrança (última cobrança recusada e ainda não paga, B3), que tem regra própria.
  AP4. Regra de contato, a do plano do Board Deck (B9–B11):
       - Regulares (ao ar livre ou ambiente fechado), mensal, renovação ligada: push + e-mail com o desafio; os 10% de
         maior score entre eles são elegíveis ao cupom de 30% por 3 meses (B10: 0,188 e 479 pessoas em 30/09); entre
         os elegíveis, o cupom é sorteado (B25: md5 do `user_id` ímpar recebe; os pares ficam só com o desafio, como
         controle do cupom), o mesmo sorteio da AP9 com o lado trocado;
       - Parados: nenhum contato (B9, "não acordar");
       - Irregulares: teste com sorteio, push + e-mail com o plano de treino personalizado (sem custo de oferta) para
         metade; a outra metade é o grupo de controle, sem contato (AP9: md5 do `user_id`, par = contato);
       - Já desligou: atendimento de CS com a pausa de 60 dias, para os 300 de maior score (teto do CS, enunciado §03);
       - Regulares ao ar livre no anual: push + e-mail com o desafio (AP16: −6,1 p.p., firme na campanha de 10/08);
         o benefício fica fora do ROI, porque o anual só deixa de pagar na renovação;
       - Regulares em ambiente fechado no anual e Veteranos: sem contato neste ciclo (efeito sem clareza, I1–I4).
  AP5. O corte do cupom é calculado aqui (os 10% de maior score, por posição, nos 4.792 Regulares mensais de renovação ligada; os 21
       em carência recebem o desafio, mas não entram na ordem) e conferido com B10; o notebook para se deixar de dar
       479 pessoas.
  AP6. Para explicar o score de um assinante, guarda também a mediana de cada variável na persona (o app troca o valor
       do assinante pela mediana e mede quanto o score muda).

Uso: .venv/bin/python notebooks/vitrine_app_ouro.py  (a partir da raiz, depois de treino_floresta_ouro.py; ~1 minuto)
"""
import hashlib
import pickle
import sys

import numpy as np
import pandas as pd

from _base_modelo import Personas, Prata
from _floresta import preve_arvore
from _ouro import OURO

REF, REF_ATUAL = "2026-07-31", "2026-09-30"
SAIDA, MEDIANAS = OURO / "vitrine_app.csv", OURO / "vitrine_app_medianas.csv"
REGULARES = ["Regulares ao ar livre", "Regulares em ambiente fechado"]
CORTE_B10, N_CUPOM_B10, TETO_CS = 0.188, 479, 300
# variáveis que entram no prompt (briefing do slide 4 do deck) e que o app mostra
PROMPT = ["treinos_semana", "dias_sem_treino", "tempo_casa_dias", "pct_ar_livre", "dias_ate_renovar", "treinos_30d",
          "km_treino"]

with open(OURO / "floresta.pkl", "rb") as arq:
    modelo = pickle.load(arq)
V = modelo["variaveis"]

prata = Prata()
bruta = {r: prata.base(r, com_desligados=True) for r in (REF, REF_ATUAL)}
b = Personas(bruta[REF]).aplica(bruta[REF_ATUAL])

# AP2: o modelo salvo reproduz o score publicado
pub = pd.read_csv(OURO / "scores_floresta.csv")
pub = pub[pub.data_ref == REF_ATUAL].set_index("user_id")
X = b[V].to_numpy(float)
b["score"] = np.mean([preve_arvore(t, X) for t in modelo["arvores"]], axis=0)
dif = (b.set_index("user_id").score - pub.score.reindex(b.user_id)).abs()
if len(b) != len(pub) or dif.isna().any() or dif.max() > 1e-9:
    sys.exit(f"o modelo salvo não reproduz scores_floresta.csv (diferença máxima {dif.max()})")

# AP3: segmento de negócio
b["segmento"] = np.where(b.renovacao == "desligada", "Já desligou", b.persona)
seg = pub.segmento.reindex(b.user_id).to_numpy()
assert (b.segmento.to_numpy() == seg).all(), "segmento difere de scores_floresta.csv"
b["cobranca_recusada"] = b.pendente

# AP4 e AP5: regra de contato
alvo = b.segmento.isin(REGULARES) & (b.plano == "mensal")
ligada = alvo & (b.renovacao == "ligada")                       # B10: os 21 em carência não entram na ordem
n_cupom = round(0.1 * int(ligada.sum()))                         # os 10% de maior score, por posição
cupom = ligada & (b.score.where(ligada).rank(ascending=False, method="first") <= n_cupom)
corte = float(b.loc[cupom, "score"].min())
if int(cupom.sum()) != N_CUPOM_B10 or round(corte, 3) != CORTE_B10:
    sys.exit(f"o corte do cupom mudou: {corte:.3f} e {int(cupom.sum())} pessoas, contra {CORTE_B10} e {N_CUPOM_B10} da B10")
desligou = b.segmento == "Já desligou"
cs = desligou & (b.score.where(desligou).rank(ascending=False, method="first") <= TETO_CS)
# AP9: sorteio fixo do teste dos Irregulares, refazível por qualquer pessoa (md5 do user_id; par = contato)
irregular = b.segmento == "Irregulares"
contato = b.user_id.map(lambda u: int(hashlib.md5(u.encode()).hexdigest(), 16) % 2 == 0)

regras = [
    (cupom & ~contato, "contatar", "push + e-mail", "desafio + cupom 30% por 3 meses",
     "Regular mensal entre os 10% de maior score, sorteado para o cupom (B10, B25)"),
    (cupom & contato, "contatar", "push + e-mail", "desafio de 6 semanas",
     "Regular mensal entre os 10% de maior score, sorteado para o controle do cupom: só o desafio (B25)"),
    (alvo & ~ligada, "contatar", "push + e-mail", "desafio de 6 semanas",
     "Regular mensal com cobrança recusada (em carência): recebe o desafio, mas fica fora da ordem do cupom"),
    (alvo & ~cupom, "contatar", "push + e-mail", "desafio de 6 semanas",
     "Regular mensal: o contato reduziu a saída na campanha de 10/08 (I1–I6)"),
    ((b.segmento == "Regulares ao ar livre") & (b.plano == "anual"), "contatar", "push + e-mail", "desafio de 6 semanas",
     "Regular ao ar livre no anual: o desafio reduziu a saída em 6,1 p.p. na campanha de 10/08 (AP16)"),
    (b.segmento == "Parados", "não contatar", "—", "nenhuma",
     "Parados saíram mais quando contatados: +29,2 p.p. (B9)"),
    (irregular & contato, "testar", "push + e-mail", "plano de treino personalizado",
     "Teste dos Irregulares, braço de contato: o efeito na campanha de 10/08 não ficou claro (AP9)"),
    (irregular & ~contato, "testar", "— (controle)", "nenhuma",
     "Teste dos Irregulares, grupo de controle: sem contato, para medir o efeito do plano de treino (AP9)"),
    (cs, "contatar", "CS (ligação ou chat)", "pausa de 60 dias",
     f"Renovação desligada e entre os {TETO_CS} de maior score (teto do CS)"),
    (b.segmento == "Já desligou", "não contatar", "—", "nenhuma",
     f"Renovação desligada fora dos {TETO_CS} do CS: o contato não religou na campanha"),
]
b["acao"], b["canal_contato"], b["oferta"], b["motivo"] = "não contatar", "—", "nenhuma", \
    "Sem efeito claro do contato na campanha de 10/08 (Regulares em ambiente fechado no anual ou Veteranos): monitorar"
feito = pd.Series(False, index=b.index)
for m, acao, canal, oferta, motivo in regras:
    m = m & ~feito
    b.loc[m, ["acao", "canal_contato", "oferta", "motivo"]] = [acao, canal, oferta, motivo]
    feito |= m
b["corte_cupom"] = corte
b["pct_score"] = 100 * b.score.rank(pct=True)                   # posição do assinante na base inteira

cols = ["user_id", "segmento", "plano", "canal", "renovacao", "cobranca_recusada", "score", "pct_score", "acao",
        "canal_contato", "oferta", "motivo", "corte_cupom", *dict.fromkeys(PROMPT + V)]
b[cols].sort_values("score", ascending=False).to_csv(SAIDA, index=False)

# AP6: mediana de cada variável por segmento
b.groupby("segmento")[V].median().to_csv(MEDIANAS)

r = b.groupby(["segmento", "acao", "oferta"]).size().rename("assinantes")
print(f"{SAIDA.name}: {len(b)} assinantes · corte do cupom {corte:.3f} ({int(cupom.sum())} elegíveis, "
      f"{int((cupom & ~contato).sum())} sorteados para o cupom)")
print(r.to_string())
