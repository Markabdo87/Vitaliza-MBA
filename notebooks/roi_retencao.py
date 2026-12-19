"""Ouro -> artefatos/entrega/negocios/ROI_plano_retencao.xlsx: a conta única do ROI do plano de retenção (slide 5 do Board Deck).

Junta a planilha do deck (B13) e a de custo de IA (B14–B16) numa conta só, com as fórmulas abertas no Excel. Os
números de comportamento saem do ouro; os de negócio, do enunciado (seção 03). Não cria tabela de ouro.

Regras (B17–B20 no decisoes.md):
  1. Quem e quanto (B17): os Regulares mensais de 30/09/2026 (vitrine_app.csv, AP4), divididos nas três faixas de
     risco do modelo com os cortes de 31/07 (uplift_faixas.csv, I6). Saídas evitadas = pessoas da faixa × efeito medido
     da faixa (p.p. contra o controle da campanha de 10/08). O efeito já é a diferença contra o controle: quem ficaria
     de qualquer jeito não entra. Não se multiplica pelo churn de novo.
  2. Cenários (B21, revê B17): realista = efeito medido; pessimista e otimista = intervalo de 95% do total de saídas
     evitadas. As três faixas são amostras independentes: o erro padrão do total é a raiz da soma de (pessoas × erro
     padrão da faixa)². Somar o limite de cada faixa supõe que as três errariam juntas no mesmo sentido. O cupom não
     soma efeito: o que ele acrescenta ao desafio não foi medido (teste da B12).
  3. Valor de quem fica (B18): margem mensal conservadora (R$ 29,72, B13) × meses pagos esperados em 12 meses, com o
     churn mensal tirado da saída do controle dos Regulares mensais (15,8% em 60 dias). Doze meses cheios (B13) e o CAC
     (H7) ficam como sensibilidade.
  4. Custo do ciclo (B19, B25): envios do enunciado, cupom para os sorteados entre os 479 de maior score (B25: 243;
     aceite de 100%, conservador), teste dos
     Irregulares, CS dos 300 que já desligaram, piloto de WhatsApp (B11) e IA: uma mensagem por contato (Regulares,
     Irregulares e CS) com os tokens medidos no app (AP8), o fator 1,10 (B15) e o câmbio de R$ 5,70 (B14), mais dois
     meses de hospedagem do app (B16). Os Regulares ao ar livre anuais recebem o desafio (AP16): entram no plano
     mínimo como custo, sem benefício na conta, porque o anual só deixa de pagar na renovação. Só os Regulares
     mensais têm benefício na conta; os outros blocos entram só como custo.
  5. IA (B20): Claude Sonnet 5.5 (AP7) na conta; Gemini 3.8 Flash e GPT-5.4 mini como comparação na mesma aba.

Uso: .venv/bin/python notebooks/roi_retencao.py  (a partir da raiz, depois de uplift_personas_ouro.py e vitrine_app_ouro.py)
"""
import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import vitaliza as vz  # noqa: E402  (tamanho real do briefing e do prompt do app)

from _ouro import OURO, RAIZ  # noqa: E402

SAIDA = RAIZ / "artefatos" / "entrega" / "negocios" / "ROI_plano_retencao.xlsx"
REGULARES = ["Regulares ao ar livre", "Regulares em ambiente fechado"]

for arq in ("vitrine_app.csv", "uplift_faixas.csv"):
    if not (OURO / arq).exists():
        sys.exit(f"falta dados/3.ouro/{arq}: rode uplift_personas_ouro.py e vitrine_app_ouro.py antes")

# --- 1. números do ouro --------------------------------------------------------------------------
b = pd.read_csv(OURO / "vitrine_app.csv")
fx = pd.read_csv(OURO / "uplift_faixas.csv").set_index("faixa")
reg = b[b.segmento.isin(REGULARES) & (b.plano == "mensal")]
cortes = [fx.score_de["médio"], fx.score_de["alto"]]
reg_faixa = pd.cut(reg.score, [-1, *cortes, 2], labels=fx.index, right=False).value_counts().reindex(fx.index)
n = {
    "regulares": len(reg),
    "cupom": int((b.oferta == "desafio + cupom 30% por 3 meses").sum()),          # sorteados para o cupom (B25)
    "elegiveis": int(b.motivo.str.contains("B25").sum()),                          # os 10% de maior score (B10)
    "irregulares": int(((b.acao == "testar") & (b.oferta != "nenhuma")).sum()),   # só o braço de contato (AP9)
    "cs": int((b.oferta == "pausa de 60 dias").sum()),
    "anual_ar": int(((b.segmento == "Regulares ao ar livre") & (b.plano == "anual") & (b.acao == "contatar")).sum()),  # AP16
}
assert reg_faixa.sum() == n["regulares"] and n["elegiveis"] == 479 and 0 < n["cupom"] < 479, (reg_faixa, n)

