"""RASCUNHO DESCONTINUADO (15/12/2026). O app da entrega da semana 10 é `app/app.py` (Marimo, com `app/vitaliza.py` e
`notebooks/vitrine_app_ouro.py`, AP1–AP10) e a versão de navegador em `app/web/`. Este arquivo fica no repositório
como referência do PR #4 (decisões AW1–AW8, riscadas no decisoes.md): o corte do cupom (AW4, 482 pessoas), o câmbio
e os tokens (AW8) divergem do Board Deck. Não use os números daqui.

Regra de contato do plano de retenção (AW3, a partir de B9–B12 do Board Deck). Não lê dado.

Usada por `app_clientes.py`, que grava a decisão de cada assinante, e pelo app (`app/motor.py`), que refaz a
decisão quando o usuário mexe nas variáveis. Uma regra só, nos dois lugares.
"""
import hashlib

TETO_CS = 300                       # atendimentos de CS por mês (enunciado, seção 03)
CUSTO = {"email": 0.01, "cs": 18.00, "cupom_mensal": 35.91}     # R$ por contato ou oferta (enunciado, seção 03)
REGULARES = ["Regulares ao ar livre", "Regulares em ambiente fechado"]
ORDEM = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos",
         "Já desligou"]


def braco_teste(user_id):
    """AW5: sorteio fixo do teste dos Irregulares (md5 do user_id; par = contato)."""
    return "contato" if int(hashlib.md5(user_id.encode()).hexdigest(), 16) % 2 == 0 else "controle"


def decide(segmento, plano, score, corte, braco="", fila_cs=0):
    """(ação, canal, oferta, custo em R$ por mês, gera mensagem da IA: 1/0)."""
    if segmento == "Parados":
        return "não contatar", "", "", 0.0, 0
    if segmento in REGULARES and plano == "mensal":
        if score >= corte:
            return ("desafio + cupom", "push + e-mail", "desafio de 6 semanas + 30% de desconto por 3 meses",
                    CUSTO["email"] + CUSTO["cupom_mensal"], 1)
        return "desafio", "push + e-mail", "desafio de 6 semanas", CUSTO["email"], 1
    if segmento in REGULARES or segmento == "Veteranos":
        return "monitorar", "", "", 0.0, 0
    if segmento == "Irregulares":
        if braco == "contato":
            return "teste: plano personalizado", "push + e-mail", "plano de treino personalizado", CUSTO["email"], 1
        return "teste: controle", "", "", 0.0, 0
    if 0 < fila_cs <= TETO_CS:                                       # Já desligou
        return "CS: pausa", "CS", "pausa da assinatura por até 60 dias", CUSTO["cs"], 0
    return "fila do CS", "", "", 0.0, 0


POR_QUE = {
    "não contatar": "Parados saíram 29,2 p.p. mais quando contatados na campanha de 10/08 (B9): o contato acorda "
                    "quem esqueceu que paga.",
    "desafio": "Regulares mensais: a campanha reduziu a saída em 7,3 p.p. (ar livre) e 5,7 p.p. (fechado) por "
               "push + e-mail (B10). Desafio para todos, porque custa R$ 0,01.",
    "desafio + cupom": "Regulares mensais nos 10% de maior risco (B10): o cupom custa R$ 35,91 e só vai a quem o "
                       "modelo aponta, para cada falso positivo sair caro só onde o risco é alto.",
    "monitorar": "Sem efeito claro da campanha neste grupo (I3): contato seria custo sem retorno medido.",
    "teste: plano personalizado": "Irregulares: o efeito do contato ainda não foi medido. Metade recebe, metade é "
                                  "controle, e a diferença na semana 6 diz se vale escalar.",
    "teste: controle": "Irregulares: sorteado para o controle do teste. Não recebe nada, e é contra ele que o "
                       "efeito do contato será medido.",
    "CS: pausa": "Já desligou a renovação: a oferta de pausa chega por CS, que tem teto de 300 atendimentos por "
                 "mês, ocupado pelos de maior score.",
    "fila do CS": "Já desligou a renovação, mas o teto de 300 atendimentos de CS do mês já foi ocupado por "
                  "quem tem score maior.",
}
