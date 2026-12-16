"""Identidade visual da Calculadora da Reforma (mesma família do Dispersio PDF, Convergio, Instantia e Ratio).

Marca: uma nota fiscal em vidro sobre o fundo índigo, com o selo "%" em dourado (o tributo calculado).
Gera: logo.png (1024), reforma.png (256), reforma.ico (16–256) e as imagens do instalador.
Requer: pip install cairocffi pillow
"""
import math
import os

import cairocffi as cairo
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
S = 1024


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def desenhar(size=S):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    cr.scale(size / S, size / S)

    # fundo índigo arredondado
    rrect(cr, 56, 56, 912, 912, 210)
    cr.save()
    cr.clip_preserve()
    g = cairo.LinearGradient(56, 56, 968, 968)
    g.add_color_stop_rgb(0, 24 / 255, 16 / 255, 70 / 255)
    g.add_color_stop_rgb(1, 70 / 255, 38 / 255, 176 / 255)
    cr.set_source(g)
    cr.fill()
    rg = cairo.RadialGradient(512, 450, 0, 512, 450, 560)
    rg.add_color_stop_rgba(0, 124 / 255, 58 / 255, 237 / 255, 0.85)
    rg.add_color_stop_rgba(1, 124 / 255, 58 / 255, 237 / 255, 0)
    cr.set_source(rg)
    cr.paint()
    topo = cairo.LinearGradient(0, 56, 0, 968)
    topo.add_color_stop_rgba(0, 1, 1, 1, 0.14)
    topo.add_color_stop_rgba(0.45, 1, 1, 1, 0)
    cr.set_source(topo)
    cr.paint()
    cr.restore()
    rrect(cr, 58, 58, 908, 908, 208)
    cr.set_source_rgba(1, 1, 1, 0.18)
    cr.set_line_width(5)
    cr.stroke()

    # sombra da nota
    for i in range(14):
        rrect(cr, 262 - i * 2, 212 + 30 - i * 2 + 10, 440 + i * 4, 600 + i * 4, 56 + i)
        cr.set_source_rgba(6 / 255, 3 / 255, 30 / 255, 0.035)
        cr.fill()

    # nota fiscal (vidro) com borda serrilhada embaixo
    x0, y0, w, h = 262, 196, 440, 610
    cr.move_to(x0 + 52, y0)
    cr.line_to(x0 + w - 52, y0)
    cr.arc(x0 + w - 52, y0 + 52, 52, -math.pi / 2, 0)
    cr.line_to(x0 + w, y0 + h)
    dentes = 7
    passo = w / dentes
    for k in range(dentes):
        xa = x0 + w - k * passo
        cr.line_to(xa - passo / 2, y0 + h - 34)
        cr.line_to(xa - passo, y0 + h)
    cr.line_to(x0, y0 + 52)
    cr.arc(x0 + 52, y0 + 52, 52, math.pi, 3 * math.pi / 2)
    cr.close_path()
    vidro = cairo.LinearGradient(x0, y0, x0 + w, y0 + h)
    vidro.add_color_stop_rgba(0, 1, 1, 1, 0.96)
    vidro.add_color_stop_rgba(1, 226 / 255, 216 / 255, 1, 0.90)
    cr.set_source(vidro)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, 0.9)
    cr.set_line_width(4)
    cr.stroke()

    # linhas do documento
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i, (comp, alpha) in enumerate(((300, 0.85), (240, 0.45), (280, 0.45), (180, 0.45))):
        y = y0 + 110 + i * 70
        cr.move_to(x0 + 70, y)
        cr.line_to(x0 + 70 + comp, y)
        cr.set_source_rgba(70 / 255, 38 / 255, 176 / 255, alpha)
        cr.set_line_width(30 if i == 0 else 22)
        cr.stroke()

    # selo dourado com %
    cx, cy, r = 690, 690, 168
    for i in range(18):
        cr.arc(cx, cy + 14, r + 18 - i, 0, 2 * math.pi)
        cr.set_source_rgba(20 / 255, 8 / 255, 40 / 255, 0.03)
        cr.fill()
    ouro = cairo.LinearGradient(cx - r, cy - r, cx + r, cy + r)
    ouro.add_color_stop_rgb(0, 1, 206 / 255, 110 / 255)
    ouro.add_color_stop_rgb(1, 238 / 255, 140 / 255, 20 / 255)
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.set_source(ouro)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, 0.55)
    cr.set_line_width(6)
    cr.stroke()
    # símbolo %
    cr.set_source_rgb(58 / 255, 26 / 255, 120 / 255)
    cr.set_line_width(30)
    cr.move_to(cx + 62, cy - 72)
    cr.line_to(cx - 62, cy + 72)
    cr.stroke()
    for dx, dy in ((-52, -50), (52, 50)):
        cr.arc(cx + dx, cy + dy, 30, 0, 2 * math.pi)
        cr.set_line_width(22)
        cr.stroke()
    surf.flush()
    return Image.frombuffer("RGBA", (size, size), bytes(surf.get_data()), "raw", "BGRA", 0, 1)


def wizard(w, h, nome):
    """Imagens laterais/pequenas do instalador (BMP)."""
    base = Image.new("RGB", (w, h), (40, 26, 110))
    ic = desenhar(512).resize((int(min(w, h) * 0.8),) * 2, Image.LANCZOS)
    fundo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(a + (b - a) * t) for a, b in zip((42, 27, 110), (109, 60, 240)))
        Image.Image.paste(fundo, c + (255,), (0, y, w, y + 1))
    fundo.alpha_composite(ic, ((w - ic.width) // 2, (h - ic.height) // 2 if h < 120 else h // 5))
    base.paste(fundo.convert("RGB"))
    base.save(os.path.join(AQUI, nome))


if __name__ == "__main__":
    logo = desenhar(1024)
    logo.save(os.path.join(AQUI, "logo.png"))
    logo.resize((256, 256), Image.LANCZOS).save(os.path.join(AQUI, "reforma.png"))
    logo.save(os.path.join(AQUI, "reforma.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                                     (128, 128), (256, 256)])
    wizard(164, 314, "wizard.bmp")
    wizard(55, 58, "wizard_small.bmp")
    print("ícones gerados")
