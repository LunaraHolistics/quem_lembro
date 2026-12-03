# -*- coding: utf-8 -*-
"""App local "Quem Eu Lembro?" - Streamlit (revisao v5, simplificado).

    streamlit run app.py

Filosofia desta versao:
  - A FOTO MANDA: pele e cabelo sao medidos da selfie e aplicados sozinhos.
  - Sidebar minima: genero, tipo de imagem e corte minimo. Nada mais.
  - Motor fixo: checklist de tracos. Ordem fixa: forca final.
  - Boost de pele/cabelo fixo ligado (x1,5).
  - Semelhanca visual virou uma faixa experimental separada (imagem unica).
  - Sempre upload de selfie de frente (sem foto de exemplo).
"""
import io
import os
from collections import Counter

import numpy as np
import streamlit as st
import cv2
from PIL import Image

import banco
import motor
import motor_detalhe
import motor_visual
import quadro
import rostos

BASE = os.path.dirname(os.path.abspath(__file__))

st.set_page_config(page_title="Quem Eu Lembro?", page_icon="🙂", layout="wide")

ABAS = {
    "celebridades": ("celebridade", "Celebridades (pessoas reais)"),
    "personagens": ("personagem", "Personagens de animação (fictícios)"),
}
ROTULOS_GENERO = {"todos": (None, "Todos os gêneros"),
                  "fem": ("fem", "Feminino"),
                  "masc": ("masc", "Masculino")}
ROTULO_CURTO = {"celebridade": "celebridades", "personagem": "personagens"}

# regras fixas desta versao
ORDEM = "forca"
BOOST = True


def caminho_foto(entrada):
    bruto = str(entrada.get("foto") or "")
    bruto = bruto.replace("\\", os.sep).replace("/", os.sep)
    return bruto if os.path.isabs(bruto) else os.path.join(BASE, bruto)


def filtrar_fotos(itens):
    validos, ausentes = [], []
    for item in itens:
        if os.path.isfile(caminho_foto(item[0])):
            validos.append(item)
        else:
            ausentes.append(item[0].get("nome", "(sem nome)"))
    return validos, ausentes


# ---------------------------------------------------------------------------
# sidebar minima
# ---------------------------------------------------------------------------
st.sidebar.title("Quem eu lembro?")
st.sidebar.caption("A selfie define pele e cabelo automaticamente. "
                   "Comparação por diversão, não é reconhecimento facial.")

gen_chave = st.sidebar.radio("Gênero", ["todos", "fem", "masc"],
                             format_func=lambda g: ROTULOS_GENERO[g][1])
genero, _ = ROTULOS_GENERO[gen_chave]

mostrar = st.sidebar.radio(
    "Tipo de imagem", ["ambas", "celebridades", "personagens"],
    format_func=lambda a: "Celebridades + Personagens" if a == "ambas"
    else ABAS[a][1])
abas_ativas = ["celebridades", "personagens"] if mostrar == "ambas" else [mostrar]

corte = st.sidebar.slider("Corte mínimo de força (%)", 0, 100, 50, 5,
                          help="Abaixo disso não aparece nos cards nem no PNG.")

if "perfil" not in st.session_state:
    st.session_state.perfil = dict(motor.PERFIL_DEMO)

# ---------------------------------------------------------------------------
# foto: sempre upload; pele e cabelo aplicados automaticamente
# ---------------------------------------------------------------------------
st.header("Com quem eu lembro?")
st.caption("Envie uma selfie de frente, bem iluminada. Pele e cabelo são lidos "
           "da foto; os demais traços você pode refinar em “Ajustar traços”.")

foto_pil, aviso, foto_id = None, None, None
upload = st.file_uploader("Selfie de referência (JPG/PNG)", type=["jpg", "jpeg", "png"])
if upload is not None:
    dados = upload.read()
    foto_id = f"{upload.name}:{len(dados)}"
    try:
        foto_pil = Image.open(io.BytesIO(dados)).convert("RGB")
    except Exception:
        st.error("Não consegui abrir essa imagem. Tente outro JPG/PNG.")
        foto_pil = None

    if foto_pil is not None and st.session_state.get("foto_id") != foto_id:
        st.session_state["foto_id"] = foto_id
        sug, med = motor_detalhe.sugerir_tracos_da_foto(foto_pil)
        for chave, valor in sug.items():
            st.session_state.perfil[chave] = valor
            st.session_state[f"traco_{chave}"] = valor
        st.session_state["medicoes_foto"] = med

