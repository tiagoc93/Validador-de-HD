#!/usr/bin/env python3
"""
Validador de Dispositivos de Armazenamento — Interface Gráfica PyQt5
HD · SSD · Pendrive · Cartão SD

Instalação:
    pip install PyQt5 psutil

Execução:
    python validar_dispositivo_gui.py
"""

import os, sys, time, shutil, platform, struct, math
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QListWidget, QListWidgetItem, QFrame,
    QProgressBar, QCheckBox, QSplitter, QScrollArea, QGroupBox,
    QSizePolicy, QStackedWidget, QGraphicsDropShadowEffect,
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation,
    QEasingCurve, QRect, QSize, pyqtProperty,
)
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QBrush, QFont, QFontDatabase,
    QPalette, QLinearGradient, QRadialGradient, QPixmap, QIcon,
)

try:
    import psutil
    PSUTIL_DISPONIVEL = True
except ImportError:
    PSUTIL_DISPONIVEL = False

# ══════════════════════════════════════════════════════════════════════════════
#  PALETA DE CORES
# ══════════════════════════════════════════════════════════════════════════════
C = {
    "bg":          "#0D0F14",
    "bg2":         "#13161E",
    "bg3":         "#1A1E2A",
    "border":      "#252A38",
    "border2":     "#2E3448",
    "accent":      "#00D4FF",
    "accent2":     "#0099BB",
    "green":       "#00FF9C",
    "yellow":      "#FFD600",
    "red":         "#FF3B5C",
    "text":        "#E8EAF0",
    "text2":       "#8892A4",
    "text3":       "#4A5568",
    "card":        "#161B28",
}

# ══════════════════════════════════════════════════════════════════════════════
#  LÓGICA DE BACKEND (sem dependência de UI)
# ══════════════════════════════════════════════════════════════════════════════
def formatar_tamanho(b, d=2):
    if b == 0: return "0 B"
    for u in ["B","KB","MB","GB","TB","PB"]:
        if b < 1024: return f"{b:.{d}f} {u}"
        b /= 1024
    return f"{b:.{d}f} PB"

def bytes_gb(b): return b / (1024**3)

def listar_dispositivos():
    devs = []
    if PSUTIL_DISPONIVEL:
        for p in psutil.disk_partitions(all=False):
            try:
                u = psutil.disk_usage(p.mountpoint)
                devs.append({"caminho": p.mountpoint, "dispositivo": p.device,
                              "fstype": p.fstype, "total": u.total,
                              "usado": u.used, "livre": u.free, "percentual": u.percent})
            except: pass
    else:
        if platform.system() == "Windows":
            import ctypes
            bm = ctypes.windll.kernel32.GetLogicalDrives()
            for l in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                if bm & 1:
                    c = f"{l}:\\"
                    try:
                        t,u,f = shutil.disk_usage(c)
                        devs.append({"caminho":c,"dispositivo":c,"fstype":"N/A",
                                     "total":t,"usado":u,"livre":f,"percentual":(u/t*100)if t else 0})
                    except: pass
                bm >>= 1
        else:
            try:
                with open("/proc/mounts") as f:
                    for l in f:
                        p = l.split()
                        if len(p)>=2 and p[1].startswith("/"):
                            try:
                                t,u,fr = shutil.disk_usage(p[1])
                                devs.append({"caminho":p[1],"dispositivo":p[0],
                                             "fstype":p[2] if len(p)>2 else "N/A",
                                             "total":t,"usado":u,"livre":fr,
                                             "percentual":(u/t*100) if t else 0})
                            except: pass
            except: pass
    return devs

