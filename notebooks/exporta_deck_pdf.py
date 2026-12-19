"""Exporta o Board Deck (artefatos/entrega/negocios/board_deck.html) para PDF, um slide por página.

Uso, a partir da raiz do repo:
    .venv/bin/python notebooks/exporta_deck_pdf.py [saida.pdf]

Saída padrão: artefatos/entrega/negocios/board_deck.pdf (10 páginas de 16 × 9 polegadas).

Regras:
- Usa o CSS de impressão do próprio deck (@page 16in × 9in, sem margem, sem a faixa de
  navegação), o mesmo resultado da tecla "p" no navegador. Nada do conteúdo muda aqui:
  texto e números moram no HTML.
- Antes de gerar, confere se algum elemento passa da borda de um slide na impressão e
  avisa qual (o PDF sai mesmo assim, para o grupo ver o problema).
- Avisa quantas lacunas `.gap` (texto em vermelho) ainda existem; com o deck final, o
  número deve ser zero e a faixa "RASCUNHO" sai do HTML.

Dependência opcional, fora do requirements.txt para não pesar a instalação do grupo:
    .venv/bin/pip install playwright && .venv/bin/playwright install chromium
Sem ela, abra o deck no Chrome, tecle "p" e salve como PDF (margens: nenhuma; gráficos
de fundo: ligado).
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DECK = RAIZ / "artefatos" / "entrega" / "negocios" / "board_deck.html"
SAIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "artefatos" / "entrega" / "negocios" / "board_deck.pdf"

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("Falta o playwright: .venv/bin/pip install playwright && .venv/bin/playwright install chromium\n"
             "Ou abra o deck no Chrome, tecle 'p' e salve como PDF.")

CONFERE = """() => [...document.querySelectorAll('.slide')].map((s, i) => {
  const R = s.getBoundingClientRect(), fora = [];
  for (const el of s.querySelectorAll('*')) {
    const e = el.getBoundingClientRect();
    if (e.width && e.height && (e.bottom > R.bottom + 1 || e.right > R.right + 1))
      fora.push((el.textContent || '').trim().slice(0, 50));
  }
  return {n: i + 1, fora: fora.slice(0, 3), lacunas: s.querySelectorAll('.gap').length};
})"""


def abre(p):
    # Chromium do sistema (ex.: /opt/pw-browsers) quando o do pacote não foi baixado
    try:
        return p.chromium.launch()
    except Exception:
        for cand in ("/opt/pw-browsers/chromium", os.environ.get("CHROME_PATH", "")):
            if cand and Path(cand).exists():
                exe = cand if Path(cand).is_file() else next(Path(cand).rglob("chrome"), None)
                if exe:
                    return p.chromium.launch(executable_path=str(exe))
        raise


with sync_playwright() as p:
    nav = abre(p)
    pag = nav.new_page(viewport={"width": 1536, "height": 864})  # 16in × 9in a 96 dpi
    pag.goto(DECK.as_uri())
    pag.emulate_media(media="print")
    pag.wait_for_load_state("networkidle")
    pag.evaluate("document.fonts.ready")
    slides = pag.evaluate(CONFERE)
    pag.pdf(path=str(SAIDA), prefer_css_page_size=True, print_background=True)
    nav.close()

problemas = [s for s in slides if s["fora"]]
for s in problemas:
    print(f"  slide {s['n']}: passa da borda -> {s['fora']}")
lacunas = sum(s["lacunas"] for s in slides)
print(f"{SAIDA.relative_to(RAIZ) if SAIDA.is_relative_to(RAIZ) else SAIDA}: {len(slides)} slides, "
      f"{'nenhum' if not problemas else len(problemas)} com conteúdo fora da borda, "
      f"{lacunas} lacunas em vermelho"
      + (" (por slide: " + ", ".join(f"{s['n']}:{s['lacunas']}" for s in slides if s["lacunas"]) + ")" if lacunas else ""))