pessoas, erro_banco = [], None
conn = None
try:
    conn = banco.conectar()
    pessoas = banco.listar_pessoas(conn)
except Exception as exc:
    erro_banco = str(exc)
finally:
    if conn is not None:
        conn.close()

if erro_banco:
    st.error(f"Não consegui ler o banco ({erro_banco}). Rode `python construir_banco.py`.")
else:
    contagem = Counter((p.get("categoria"), p.get("genero")) for p in pessoas)
    partes = [f"{n} {ROTULO_CURTO.get(c, c)}/{g}"
              for (c, g), n in sorted(contagem.items(), key=lambda kv: str(kv[0]))]
    st.caption(f"Banco atual: **{len(pessoas)} rostos** (" + " · ".join(partes) + ")")

col_foto, col_txt = st.columns([1, 3])
rosto_recortado, detectado = None, False
if foto_pil is not None:
    rosto_recortado, detectado = rostos.recortar_rosto(foto_pil)

with col_foto:
    if rosto_recortado is not None:
        st.image(rosto_recortado, caption="Sua foto (rosto recortado)" if detectado
                 else "Sua foto (rosto não detectado - recorte central)")
        if not detectado:
            aviso = "Não encontramos um rosto frontal. Use uma selfie de frente, bem iluminada."
    else:
        st.info("Envie uma selfie na área acima para começar.")

with col_txt:
    st.markdown("**Como o ranking é calculado**")
    st.caption(motor_detalhe.resumo_regras(BOOST))
    st.caption(f"Só aparecem candidatos com força ≥ **{corte}%**, ordenados pela "
               "força final. Pele e cabelo pesam ×1,5 e, quando incompatíveis, "
               "cortam a força pela metade (pele) ou por 0,7 (cor de cabelo).")
    if st.session_state.get("medicoes_foto"):
        st.caption("Lido da sua foto: "
                   + " · ".join(f"{k} = {v}"
                                for k, v in st.session_state["medicoes_foto"].items()))
    if aviso:
        st.warning(aviso)

# ---------------------------------------------------------------------------
# editor opcional de tracos (recolhido); pele/cabelo ja vem da foto
# ---------------------------------------------------------------------------
with st.expander("② Ajustar traços (opcional - pele e cabelo já vêm da foto)",
                 expanded=False):
    perfil_snapshot = dict(st.session_state.perfil)
    colunas = st.columns(4)
    for i, (traco, cfg) in enumerate(motor.TRACOS.items()):
        opcoes = cfg.get("opcoes") or []
        if not opcoes:
            continue
        atual = perfil_snapshot.get(traco, opcoes[0])
        if atual not in opcoes:
            atual = opcoes[0]
        chave_widget = f"traco_{traco}"
        kwargs = {} if chave_widget in st.session_state else {"index": opcoes.index(atual)}
        with colunas[i % 4]:
            st.session_state.perfil[traco] = st.radio(
                cfg["label"], opcoes, key=chave_widget, **kwargs)
    st.markdown("**Perfil em uso:** "
                + "  ".join(f"`{k}: {v}`" for k, v in st.session_state.perfil.items()))

# ---------------------------------------------------------------------------
# rankings (checklist fixo, ordem = forca final)
# ---------------------------------------------------------------------------
if rosto_recortado is None:
    st.caption("Envie uma selfie para ver os rankings.")