# tokens por mensagem: briefing + esquema + contexto medidos no app, em caracteres / 3,5
exemplos = [vz.prompt(vz.contexto(vz.carrega(), u)) for u in list(vz.EXEMPLOS)[:2]]
chars_entrada = len(vz.SISTEMA) + len(json.dumps(vz.ESQUEMA, ensure_ascii=False)) + max(map(len, exemplos))

# --- 2. planilha ---------------------------------------------------------------------------------
FONTE = "Arial"
AZUL, PRETO, VERDE = Font(name=FONTE, color="0000FF"), Font(name=FONTE), Font(name=FONTE, color="008000")
NEG, TIT, ITAL = Font(name=FONTE, bold=True), Font(name=FONTE, bold=True, size=14), Font(name=FONTE, italic=True, size=9)
CAB, FCAB = Font(name=FONTE, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="2E2A40")
AMARELO = PatternFill("solid", fgColor="FFFF00")
FINA = Side(style="thin", color="BFBFBF")
BORDA = Border(top=FINA, bottom=FINA, left=FINA, right=FINA)
BRL, BRL2, BRL4 = 'R$ #,##0;(R$ #,##0);-', 'R$ #,##0.00;(R$ #,##0.00);-', 'R$ #,##0.0000;(R$ #,##0.0000);-'
USD2, USD4 = 'US$ #,##0.00;(US$ #,##0.00);-', 'US$ #,##0.0000;(US$ #,##0.0000);-'
INT, DEC1, DEC2 = '#,##0;(#,##0);-', '#,##0.0;(#,##0.0);-', '#,##0.00;(#,##0.00);-'
PCT, PCT3 = '0.0%;(0.0%);-', '0.000;(0.000);-'
MULT = '0.0"x";(0.0"x");-'

wb = Workbook()


def cab(ws, linha, textos):
    for i, t in enumerate(textos):
        c = ws.cell(row=linha, column=1 + i, value=t)
        c.font, c.fill, c.border = CAB, FCAB, BORDA
        c.alignment = Alignment(wrap_text=True, vertical="center")


def put(ws, ref, valor, fmt=None, font=PRETO, fill=None):
    c = ws[ref]
    c.value, c.font, c.border = valor, font, BORDA
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill


def texto(ws, ref, t, font=PRETO):
    ws[ref] = t
    ws[ref].font = font
    ws[ref].alignment = Alignment(wrap_text=True, vertical="top")


