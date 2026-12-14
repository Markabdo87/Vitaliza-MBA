"""Concilia as duas contas de ROI do Board Deck: a do slide 5 (B13, `artefatos/anexos/ROI_plano_retencao.xlsx`) e a
planilha de custo de IA (B14–B16, `estudos-analises/board_deck/roi_custo_ia.xlsx`). Escreve `conciliacao_roi.md`
ao lado deste arquivo.

As duas usam o mesmo público (4.813 Regulares mensais em 30/09/2026) e o mesmo efeito do contato (I6: −4,8, −7,0 e
−7,7 p.p. nas três faixas de risco; ponderado 6,5 p.p., IC de 2,2 a 10,7). Divergem em quatro pontos, que este script
põe lado a lado:
  1. Retidos. O efeito da campanha (`uplift_personas.csv`, `efeito_pp`) é a diferença de taxa de saída entre
     contatados e controle, em pontos absolutos. Retidos = contatados × efeito. O B13 multiplica também pelo churn do
     controle (4.813 × 15,83% × 6,5% = 49,5) e conta o efeito duas vezes; o certo é 4.813 × 6,5% = 312,8 (B14).
  2. Valor de um retido. B13: margem conservadora × 12 meses (R$ 29,72 × 12 = R$ 356,64). B14: CAC de R$ 118 (H7).
  3. Custo de IA por mensagem. B13: R$ 0,005 (1.200 + 200 tokens a R$ 2,50 e R$ 10 por milhão: preço em real, sem
     câmbio). B14: Claude Sonnet 5.5, 800 + 200 tokens, US$ 2 e US$ 10 por milhão, × 1,10 (B15) × R$ 5,70 (B14) =
     R$ 0,0226. B14 soma ainda a extração de texto e a hospedagem do app (B16), custos fixos por mês.
  4. Cupom. B13 cobra o cupom dos 479 de maior score com aceite de 100% e não soma retenção extra. B14 testa cupom para
     todos. Nenhuma das duas tem o plano do deck com aceite de 16% (H5); o ganho do cupom sobre o desafio não foi
     medido (B12), então aqui ele entra com zero.

Horizonte: um ciclo de 60 dias (o alvo do modelo). Custos fixos de IA (extração + hospedagem) contam dois meses.

Rodar da raiz: .venv/bin/python estudos-analises/board_deck/concilia_roi.py  (lê `dados/3.ouro/vitrine_app.csv`)
"""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = Path(__file__).with_name("conciliacao_roi.md")

# público do plano, do ouro (vitrine_app_ouro.py, AP4–AP5)
b = pd.read_csv(RAIZ / "dados" / "3.ouro" / "vitrine_app.csv")
regulares = b.segmento.isin(["Regulares ao ar livre", "Regulares em ambiente fechado"]) & (b.plano == "mensal")
N = int((regulares & (b.acao == "contatar")).sum())
N_CUPOM = int((b.oferta == "desafio + cupom 30% por 3 meses").sum())
assert (N, N_CUPOM) == (4813, 479), (N, N_CUPOM)

# efeito do contato (I6), em p.p. absolutos; controle ponderado 15,83%
EFEITO = {"pessimista": 2.2, "central": 6.5, "otimista": 10.7}
CHURN_CONTROLE = 0.1583

# premissas do enunciado (seção 03) e das decisões
EMAIL, CUPOM, ACEITE = 0.01, 35.91, 0.16                     # §03; H5
VALOR = {"CAC (H7, B14)": 118.0, "margem × 12 meses (B13)": 29.72 * 12}
IA_MSG = {"B13": 0.005, "B14": (800 * 2 + 200 * 10) / 1e6 * 1.10 * 5.70}
IA_FIXO_MES = 261.87 - 108.62                                # B14, opção A: total do mês − só a redação (R$)

br = lambda x, d=0: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
linhas = []


def conta(nome, retidos, valor, ia_msg, fixo, aceite):
    custo = N * EMAIL + N * ia_msg + fixo + N_CUPOM * aceite * CUPOM
    receita = retidos * valor
    linhas.append([nome, br(retidos, 1), br(receita), br(custo), br(receita - custo), br((receita - custo) / custo, 1)])


