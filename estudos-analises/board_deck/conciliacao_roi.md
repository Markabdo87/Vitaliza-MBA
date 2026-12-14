# Conciliação do ROI: slide 5 (B13) × planilha de custo de IA (B14–B16)

Gerado por `estudos-analises/board_deck/concilia_roi.py` a partir de `dados/3.ouro/vitrine_app.csv`
(4.813 Regulares mensais contatados, 479 com cupom) e das premissas registradas no `decisoes.md`.
Um ciclo de 60 dias, cenário central do efeito (6,5 p.p.) salvo indicação.

## Onde as duas contas divergem

| Ponto | B13 (slide 5) | B14–B16 (planilha de IA) | Proposta |
|---|---|---|---|
| Retidos | contatados × churn × efeito = **49,5** | contatados × efeito = **312,8** | **B14**: o efeito já é diferença de taxa de saída (p.p.); o B13 conta o churn duas vezes |
| Valor de um retido | margem × 12 = R$ 356,64 | CAC = R$ 118 (H7) | CAC como base (decisão H7, piso); margem × 12 como sensibilidade |
| Custo de IA por mensagem | R$ 0,005 (preço em real, sem câmbio) | R$ 0,0226 (Sonnet 5.5, × 1,10, câmbio 5,70) | **B14**, conferido com o app na chamada real |
| Custo fixo de IA | não tem | R$ 153,25/mês (extração + hospedagem) | B14, dois meses por ciclo de 60 dias |
| Cupom | 479 pessoas, aceite 100%, sem retenção extra | cupom a todos, aceite 16% ou 100% | plano do deck: 479 pessoas, aceite 16% (H5), retenção extra zero até o teste (B12) |

## As duas contas e a correção

| Conta | Retidos | Valor preservado (R$) | Custo (R$) | Líquido (R$) | ROI (x) |
|---|---|---|---|---|---|
| B13 como está (com cupom, aceite 100%) | 49,5 | 17.662 | 17.273 | 389 | 0,0 |
| B14 como está (cenário 1, desafio a todos) | 312,8 | 36.916 | 310 | 36.606 | 118,1 |
| B13 com retidos = contatados × efeito | 312,8 | 111.573 | 17.273 | 94.300 | 5,5 |

## Número proposto para o slide 5 (plano do deck, por ciclo de 60 dias)

Desafio por push + e-mail aos 4.813 Regulares mensais, cupom aos 479 de maior score com aceite de 16%, mensagem
escrita pelo Claude Sonnet 5.5, extração e hospedagem por dois meses.

| Efeito | Valor de um retido | Retidos | Valor preservado (R$) | Custo (R$) | Líquido (R$) | ROI (x) |
|---|---|---|---|---|---|---|
| pessimista | CAC (H7, B14) | 105,9 | 12.495 | 3.215 | 9.279 | 2,9 |
| pessimista | margem × 12 meses (B13) | 105,9 | 37.763 | 3.215 | 34.548 | 10,7 |
| central | CAC (H7, B14) | 312,8 | 36.916 | 3.215 | 33.700 | 10,5 |
| central | margem × 12 meses (B13) | 312,8 | 111.573 | 3.215 | 108.358 | 33,7 |
| otimista | CAC (H7, B14) | 515,0 | 60.769 | 3.215 | 57.554 | 17,9 |
| otimista | margem × 12 meses (B13) | 515,0 | 183.666 | 3.215 | 180.451 | 56,1 |

Leitura: com a fórmula dos retidos corrigida, o plano se paga com folga em qualquer cenário e com qualquer das duas
regras de valor. O custo de IA é pequeno frente ao cupom: o que pesa no custo é o aceite do cupom, e o que pesa no
retorno é o valor atribuído a um retido. A troca de R$ 0,005 por R$ 0,023 por mensagem soma cerca de R$ 85 por ciclo.
