# -*- coding: utf-8 -*-
"""Recorte de rosto com OpenCV para a selfie enviada pelo usuario.

Usa o classificador Haar frontal; se nenhum rosto for detectado, devolve um
recorte central quadrado como fallback.
"""
import numpy as np
import cv2
from PIL import Image

CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
TAM_SAIDA = 760


def recortar_rosto(imagem_pil, multiplicador=1.75):
    """Recebe PIL.Image e devolve (PIL.Image quadrada com o rosto, rosto_detectado: bool)."""
    img = np.array(imagem_pil.convert("RGB"))
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape[:2]

    faces = CASCADE.detectMultiScale(
        gray, scaleFactor=1.08, minNeighbors=6,
        minSize=(max(40, int(w * 0.06)), max(40, int(w * 0.06))),
    )

    if len(faces):
        x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
        cx, cy = x + fw / 2.0, y + fh / 2.0
        lado = max(fw, fh) * multiplicador
        cy -= lado * 0.05  # inclui um pouco da testa
        detectado = True
    else:
        # fallback: recorte central quadrado
        lado = min(w, h) * 0.9
        cx, cy = w / 2.0, h * 0.42
        detectado = False

    x0 = int(max(0, min(cx - lado / 2, w - lado)))
    y0 = int(max(0, min(cy - lado / 2, h - lado)))
    lado = int(lado)
    recorte = img[y0:y0 + lado, x0:x0 + lado]
    recorte = cv2.resize(recorte, (TAM_SAIDA, TAM_SAIDA), interpolation=cv2.INTER_AREA)
    return Image.fromarray(recorte), detectado
