# -*- coding: utf-8 -*-
"""Seletor visual dos candidatos baixados pelo buscar_imagens.py.

Rodar:
    streamlit run escolher_fotos.py --server.port 8503

Mostra os candidatos de entrada/_candidatos/<slug>/, deixa voce escolher
o melhor enquadramento e salva em entrada/<slug>.jpg, registrando
fonte / licenca / autor em entrada/_escolhas.json (usado pelo template).
"""
import io
import json
import os
import re
import unicodedata

import streamlit as st
from PIL import Image

BASE = os.path.dirname(os.path.abspath(__file__))
ENTRADA = os.path.join(BASE, "entrada")
CANDIDATOS = os.path.join(ENTRADA, "_candidatos")
ESCOLHAS = os.path.join(ENTRADA, "_escolhas.json")

st.set_page_config(page_title="Escolher fotos", page_icon="🖼️", layout="wide")


def slugify(nome):
    txt = unicodedata.normalize("NFD", str(nome or ""))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "_", txt).strip("_") or "sem_nome"


def ler_escolhas():
    if os.path.isfile(ESCOLHAS):
        try:
            with open(ESCOLHAS, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return {}
    return {}


def salvar_escolha(slug, dados):
    todas = ler_escolhas()
    todas[slug] = dados
    os.makedirs(ENTRADA, exist_ok=True)
    with open(ESCOLHAS, "w", encoding="utf-8") as fh:
        json.dump(todas, fh, ensure_ascii=False, indent=2)


def gravar_jpg(pil, slug):
    img = pil.convert("RGB")
    if max(img.size) > 1600:
        img.thumbnail((1600, 1600), Image.LANCZOS)
    destino = os.path.join(ENTRADA, f"{slug}.jpg")
    os.makedirs(ENTRADA, exist_ok=True)
    img.save(destino, "JPEG", quality=94, optimize=True)
    return destino


st.title("🖼️ Escolher as fotos do lote")
st.caption("Escolha o melhor enquadramento de cada pessoa. "
           "A foto vai para `entrada/` e a licença é registrada automaticamente.")

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

escolhas = ler_escolhas()
prontas = [f for f in sorted(os.listdir(ENTRADA))
           if os.path.splitext(f)[1].lower() in (".jpg", ".jpeg", ".png", ".webp")] \
    if os.path.isdir(ENTRADA) else []

c1, c2 = st.columns(2)
c1.metric("Candidatos baixados", len([d for d in os.listdir(CANDIDATOS)
                                      if os.path.isdir(os.path.join(CANDIDATOS, d))])
          if os.path.isdir(CANDIDATOS) else 0)
c2.metric("Fotos prontas em entrada/", len(prontas))

if prontas:
    st.info("Já escolhidas: " + ", ".join(prontas))

st.markdown("---")

if not os.path.isdir(CANDIDATOS):
    st.warning("Nenhuma pasta de candidatos. Rode antes: "
               "`python buscar_imagens.py \"Nome\" --por-nome 6")
else:
    pastas = sorted(d for d in os.listdir(CANDIDATOS)
                    if os.path.isdir(os.path.join(CANDIDATOS, d)))
    if not pastas:
        st.warning("Nenhum candidato encontrado.")
    for slug in pastas:
        pasta = os.path.join(CANDIDATOS, slug)
        meta = {}
        caminho_meta = os.path.join(pasta, "meta.json")
        if os.path.isfile(caminho_meta):
            try:
                with open(caminho_meta, encoding="utf-8") as fh:
                    meta = json.load(fh)
            except Exception:
                meta = {}
        itens = [i for i in meta.get("itens", []) if i.get("arquivo")
                 and os.path.isfile(os.path.join(pasta, i["arquivo"]))]
        termo = meta.get("termo", slug.replace("_", " ").title())
        marcado = "✅" if slug in escolhas else "⬜"

        with st.expander(f"{marcado} {termo} · {len(itens)} candidato(s)",
                         expanded=slug not in escolhas):
            if not itens:
                st.warning("Sem arquivos válidos nesta pasta.")
                continue
            cols = st.columns(3)
            for i, item in enumerate(itens):
                caminho = os.path.join(pasta, item["arquivo"])
                with cols[i % 3]:
                    try:
                        st.image(Image.open(caminho), use_container_width=True)
                    except Exception:
                        st.error("não abriu")
                    st.caption(f"{item.get('largura')}×{item.get('altura')} · "
                               f"{item.get('licenca', '?')}")
                    st.caption(f"autor: {item.get('autor', '?')[:60]}")
                    if st.button("Usar esta", key=f"pick_{slug}_{i}"):
                        try:
                            destino = gravar_jpg(Image.open(caminho), slug)
                            salvar_escolha(slug, {
                                "nome": termo,
                                "arquivo": os.path.basename(destino),
                                "categoria": "celebridade",
                                "fonte": item.get("pagina", ""),
                                "licenca": item.get("licenca", ""),
                                "autor": item.get("autor", ""),
                            })
                            st.session_state["flash"] = (
                                f"{termo}: foto salva em entrada/{slug}.jpg")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falhou: {exc}")

st.markdown("---")
st.subheader("➕ Ou envie uma imagem manual (personagens de animação)")
st.caption("Personagens não vêm do Commons. Use aqui as artes que você já tem.")

c1, c2 = st.columns(2)
with c1:
    nome_m = st.text_input("Nome", key="man_nome", placeholder="Ex.: Rapunzel")
    cat_m = st.selectbox("Categoria", ["personagem", "celebridade"], key="man_cat")
with c2:
    arquivo_m = st.file_uploader("Imagem", type=["jpg", "jpeg", "png", "webp"], key="man_file")
    fonte_m = st.text_input("Fonte", key="man_fonte", placeholder="arte oficial / URL")
    licenca_m = st.text_input("Licença / crédito", key="man_lic", value="arte oficial")

if st.button("Salvar em entrada/", type="primary"):
    if not nome_m.strip() or arquivo_m is None:
        st.error("Informe o nome e envie a imagem.")
    else:
        try:
            slug = slugify(nome_m)
            pil = Image.open(io.BytesIO(arquivo_m.read()))
            gravar_jpg(pil, slug)
            salvar_escolha(slug, {"nome": nome_m.strip(), "arquivo": f"{slug}.jpg",
                                  "categoria": cat_m, "fonte": fonte_m.strip(),
                                  "licenca": licenca_m.strip(), "autor": ""})
            st.session_state["flash"] = f"{nome_m}: salva em entrada/{slug}.jpg"
            st.rerun()
        except Exception as exc:
            st.error(f"Falhou: {exc}")

st.markdown("---")
st.subheader("Próximo passo")
st.code("python importar_lote.py --template", language="powershell")
st.caption("O template vai listar as fotos escolhidas e já preencher nome, categoria, "
           "fonte e licença. Você só precisa preencher gênero, origem e os 7 traços.")