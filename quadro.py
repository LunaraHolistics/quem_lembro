# -*- coding: utf-8 -*-
"""Geracao do quadro comparativo em PNG, com justificativa traco a traco.

Um quadro por categoria. Cada cartao mostra:
  - quantos tracos sao iguais aos seus (ex.: 5/7)
  - quais tracos sao iguais / parecidos / diferentes
  - a forca ponderada da semelhanca (barra + %)

Aceita ranking como (entrada, score) ou (entrada, score, comparacao), onde
comparacao e o dicionario devolvido por motor_detalhe.comparar().
Depende apenas de Pillow.
"""
import os

from PIL import Image, ImageDraw, ImageFont

try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE = Image.LANCZOS

BASE = os.path.dirname(os.path.abspath(__file__))

COR_FUNDO = "#F7F2EB"
COR_CARTAO = "#FFFFFF"
COR_TEXTO = "#2B2320"
COR_ACENTO = "#C4733A"
COR_SUAVE = "#8A7E73"
COR_BORDA = "#EAE1D6"
COR_BARRA_BG = "#EFE7DB"
COR_VERDE = "#2E6B3F"
COR_AMBAR = "#8A6A2F"
COR_VERMELHO = "#9C3B2E"

LARGURA_CARTAO = 260
FOTO_LADO = 252
ESPACO = 24
MARGEM = 60

NOME_CURTO = {"rosto": "rosto", "olhos": "olhos", "pele": "pele",
              "cabelo": "cabelo", "nariz": "nariz",
              "sobrancelhas": "sobrancelhas", "labios": "lábios"}