def analisar_capacidade(total):
    gb_real    = bytes_gb(total)
    gb_dec     = total / 1e9
    comuns     = [2,4,8,16,32,64,128,256,512,1000,2000,4000,6000,8000,10000,12000,16000]
    anunciado  = min(comuns, key=lambda x: abs(x-gb_dec))
    diff_pct   = abs(gb_dec - anunciado) / anunciado * 100
    if diff_pct <= 8:
        status,nivel = "OK","green"
        msg = "Capacidade dentro do esperado (diferença normal binário/decimal)."
    elif diff_pct <= 15:
        status,nivel = "ATENÇÃO","yellow"
        msg = f"Diferença de {diff_pct:.1f}% — ligeiramente acima do normal."
    else:
        status,nivel = "SUSPEITO","red"
        msg = f"Diferença de {diff_pct:.1f}% — possível fraude de capacidade!"
    return {"gb_binario":gb_real,"gb_decimal":gb_dec,"tamanho_anunciado":anunciado,
            "diferenca_pct":diff_pct,"status":status,"nivel":nivel,"mensagem":msg}

def teste_velocidade(caminho, tamanho_mb=64, progress_cb=None):
    arq = os.path.join(caminho, "_validacao_temp_.bin")
    bloco = b"\x00" * (1024*1024)
    res = {"escrita_mbs":0.0,"leitura_mbs":0.0,"erro":None}
    try:
        t0 = time.perf_counter()
        with open(arq,"wb") as f:
            for i in range(tamanho_mb):
                f.write(bloco)
                if progress_cb: progress_cb(int((i+1)/tamanho_mb*50))
            f.flush(); os.fsync(f.fileno())
        res["escrita_mbs"] = tamanho_mb / (time.perf_counter()-t0)

        t0 = time.perf_counter()
        with open(arq,"rb") as f:
            i = 0
            while f.read(1024*1024):
                i+=1
                if progress_cb: progress_cb(50 + int(i/tamanho_mb*50))
        res["leitura_mbs"] = tamanho_mb / (time.perf_counter()-t0)
    except PermissionError:
        res["erro"] = "Sem permissão de escrita."
    except OSError as e:
        res["erro"] = str(e)
    finally:
        if os.path.exists(arq): os.remove(arq)
    return res

def classificar_velocidade(e, l):
    m = (e+l)/2
    if m>=400: return "SSD NVMe / Alta Performance"
    if m>=100: return "SSD SATA / HD Rápido"
    if m>=40:  return "HD Interno / SSD Externo"
    if m>=15:  return "HD Externo / Pendrive USB 3.0"
    if m>=5:   return "Pendrive USB 2.0 / SD Card"
    return "Pendrive Lento / SD Card Antigo"