def larguras(ws, ls):
    for i, w in enumerate(ls, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


# --- Leia-me
lm = wb.active
lm.title = "Leia-me"
linhas = [
    ("Planilha do ROI · Plano de retenção Vitaliza · Grupo 07", TIT),
    ("", PRETO),
    ("Para que serve", NEG),
    ("A conta do slide 5 do Board Deck, com as fórmulas abertas. Gerada por notebooks/roi_retencao.py a partir do ouro "
     "(decisões B17–B20 no decisoes.md). Troque uma célula azul na aba Premissas e tudo recalcula.", PRETO),
    ("", PRETO),
    ("Como está organizada", NEG),
    ("Premissas: números do enunciado (seção 03), do ouro e do grupo, cada um com a fonte. Azul = digitado; amarelo = "
     "premissa a confirmar; preto = fórmula; verde = vem de outra aba.", PRETO),
    ("Efeito por faixa: quem são os Regulares mensais de 30/09 em cada faixa de risco do modelo e quanto o contato "
     "mudou a saída de cada faixa na campanha de 10/08.", PRETO),
    ("Valor de quem fica: margem e meses pagos esperados em 12 meses (o LTV do horizonte).", PRETO),
    ("Custo de IA: tokens por mensagem, preço de três provedores e hospedagem do app.", PRETO),
    ("Custo do ciclo: quem recebe o quê no ciclo de 60 dias e quanto custa, contra o teto de R$ 40 mil do CRM.", PRETO),
    ("ROI: três cenários (só o efeito muda), KPIs e a sensibilidade ao valor de quem fica e ao provedor de IA.", PRETO),
    ("Teste do cupom: o sorteio do cupom entre os 10% de maior score (B25, anexo C). Limites: o que a conta assume.", PRETO),
    ("", PRETO),
    ("As três convenções", NEG),
    ("1. Todo número de negócio vem do enunciado, seção 03; todo número de comportamento vem do ouro.", PRETO),
    ("2. O efeito do contato é a diferença contra o controle sorteado da mesma faixa: quem ficaria de qualquer jeito não "
     "entra na receita preservada. Nada de conversão de 100%.", PRETO),
    ("3. Custo conservador: o cupom conta para todos os sorteados (aceite de 100%), e Irregulares, CS e WhatsApp entram como custo sem "
     "benefício, porque o efeito deles não foi medido. Tokens de saída pelo maior valor medido no app (B22).", PRETO),
]
for i, (t, f) in enumerate(linhas, start=1):
    texto(lm, f"A{i}", t, f)
larguras(lm, [130])

# --- Premissas
p = wb.create_sheet("Premissas")
texto(p, "A1", "Premissas do ROI", TIT)
texto(p, "A2", "Mexa só nas células azuis. Tudo nas outras abas é fórmula.", ITAL)
cab(p, 4, ["Premissa", "Valor", "Unidade", "Fonte"])
prem = [
    # linha, rótulo, valor, formato, unidade, fonte, amarelo
    (5, "Receita líquida do mensal na loja (taxa de 15%)", 33.92, BRL2, "R$/mês", "enunciado §03", False),
    (6, "Receita líquida do mensal no cartão", 38.50, BRL2, "R$/mês", "enunciado §03", False),
    (7, "Participação da loja nas vendas", 0.70, PCT, "%", "enunciado §03", False),
    (8, "Custo de servir", 4.20, BRL2, "R$/mês", "enunciado §03", False),
    (9, "Margem mensal usada no ROI (conservadora, loja)", "=B5-B8", BRL2, "R$/mês", "B13: receita da loja − custo de servir", False),
    (10, "Margem mensal pelo mix 70/30 (sensibilidade)", "=B7*B5+(1-B7)*B6-B8", BRL2, "R$/mês", "não usada no ROI", False),
    (11, "CAC (custo de repor um assinante)", 118, BRL, "R$", "enunciado §03; H7 (piso do valor de quem fica)", False),
    (12, "Horizonte do ROI", 12, INT, "meses", "B13", False),
    (13, "Teto do CRM", 40000, BRL, "R$/mês", "enunciado §03 (inclui descontos e IA)", False),
    (14, "Custo por e-mail", 0.01, BRL2, "R$/envio", "enunciado §03 (push sem custo)", False),
    (15, "Custo por WhatsApp", 0.40, BRL2, "R$/mensagem", "enunciado §03", False),
    (16, "Custo por atendimento de CS", 18, BRL2, "R$/atendimento", "enunciado §03", False),
    (17, "Oferta do mensal (30% por 3 meses)", 35.91, BRL2, "R$/pessoa", "enunciado §03; conta para todos que recebem (B19)", False),
    (18, "Câmbio", 5.70, BRL2, "R$ por US$", "B14 (PTAX de 04/12/2026 = R$ 5,6934)", True),
    (19, "Fator de reprocessamento de IA", 1.10, '0.00"x"', "× tokens", "B15 (testes, regeração, erro de formato)", False),
    (20, "Hospedagem do app", 25, USD2, "US$/mês", "B16 (servidor pequeno + armazenamento)", False),
    (21, "Meses de hospedagem por ciclo", 2, INT, "meses", "ciclo de 60 dias", False),
    (22, "Provedor de IA na conta (1 = A, 2 = B, 3 = C)", 1, INT, "opção", "AP7: Claude Sonnet 5.5", True),
]
for lin, rot, val, fmt, uni, fonte, am in prem:
    put(p, f"A{lin}", rot)
    put(p, f"B{lin}", val, fmt, PRETO if isinstance(val, str) else AZUL, AMARELO if am else None)
    put(p, f"C{lin}", uni)
    put(p, f"D{lin}", fonte)
texto(p, "A24", "Público do ciclo (dados/3.ouro/vitrine_app.csv, 30/09/2026, regra AP4)", NEG)
cab(p, 25, ["Bloco", "Pessoas", "Unidade", "Fonte"])
pub = [
    (26, "Regulares mensais (desafio por push + e-mail)", n["regulares"], "B10; benefício medido"),
    (27, "… dos quais recebem o cupom (sorteio)", n["cupom"], "B25: md5 do user_id ímpar, entre os elegíveis da linha 31"),
    (28, "Irregulares em teste (plano de treino, push + e-mail)", n["irregulares"], "AP4 e AP9 (braço de contato; a outra metade é o controle); efeito ainda sem sinal claro"),
    (29, "Já desligou: CS com pausa de 60 dias", n["cs"], "AP4; teto do CS, enunciado §03"),
    (30, "WhatsApp em piloto com controle (teto)", 1500, "B11; canal sem efeito medido"),
    (31, "Elegíveis ao cupom (10% de maior score)", n["elegiveis"], "B10 e AP5: score ≥ 0,188; a outra parte é o controle do cupom"),
    (32, "Regulares ao ar livre anuais (desafio por push + e-mail)", n["anual_ar"], "AP16: −6,1 p.p. firme na campanha; benefício fora da conta"),
]
for lin, rot, val, fonte in pub:
    put(p, f"A{lin}", rot)
    put(p, f"B{lin}", val, INT, AZUL)
    put(p, f"C{lin}", "pessoas")
    put(p, f"D{lin}", fonte)
larguras(p, [52, 14, 14, 60])

# --- Efeito por faixa
e = wb.create_sheet("Efeito por faixa")
texto(e, "A1", "Quanto o contato mudou a saída, por faixa de risco do modelo", TIT)
texto(e, "A2", "Campanha de 10/08/2026 (push + e-mail), Regulares mensais, contatados contra o controle sorteado, "
               "saída de 10/08 a 30/09 (I6, dados/3.ouro/uplift_faixas.csv). Faixas: terços do score de 31/07; "
               "as pessoas são os Regulares mensais de 30/09 classificados pelos mesmos cortes.", ITAL)
e.row_dimensions[2].height = 42
cab(e, 4, ["Faixa de risco", "Score de", "Score até", "Pessoas em 30/09", "Saída no controle", "Efeito medido",
           "Limite pessimista (IC 95%)", "Limite otimista (IC 95%)", "Controle / contatados na campanha",
           "Erro padrão do efeito"])
for k, f_ in enumerate(fx.index):
    r = 5 + k
    put(e, f"A{r}", f_)
    put(e, f"B{r}", round(float(fx.score_de[f_]), 4) if k else 0, PCT3, AZUL)
    put(e, f"C{r}", round(float(fx.score_ate[f_]), 4) if k < 2 else 1, PCT3, AZUL)
    put(e, f"D{r}", int(reg_faixa[f_]), INT, AZUL)
    put(e, f"E{r}", round(fx.taxa_controle[f_] / 100, 4), PCT, AZUL)
    put(e, f"F{r}", round(fx.efeito_pp[f_] / 100, 4), PCT, AZUL)
    put(e, f"G{r}", round(fx.ic_sup[f_] / 100, 4), PCT, AZUL)
    put(e, f"H{r}", round(fx.ic_inf[f_] / 100, 4), PCT, AZUL)
    put(e, f"I{r}", f"{int(fx.n_controle[f_])} / {int(fx.n_contatados[f_])}")
    put(e, f"J{r}", f"=(G{r}-H{r})/3.92", PCT)
put(e, "A8", "Total ou média ponderada", font=NEG)
put(e, "D8", "=SUM(D5:D7)", INT, NEG)
for col in "EF":
    put(e, f"{col}8", f"=SUMPRODUCT($D$5:$D$7,{col}5:{col}7)/$D$8", PCT, NEG)
# intervalo do efeito médio: faixas independentes (B21)
put(e, "J8", "=SQRT(SUMPRODUCT($D$5:$D$7^2,J5:J7^2))/$D$8", PCT, NEG)
put(e, "G8", "=F8+1.96*J8", PCT, NEG)
put(e, "H8", "=F8-1.96*J8", PCT, NEG)
texto(e, "A10", "Negativo = menos saídas. As três faixas excluem o zero; a diferença entre elas não é conclusiva (I6). "
                "A campanha mediu 51 dias (10/08–30/09); a conta aplica o efeito ao ciclo de 60 dias.", ITAL)
texto(e, "A11", "Linha 8, colunas G e H: intervalo de 95% do efeito médio (B21). As faixas são amostras independentes, então "
                "os erros se compensam em parte; somar o pior caso de cada faixa alargaria o intervalo.", ITAL)
e.row_dimensions[11].height = 30
larguras(e, [26, 10, 10, 14, 14, 14, 16, 16, 20, 14])

# --- Valor de quem fica
v = wb.create_sheet("Valor de quem fica")
texto(v, "A1", "Quanto vale um assinante que fica (LTV do horizonte)", TIT)
texto(v, "A2", "Quem fica por causa do contato continua sujeito ao churn normal depois. O valor é a margem dos meses "
               "que ele deve pagar dentro do horizonte, não do horizonte inteiro (B18).", ITAL)
v.row_dimensions[2].height = 30
cab(v, 4, ["Item", "Valor", "Como se calcula"])
val = [
    (5, "Saída em 60 dias sem contato (Regulares mensais)", "='Efeito por faixa'!E8", PCT, "controle da campanha, ponderado pelas faixas de 30/09"),
    (6, "Churn mensal equivalente", "=1-(1-B5)^(1/2)", PCT, "60 dias = 2 meses"),
    (7, "Meses pagos esperados no horizonte", "=(1-(1-B6)^Premissas!B12)/B6", DEC2, "soma de (1 − churn)^t, t = 0 … horizonte − 1"),
    (8, "Margem mensal", "=Premissas!B9", BRL2, "Premissas (B13)"),
    (9, "Valor de quem fica · realista (usado no ROI)", "=B7*B8", BRL2, "B18: margem × meses esperados"),
    (10, "Valor de quem fica · 12 meses cheios", "=Premissas!B12*B8", BRL2, "B13 original (sensibilidade, teto)"),
    (11, "Valor de quem fica · CAC", "=Premissas!B11", BRL2, "H7 (sensibilidade, piso)"),
]
for lin, rot, f, fmt, como in val:
    put(v, f"A{lin}", rot)
    put(v, f"B{lin}", f, fmt, VERDE if "!" in f else PRETO, AMARELO if lin == 9 else None)
    put(v, f"C{lin}", como)
larguras(v, [50, 16, 62])

# --- Custo de IA
c = wb.create_sheet("Custo de IA")
texto(c, "A1", "Custo de IA por mensagem e da hospedagem", TIT)
texto(c, "A2", "Uma mensagem por contato (Regulares, Irregulares, CS). Entrada medida no app (briefing + esquema + "
               "contexto do assinante, em caracteres ÷ 3,5); saída = o JSON (push, e-mail, roteiro) mais o raciocínio "
               "do modelo, pelo maior valor medido no app (B22).", ITAL)
c.row_dimensions[2].height = 42
cab(c, 4, ["Item", "Valor", "Unidade", "Fonte"])
ia = [
    (5, "Caracteres de entrada por mensagem", chars_entrada, INT, "caracteres", "app/vitaliza.py: SISTEMA + ESQUEMA + maior prompt dos exemplos", AZUL),
    (6, "Caracteres por token (português)", 3.5, DEC1, "caracteres", "estimativa; trocar pela contagem do provedor", AZUL),
    (7, "Tokens de entrada por mensagem", "=ROUNDUP(B5/B6,-1)+100", INT, "tokens", "+100 de instrução do formato de saída", PRETO),
    (8, "Tokens de saída por mensagem", 2232, INT, "tokens", "B22: maior valor medido no app (AP12, 1.852–2.232 com o raciocínio); trocar pela medida do modelo de produção", AZUL),
]
for lin, rot, val_, fmt, uni, fonte, font in ia:
    put(c, f"A{lin}", rot)
    put(c, f"B{lin}", val_, fmt, font, AMARELO if lin == 8 else None)
    put(c, f"C{lin}", uni)
    put(c, f"D{lin}", fonte)
cab(c, 10, ["Opção", "Entrada (US$/mi)", "Saída (US$/mi)", "Fonte do preço", "US$ por mensagem", "R$ por mensagem"])
prov = [
    (11, "A · Claude Sonnet 5.5 (Anthropic)", 2.00, 10.00, "tabela da Anthropic (cache de 03/11/2026)"),
    (12, "B · Gemini 3.8 Flash (Google)", 0.75, 3.75, "agregadores (dez/2026): conferir na tabela oficial; pode dobrar em 01/01/2027"),
    (13, "C · GPT-5.4 mini (OpenAI)", 0.75, 4.50, "agregadores (02/12/2026): conferir na tabela oficial"),
]
for lin, rot, pin, pout, fonte in prov:
    put(c, f"A{lin}", rot)
    put(c, f"B{lin}", pin, USD2, AZUL, AMARELO)
    put(c, f"C{lin}", pout, USD2, AZUL, AMARELO)
    put(c, f"D{lin}", fonte)
    put(c, f"E{lin}", f"=($B$7*B{lin}+$B$8*C{lin})/1000000*Premissas!$B$19", USD4)
    put(c, f"F{lin}", f"=E{lin}*Premissas!$B$18", BRL4)
put(c, "A15", "R$ por mensagem do provedor escolhido", font=NEG)
put(c, "B15", "=INDEX(F11:F13,Premissas!B22)", BRL4, NEG, AMARELO)
put(c, "A16", "Hospedagem do app por ciclo (R$)", font=NEG)
put(c, "B16", "=Premissas!B20*Premissas!B21*Premissas!B18", BRL2, NEG)
texto(c, "A18", "As variáveis de texto do modelo (objetivo do cadastro) saem de regra, não de IA (J): a conta não "
                "inclui extração de texto. A extração dos chamados e da pesquisa de saída, se entrar, soma algumas "
                "dezenas de reais por mês.", ITAL)
larguras(c, [44, 16, 16, 62, 16, 16])

# --- Custo do ciclo
k = wb.create_sheet("Custo do ciclo")
texto(k, "A1", "Quem recebe o quê no ciclo de 60 dias e quanto custa", TIT)
cab(k, 3, ["Bloco", "Pessoas", "Custo unitário", "Custo no ciclo", "Benefício na conta?"])
blocos = [
    (4, "Desafio para os Regulares mensais (push + e-mail)", "=Premissas!B26", "=Premissas!B14", "sim (efeito medido)"),
    (5, "Cupom sorteado entre os 10% de maior risco", "=Premissas!B27", "=Premissas!B17", "não: efeito a medir (B25)"),
    (6, "Mensagens de IA dos Regulares", "=Premissas!B26", "='Custo de IA'!B15", "parte do desafio"),
    (7, "Irregulares em teste (e-mail + IA)", "=Premissas!B28", "=Premissas!B14+'Custo de IA'!B15", "não: teste com sorteio"),
    (8, "CS para quem já desligou (atendimento + roteiro de IA)", "=Premissas!B29", "=Premissas!B16+'Custo de IA'!B15", "não: sem efeito medido"),
    (9, "WhatsApp em piloto", "=Premissas!B30", "=Premissas!B15", "não: sem efeito medido (B11)"),
    (10, "Hospedagem do app", 1, "='Custo de IA'!B16", "infraestrutura"),
    (11, "Desafio para os Regulares ao ar livre anuais (e-mail + IA)", "=Premissas!B32", "=Premissas!B14+'Custo de IA'!B15",
     "não: o anual paga na renovação (AP16)"),
]
for lin, rot, pes, unit, ben in blocos:
    put(k, f"A{lin}", rot)
    put(k, f"B{lin}", pes, INT, VERDE if isinstance(pes, str) else PRETO)
    put(k, f"C{lin}", unit, BRL4 if lin in (6, 7, 8, 11) else BRL2, VERDE)
    put(k, f"D{lin}", f"=B{lin}*C{lin}", BRL2)
    put(k, f"E{lin}", ben)
tot = [
    (12, "Plano mínimo: desafio (mensais e anuais ao ar livre) + IA + hospedagem", "=D4+D6+D10+D11"),
    (13, "Plano recomendado: mínimo + teste do cupom (B25)", "=D12+D5"),
    (14, "Plano completo do ciclo: todos os blocos", "=SUM(D4:D11)"),
    (15, "Custo de IA no plano completo (mensagens + hospedagem)", "=D6+B7*'Custo de IA'!B15+B8*'Custo de IA'!B15+B11*'Custo de IA'!B15+D10"),
    (16, "Sobra do teto do CRM no plano completo", "=Premissas!B13-D14"),
]
for lin, rot, f in tot:
    put(k, f"A{lin}", rot, font=NEG)
    put(k, f"D{lin}", f, BRL2, NEG)
put(k, "A17", "Cabe no teto do CRM?", font=NEG)
put(k, "D17", '=IF(D14<=Premissas!B13,"sim","não")', None, NEG)
texto(k, "A19", "O cupom é quase todo o custo: o desafio e a IA custam centavos por pessoa.", ITAL)
larguras(k, [56, 12, 16, 16, 30])

# --- ROI
r = wb.create_sheet("ROI")
texto(r, "A1", "ROI do plano em três cenários (por ciclo de 60 dias)", TIT)
texto(r, "A2", "Os cenários mudam só o efeito do contato (intervalo de 95% do total, B21). Saídas evitadas = "
               "pessoas da faixa × efeito da faixa. Margem preservada = evitadas × valor de quem fica.", ITAL)
r.row_dimensions[2].height = 30
cab(r, 4, ["Indicador", "Pessimista", "Realista", "Otimista", "Como se calcula"])
col_ef = {"B": "G", "C": "F", "D": "H"}


def lin3(row, rot, f, fmt, como, font=PRETO, fill=None):
    put(r, f"A{row}", rot, font=font)
    for col, ef in col_ef.items():
        put(r, f"{col}{row}", f.format(c=col, ef=ef), fmt, font, fill)
    put(r, f"E{row}", como)


lin3(5, "Regulares mensais contatados", "='Efeito por faixa'!$D$8", INT, "Premissas (vitrine_app.csv)")
lin3(6, "Efeito médio do contato (p.p.)", "='Efeito por faixa'!{ef}8", PCT, "média ponderada das faixas")
lin3(7, "Saídas evitadas no ciclo", "=-'Efeito por faixa'!$D$8*'Efeito por faixa'!{ef}8", DEC1,
     "pessoas × efeito médio (= Σ pessoas × efeito da faixa); limites do total (B21)", NEG)
lin3(8, "Valor de quem fica (R$)", "='Valor de quem fica'!$B$9", BRL2, "B18 (LTV de 12 meses)")
lin3(9, "Margem preservada no horizonte", "={c}7*{c}8", BRL, "evitadas × valor de quem fica (B23)", NEG)
lin3(10, "Custo · plano mínimo", "='Custo do ciclo'!$D$12", BRL2, "desafio + IA + hospedagem")
lin3(11, "Custo · plano recomendado (com o teste do cupom)", "='Custo do ciclo'!$D$13", BRL2, "mínimo + cupom sorteado")
lin3(12, "Custo · plano completo", "='Custo do ciclo'!$D$14", BRL2, "todos os blocos")
lin3(14, "Resultado · plano mínimo", "={c}9-{c}10", BRL, "receita − custo", NEG)
lin3(15, "Resultado · plano recomendado", "={c}9-{c}11", BRL, "receita − custo", NEG, AMARELO)
lin3(16, "Resultado · plano completo", "={c}9-{c}12", BRL, "receita − custo", NEG)
lin3(17, "ROI · plano mínimo", "=({c}9-{c}10)/{c}10", MULT, "(receita − custo) ÷ custo")
lin3(18, "ROI · plano recomendado", "=({c}9-{c}11)/{c}11", MULT, "(receita − custo) ÷ custo", NEG, AMARELO)
lin3(19, "ROI · plano completo", "=({c}9-{c}12)/{c}12", MULT, "(receita − custo) ÷ custo")
lin3(20, "Payback · plano recomendado (meses)", "={c}11/({c}7*Premissas!$B$9)", DEC1, "custo ÷ margem preservada por mês")

cab(r, 22, ["KPIs do ciclo (realista)", "Valor", "", "", "Como se calcula"])
kp = [
    (23, "Saída esperada sem contato", "='Efeito por faixa'!E8", PCT, "controle da campanha"),
    (24, "Saída esperada com contato", "=B23+'Efeito por faixa'!F8", PCT, "controle + efeito"),
    (25, "Retenção no ciclo sem contato", "=1-B23", PCT, ""),
    (26, "Retenção no ciclo com contato", "=1-B24", PCT, ""),
    (27, "Uplift (saída evitada, p.p.)", "=-'Efeito por faixa'!F8", PCT, "a medir de novo no ciclo (semana 6)"),
    (28, "Custo por assinante retido · recomendado", "=C11/C7", BRL2, "custo ÷ evitadas"),
    (29, "Custo de IA ÷ custo do plano completo", "='Custo do ciclo'!D15/'Custo do ciclo'!D14", PCT, "tokens + hospedagem"),
    (30, "Plano completo ÷ teto do CRM", "='Custo do ciclo'!D14/Premissas!B13", PCT, ""),
]
for lin, rot, f, fmt, como in kp:
    put(r, f"A{lin}", rot)
    put(r, f"B{lin}", f, fmt)
    put(r, f"E{lin}", como)

cab(r, 32, ["Sensibilidade · resultado do plano recomendado (realista)", "Valor de quem fica", "Resultado", "ROI", ""])
sens = [
    (33, "Valor realista: margem × meses esperados (usado)", "='Valor de quem fica'!B9"),
    (34, "12 meses cheios de margem (B13)", "='Valor de quem fica'!B10"),
    (35, "Só o CAC (H7, piso)", "='Valor de quem fica'!B11"),
]
for lin, rot, f in sens:
    put(r, f"A{lin}", rot)
    put(r, f"B{lin}", f, BRL2, VERDE)
    put(r, f"C{lin}", f"=$C$7*B{lin}-$C$11", BRL)
    put(r, f"D{lin}", f"=($C$7*B{lin}-$C$11)/$C$11", MULT)
cab(r, 37, ["Sensibilidade · provedor de IA (plano completo, realista)", "R$ por mensagem", "Custo do plano", "ROI", ""])
mensagens = "(Premissas!$B$26+Premissas!$B$28+Premissas!$B$29+Premissas!$B$32)"
for j, lin in enumerate((38, 39, 40)):
    put(r, f"A{lin}", f"='Custo de IA'!A{11 + j}", font=VERDE)
    put(r, f"B{lin}", f"='Custo de IA'!F{11 + j}", BRL4, VERDE)
    put(r, f"C{lin}", f"='Custo do ciclo'!$D$14+{mensagens}*(B{lin}-'Custo de IA'!$B$15)", BRL2)
    put(r, f"D{lin}", f"=($C$9-C{lin})/C{lin}", MULT)
texto(r, "A42", "O cupom decide o resultado: sem ele o plano se paga em dias; com ele, o que paga a conta é o efeito do "
                "desafio, e o cupom só se justifica se o teste (aba Teste do cupom) mostrar ganho extra.", ITAL)
larguras(r, [56, 16, 16, 16, 44])

# --- Teste do cupom (anexo C, B12)
t = wb.create_sheet("Teste do cupom")
texto(t, "A1", "Teste embutido do cupom (anexo C do deck, B25)", TIT)
texto(t, "A2", "Desafio para todos os Regulares mensais; entre os 10% de maior score, o cupom é sorteado (md5 do user_id "
               "ímpar recebe) e quem não foi sorteado é o controle.", ITAL)
cab(t, 4, ["Item", "Valor", "Unidade", "Como se calcula"])
te = [
    (5, "Elegíveis ao cupom em 30/09", "=Premissas!B31", INT, "pessoas", "10% de maior score (B10)"),
    (6, "Com cupom (sorteados)", "=Premissas!B27", INT, "pessoas", "md5 do user_id ímpar (B25)"),
    (7, "Controle (só desafio)", "=B5-B6", INT, "pessoas", "os demais elegíveis"),
    (8, "Custo do cupom no teste", "=B6*Premissas!B17", BRL, "R$", "pessoas × oferta"),
    (9, "Saída esperada com o desafio", "='Efeito por faixa'!E7+'Efeito por faixa'!F7", PCT, "%",
     "controle da faixa alta + efeito (os elegíveis estão todos na faixa alta)"),
    (10, "Diferença detectável em 60 dias", "=2*SQRT(B9*(1-B9)*(1/B6+1/B7))", PCT, "p.p.", "2 erros padrão da diferença entre os dois braços"),
    (11, "Ganho que paga o cupom no horizonte", "=Premissas!B17/'Valor de quem fica'!B9", PCT, "p.p.", "oferta ÷ valor de quem fica"),
]
for lin, rot, f, fmt, uni, como in te:
    put(t, f"A{lin}", rot)
    put(t, f"B{lin}", f, fmt)
    put(t, f"C{lin}", uni)
    put(t, f"D{lin}", como)
texto(t, "A13", "Regra de decisão (B24): se o cupom tirar da saída, sobre o desafio, pelo menos o ganho da linha 11 "
                "(cerca de 15,6 p.p.), ele fica; abaixo disso, sai do plano e fica só o desafio.", ITAL)
larguras(t, [44, 14, 10, 56])

# --- Limites
li = wb.create_sheet("Limites")
texto(li, "A1", "O que a conta assume e o que pode enganar", TIT)
itens = [
    "O efeito vem de uma campanha só (10/08/2026, push + e-mail, 51 dias). Supor que se repete a cada ciclo não foi testado: "
    "a regra da semana 6 (B10) mede de novo.",
    "O efeito por faixa é de qualquer oferta da campanha (desafio, cupom ou conteúdo). O desafio sozinho pode render menos.",
    "Quem fica continua sujeito ao churn normal (B18). Doze meses cheios de margem (B13) superestimam o valor; o CAC (H7) é piso.",
    "O cupom conta para todos os sorteados (aceite de 100%) e não soma efeito: é a hipótese mais dura contra ele.",
    "O teste do cupom tem cerca de 240 pessoas por braço: distingue o ganho que paga o cupom, não diferenças pequenas.",
    "Irregulares, CS e WhatsApp entram só como custo: o efeito deles não foi medido. Se funcionarem, o ROI sobe.",
    "Tokens de saída vêm de três chamadas a um modelo gratuito (AP12); o modelo de produção pode gastar outra quantidade. "
    "Caracteres por token são estimativa.",
    "Preços do Google e da OpenAI vêm de agregadores; conferir nas tabelas oficiais.",
    "Parados não são contatados: o contato aumentou a saída deles em 29,2 p.p. (B9).",
]
for i, tx in enumerate(itens):
    texto(li, f"A{3 + i}", f"{i + 1}. {tx}")
larguras(li, [130])

for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
SAIDA.parent.mkdir(parents=True, exist_ok=True)
wb.save(SAIDA)

# --- 3. a mesma conta em Python, para conferir a planilha ---------------------------------------
import numpy as np  # noqa: E402

fxr = fx[["efeito_pp", "ic_sup", "ic_inf", "taxa_controle"]].round(2)  # a planilha grava taxas e efeitos com duas casas em p.p.
real = -(fxr.efeito_pp / 100 * reg_faixa).sum()
dp = np.sqrt((((fxr.ic_sup - fxr.ic_inf) / 100 / 3.92 * reg_faixa) ** 2).sum())
evit = [real - 1.96 * dp, real, real + 1.96 * dp]
p60 = (fxr.taxa_controle / 100 * reg_faixa).sum() / reg_faixa.sum()
cm = 1 - (1 - p60) ** 0.5
valor = 29.72 * (1 - (1 - cm) ** 12) / cm
tok_in = -(-chars_entrada // 35) * 10 + 100
msg = (tok_in * 2 + 2232 * 10) / 1e6 * 1.10 * 5.70
hosp = 25 * 2 * 5.70
minimo = (n["regulares"] + n["anual_ar"]) * (0.01 + msg) + hosp
recomendado = minimo + n["cupom"] * 35.91
completo = recomendado + n["irregulares"] * (0.01 + msg) + n["cs"] * (18 + msg) + 1500 * 0.40
print(f"{SAIDA.relative_to(RAIZ)}")
print(f"Regulares mensais por faixa: {reg_faixa.to_dict()} · tokens de entrada {tok_in} · R$ {msg:.4f} por mensagem")
print(f"saída sem contato {p60:.2%} · churn mensal {cm:.2%} · valor de quem fica R$ {valor:.2f}")
for nome, ev in zip(["pessimista", "realista", "otimista"], evit):
    rec = ev * valor
    print(f"{nome:10s} evitadas {ev:6.1f} · margem R$ {rec:9,.0f} · resultado recomendado R$ {rec - recomendado:9,.0f} "
          f"(ROI {(rec - recomendado) / recomendado:.1f}x) · completo R$ {rec - completo:9,.0f}")
print(f"custo mínimo R$ {minimo:,.2f} · recomendado R$ {recomendado:,.2f} · completo R$ {completo:,.2f}")