_FONTE_CANDIDATAS_BOLD = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
_FONTE_CANDIDATAS_REG = [
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

_cache = {}


def _carregar_fonte(tamanho, bold=True):
    chave = (tamanho, bold)
    if chave in _cache:
        return _cache[chave]
    candidatos = _FONTE_CANDIDATAS_BOLD if bold else _FONTE_CANDIDATAS_REG
    for caminho in candidatos:
        if os.path.exists(caminho):
            try:
                fonte = ImageFont.truetype(caminho, tamanho)
                _cache[chave] = fonte
                return fonte
            except Exception:
                continue
    try:
        fonte = ImageFont.load_default(size=tamanho)
    except TypeError:
        fonte = ImageFont.load_default()
    _cache[chave] = fonte
    return fonte


def _quebrar_texto(draw, texto, fonte, largura_max):
    linhas, atual = [], ""
    for palavra in str(texto).split():
        tentativa = (atual + " " + palavra).strip()
        if draw.textlength(tentativa, font=fonte) <= largura_max:
            atual = tentativa
        else:
            if atual:
                linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas or [""]


def _caminho_foto(entrada):
    bruto = str(entrada.get("foto") or "")
    bruto = bruto.replace("\\", os.sep).replace("/", os.sep)
    return bruto if os.path.isabs(bruto) else os.path.join(BASE, bruto)


def _abrir_foto(entrada):
    caminho = _caminho_foto(entrada)
    if os.path.isfile(caminho):
        try:
            return Image.open(caminho).convert("RGB")
        except Exception:
            pass
    foto = Image.new("RGB", (FOTO_LADO, FOTO_LADO), COR_BARRA_BG)
    desenho = ImageDraw.Draw(foto)
    desenho.text((16, FOTO_LADO // 2 - 8), "foto não encontrada",
                 font=_carregar_fonte(14, bold=True), fill=COR_SUAVE)
    return foto


def _quadrada(img, lado):
    largura, altura = img.size
    menor = min(largura, altura)
    x0 = (largura - menor) // 2
    y0 = (altura - menor) // 2
    return img.crop((x0, y0, x0 + menor, y0 + menor)).resize((lado, lado), RESAMPLE)


def _rotulo_traco(detalhe):
    chave = str(detalhe.get("traco") or "")
    return NOME_CURTO.get(chave, detalhe.get("label") or chave)


def gerar_quadro(foto_usuario_pil, ranking, caminho_saida, aba="todos", top_n=5,
                 motor_rotulo="checklist", perfil=None, ordem="tracos", boost=False):
    """Gera um quadro: cabecalho + cartao do usuario + top N de UMA categoria.

    ranking: [(entrada, score)] ou [(entrada, score, comparacao)]
    aba: 'celebridades' | 'personagens' | 'todos'
    perfil: tracos usados na comparacao (aparece no cabecalho e no seu cartao)
    """
    itens = []
    for item in list(ranking)[:top_n]:
        if len(item) >= 3:
            entrada, score, comp = item[0], item[1], item[2]
        else:
            entrada, score, comp = item[0], item[1], None
        itens.append((entrada, float(score), comp))

    rotulos = {"celebridades": "CELEBRIDADES (PESSOAS REAIS)",
               "personagens": "PERSONAGENS DE ANIMAÇÃO",
               "todos": "BANCO COMPLETO - CELEBRIDADES + PERSONAGENS"}
    rotulo = rotulos.get(aba, rotulos["todos"])
    titulo = "Com quem eu lembro?"
    if motor_rotulo == "visual":
        subtitulo = ("Ranking pelo motor visual (descritor de imagem) - experimental, "
                     "subjetivo e por diversão. Não é reconhecimento facial.")
    else:
        subtitulo = ("Ranking pelo checklist de traços - comparação subjetiva e por "
                     "diversão. Não é reconhecimento facial nem identificação.")

    n_cartoes = 1 + len(itens)
    largura = MARGEM * 2 + n_cartoes * LARGURA_CARTAO + (n_cartoes - 1) * ESPACO
    largura_txt = LARGURA_CARTAO - 28
    largura_util = largura - MARGEM * 2

    medidor = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f_titulo = _carregar_fonte(40, bold=True)
    f_kicker = _carregar_fonte(14, bold=True)
    f_sub = _carregar_fonte(15, bold=False)
    f_perfil = _carregar_fonte(13, bold=False)
    f_lbl = _carregar_fonte(11, bold=True)
    f_nome = _carregar_fonte(17, bold=True)
    f_origem = _carregar_fonte(12, bold=False)
    f_conta = _carregar_fonte(14, bold=True)
    f_traco = _carregar_fonte(12, bold=False)
    f_pct = _carregar_fonte(22, bold=True)
    f_nota = _carregar_fonte(13, bold=False)

    # ---------------- blocos de texto de cada cartao ----------------
    def montar_blocos(nome, origem, rotulo_card, comp, eh_usuario=False):
        blocos = [([rotulo_card], f_lbl, COR_ACENTO, 16, 0)]
        blocos.append((_quebrar_texto(medidor, nome, f_nome, largura_txt)[:2],
                       f_nome, COR_TEXTO, 21, 2))
        if origem:
            blocos.append((_quebrar_texto(medidor, origem, f_origem, largura_txt)[:2],
                           f_origem, COR_SUAVE, 16, 2))
        if eh_usuario and perfil:
            for chave in ("pele", "cabelo", "olhos"):
                if chave in perfil:
                    texto = f"{NOME_CURTO.get(chave, chave)}: {perfil[chave]}"
                    blocos.append((_quebrar_texto(medidor, texto, f_traco, largura_txt)[:2],
                                   f_traco, COR_TEXTO, 16, 3))
        if comp:
            total = len(comp["detalhes"])
            blocos.append(([f"✔ {comp['n_iguais']}/{total} traços iguais"],
                           f_conta, COR_VERDE, 20, 8))
            for status, prefixo, cor, maximo in (("igual", "Igual: ", COR_VERDE, 3),
                                                 ("adjacente", "≈ Parecido: ", COR_AMBAR, 2),
                                                 ("diferente", "✘ Difere: ", COR_VERMELHO, 2)):
                nomes = [_rotulo_traco(d) for d in comp["detalhes"]
                         if d["status"] == status]
                if nomes:
                    texto = prefixo + ", ".join(nomes)
                    blocos.append((_quebrar_texto(medidor, texto, f_traco, largura_txt)[:maximo],
                                   f_traco, cor, 16, 3))
        return blocos

    cartoes = [(None, "Você / a modelo", "foto enviada no app", 100.0,
                montar_blocos("Você / a modelo", "foto enviada no app", "SUA FOTO",
                              None, eh_usuario=True), True)]
    for i, (entrada, score, comp) in enumerate(itens, start=1):
        rotulo_card = f"{i}º LUGAR" if i == 1 else f"{i}º"
        if entrada.get("categoria"):
            tipo = "CELEBRIDADE" if entrada["categoria"] == "celebridade" else "PERSONAGEM"
            rotulo_card = f"{rotulo_card} · {tipo}"
        nome = entrada.get("nome", "?")
        origem = entrada.get("origem", "")
        cartoes.append((entrada, nome, origem, score,
                        montar_blocos(nome, origem, rotulo_card, comp), i == 1))

    def altura_blocos(blocos):
        return sum(antes + alt * len(linhas)
                   for linhas, _fonte, _cor, alt, antes in blocos)

    altura_texto = max(altura_blocos(c[4]) for c in cartoes)
    altura_cartao = FOTO_LADO + 18 + altura_texto + 12 + 8 + 12 + 26 + 14

    sub_linhas = _quebrar_texto(medidor, subtitulo, f_sub, largura_util)[:2]
    perfil_linhas = []
    if perfil:
        texto_perfil = "Traços usados: " + " · ".join(f"{k}: {v}" for k, v in perfil.items())
        perfil_linhas = _quebrar_texto(medidor, texto_perfil, f_perfil, largura_util)[:2]
    altura_cab = 112 + 20 * len(sub_linhas)
    if perfil_linhas:
        altura_cab += 8 + 18 * len(perfil_linhas)
    altura_cab += 24

    if motor_rotulo == "visual":
        nota = ("Nota: pontuação do motor visual (descritor de imagem: HOG + cor + DCT), "
                "experimental e não calibrada. Não é reconhecimento facial nem identificação. "
                "Imagens do banco: recortes de fotos públicas / artes oficiais.")
    else:
        regra = ("nº de traços iguais (empate: mais parecidos, depois força)"
                 if ordem == "tracos" else "força ponderada")
        extra = " com peso ×1,5 em cabelo e pele" if boost else ""
        nota = (f"Nota: ordem por {regra}. Força = pesos do checklist (rosto 20, olhos 20, "
                f"cabelo 20, pele 12, sobrancelhas 10, lábios 10, nariz 8; traço vizinho "
                f"vale 0,4){extra}. Quando a ordem é por traços iguais, a força pode não ser "
                "decrescente. Comparação subjetiva, por diversão - não é reconhecimento "
                "facial. Imagens: recortes de fotos públicas / artes oficiais.")
    nota_linhas = _quebrar_texto(medidor, nota, f_nota, largura_util)[:5]
    altura_nota = 22 * len(nota_linhas) + 46

    altura = altura_cab + altura_cartao + altura_nota
    img = Image.new("RGB", (largura, altura), COR_FUNDO)
    d = ImageDraw.Draw(img)

    # ---------------- cabecalho ----------------
    d.text((MARGEM, 34), rotulo, font=f_kicker, fill=COR_ACENTO)
    d.text((MARGEM, 56), titulo, font=f_titulo, fill=COR_TEXTO)
    y = 112
    for linha in sub_linhas:
        d.text((MARGEM, y), linha, font=f_sub, fill=COR_SUAVE)
        y += 20
    if perfil_linhas:
        y += 8
        for linha in perfil_linhas:
            d.text((MARGEM, y), linha, font=f_perfil, fill=COR_TEXTO)
            y += 18
    d.line((MARGEM, altura_cab - 12, largura - MARGEM, altura_cab - 12),
           fill=COR_BORDA, width=2)

    # ---------------- cartoes ----------------
    y_topo = altura_cab
    y_barra = y_topo + FOTO_LADO + 18 + altura_texto + 12
    x = MARGEM
    for entrada, nome, origem, pct, blocos, destaque in cartoes:
        d.rounded_rectangle((x, y_topo, x + LARGURA_CARTAO, y_topo + altura_cartao),
                            radius=14, fill=COR_CARTAO,
                            outline=COR_ACENTO if destaque else COR_BORDA,
                            width=3 if destaque else 1)
        foto = foto_usuario_pil if entrada is None else _abrir_foto(entrada)
        img.paste(_quadrada(foto.convert("RGB"), FOTO_LADO), (x + 4, y_topo + 4))

        y_txt = y_topo + FOTO_LADO + 14
        for linhas, fonte, cor, alt, antes in blocos:
            y_txt += antes
            for linha in linhas:
                d.text((x + 14, y_txt), linha, font=fonte, fill=cor)
                y_txt += alt

        bar_x0, bar_x1 = x + 14, x + LARGURA_CARTAO - 14
        d.rounded_rectangle((bar_x0, y_barra, bar_x1, y_barra + 8), radius=4,
                            fill=COR_BARRA_BG)
        preenchido = int((bar_x1 - bar_x0) * max(0.0, min(pct, 100.0)) / 100.0)
        if preenchido > 8:
            d.rounded_rectangle((bar_x0, y_barra, bar_x0 + preenchido, y_barra + 8),
                                radius=4, fill=COR_ACENTO)
        d.text((bar_x0, y_barra + 14), f"~{pct:.0f}%", font=f_pct, fill=COR_ACENTO)
        if entrada is not None:
            d.text((bar_x0 + 96, y_barra + 24), "força", font=f_origem, fill=COR_SUAVE)
        x += LARGURA_CARTAO + ESPACO

    # ---------------- rodape ----------------
    y_nota = y_topo + altura_cartao + 26
    for linha in nota_linhas:
        d.text((MARGEM, y_nota), linha, font=f_nota, fill=COR_SUAVE)
        y_nota += 22

    if hasattr(caminho_saida, "write"):
        img.save(caminho_saida, format="PNG")
    else:
        img.save(caminho_saida)
    return caminho_saida


if __name__ == "__main__":
    import banco
    import motor
    import motor_detalhe

    foto = Image.open(os.path.join(BASE, "exemplo_face.jpg")).convert("RGB")
    conn = banco.conectar()
    try:
        pessoas = banco.listar_pessoas(conn)
    finally:
        conn.close()

    perfil = dict(motor.PERFIL_DEMO)
    perfil["pele"] = "oliva/dourada"      # perfil da modelo (morena)
    for aba, categoria in (("celebridades", "celebridade"),
                           ("personagens", "personagem")):
        rank = motor_detalhe.ranquear_detalhado(perfil, pessoas,
                                                categoria=categoria, genero="fem")
        saida = os.path.join(BASE, f"exemplo_quadro_{aba}.png")
        gerar_quadro(foto, rank, saida, aba=aba, perfil=perfil)
        print("ok:", saida)
        for i, (entrada, score, comp) in enumerate(rank[:5], start=1):
            print(f"  {i}. {entrada['nome']} - {comp['n_iguais']} iguais - ~{score:.0f}%")