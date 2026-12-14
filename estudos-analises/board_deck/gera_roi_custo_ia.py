"""Gera estudos-analises/board_deck/roi_custo_ia.xlsx: ROI da retenção e custo de IA em três provedores.

Rascunho para o slide 5 do Board Deck (handoff de 13/12/2026). Tudo que é conta fica em fórmula
no Excel; os números fixos estão na aba Premissas (azul), cada um com a fonte.

Origem dos números fixos:
- enunciado, seção 03: e-mail R$ 0,01, cupom mensal R$ 35,91, orçamento de CRM R$ 40.000/mês, CAC R$ 118;
- decisões H5 e H7 (decisoes.md): valor do retido = CAC, aceite do cupom = clique (16%), 800/200 tokens por mensagem;
- artefatos/11_campanha_personas.html (I1–I6): 4.813 Regulares mensais em 30/09/2026, efeito por faixa de risco
  e por oferta, saída no controle;
- artefatos/09_personas.html: Regulares mensais em 31/07 (peso das ofertas);
- dados/2.prata (medido em 13/12/2026): textos por mês e tamanho médio; heatmaps da bronze (192 x 192 px);
- preços das APIs: tabela da Anthropic (cache de 03/11/2026) e agregadores para Google e OpenAI (dez/2026).

Pendência: virar notebook que lê o ouro (uplift_personas.csv, scores_floresta.csv) quando o venv tiver
Python >= 3.11; hoje os números do ouro entram copiados das páginas de artefatos.

Rodar: python gera_roi_custo_ia.py (precisa só de openpyxl).
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

SAIDA = Path(__file__).with_name("roi_custo_ia.xlsx")

FONTE = "Arial"
AZUL = Font(name=FONTE, color="0000FF")
PRETO = Font(name=FONTE)
VERDE = Font(name=FONTE, color="008000")
NEGRITO = Font(name=FONTE, bold=True)
TITULO = Font(name=FONTE, bold=True, size=14)
CAB = Font(name=FONTE, bold=True, color="FFFFFF")
FUNDO_CAB = PatternFill("solid", fgColor="2E2A40")
AMARELO = PatternFill("solid", fgColor="FFFF00")
CINZA = PatternFill("solid", fgColor="F2F2F2")
FINA = Side(style="thin", color="BFBFBF")
BORDA = Border(top=FINA, bottom=FINA, left=FINA, right=FINA)

BRL = 'R$ #,##0;(R$ #,##0);-'
BRL2 = 'R$ #,##0.00;(R$ #,##0.00);-'
BRL4 = 'R$ #,##0.0000;(R$ #,##0.0000);-'
USD2 = 'US$ #,##0.00;(US$ #,##0.00);-'
INT = '#,##0;(#,##0);-'
DEC1 = '#,##0.0;(#,##0.0);-'
PCT = '0.0%;(0.0%);-'
MULT = '0.0"x";(0.0"x");-'

wb = Workbook()


def cab(ws, linha, textos, col=1):
    for i, t in enumerate(textos):
        c = ws.cell(row=linha, column=col + i, value=t)
        c.font, c.fill, c.border = CAB, FUNDO_CAB, BORDA
        c.alignment = Alignment(wrap_text=True, vertical="center")


def put(ws, ref, valor, fmt=None, font=PRETO, fill=None):
    c = ws[ref]
    c.value = valor
    c.font = font
    c.border = BORDA
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    return c


def larguras(ws, ws_larg):
    for i, w in enumerate(ws_larg, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


# ---------------------------------------------------------------- Premissas
p = wb.active
p.title = "Premissas"
p["A1"] = "Premissas do ROI e do custo de IA"
p["A1"].font = TITULO
p["A2"] = ("Azul = valor digitado (pode editar). Amarelo = premissa-chave ou a confirmar pelo grupo. "
           "Preto = fórmula. Verde = vem de outra aba.")
p["A2"].font = Font(name=FONTE, italic=True)
cab(p, 4, ["Premissa", "Valor", "Unidade", "Fonte / regra"])

premissas = [
    # (linha, rótulo, valor, fmt, unidade, fonte, amarelo)
    (5, "Câmbio", 5.70, BRL2, "R$ por US$",
     "PTAX venda de 04/12/2026 = R$ 5,6934 (Banco Central, via brapi.dev), arredondada (B14). A H5 usou R$ 5,50", True),
    (6, "Valor de um assinante retido", 118, BRL, "R$",
     "CAC de 2026, enunciado seção 03; decisão H7 (piso: quem fica também paga as mensalidades seguintes)", True),
    (7, "Custo por e-mail", 0.01, BRL2, "R$ por envio", "Enunciado seção 03", False),
    (8, "Custo por push", 0, BRL2, "R$ por envio", "Enunciado seção 03 (custo desprezível; máx. 1 por semana)", False),
    (9, "Orçamento de CRM", 40000, BRL, "R$ por mês",
     "Enunciado seção 03; inclui descontos e custo de IA", False),
    (10, "Custo do cupom no mensal (30% x 3 meses)", 35.91, BRL2, "R$ por aceite", "Enunciado seção 03", False),
    (11, "Aceite do cupom", 0.16, PCT, "% dos contatados",
     "H5: aceite = clique (16%); o aceite real não está nos dados. Teste com 100% para o pior caso", True),
    (12, "Fator de reprocessamento de IA", 1.10, '0.00"x"', "multiplica os tokens",
     "Premissa do grupo (B15): +10% para testes, regeração e erros de formato", True),
    (13, "Infraestrutura do app (hospedagem)", 25, USD2, "US$ por mês",
     "Premissa do grupo a confirmar (B16): servidor pequeno para o app Marimo + armazenamento", True),
    (14, "Desconto do processamento em lote (batch)", 0.50, PCT, "% sobre o preço",
     "Os três provedores cobram ~50% menos em lote (resposta em até 24 h)", False),
    (15, "Caracteres por token (português)", 3.5, DEC1, "caracteres",
     "Estimativa para texto em português; conferir com a contagem de tokens do provedor", True),
]
for lin, rot, val, fmt, uni, fonte, amarelo in premissas:
    put(p, f"A{lin}", rot)
    put(p, f"B{lin}", val, fmt, AZUL, AMARELO if amarelo else None)
    put(p, f"C{lin}", uni)
    put(p, f"D{lin}", fonte)

p["A17"] = "Público e efeito do contato (campanha de 10/08/2026, push + e-mail)"
p["A17"].font = NEGRITO
cab(p, 18, ["Item", "Valor", "Unidade", "Fonte / regra"])
publico = [
    (19, "Regulares mensais em 30/09/2026 (lista de ação)", 4813, INT, "assinantes",
     "Página 11, seção 5 (I1–I6): Regulares ao ar livre + em ambiente fechado, plano mensal"),
    (20, "Regulares ao ar livre · mensal (31/07)", 2192, INT, "assinantes", "Página 09, seção 3; peso das ofertas"),
    (21, "Regulares em ambiente fechado · mensal (31/07)", 1960, INT, "assinantes", "Página 09, seção 3"),
    (22, "Efeito do desafio · ao ar livre · mensal", -0.061, PCT, "p.p. de saída", "Página 11, seção 2"),
    (23, "Efeito do desafio · ambiente fechado · mensal", -0.077, PCT, "p.p. de saída", "Página 11, seção 2"),
    (24, "Efeito do cupom · ao ar livre · mensal", -0.093, PCT, "p.p. de saída", "Página 11, seção 2"),
    (25, "Efeito do cupom · ambiente fechado · mensal", -0.056, PCT, "p.p. de saída", "Página 11, seção 2"),
]
for lin, rot, val, fmt, uni, fonte in publico:
    put(p, f"A{lin}", rot)
    put(p, f"B{lin}", val, fmt, AZUL)
    put(p, f"C{lin}", uni)
    put(p, f"D{lin}", fonte)
put(p, "A26", "Efeito médio do desafio nos Regulares mensais")
put(p, "B26", "=(B22*B20+B23*B21)/(B20+B21)", PCT)
put(p, "C26", "p.p. de saída")
put(p, "D26", "Média ponderada pelo tamanho de cada persona")
put(p, "A27", "Efeito médio do cupom nos Regulares mensais")
put(p, "B27", "=(B24*B20+B25*B21)/(B20+B21)", PCT)
put(p, "C27", "p.p. de saída")
put(p, "D27", "Média ponderada pelo tamanho de cada persona")

p["A29"] = "Faixas de risco do modelo (random forest, J9) nos Regulares mensais: qualquer oferta"
p["A29"].font = NEGRITO
cab(p, 30, ["Faixa", "Saída no controle", "Efeito central", "Limite conservador (IC 95%)", "Limite otimista (IC 95%)"])
faixas = [(31, "Risco baixo", 0.115, -0.048, -0.010, -0.085),
          (32, "Risco médio", 0.155, -0.070, -0.028, -0.112),
          (33, "Risco alto", 0.205, -0.077, -0.029, -0.125)]
for lin, rot, ctrl, ef, lo, hi in faixas:
    put(p, f"A{lin}", rot)
    for col, v in zip("BCDE", (ctrl, ef, lo, hi)):
        put(p, f"{col}{lin}", v, PCT, AZUL)
p["A34"] = "Fonte: página 11, seção 4 (I6). Três faixas iguais do score de 31/07; o intervalo não exclui que o efeito seja igual nas três."
p["A34"].font = Font(name=FONTE, italic=True, size=9)

p["A36"] = "Preços das APIs (US$ por 1 milhão de tokens, sem lote)"
p["A36"].font = NEGRITO
cab(p, 37, ["Opção", "Entrada", "Saída", "Tokens por imagem 192 x 192", "Fonte"])
precos = [
    (38, "A · Claude Sonnet 5.5 (Anthropic)", 2.00, 10.00, 49,
     "Tabela da Anthropic (cache de 03/11/2026). Imagem: largura x altura / 750"),
    (39, "B · Gemini 3.8 Flash (Google)", 0.75, 3.75, 258,
     "Agregadores (dez/2026). Um deles indica que o preço dobra em 01/01/2027: conferir na tabela do Google"),
    (40, "C · GPT-5.4 mini (OpenAI)", 0.75, 4.50, 85,
     "Agregadores (02/12/2026). Tokens por imagem: estimativa, conferir na documentação"),
]
for lin, rot, pin, pout, img, fonte in precos:
    put(p, f"A{lin}", rot)
    put(p, f"B{lin}", pin, USD2, AZUL, AMARELO)
    put(p, f"C{lin}", pout, USD2, AZUL, AMARELO)
    put(p, f"D{lin}", img, INT, AZUL)
    put(p, f"E{lin}", fonte)
larguras(p, [52, 16, 18, 30, 90])

# ---------------------------------------------------------------- Volumes e tokens
v = wb.create_sheet("Volumes")
v["A1"] = "Volume de processamento e tokens por item"
v["A1"].font = TITULO
v["A2"] = ("Volume mensal = média dos três últimos meses (jul–set/2026) na prata; carga inicial = todo o histórico. "
           "Incluir: 1 = entra no custo mensal, 0 = fica fora.")
v["A2"].font = Font(name=FONTE, italic=True)
cab(v, 4, ["Tarefa", "Incluir (1/0)", "Itens por mês", "Carga inicial (itens)", "Caracteres médios",
           "Instrução (tokens)", "Itens por chamada", "Tokens de entrada por item", "Tokens de saída por item",
           "Usa lote (1/0)", "Fonte do volume"])
tarefas = [
    # (linha, tarefa, incluir, mes, carga, chars, instr, lote, saida, batch, fonte)
    (5, "Mensagem de retenção (redação)", 1, "=Premissas!B19", 0, None, 600, 1, 200, 0,
     "Um texto por contato do ciclo; 600 tokens de briefing + 200 de variáveis do cliente (H5: 800/200)"),
    (6, "Extração · objetivo do cadastro (onboarding)", 1, 2201, 58462, 28, 400, 20, 25, 1,
     "prata/onboarding.csv, objetivo_texto não nulo"),
    (7, "Extração · chamados de suporte", 1, 264, 4422, 37, 400, 20, 25, 1,
     "prata/tickets_suporte.csv, texto_cliente"),
    (8, "Extração · posts do feed", 1, 8258, 118095, 28, 400, 20, 25, 1, "prata/feed_posts.csv, texto"),
    (9, "Extração · pesquisa de saída", 1, 105, 460, 35, 400, 20, 25, 1, "prata/pesquisa_saida.csv, comentario"),
    (10, "Leitura de imagem · mapas de calor", 0, 13047, 25479, None, 300, 1, 30, 1,
     "bronze/heatmaps: 13.047 imagens em 30/09 e 12.431 em 31/07. Fora por padrão: o modelo (J5) não usa imagem e a contagem de pixels é grátis"),
]
for lin, nome, inc, mes, carga, chars, instr, lote, saida, batch, fonte in tarefas:
    put(v, f"A{lin}", nome)
    put(v, f"B{lin}", inc, INT, AZUL, AMARELO)
    put(v, f"C{lin}", mes, INT, VERDE if isinstance(mes, str) else AZUL)
    put(v, f"D{lin}", carga, INT, AZUL)
    put(v, f"E{lin}", chars, INT, AZUL)
    put(v, f"F{lin}", instr, INT, AZUL)
    put(v, f"G{lin}", lote, INT, AZUL)
    if lin == 5:
        put(v, f"H{lin}", "=F5+200", INT)
        v["H5"].comment = Comment("600 de briefing (instrução) + 200 de variáveis do cliente = 800 (H5)", "G07")
    elif lin == 10:
        put(v, f"H{lin}", "=F10/G10+20", INT)
        v["H10"].comment = Comment("Só o texto da instrução; os tokens da imagem somam por provedor na aba Custo_IA", "G07")
    else:
        put(v, f"H{lin}", f"=F{lin}/G{lin}+E{lin}/Premissas!$B$15+5", DEC1)
        v[f"H{lin}"].comment = Comment(
            "Instrução dividida pelos itens da chamada + texto (caracteres / caracteres por token) + 5 de identificador",
            "G07")
    put(v, f"I{lin}", saida, INT, AZUL)
    put(v, f"J{lin}", batch, INT, AZUL)
    put(v, f"K{lin}", fonte)
larguras(v, [44, 10, 12, 14, 11, 12, 11, 14, 12, 10, 100])

# ---------------------------------------------------------------- Custo de IA
c = wb.create_sheet("Custo_IA")
c["A1"] = "Custo de IA por mês e da carga inicial, nas três opções"
c["A1"].font = TITULO
c["A2"] = ("Custo (US$) = itens x fator de reprocessamento x (tokens de entrada x preço de entrada + tokens de saída x "
           "preço de saída) / 1.000.000 x (1 - desconto de lote, se usa lote). Imagem soma os tokens da imagem à entrada.")
c["A2"].font = Font(name=FONTE, italic=True)
c["A2"].alignment = Alignment(wrap_text=True)
c.row_dimensions[2].height = 30

opcoes = [("A · Claude Sonnet 5.5", 38), ("B · Gemini 3.8 Flash", 39), ("C · GPT-5.4 mini", 40)]


def custo_formula(qtd, lin, prow):
    img = f"+Premissas!$D${prow}" if lin == 10 else ""
    return (f"={qtd}*Premissas!$B$12*((Volumes!$H${lin}{img})*Premissas!$B${prow}"
            f"+Volumes!$I${lin}*Premissas!$C${prow})/1000000*(1-Volumes!$J${lin}*Premissas!$B$14)")


# custo mensal
cab(c, 4, ["Por mês (US$)"] + [o[0] for o in opcoes])
for lin in range(5, 11):
    r = lin
    put(c, f"A{r}", f"=Volumes!A{lin}", font=VERDE)
    for j, (_, prow) in enumerate(opcoes):
        col = get_column_letter(2 + j)
        put(c, f"{col}{r}", custo_formula(f"Volumes!$C${lin}*Volumes!$B${lin}", lin, prow), USD2)
put(c, "A11", "Infraestrutura do app", font=VERDE)
for j in range(3):
    put(c, f"{get_column_letter(2 + j)}11", "=Premissas!$B$13", USD2, VERDE)
put(c, "A12", "Total por mês (US$)", font=NEGRITO)
put(c, "A13", "Total por mês (R$)", font=NEGRITO)
put(c, "A14", "Só a redação das mensagens (R$)")
put(c, "A15", "Custo de IA por contato (R$)")
put(c, "A16", "% do orçamento de CRM")
for j in range(3):
    col = get_column_letter(2 + j)
    put(c, f"{col}12", f"=SUM({col}5:{col}11)", USD2, NEGRITO)
    put(c, f"{col}13", f"={col}12*Premissas!$B$5", BRL2, NEGRITO, AMARELO)
    put(c, f"{col}14", f"={col}5*Premissas!$B$5", BRL2)
    put(c, f"{col}15", f"=IF(Volumes!$C$5=0,0,{col}14/Volumes!$C$5)", BRL4)
    put(c, f"{col}16", f"={col}13/Premissas!$B$9", '0.00%')

# carga inicial
cab(c, 18, ["Carga inicial, uma vez (US$)"] + [o[0] for o in opcoes])
for k, lin in enumerate(range(6, 11)):
    r = 19 + k
    put(c, f"A{r}", f"=Volumes!A{lin}", font=VERDE)
    for j, (_, prow) in enumerate(opcoes):
        col = get_column_letter(2 + j)
        put(c, f"{col}{r}", custo_formula(f"Volumes!$D${lin}*Volumes!$B${lin}", lin, prow), USD2)
put(c, "A24", "Total da carga inicial (US$)", font=NEGRITO)
put(c, "A25", "Total da carga inicial (R$)", font=NEGRITO)
for j in range(3):
    col = get_column_letter(2 + j)
    put(c, f"{col}24", f"=SUM({col}19:{col}23)", USD2, NEGRITO)
    put(c, f"{col}25", f"={col}24*Premissas!$B$5", BRL2, NEGRITO)

# tokens do mês, para conferência
cab(c, 27, ["Tokens por mês (milhões)", "Entrada", "Saída"])
put(c, "A28", "Todas as tarefas incluídas, sem imagem")
put(c, "B28", "=SUMPRODUCT(Volumes!B5:B9,Volumes!C5:C9,Volumes!H5:H9)*Premissas!B12/1000000", '#,##0.00')
put(c, "C28", "=SUMPRODUCT(Volumes!B5:B9,Volumes!C5:C9,Volumes!I5:I9)*Premissas!B12/1000000", '#,##0.00')
larguras(c, [46, 24, 24, 24])

# ---------------------------------------------------------------- ROI
r = wb.create_sheet("ROI")
r["A1"] = "ROI da regra de contato: Regulares mensais, push + e-mail, por ciclo de 60 dias"
r["A1"].font = TITULO
r["A2"] = ("Só conta quem ficou por causa do contato: contatados x efeito medido contra o controle da campanha de "
           "agosto. Quem ficaria de qualquer jeito não entra. Valor do retido = CAC (H7).")
r["A2"].font = Font(name=FONTE, italic=True)

cab(r, 4, ["Faixa de risco", "Contatados", "Saída sem contato", "Saídas sem contato", "Efeito central",
           "Retidos (central)", "Efeito conservador", "Retidos (conservador)"])
for k, lin in enumerate(range(31, 34)):
    row = 5 + k
    put(r, f"A{row}", f"=Premissas!A{lin}", font=VERDE)
    put(r, f"B{row}", "=Premissas!$B$19/3", INT)
    put(r, f"C{row}", f"=Premissas!B{lin}", PCT, VERDE)
    put(r, f"D{row}", f"=B{row}*C{row}", DEC1)
    put(r, f"E{row}", f"=Premissas!C{lin}", PCT, VERDE)
    put(r, f"F{row}", f"=-B{row}*E{row}", DEC1)
    put(r, f"G{row}", f"=Premissas!D{lin}", PCT, VERDE)
    put(r, f"H{row}", f"=-B{row}*G{row}", DEC1)
put(r, "A8", "Total", font=NEGRITO)
for col in "BDFH":
    put(r, f"{col}8", f"=SUM({col}5:{col}7)", INT if col == "B" else DEC1, NEGRITO)
put(r, "C8", "=D8/B8", PCT, NEGRITO)
put(r, "E8", "=-F8/B8", PCT, NEGRITO)
put(r, "G8", "=-H8/B8", PCT, NEGRITO)

# cenários x provedores
cab(r, 10, ["Cenário (por ciclo)", "Retidos", "Receita protegida (R$)", "Envios (R$)", "Ofertas (R$)",
            "IA, opção A (R$)", "IA, opção B (R$)", "IA, opção C (R$)"])
cenarios = [
    (11, "1 · Desafio a todos, efeito central (recomendado)", "=F8", "0"),
    (12, "2 · Desafio a todos, efeito conservador", "=H8", "0"),
    (13, "3 · Cupom a todos, aceite de 16%", "=-Premissas!B19*Premissas!B27",
     "=Premissas!B19*Premissas!B11*Premissas!B10"),
    (14, "4 · Cupom a todos, aceite de 100%", "=-Premissas!B19*Premissas!B27",
     "=Premissas!B19*Premissas!B10"),
]
for row, nome, ret, oferta in cenarios:
    put(r, f"A{row}", nome)
    put(r, f"B{row}", ret, DEC1)
    put(r, f"C{row}", f"=B{row}*Premissas!$B$6", BRL)
    put(r, f"D{row}", "=Premissas!$B$19*(Premissas!$B$7+Premissas!$B$8)", BRL2)
    put(r, f"E{row}", oferta if oferta != "0" else 0, BRL)
    for j, col in enumerate("FGH"):
        put(r, f"{col}{row}", f"=Custo_IA!{get_column_letter(2 + j)}$13", BRL2, VERDE)
r["A15"] = ("Cupom: efeito médio do cupom nos Regulares mensais (Premissas B27) aplicado a todos; o sorteio não mede "
            "o cupom por faixa de risco. IA = custo mensal completo (mensagens + extração + infraestrutura).")
r["A15"].font = Font(name=FONTE, italic=True, size=9)

cab(r, 17, ["Resultado por cenário e opção de IA", "Custo total A", "Lucro líquido A", "ROI A",
            "Custo total B", "Lucro líquido B", "ROI B", "Custo total C", "Lucro líquido C", "ROI C"])
for k, row in enumerate(range(11, 15)):
    out = 18 + k
    put(r, f"A{out}", f"=A{row}")
    for j, ia in enumerate("FGH"):
        base = 2 + 3 * j
        ct, ll, roi = (get_column_letter(base + i) for i in range(3))
        put(r, f"{ct}{out}", f"=D{row}+E{row}+{ia}{row}", BRL)
        put(r, f"{ll}{out}", f"=C{row}-{ct}{out}", BRL, NEGRITO)
        put(r, f"{roi}{out}", f"=IF({ct}{out}=0,0,{ll}{out}/{ct}{out})", MULT,
            fill=AMARELO if row == 11 else None)
r["A22"] = "ROI = lucro líquido / custo total (ex.: 10,0x = cada R$ 1 gasto volta R$ 10 além do próprio real)."
r["A22"].font = Font(name=FONTE, italic=True, size=9)

# KPIs do cenário recomendado
cab(r, 24, ["KPIs do cenário 1", "Opção A", "Opção B", "Opção C"])
kpis = [
    ("Saídas esperadas sem contato", "=$D$8", DEC1),
    ("Saídas esperadas com contato", "=$D$8-$F$8", DEC1),
    ("Retenção no ciclo sem contato", "=1-$D$8/$B$8", PCT),
    ("Retenção no ciclo com contato", "=1-($D$8-$F$8)/$B$8", PCT),
    ("Uplift (saída evitada, p.p.)", "=-$E$8", PCT),
    ("Custo por assinante retido (R$)", "=IF($F$8=0,0,{ct}18/$F$8)", BRL2),
    ("Payback (dias, ciclo de 60 dias)", "=IF($C$11=0,0,{ct}18/($C$11/60))", '0.0'),
    ("Custo de IA / custo total", "=IF({ct}18=0,0,{ia}11/{ct}18)", PCT),
    ("Custo total / orçamento de CRM", "={ct}18/Premissas!$B$9", '0.00%'),
]
for k, (nome, f, fmt) in enumerate(kpis):
    row = 25 + k
    put(r, f"A{row}", nome)
    for j, (ct, ia) in enumerate((("B", "F"), ("E", "G"), ("H", "H"))):
        put(r, f"{get_column_letter(2 + j)}{row}", f.format(ct=ct, ia=ia), fmt)
r["A35"] = ("Leitura: o ROI quase não muda entre as opções, porque o custo de IA é pequeno perto do valor de quem fica. "
            "A escolha do provedor sai da qualidade do texto e do tratamento de dados, não do custo.")
r["A35"].font = Font(name=FONTE, italic=True, size=9)
larguras(r, [52, 16, 18, 16, 16, 16, 16, 16, 16, 12])

# ---------------------------------------------------------------- Limites
lim = wb.create_sheet("Limites")
lim["A1"] = "O que a conta assume e o que pode enganar"
lim["A1"].font = TITULO
itens = [
    "O efeito vem de uma campanha só (10/08/2026, push + e-mail, sete semanas). Supor que se repete a cada ciclo não foi testado.",
    "Retido vale o CAC (R$ 118, H7): é piso. Quem fica também paga as mensalidades seguintes.",
    "O efeito por faixa de risco (I6) é de qualquer oferta; a diferença entre as faixas não é conclusiva.",
    "Cupom: o aceite real não está nos dados (H5). Com aceite total, o cupom perde para o desafio.",
    "Preços do Google e da OpenAI vêm de agregadores; conferir nas tabelas oficiais antes do deck. "
    "Um agregador indica que o Gemini 3.8 Flash dobra de preço em 01/01/2027.",
    "Tokens por item são estimativa (caracteres / 3,5); medir com a contagem de tokens de cada API na amostra rotulada.",
    "Mapas de calor ficam fora do custo mensal por padrão: o modelo escolhido (J5) não usa imagem.",
    "WhatsApp e CS não entram: a campanha medida não usou esses canais. Entram como teste com grupo de controle.",
    "Parados não são contatados: o contato aumentou a saída deles em 29,2 p.p. (página 11).",
]
for k, t in enumerate(itens):
    cell = lim.cell(row=3 + k, column=1, value=f"{k + 1}. {t}")
    cell.font = PRETO
    cell.alignment = Alignment(wrap_text=True)
lim.column_dimensions["A"].width = 130

for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = None

wb.save(SAIDA)
print(SAIDA)
