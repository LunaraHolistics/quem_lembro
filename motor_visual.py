# -*- coding: utf-8 -*-
"""Motor visual de semelhanca (Fase 2) - descritor de rosto + cosseno.

Como funciona (versao local, sem dependencias pesadas):

1. O recorte do rosto (760x760) e reduzido para 96x96.
2. Extraimos 3 familias de caracteristicas:
     - HOG-lite: histogramas de gradientes em orientacoes (estrutura do
       rosto: mandibula, olhos, boca) ................. peso 0.45
     - histograma de cor no espaco LAB (tom de pele,
       cor de cabelo) .................................. peso 0.25
     - DCT 16x16 (geometria geral/sombreamento) ........ peso 0.30
3. Cada bloco e normalizado (L2) e concatenado num vetor so (dim 1000).
4. A semelhanca entre duas pessoas e o cosseno entre os vetores, mapeado
   para um indice 0-100 com calibracao preliminar:
       indice = (cosseno - 0.50) / 0.45, cortado em [0, 1].

Limitacoes honestas: nao e reconhecimento facial nem identidade; a
calibracao e heuristica. Em producao, troque `descritor()` por embeddings
ArcFace/FaceNet (mesma interface) e mantenha o resto do pipeline.
"""
import cv2
import numpy as np

TAM = 96
PESO_HOG = 0.45
PESO_COR = 0.25
PESO_DCT = 0.30
COS_MIN = 0.40   # cosseno -> indice 0   (medido no conjunto atual)
COS_MAX = 0.78   # cosseno -> indice 100 (calibracao preliminar)
METODO = "visual_v1"


def _hog_lite(gray):
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    bins = (ang // 20).astype(np.int32) % 18          # 18 orientacoes
    cel, lados = 16, TAM // 16                        # celulas 16x16
    blocos = []
    for cy in range(lados):
        for cx in range(lados):
            m = mag[cy * cel:(cy + 1) * cel, cx * cel:(cx + 1) * cel]
            b = bins[cy * cel:(cy + 1) * cel, cx * cel:(cx + 1) * cel]
            blocos.append(np.bincount(b.ravel(), weights=m.ravel(),
                                      minlength=18))
    hog = np.concatenate(blocos)
    return hog / (np.linalg.norm(hog) + 1e-9)


def _cor(lab):
    partes = []
    for ch in range(3):
        h = cv2.calcHist([lab], [ch], None, [32], [0, 256]).flatten()
        partes.append(h / (h.sum() + 1e-9))
    cor = np.concatenate(partes)
    return cor / (np.linalg.norm(cor) + 1e-9)


def _dct(gray):
    f = gray.astype(np.float32) / 255.0
    d = cv2.dct(f)[:16, :16].flatten()
    d = (d - d.mean()) / (d.std() + 1e-9)
    return d / (np.linalg.norm(d) + 1e-9)


def descritor(imagem_bgr):
    """Recebe um recorte de rosto (numpy BGR) e devolve o vetor (float32)."""
    img = cv2.resize(imagem_bgr, (TAM, TAM), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    vet = np.concatenate([
        PESO_HOG * _hog_lite(gray),
        PESO_COR * _cor(lab),
        PESO_DCT * _dct(gray),
    ])
    return vet.astype(np.float32)


def descritor_de_pil(imagem_pil):
    """Versao de conveniencia para PIL.Image (app/Streamlit)."""
    import numpy as _np
    return descritor(_np.array(imagem_pil.convert("RGB"))[:, :, ::-1])


def cosseno(a, b):
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def indice(coss):
    """Converte cosseno [-1,1] em indice 0-100 (calibracao preliminar)."""
    return int(round(np.clip((coss - COS_MIN) / (COS_MAX - COS_MIN), 0, 1) * 100))


def ranquear(descritor_usuario, pessoas, categoria=None, genero=None):
    """Ordena as pessoas do banco por semelhanca visual.

    pessoas: lista vinda de banco.listar_pessoas (com chave 'descritor').
    Devolve lista de (entrada, indice_0_100) decrescente.
    """
    itens = [p for p in pessoas
             if (categoria is None or p["categoria"] == categoria)
             and (genero is None or p["genero"] == genero)
             and "descritor" in p]
    lista = []
    for p in itens:
        cos = cosseno(descritor_usuario, p["descritor"])
        lista.append((p, indice(cos)))
    lista.sort(key=lambda par: -par[1])
    return lista
