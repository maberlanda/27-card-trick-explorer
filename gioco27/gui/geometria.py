"""Posizione della finestra principale: salvataggio e ripristino sicuri."""
import sys
import re
import tkinter as tk

_GEOMETRIA = re.compile(r"^(\d+)x(\d+)(?:([+-])(-?\d+)([+-])(-?\d+))?$")

#: parte della barra del titolo che deve restare afferrabile
_MARGINE = 80


def geometria_visibile(testo, schermo):
    """`testo` se la finestra cade nello schermo, altrimenti solo la dimensione.

    `schermo` = (x, y, larghezza, altezza) dell'area virtuale, che con piu'
    monitor puo' cominciare a coordinate negative. Un monitor scollegato non
    deve lasciare la finestra dove nessuno puo' raggiungerla.
    """
    m = _GEOMETRIA.match(testo)
    if m is None:
        return None
    larghezza, altezza = int(m[1]), int(m[2])
    dimensione = f"{larghezza}x{altezza}"
    if m[3] is None:
        return testo
    sx, sy, sl, sa = schermo
    # «-8» in Tk significa 8 pixel dal bordo opposto; «+-8» coordinata negativa.
    x = int(m[4]) if m[3] == "+" else sx + sl - larghezza - int(m[4])
    y = int(m[6]) if m[5] == "+" else sy + sa - altezza - int(m[6])
    raggiungibile = (x + larghezza >= sx + _MARGINE and x <= sx + sl - _MARGINE
                     and y >= sy - 40 and y <= sy + sa - _MARGINE)
    return testo if raggiungibile else dimensione


def massimizzata(finestra):
    try:
        if finestra.state() == "zoomed":
            return True
        return bool(int(finestra.attributes("-zoomed")))       # X11
    except (tk.TclError, AttributeError, TypeError, ValueError):
        return False


def massimizza(finestra):
    try:
        finestra.state("zoomed")
    except tk.TclError:
        try:
            finestra.attributes("-zoomed", True)
        except tk.TclError:
            pass


def _aree_windows():
    """Aree di lavoro in coordinate dello stesso processo Tk (primaria per prima)."""
    import ctypes as c
    from ctypes import wintypes as w

    class Info(c.Structure):
        _fields_ = [("size", w.DWORD), ("monitor", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]

    user = c.windll.user32
    aree = []

    @c.WINFUNCTYPE(w.BOOL, w.HANDLE, w.HDC, c.POINTER(w.RECT), w.LPARAM)
    def aggiungi(monitor, dc, rettangolo, dati):
        info = Info()
        info.size = c.sizeof(info)
        if user.GetMonitorInfoW(w.HANDLE(monitor), c.byref(info)):
            r = info.work
            aree.insert(0 if info.flags & 1 else len(aree),
                        (r.left, r.top, r.right - r.left, r.bottom - r.top))
        return True

    if not user.EnumDisplayMonitors(None, None, aggiungi, 0):
        return []
    return aree


def _colloca(testo, schermo, aree, bordi):
    m = _GEOMETRIA.fullmatch(testo)
    if not m:
        return None
    w, h = int(m[1]), int(m[2])
    sx, sy, sw, sh = schermo
    x, y = aree[0][:2]
    if m[3]:
        x = int(m[4]) if m[3] == "+" else sx + sw - w - int(m[4])
        y = int(m[6]) if m[5] == "+" else sy + sh - h - int(m[6])

    def barra(area):
        a, b, l, t = area
        return max(0, min(x + w, a + l) - max(x, a)) if b <= y <= b + t - 32 else 0

    area = max(aree, key=barra)
    if barra(area) < _MARGINE:
        area = aree[0]
        x, y = area[:2]
    a, b, l, t = area
    w, h = max(1, min(w, l - bordi[0])), max(1, min(h, t - bordi[1]))
    x, y = max(a, min(x, a + l - w - bordi[0])), max(b, min(y, b + t - h - bordi[1]))
    return f"{w}x{h}+{x}+{y}"


def _normale(finestra, evento):
    if evento.widget is finestra and finestra.state() == "normal" and not massimizzata(finestra):
        finestra._ultima_normale = finestra.geometry()


def ripristina(finestra, cfg):
    finestra.bind("<Configure>", lambda e: _normale(finestra, e), add="+")
    geometria = cfg.get("window_geometry")
    if geometria:
        try:
            schermo = (finestra.winfo_vrootx(), finestra.winfo_vrooty(),
                       finestra.winfo_vrootwidth(), finestra.winfo_vrootheight())
            aree = _aree_windows() if sys.platform == "win32" else []
            if aree:
                from ctypes import windll
                metrica = windll.user32.GetSystemMetrics
                bordo = 2 * (metrica(32) + metrica(92))
                geometria = _colloca(geometria, schermo, aree, (bordo, bordo + metrica(4)))
            else:
                geometria = geometria_visibile(geometria, schermo)
            if geometria:
                finestra.geometry(geometria)
                finestra._ultima_normale = geometria
        except tk.TclError:
            pass
    if cfg.get("window_zoomed", False):
        massimizza(finestra)


def ricorda(finestra, cfg):
    """Da massimizzata si conserva la geometria normale precedente."""
    if massimizzata(finestra):
        if isinstance(getattr(finestra, "_ultima_normale", None), str):
            cfg["window_geometry"] = finestra._ultima_normale
        cfg["window_zoomed"] = True
        return
    cfg["window_geometry"] = finestra.geometry()
    if cfg.get("window_zoomed", False):
        cfg["window_zoomed"] = False