# 1. as duas planilhas como estão (cenário central)
conta("B13 como está (com cupom, aceite 100%)", N * CHURN_CONTROLE * EFEITO["central"] / 100,
      VALOR["margem × 12 meses (B13)"], IA_MSG["B13"], 0, 1.0)
conta("B14 como está (cenário 1, desafio a todos)", N * EFEITO["central"] / 100, VALOR["CAC (H7, B14)"],
      IA_MSG["B14"], IA_FIXO_MES, 0)
# 2. B13 só com a fórmula dos retidos corrigida
conta("B13 com retidos = contatados × efeito", N * EFEITO["central"] / 100, VALOR["margem × 12 meses (B13)"],
      IA_MSG["B13"], 0, 1.0)
# 3. proposta: plano do deck, custo de IA da B14 (dois meses de fixo), cupom com aceite de 16%
propostas = []
for cen, ef in EFEITO.items():
    for vnome, v in VALOR.items():
        retidos = N * ef / 100
        custo = N * EMAIL + N * IA_MSG["B14"] + 2 * IA_FIXO_MES + N_CUPOM * ACEITE * CUPOM
        receita = retidos * v
        propostas.append([cen, vnome, br(retidos, 1), br(receita), br(custo), br(receita - custo),
                          br((receita - custo) / custo, 1)])

texto = f"""# Conciliação do ROI: slide 5 (B13) × planilha de custo de IA (B14–B16)

Gerado por `estudos-analises/board_deck/concilia_roi.py` a partir de `dados/3.ouro/vitrine_app.csv`
({br(N)} Regulares mensais contatados, {N_CUPOM} com cupom) e das premissas registradas no `decisoes.md`.
Um ciclo de 60 dias, cenário central do efeito (6,5 p.p.) salvo indicação.

## Onde as duas contas divergem

| Ponto | B13 (slide 5) | B14–B16 (planilha de IA) | Proposta |
|---|---|---|---|
| Retidos | contatados × churn × efeito = **{br(N * CHURN_CONTROLE * 0.065, 1)}** | contatados × efeito = **{br(N * 0.065, 1)}** | **B14**: o efeito já é diferença de taxa de saída (p.p.); o B13 conta o churn duas vezes |
| Valor de um retido | margem × 12 = R$ {br(VALOR['margem × 12 meses (B13)'], 2)} | CAC = R$ 118 (H7) | CAC como base (decisão H7, piso); margem × 12 como sensibilidade |
| Custo de IA por mensagem | R$ 0,005 (preço em real, sem câmbio) | R$ {br(IA_MSG['B14'], 4)} (Sonnet 5.5, × 1,10, câmbio 5,70) | **B14**, conferido com o app na chamada real |
| Custo fixo de IA | não tem | R$ {br(IA_FIXO_MES, 2)}/mês (extração + hospedagem) | B14, dois meses por ciclo de 60 dias |
| Cupom | 479 pessoas, aceite 100%, sem retenção extra | cupom a todos, aceite 16% ou 100% | plano do deck: 479 pessoas, aceite 16% (H5), retenção extra zero até o teste (B12) |

## As duas contas e a correção

| Conta | Retidos | Valor preservado (R$) | Custo (R$) | Líquido (R$) | ROI (x) |
|---|---|---|---|---|---|
""" + "\n".join("| " + " | ".join(l) + " |" for l in linhas) + f"""

## Número proposto para o slide 5 (plano do deck, por ciclo de 60 dias)

Desafio por push + e-mail aos {br(N)} Regulares mensais, cupom aos {N_CUPOM} de maior score com aceite de 16%, mensagem
escrita pelo Claude Sonnet 5.5, extração e hospedagem por dois meses.

| Efeito | Valor de um retido | Retidos | Valor preservado (R$) | Custo (R$) | Líquido (R$) | ROI (x) |
|---|---|---|---|---|---|---|
""" + "\n".join("| " + " | ".join(l) + " |" for l in propostas) + """

Leitura: com a fórmula dos retidos corrigida, o plano se paga com folga em qualquer cenário e com qualquer das duas
regras de valor. O custo de IA é pequeno frente ao cupom: o que pesa no custo é o aceite do cupom, e o que pesa no
retorno é o valor atribuído a um retido. A troca de R$ 0,005 por R$ 0,023 por mensagem soma cerca de R$ 85 por ciclo.
"""
SAIDA.write_text(texto)
print(texto)