def teste_integridade(caminho, amostras=8, mb=4, progress_cb=None):
    livre = shutil.disk_usage(caminho).free
    bloco = mb*1024*1024
    if livre < bloco*amostras*2:
        return {"ok":None,"erro":"Espaço livre insuficiente."}
    arqs, pads, falhas = [], [], 0
    try:
        for i in range(amostras):
            pad = struct.pack(">I",0xDEAD0000+i)*(bloco//4)
            n = os.path.join(caminho,f"_val_integ_{i:03d}_.bin")
            with open(n,"wb") as f: f.write(pad)
            arqs.append(n); pads.append(pad)
            if progress_cb: progress_cb(int((i+1)/amostras*50))
        for i,(n,pad) in enumerate(zip(arqs,pads)):
            with open(n,"rb") as f: lido=f.read()
            if lido!=pad: falhas+=1
            if progress_cb: progress_cb(50+int((i+1)/amostras*50))
        return {"ok":falhas==0,"falhas":falhas,"total":amostras,"erro":None}
    except PermissionError:
        return {"ok":None,"erro":"Sem permissão de escrita."}
    except OSError as e:
        return {"ok":None,"erro":str(e)}
    finally:
        for a in arqs:
            try: os.remove(a)
            except: pass

# ══════════════════════════════════════════════════════════════════════════════
#  WORKERS (QThread)
# ══════════════════════════════════════════════════════════════════════════════
class WorkerValidar(QThread):
    progresso     = pyqtSignal(int, str)
    resultado_vel = pyqtSignal(dict)
    resultado_int = pyqtSignal(dict)
    concluido     = pyqtSignal()

    def __init__(self, caminho, fazer_vel=True, fazer_int=False):
        super().__init__()
        self.caminho   = caminho
        self.fazer_vel = fazer_vel
        self.fazer_int = fazer_int

    def run(self):
        if self.fazer_vel:
            self.progresso.emit(5, "Testando velocidade de escrita/leitura…")
            livre = shutil.disk_usage(self.caminho).free
            if livre < 70*1024*1024:
                self.resultado_vel.emit({"erro":"Espaço livre insuficiente (< 70 MB)."})
            else:
                def cb(v): self.progresso.emit(5 + int(v*0.45), "Testando velocidade…")
                r = teste_velocidade(self.caminho, 64, cb)
                self.resultado_vel.emit(r)

        if self.fazer_int:
            self.progresso.emit(55, "Testando integridade (fake-flash detection)…")
            def cb(v): self.progresso.emit(55 + int(v*0.43), "Testando integridade…")
            r = teste_integridade(self.caminho, progress_cb=cb)
            self.resultado_int.emit(r)

        self.progresso.emit(100, "Concluído.")
        self.concluido.emit()

# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET: GRÁFICO CIRCULAR DE USO
# ══════════════════════════════════════════════════════════════════════════════
class GraficoCircular(QWidget):
    def __init__(self, percent=0, parent=None):
        super().__init__(parent)
        self._percent = percent
        self._anim_percent = 0.0
        self.setFixedSize(130, 130)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animar)
        self._timer.start(16)

    def set_percent(self, v):
        self._percent = v

    def _animar(self):
        if abs(self._anim_percent - self._percent) > 0.5:
            self._anim_percent += (self._percent - self._anim_percent) * 0.08
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w//2, h//2
        r = min(w,h)//2 - 10

        # fundo do arco
        pen = QPen(QColor(C["border2"]), 10)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawEllipse(cx-r, cy-r, r*2, r*2)

        # arco preenchido
        pct = self._anim_percent
        cor = QColor(C["red"]) if pct>85 else QColor(C["yellow"]) if pct>60 else QColor(C["accent"])
        pen2 = QPen(cor, 10)
        pen2.setCapStyle(Qt.RoundCap)
        p.setPen(pen2)
        span = int(-pct / 100 * 5760)
        p.drawArc(cx-r, cy-r, r*2, r*2, 90*16, span)

        # texto central
        p.setPen(QColor(C["text"]))
        f = QFont("Consolas", 16, QFont.Bold)
        p.setFont(f)
        p.drawText(QRect(0,0,w,h), Qt.AlignCenter, f"{int(pct)}%")

# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET: BARRA DE VELOCIDADE
# ══════════════════════════════════════════════════════════════════════════════
class BarraVelocidade(QWidget):
    def __init__(self, label, max_val=600, parent=None):
        super().__init__(parent)
        self.label   = label
        self.max_val = max_val
        self._val    = 0
        self._aval   = 0
        self.setFixedHeight(52)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animar)
        self._timer.start(16)

    def set_val(self, v):
        self._val = min(v, self.max_val)

    def _animar(self):
        if abs(self._aval - self._val) > 0.3:
            self._aval += (self._val - self._aval) * 0.07
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # label
        p.setPen(QColor(C["text2"]))
        p.setFont(QFont("Consolas", 9))
        p.drawText(0, 0, w, 18, Qt.AlignLeft | Qt.AlignVCenter, self.label)

        # barra de fundo
        bx, by, bw, bh = 0, 22, w, 18
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["border2"]))
        p.drawRoundedRect(bx, by, bw, bh, 4, 4)

        # barra preenchida com gradiente
        ratio = self._aval / self.max_val
        fill_w = int(bw * ratio)
        if fill_w > 4:
            cor1 = QColor(C["accent"])
            cor2 = QColor(C["green"])
            grad = QLinearGradient(bx, 0, bx+fill_w, 0)
            grad.setColorAt(0, cor1)
            grad.setColorAt(1, cor2)
            p.setBrush(grad)
            p.drawRoundedRect(bx, by, fill_w, bh, 4, 4)

        # valor
        p.setPen(QColor(C["text"]))
        p.setFont(QFont("Consolas", 9, QFont.Bold))
        p.drawText(bx, by, bw-4, bh, Qt.AlignRight | Qt.AlignVCenter,
                   f"{self._aval:.1f} MB/s")

# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET: CARD DE INFORMAÇÃO
# ══════════════════════════════════════════════════════════════════════════════
class CardInfo(QFrame):
    def __init__(self, icone, titulo, valor="—", cor=None, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border']};
                border-radius: 10px;
            }}
        """)
        self.setMinimumHeight(80)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        h = QHBoxLayout()
        h.setSpacing(8)
        ico = QLabel(icone)
        ico.setFont(QFont("Segoe UI Emoji", 16))
        h.addWidget(ico)
        t = QLabel(titulo)
        t.setStyleSheet(f"color:{C['text2']}; font:10px 'Consolas'; background:transparent; border:none;")
        h.addWidget(t)
        h.addStretch()
        lay.addLayout(h)

        self.val_label = QLabel(valor)
        c = cor or C["text"]
        self.val_label.setStyleSheet(f"color:{c}; font:bold 15px 'Consolas'; background:transparent; border:none;")
        lay.addWidget(self.val_label)

    def set_valor(self, v, cor=None):
        self.val_label.setText(v)
        c = cor or C["text"]
        self.val_label.setStyleSheet(f"color:{c}; font:bold 15px 'Consolas'; background:transparent; border:none;")

# ══════════════════════════════════════════════════════════════════════════════
#  PAINEL DE RESULTADO
# ══════════════════════════════════════════════════════════════════════════════
class PainelResultado(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"background:{C['bg2']}; border-radius:12px;")
        main = QVBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(16)

        # ── Título do dispositivo ──
        self.lbl_titulo = QLabel("Selecione um dispositivo")
        self.lbl_titulo.setStyleSheet(f"color:{C['text']}; font:bold 18px 'Consolas';")
        self.lbl_titulo.setAlignment(Qt.AlignLeft)
        main.addWidget(self.lbl_titulo)

        self.lbl_sub = QLabel("")
        self.lbl_sub.setStyleSheet(f"color:{C['text2']}; font:11px 'Consolas';")
        main.addWidget(self.lbl_sub)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"color:{C['border']};")
        main.addWidget(sep)

        # ── Cards superiores ──
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(12)
        self.card_total  = CardInfo("💾", "Capacidade Total")
        self.card_usado  = CardInfo("📊", "Usado")
        self.card_livre  = CardInfo("✨", "Livre")
        self.card_status = CardInfo("🔍", "Status Capacidade")
        for c in [self.card_total, self.card_usado, self.card_livre, self.card_status]:
            cards_layout.addWidget(c)
        main.addLayout(cards_layout)

        # ── Gráfico + info extra ──
        mid = QHBoxLayout()
        mid.setSpacing(20)

        # Gráfico circular
        circ_box = QVBoxLayout()
        circ_box.setAlignment(Qt.AlignCenter)
        self.grafico = GraficoCircular(0)
        circ_box.addWidget(self.grafico, 0, Qt.AlignCenter)
        lbl_uso = QLabel("USO DO DISCO")
        lbl_uso.setStyleSheet(f"color:{C['text3']}; font:9px 'Consolas'; letter-spacing:2px;")
        lbl_uso.setAlignment(Qt.AlignCenter)
        circ_box.addWidget(lbl_uso)
        mid.addLayout(circ_box)

        # Detalhes técnicos
        det_box = QVBoxLayout()
        det_box.setSpacing(8)
        self.card_bin    = CardInfo("🖥️",  "Tamanho (SO/Binário)")
        self.card_dec    = CardInfo("🏭", "Tamanho (Fabricante/Decimal)")
        self.card_diff   = CardInfo("📐", "Diferença Binário/Decimal")
        self.card_fstype = CardInfo("🗂️",  "Sistema de Arquivos")
        for c in [self.card_bin, self.card_dec, self.card_diff, self.card_fstype]:
            det_box.addWidget(c)
        mid.addLayout(det_box, 1)
        main.addLayout(mid)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.HLine)
        sep2.setStyleSheet(f"color:{C['border']};")
        main.addWidget(sep2)

        # ── Velocidade ──
        lbl_vel = QLabel("⚡  VELOCIDADE SEQUENCIAL")
        lbl_vel.setStyleSheet(f"color:{C['text2']}; font:bold 11px 'Consolas'; letter-spacing:1px;")
        main.addWidget(lbl_vel)

        vel_box = QVBoxLayout()
        vel_box.setSpacing(6)
        self.barra_escrita = BarraVelocidade("ESCRITA")
        self.barra_leitura = BarraVelocidade("LEITURA")
        vel_box.addWidget(self.barra_escrita)
        vel_box.addWidget(self.barra_leitura)
        main.addLayout(vel_box)

        self.card_tipo = CardInfo("🏷️", "Tipo Estimado do Dispositivo")
        main.addWidget(self.card_tipo)

        # ── Integridade ──
        sep3 = QFrame(); sep3.setFrameShape(QFrame.HLine)
        sep3.setStyleSheet(f"color:{C['border']};")
        main.addWidget(sep3)

        lbl_int = QLabel("🔬  INTEGRIDADE (FAKE-FLASH DETECTION)")
        lbl_int.setStyleSheet(f"color:{C['text2']}; font:bold 11px 'Consolas'; letter-spacing:1px;")
        main.addWidget(lbl_int)

        self.card_integridade = CardInfo("🛡️", "Resultado do Teste de Integridade", "Não executado")
        main.addWidget(self.card_integridade)

        main.addStretch()

    def atualizar_basico(self, dev):
        a = analisar_capacidade(dev["total"])
        self.lbl_titulo.setText(f"  {dev['caminho']}")
        self.lbl_sub.setText(f"Dispositivo: {dev['dispositivo']}  |  FS: {dev['fstype']}")

        self.card_total.set_valor(formatar_tamanho(dev["total"]))
        self.card_usado.set_valor(formatar_tamanho(dev["usado"]))
        self.card_livre.set_valor(formatar_tamanho(dev["livre"]))

        cor_status = {"green": C["green"], "yellow": C["yellow"], "red": C["red"]}.get(a["nivel"], C["text"])
        self.card_status.set_valor(a["status"], cor_status)

        self.grafico.set_percent(dev["percentual"])

        self.card_bin.set_valor(f"{a['gb_binario']:.2f} GB")
        self.card_dec.set_valor(f"{a['gb_decimal']:.2f} GB")

        cor_diff = C["green"] if a["diferenca_pct"]<=8 else C["yellow"] if a["diferenca_pct"]<=15 else C["red"]
        self.card_diff.set_valor(f"{a['diferenca_pct']:.2f}%", cor_diff)
        self.card_fstype.set_valor(dev["fstype"] or "—")

        # Reset velocidade e integridade
        self.barra_escrita.set_val(0)
        self.barra_leitura.set_val(0)
        self.card_tipo.set_valor("Aguardando teste…")
        self.card_integridade.set_valor("Não executado")

    def atualizar_velocidade(self, r):
        if r.get("erro"):
            self.card_tipo.set_valor(f"Erro: {r['erro']}", C["red"])
        else:
            e, l = r["escrita_mbs"], r["leitura_mbs"]
            self.barra_escrita.set_val(e)
            self.barra_leitura.set_val(l)
            self.card_tipo.set_valor(classificar_velocidade(e, l), C["accent"])

    def atualizar_integridade(self, r):
        if r.get("erro"):
            self.card_integridade.set_valor(f"Erro: {r['erro']}", C["yellow"])
        elif r.get("ok") is None:
            self.card_integridade.set_valor("Não executado")
        elif r["ok"]:
            self.card_integridade.set_valor(f"✓ APROVADO  —  {r['total']} blocos OK", C["green"])
        else:
            self.card_integridade.set_valor(
                f"✗ REPROVADO  —  {r['falhas']}/{r['total']} falhas! Possível dispositivo FAKE!", C["red"])

# ══════════════════════════════════════════════════════════════════════════════
#  ITEM DA LISTA DE DISPOSITIVOS
# ══════════════════════════════════════════════════════════════════════════════
class ItemDispositivo(QWidget):
    def __init__(self, dev, parent=None):
        super().__init__(parent)
        self.dev = dev
        a = analisar_capacidade(dev["total"])
        cor = {"green": C["green"], "yellow": C["yellow"], "red": C["red"]}.get(a["nivel"], C["text"])

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(12)

        # Ícone disco
        icone = "💿" if "sd" in dev["dispositivo"].lower() or "mmcblk" in dev["dispositivo"].lower() \
                     else "🖴"
        lbl_ico = QLabel(icone)
        lbl_ico.setFont(QFont("Segoe UI Emoji", 18))
        lbl_ico.setFixedWidth(30)
        lay.addWidget(lbl_ico)

        # Info
        info = QVBoxLayout()
        info.setSpacing(2)
        n = QLabel(dev["caminho"])
        n.setStyleSheet(f"color:{C['text']}; font:bold 12px 'Consolas';")
        info.addWidget(n)
        sub = QLabel(f"{dev['fstype']}  ·  {formatar_tamanho(dev['total'])}")
        sub.setStyleSheet(f"color:{C['text2']}; font:10px 'Consolas';")
        info.addWidget(sub)
        lay.addLayout(info, 1)

        # Badge status
        badge = QLabel(a["status"])
        badge.setAlignment(Qt.AlignCenter)
        badge.setFixedSize(80, 22)
        badge.setStyleSheet(f"""
            QLabel {{
                color: {cor};
                border: 1px solid {cor};
                border-radius: 11px;
                font: bold 9px 'Consolas';
                padding: 0 6px;
            }}
        """)
        lay.addWidget(badge)

# ══════════════════════════════════════════════════════════════════════════════
#  JANELA PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════
class JanelaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Validador de Dispositivos de Armazenamento")
        self.setMinimumSize(1100, 720)
        self.worker    = None
        self.dev_atual = None
        self._setup_ui()
        self._refresh_lista()

    def _setup_ui(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {C['bg']}; color: {C['text']}; }}
            QScrollBar:vertical {{ background:{C['bg3']}; width:6px; border-radius:3px; }}
            QScrollBar::handle:vertical {{ background:{C['border2']}; border-radius:3px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
            QSplitter::handle {{ background:{C['border']}; }}
        """)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Sidebar ──────────────────────────────────────────────────────────
        sidebar = QWidget()
        sidebar.setFixedWidth(280)
        sidebar.setStyleSheet(f"background:{C['bg2']}; border-right:1px solid {C['border']};")
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(0, 0, 0, 0)
        sb_lay.setSpacing(0)

        # Logo/título
        logo = QWidget()
        logo.setFixedHeight(80)
        logo.setStyleSheet(f"background:{C['bg3']}; border-bottom:1px solid {C['border']};")
        logo_lay = QVBoxLayout(logo)
        logo_lay.setContentsMargins(16, 12, 16, 12)
        t1 = QLabel("STORAGE VALIDATOR")
        t1.setStyleSheet(f"color:{C['accent']}; font:bold 13px 'Consolas'; letter-spacing:2px;")
        t2 = QLabel("HD · SSD · Pendrive · SD Card")
        t2.setStyleSheet(f"color:{C['text3']}; font:9px 'Consolas';")
        logo_lay.addWidget(t1)
        logo_lay.addWidget(t2)
        sb_lay.addWidget(logo)

        # Botão refresh
        btn_refresh = QPushButton("↻  Atualizar Dispositivos")
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.setFixedHeight(38)
        btn_refresh.setStyleSheet(f"""
            QPushButton {{
                background: {C['bg3']};
                color: {C['text2']};
                border: none;
                border-bottom: 1px solid {C['border']};
                font: 10px 'Consolas';
                text-align: left;
                padding-left: 16px;
            }}
            QPushButton:hover {{ background:{C['border']}; color:{C['accent']}; }}
        """)
        btn_refresh.clicked.connect(self._refresh_lista)
        sb_lay.addWidget(btn_refresh)

        # Label lista
        lbl_devs = QLabel("  DISPOSITIVOS DETECTADOS")
        lbl_devs.setFixedHeight(28)
        lbl_devs.setStyleSheet(f"color:{C['text3']}; font:8px 'Consolas'; letter-spacing:2px; border-bottom:1px solid {C['border']};")
        sb_lay.addWidget(lbl_devs)

        # Lista
        self.lista = QListWidget()
        self.lista.setStyleSheet(f"""
            QListWidget {{
                background: transparent;
                border: none;
                outline: none;
            }}
            QListWidget::item {{
                background: transparent;
                border-bottom: 1px solid {C['border']};
                padding: 0;
            }}
            QListWidget::item:selected {{
                background: {C['bg3']};
                border-left: 3px solid {C['accent']};
            }}
            QListWidget::item:hover {{
                background: {C['border']};
            }}
        """)
        self.lista.setSpacing(0)
        self.lista.itemClicked.connect(self._on_select)
        sb_lay.addWidget(self.lista, 1)

        # Controles de teste
        ctrl = QWidget()
        ctrl.setStyleSheet(f"background:{C['bg3']}; border-top:1px solid {C['border']};")
        ctrl_lay = QVBoxLayout(ctrl)
        ctrl_lay.setContentsMargins(14, 12, 14, 12)
        ctrl_lay.setSpacing(10)

        lbl_opts = QLabel("OPÇÕES DE TESTE")
        lbl_opts.setStyleSheet(f"color:{C['text3']}; font:8px 'Consolas'; letter-spacing:2px;")
        ctrl_lay.addWidget(lbl_opts)

        self.chk_vel = QCheckBox("⚡  Testar Velocidade (64 MB)")
        self.chk_vel.setChecked(True)
        self.chk_vel.setStyleSheet(f"""
            QCheckBox {{ color:{C['text2']}; font:10px 'Consolas'; spacing:8px; }}
            QCheckBox::indicator {{ width:14px; height:14px; border:1px solid {C['border2']}; border-radius:3px; background:{C['bg']}; }}
            QCheckBox::indicator:checked {{ background:{C['accent']}; border-color:{C['accent']}; }}
        """)
        self.chk_int = QCheckBox("🔬  Teste de Integridade (lento)")
        self.chk_int.setStyleSheet(self.chk_vel.styleSheet())
        ctrl_lay.addWidget(self.chk_vel)
        ctrl_lay.addWidget(self.chk_int)

        self.btn_validar = QPushButton("▶  INICIAR VALIDAÇÃO")
        self.btn_validar.setFixedHeight(42)
        self.btn_validar.setCursor(Qt.PointingHandCursor)
        self.btn_validar.setEnabled(False)
        self.btn_validar.setStyleSheet(f"""
            QPushButton {{
                background: {C['accent']};
                color: {C['bg']};
                border: none;
                border-radius: 8px;
                font: bold 11px 'Consolas';
                letter-spacing: 1px;
            }}
            QPushButton:hover {{ background: {C['accent2']}; }}
            QPushButton:disabled {{
                background: {C['border']};
                color: {C['text3']};
            }}
        """)
        self.btn_validar.clicked.connect(self._iniciar_validacao)
        ctrl_lay.addWidget(self.btn_validar)

        # Barra de progresso
        self.progress = QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        self.progress.setValue(0)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background: {C['border']};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {C['accent']}, stop:1 {C['green']});
                border-radius: 3px;
            }}
        """)
        ctrl_lay.addWidget(self.progress)

        self.lbl_status = QLabel("Selecione um dispositivo para validar")
        self.lbl_status.setStyleSheet(f"color:{C['text3']}; font:9px 'Consolas';")
        self.lbl_status.setWordWrap(True)
        ctrl_lay.addWidget(self.lbl_status)

        sb_lay.addWidget(ctrl)
        root.addWidget(sidebar)

        # ── Painel principal ─────────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(f"QScrollArea {{ border:none; background:{C['bg']}; }}")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.painel = PainelResultado()
        self.painel.setStyleSheet(f"background:{C['bg']}; border-radius:0;")
        scroll.setWidget(self.painel)
        root.addWidget(scroll, 1)

        # Status bar
        sb = self.statusBar()
        sb.setStyleSheet(f"background:{C['bg3']}; color:{C['text3']}; font:9px 'Consolas'; border-top:1px solid {C['border']};")
        psutil_txt = "psutil: ✓ instalado" if PSUTIL_DISPONIVEL else "psutil: ✗ não instalado  (pip install psutil)"
        sb.showMessage(f"  Python {sys.version.split()[0]}  |  {platform.system()} {platform.release()}  |  {psutil_txt}")

    # ── Métodos de controle ───────────────────────────────────────────────────
    def _refresh_lista(self):
        self.lista.clear()
        self.dispositivos = listar_dispositivos()
        for d in self.dispositivos:
            item = QListWidgetItem(self.lista)
            widget = ItemDispositivo(d)
            item.setSizeHint(QSize(0, 66))
            item.setData(Qt.UserRole, d)
            self.lista.addItem(item)
            self.lista.setItemWidget(item, widget)

    def _on_select(self, item):
        self.dev_atual = item.data(Qt.UserRole)
        self.painel.atualizar_basico(self.dev_atual)
        self.btn_validar.setEnabled(True)
        self.lbl_status.setText(f"Pronto para validar:\n{self.dev_atual['caminho']}")
        self.progress.setValue(0)

    def _iniciar_validacao(self):
        if not self.dev_atual: return
        if self.worker and self.worker.isRunning(): return

        self.btn_validar.setEnabled(False)
        self.btn_validar.setText("⏳  VALIDANDO…")
        self.progress.setValue(0)

        self.worker = WorkerValidar(
            self.dev_atual["caminho"],
            fazer_vel=self.chk_vel.isChecked(),
            fazer_int=self.chk_int.isChecked(),
        )
        self.worker.progresso.connect(self._on_progresso)
        self.worker.resultado_vel.connect(self.painel.atualizar_velocidade)
        self.worker.resultado_int.connect(self.painel.atualizar_integridade)
        self.worker.concluido.connect(self._on_concluido)
        self.worker.start()

    def _on_progresso(self, val, msg):
        self.progress.setValue(val)
        self.lbl_status.setText(msg)

    def _on_concluido(self):
        self.btn_validar.setEnabled(True)
        self.btn_validar.setText("▶  INICIAR VALIDAÇÃO")
        self.progress.setValue(100)
        self.lbl_status.setText("✓ Validação concluída!")

# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Storage Validator")
    app.setOrganizationName("ValidadorHW")

    # Paleta escura global
    pal = QPalette()
    pal.setColor(QPalette.Window,          QColor(C["bg"]))
    pal.setColor(QPalette.WindowText,      QColor(C["text"]))
    pal.setColor(QPalette.Base,            QColor(C["bg2"]))
    pal.setColor(QPalette.AlternateBase,   QColor(C["bg3"]))
    pal.setColor(QPalette.Text,            QColor(C["text"]))
    pal.setColor(QPalette.Button,          QColor(C["bg3"]))
    pal.setColor(QPalette.ButtonText,      QColor(C["text"]))
    pal.setColor(QPalette.Highlight,       QColor(C["accent"]))
    pal.setColor(QPalette.HighlightedText, QColor(C["bg"]))
    app.setPalette(pal)

    w = JanelaPrincipal()
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()