else:
    for aba in abas_ativas:
        categoria, rotulo = ABAS[aba]
        st.markdown("---")
        st.subheader(f"Ranking de traços - {rotulo}")
        if genero:
            st.caption(f"Filtro: {ROTULOS_GENERO[gen_chave][1]}")

        itens = motor_detalhe.ranquear_detalhado(
            st.session_state.perfil, pessoas, categoria=categoria, genero=genero,
            ordem=ORDEM, boost=BOOST)

        itens, ausentes = filtrar_fotos(itens)
        if ausentes:
            nomes = ", ".join(ausentes)
            st.warning(f"⚠️ {len(ausentes)} foto(s) fora do ranking por não existirem "
                       f"em disco: {nomes}. Rode `python organizar_catalogo.py --aplicar`.")

        ocultos = [x for x in itens if x[1] < corte]
        itens = [x for x in itens if x[1] >= corte]
        if ocultos:
            st.caption(f"{len(ocultos)} candidato(s) abaixo do corte de {corte}% "
                       f"ocultados (o mais forte: {ocultos[0][0]['nome']}, "
                       f"~{ocultos[0][1]:.0f}%).")

        if not itens:
            st.info("Nenhum candidato acima do corte para esse filtro.")
            continue

        cards = itens[:5]
        cols = st.columns(len(cards))
        for i, (entrada, score, comp) in enumerate(cards):
            with cols[i]:
                st.image(caminho_foto(entrada), use_container_width=True)
                medalha = {1: "1º", 2: "2º", 3: "3º"}.get(i + 1, f"{i + 1}º")
                st.markdown(f"**{medalha} - {entrada['nome']}**")
                st.caption(entrada["origem"])
                total = len(comp["detalhes"])
                st.markdown(f"**✔ {comp['n_iguais']}/{total} traços iguais**")
                iguais = motor_detalhe.lista_por_status(comp, "igual")
                parecidos = motor_detalhe.lista_por_status(comp, "adjacente")
                diferentes = motor_detalhe.lista_por_status(comp, "diferente")
                if iguais:
                    st.markdown("**Igual:** " + ", ".join(iguais))
                if parecidos:
                    st.markdown("**≈ Parecido:** " + ", ".join(parecidos))
                if diferentes:
                    st.markdown("**✘ Difere:** " + ", ".join(diferentes))
                pen = motor_detalhe.texto_penalidades(comp)
                if pen:
                    st.markdown(f"**⚠️ Penalidade:** {pen}")
                pct = max(0.0, min(float(score), 100.0))
                st.progress(pct / 100.0, text=f"~{pct:.0f}%")

        with st.expander("Ver todos os pontos, traço a traço"):
            st.markdown(motor_detalhe.tabela_markdown(itens[:10]))
            st.caption("✔ igual · ≈ vizinho (40%) · ✘ diferente · – sem dado. "
                       + motor_detalhe.resumo_regras(BOOST))

        try:
            png = io.BytesIO()
            quadro.gerar_quadro(rosto_recortado, itens[:5], png,
                                aba=aba, motor_rotulo="checklist",
                                perfil=st.session_state.perfil,
                                ordem=ORDEM, boost=BOOST)
            st.download_button(f"Baixar quadro - {rotulo}",
                               data=png.getvalue(),
                               file_name=f"quem_eu_lembro_checklist_{aba}.png",
                               mime="image/png", key=f"download_{aba}",
                               use_container_width=True)
        except Exception as exc:
            st.error(f"Não consegui gerar o quadro de {rotulo}: {exc}")

    # -----------------------------------------------------------------------
    # faixa experimental: semelhanca visual (imagem unica, separada)
    # -----------------------------------------------------------------------
    with st.expander("🔬 Semelhança visual (experimental, imagem única)", expanded=False):
        st.caption("Motor independente: compara a foto recortada com cada rosto por "
                   "descritor de imagem (HOG + cor + DCT). Não usa os traços e não é "
                   "calibrado. Mostrado só como referência visual.")
        chave_desc = f"desc_{foto_id}"
        if chave_desc not in st.session_state:
            try:
                st.session_state[chave_desc] = motor_visual.descritor_de_pil(rosto_recortado)
            except Exception as exc:
                st.session_state[chave_desc] = None
                st.warning(f"Descritor indisponível: {exc}")
        desc = st.session_state[chave_desc]
        if desc is not None:
            pares = motor_visual.ranquear(desc, pessoas, categoria=None, genero=genero)
            pares, _ = filtrar_fotos([(e, s) for e, s in pares])
            top = pares[:5]
            if top:
                vcols = st.columns(len(top))
                for i, (entrada, score) in enumerate(top):
                    with vcols[i]:
                        st.image(caminho_foto(entrada), use_container_width=True)
                        st.markdown(f"**{i+1}º - {entrada['nome']}**")
                        st.caption(f"~{max(0.0, min(float(score), 100.0)):.0f}%")
            else:
                st.info("Sem candidatos com foto disponível.")