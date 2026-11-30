"""Janela principal: extração, visualização do grafo e gestão básica de modelos."""

import json
import math
import re
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QGraphicsLineItem, QGraphicsScene, QGraphicsView, QInputDialog,
    QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea,
    QSizePolicy, QSplitter, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from domain.errors import AppError
from domain.graph import ENTITY_TYPES, Graph, RELATION_LABELS
from providers.ollama import OllamaProvider
from services.extraction import extract
from services.models import ModelError, import_gguf, list_ollama, scan


TYPE_COLORS = {
    "PESSOA": "#7867c8", "ORGANIZACAO": "#4f83bd", "LOCAL": "#3d9884",
    "PROFISSAO": "#b17a32", "NACIONALIDADE": "#b45d78", "DATA": "#39879b",
    "OBRA": "#9b64a5", "EVENTO": "#b76c4e", "CONCEITO": "#6b8f53", "OUTRO": "#777f8a",
}


class Task(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, action):
        super().__init__()
        self.action = action

    def run(self):
        try:
            self.finished.emit(self.action())
        except Exception as error:
            self.failed.emit(str(error) if isinstance(error, AppError) else f"Ocorreu um erro: {error}")


class ClickableRelation(QGraphicsLineItem):
    def __init__(self, x1, y1, x2, y2, relation, callback):
        super().__init__(x1, y1, x2, y2)
        self.relation = relation
        self.callback = callback
        self.setPen(QPen(QColor("#000000"), 14))
        self.setOpacity(0.01)
        self.setZValue(1)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Clique para ver a sentença de origem")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.callback(self.relation)
            event.accept()
            return
        super().mousePressEvent(event)


class GraphView(QGraphicsView):
    relation_clicked = Signal(object)

    def __init__(self):
        self.scene_graph = QGraphicsScene()
        super().__init__(self.scene_graph)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QColor("#ffffff"))
        self.setFrameShape(QFrame.NoFrame)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setMinimumHeight(320)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def draw_graph(self, graph: Graph):
        scene = self.scene_graph
        scene.clear()
        if not graph.entities:
            scene.addText("O grafo aparecerá aqui após a extração.", QFont("Noto Sans", 12)).setDefaultTextColor(QColor("#73777d"))
            scene.setSceneRect(0, 0, 760, 350)
            return
        count = len(graph.entities)
        node_sizes = {}
        for entity in graph.entities:
            text_font = QFont("Noto Sans", 9, QFont.DemiBold)
            type_font = QFont("Noto Sans", 7)
            text_metrics = QFontMetricsF(text_font)
            type_metrics = QFontMetricsF(type_font)
            text_width = min(230, max(90, text_metrics.horizontalAdvance(entity.text)))
            text_item = scene.addText(entity.text, text_font)
            text_item.setTextWidth(text_width)
            type_width = type_metrics.horizontalAdvance(entity.type)
            node_sizes[entity.id] = (max(text_width, type_width) + 24, text_item.boundingRect().height() + type_metrics.height() + 24)
            scene.removeItem(text_item)
        largest_node = max(width for width, _ in node_sizes.values())
        radius = max(140, min(520, (largest_node + 65) / (2 * math.sin(math.pi / count)))) if count > 2 else max(140, largest_node / 2 + 45)
        center = (radius + 165, radius + 90)
        positions = {}
        for i, entity in enumerate(graph.entities):
            angle = -math.pi / 2 + 2 * math.pi * i / count if count > 1 else 0
            positions[entity.id] = (center[0] + (radius * math.cos(angle) if count > 1 else 0), center[1] + (radius * math.sin(angle) if count > 1 else 0))
        for relation in graph.relations:
            x1, y1 = positions[relation.source]
            x2, y2 = positions[relation.target]
            color = QColor("#8995a5")
            line = scene.addLine(x1, y1, x2, y2, QPen(color, 1.5))
            line.setZValue(0)
            line.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            hit_target = ClickableRelation(x1, y1, x2, y2, relation, self.relation_clicked.emit)
            scene.addItem(hit_target)
            dx, dy = x2 - x1, y2 - y1
            angle = math.atan2(dy, dx)
            tip_x, tip_y = x2 - 52 * math.cos(angle), y2 - 42 * math.sin(angle)
            arrow = scene.addPolygon(QPolygonF([
                QPointF(tip_x, tip_y),
                QPointF(tip_x - 12 * math.cos(angle - .45), tip_y - 12 * math.sin(angle - .45)),
                QPointF(tip_x - 12 * math.cos(angle + .45), tip_y - 12 * math.sin(angle + .45)),
            ]), QPen(color), QBrush(color))
            arrow.setZValue(1)
            arrow.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            label = scene.addText(relation.label.replace("_", " "), QFont("Noto Sans", 8, QFont.DemiBold))
            label.setDefaultTextColor(QColor("#596678"))
            label.setPos((x1 + x2) / 2 - 40, (y1 + y2) / 2 - 25)
            label.setZValue(2)
            label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        for entity in graph.entities:
            x, y = positions[entity.id]
            width, height = node_sizes[entity.id]
            color = QColor(TYPE_COLORS.get(entity.type, TYPE_COLORS["OUTRO"]))
            node_path = QPainterPath()
            node_path.addRoundedRect(x - width / 2, y - height / 2, width, height, 9, 9)
            node = scene.addPath(node_path, QPen(color, 1.4), QBrush(QColor(color).lighter(187)))
            node.setZValue(3)
            text_font = QFont("Noto Sans", 9, QFont.DemiBold)
            text = scene.addText(entity.text, text_font)
            text.setDefaultTextColor(QColor("#202328"))
            text.setTextWidth(min(230, max(90, QFontMetricsF(text_font).horizontalAdvance(entity.text))))
            text.setPos(x - text.textWidth() / 2, y - height / 2 + 9)
            text.setZValue(4)
            kind_font = QFont("Noto Sans", 7)
            kind = scene.addText(entity.type, kind_font)
            kind.setDefaultTextColor(color)
            kind.setPos(x - QFontMetricsF(kind_font).horizontalAdvance(entity.type) / 2, y + height / 2 - QFontMetricsF(kind_font).height() - 6)
            kind.setZValue(4)
        scene.setSceneRect(scene.itemsBoundingRect().adjusted(-50, -50, 50, 50))
        self.fitInView(scene.sceneRect(), Qt.KeepAspectRatio)

    def wheelEvent(self, event):
        self.scale(1.15, 1.15) if event.angleDelta().y() > 0 else self.scale(.87, .87)


class MainWindow(QMainWindow):
    task_result = Signal(object)
    task_error = Signal(str)

    def __init__(self, root: Path):
        super().__init__()
        self.root = root
        self.provider = OllamaProvider()
        self.graph = Graph()
        self.thread = None
        self._task_success = None
        self.task_result.connect(self._deliver_result, Qt.ConnectionType.QueuedConnection)
        self.task_error.connect(self._show_error, Qt.ConnectionType.QueuedConnection)
        self.setWindowTitle("LexGraph")
        self.resize(1180, 790)
        self.setMinimumSize(900, 650)
        self._build()
        self.refresh_models()
        self._load_config()
        self.graph_view.draw_graph(self.graph)

    def _build(self):
        base = QWidget()
        root_layout = QHBoxLayout(base)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(270)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(22, 24, 22, 20)
        brand = QLabel("LexGraph")
        brand.setObjectName("brand")
        side.addWidget(brand)
        side.addWidget(self._caption("MODELO DE IA"))
        self.model_combo = QComboBox()
        self.model_combo.setMinimumHeight(42)
        chevron = Path(__file__).with_name("chevron-down.svg").as_posix()
        self.model_combo.setStyleSheet(f"QComboBox::down-arrow {{ image: url('{chevron}'); width: 12px; height: 8px; }}")
        side.addWidget(self.model_combo)
        row = QHBoxLayout()
        self.refresh_btn = QPushButton("↻  Atualizar")
        self.refresh_btn.clicked.connect(self.refresh_models)
        self.import_btn = QPushButton("＋  Importar GGUF")
        self.import_btn.clicked.connect(self.import_model)
        row.addWidget(self.refresh_btn)
        side.addLayout(row)
        side.addWidget(self.import_btn)
        self.ollama_status = QLabel("Conectando ao Ollama…")
        self.ollama_status.setObjectName("muted")
        self.ollama_status.setWordWrap(True)
        side.addWidget(self.ollama_status)
        side.addStretch()
        side.addWidget(self._caption("SOBRE"))
        about = QLabel("Extraia entidades e relações de textos com modelos locais.")
        about.setObjectName("muted")
        about.setWordWrap(True)
        side.addWidget(about)

        content = QWidget()
        main = QVBoxLayout(content)
        main.setContentsMargins(30, 26, 30, 24)
        main.setSpacing(18)
        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        title = QLabel("Explorar texto")
        title.setObjectName("title")
        subtitle = QLabel("Transforme uma sentença em um grafo de conhecimento.")
        subtitle.setObjectName("muted")
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)
        header.addLayout(title_stack)
        header.addStretch()
        self.save_btn = QPushButton("Salvar grafo")
        self.save_btn.clicked.connect(self.save_graph)
        header.addWidget(self.save_btn)
        main.addLayout(header)

        input_card = self._card()
        input_layout = QVBoxLayout(input_card)
        input_layout.addWidget(self._caption("TEXTO PARA ANALISAR"))
        self.input = QTextEdit()
        self.input.setPlaceholderText("Escreva uma sentença ou carregue um documento .docx ou PDF com texto selecionável.")
        self.input.setFixedHeight(105)
        input_layout.addWidget(self.input)
        actions = QHBoxLayout()
        self.hint = QLabel("PDFs escaneados como imagem não são reconhecidos sem OCR.")
        self.hint.setObjectName("muted")
        actions.addWidget(self.hint)
        actions.addStretch()
        self.open_document_btn = QPushButton("Abrir documento")
        self.open_document_btn.clicked.connect(self.open_document)
        actions.addWidget(self.open_document_btn)
        self.extract_btn = QPushButton("Analisar texto")
        self.extract_btn.setObjectName("primary")
        self.extract_btn.clicked.connect(self.extract_text)
        actions.addWidget(self.extract_btn)
        self.loading_dot = QLabel("●")
        self.loading_dot.setFixedWidth(18)
        self.loading_dot.setAlignment(Qt.AlignCenter)
        self.loading_dot.setStyleSheet("color:#6659a8; font-size:13px; background:transparent;")
        self.loading_dot.hide()
        actions.addWidget(self.loading_dot)
        self._loading_step = 0
        self.loading_timer = QTimer(self)
        self.loading_timer.setInterval(300)
        self.loading_timer.timeout.connect(self._animate_loading)
        input_layout.addLayout(actions)
        main.addWidget(input_card)

        result_header = QHBoxLayout()
        result_header.addWidget(QLabel("Resultado"))
        result_header.addStretch()
        self.counts = QLabel("0 entidades  ·  0 relações")
        self.counts.setObjectName("muted")
        result_header.addWidget(self.counts)
        main.addLayout(result_header)

        self.graph_view = GraphView()
        self.graph_view.relation_clicked.connect(self._show_relation_source)
        self.tabs = QTabWidget()
        self.tabs.tabBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabs.addTab(self.graph_view, "  Grafo  ")
        lists_page = QWidget()
        lists_layout = QHBoxLayout(lists_page)
        lists_layout.setContentsMargins(12, 12, 12, 12)
        self.entities_box = QTextEdit()
        self.entities_box.setReadOnly(True)
        self.entities_box.setPlaceholderText("As entidades aparecerão aqui.")
        self.entities_box.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.entities_box.setLineWrapMode(QTextEdit.WidgetWidth)
        self.relations_box = QTextEdit()
        self.relations_box.setReadOnly(True)
        self.relations_box.setPlaceholderText("As relações aparecerão aqui.")
        self.relations_box.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.relations_box.setLineWrapMode(QTextEdit.WidgetWidth)
        lists_layout.addWidget(self.entities_box)
        lists_layout.addWidget(self.relations_box)
        self.tabs.addTab(lists_page, "  Lista  ")
        main.addWidget(self.tabs, 1)
        self.relation_detail = QFrame()
        self.relation_detail.setObjectName("card")
        detail_layout = QVBoxLayout(self.relation_detail)
        detail_layout.setContentsMargins(14, 10, 14, 10)
        self.relation_heading = QLabel("Trecho de origem")
        self.relation_heading.setStyleSheet("font-weight:600; color:#554b8c; background:transparent;")
        self.relation_quote = QLabel()
        self.relation_quote.setWordWrap(True)
        self.relation_quote.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.relation_quote.setStyleSheet("color:#343840; background:transparent;")
        detail_layout.addWidget(self.relation_heading)
        detail_layout.addWidget(self.relation_quote)
        self.relation_detail.hide()
        main.addWidget(self.relation_detail)
        self.status = QLabel("Pronto para começar")
        self.status.setObjectName("muted")
        main.addWidget(self.status)
        root_layout.addWidget(sidebar)
        root_layout.addWidget(content, 1)
        self.setCentralWidget(base)
        self.setStyleSheet("""
            QWidget { background: #ffffff; color: #202328; font-family: 'Noto Sans', sans-serif; font-size: 13px; }
            QWidget#sidebar { background: #f8f7fc; border-right: 1px solid #e7e4ef; }
            QLabel#brand { font-size: 20px; font-weight: 700; color: #554b8c; margin-bottom: 26px; }
            QLabel#title { font-size: 24px; font-weight: 600; }
            QLabel#muted { color: #73777d; }
            QLabel { background: transparent; }
            QFrame#card, QTextEdit, QComboBox { background: #ffffff; border: 1px solid #e1e3e8; border-radius: 8px; }
            QTabWidget::pane { background: #ffffff; border: 0; border-top: 1px solid #e7e8eb; }
            QTabBar { border: 0; }
            QTextEdit { padding: 10px; selection-background-color: #e4def8; }
            QComboBox { padding: 9px 10px; }
            QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 30px; border-left: 1px solid #e1e3e8; }
            QComboBox::down-arrow { width: 8px; height: 8px; }
            QComboBox QAbstractItemView { background: #ffffff; color: #202328; border: 1px solid #dfe2e6; selection-background-color: #eeeafb; selection-color: #554b8c; padding: 4px; outline: 0; }
            QScrollBar:vertical { background: transparent; width: 8px; margin: 3px 1px 3px 1px; }
            QScrollBar::handle:vertical { background: #c9c5d6; min-height: 28px; border-radius: 4px; }
            QScrollBar::handle:vertical:hover { background: #a9a3bd; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
            QPushButton { background: #ffffff; border: 1px solid #d5d8dc; border-radius: 5px; padding: 9px 12px; }
            QPushButton:hover { background: #f4f5f6; }
            QPushButton:disabled { color: #a0a4a9; }
            QPushButton#primary { background: #6659a8; color: #ffffff; border-color: #6659a8; font-weight: 600; padding: 10px 17px; }
            QPushButton#primary:hover { background: #7568b7; }
            QTabBar::tab { padding: 10px 14px; color: #73777d; border: 0; border-bottom: 2px solid transparent; outline: 0; }
            QTabBar::tab:selected { color: #554b8c; border: 0; border-bottom: 2px solid #7568b7; }
            QTabBar::tab:focus { outline: 0; border-right: 0; }
        """)

    def _caption(self, text):
        label = QLabel(text)
        label.setStyleSheet("color:#73777d; font-size:10px; font-weight:600; letter-spacing:0.5px; background:transparent;")
        return label

    def _card(self):
        card = QFrame()
        card.setObjectName("card")
        return card

    def _load_config(self):
        try:
            selected = json.loads((self.root / ".lexgraph/config.json").read_text()).get("selected_model")
            if selected and self.model_combo.findText(selected) >= 0:
                self.model_combo.setCurrentText(selected)
        except (OSError, ValueError):
            pass

    def _start_task(self, action, success, busy_text):
        self.status.setText(busy_text)
        self.thread = QThread(self)
        task = Task(action)
        # Keep a Python reference while the worker runs; otherwise its wrapper
        # may be collected before the queued result reaches the UI thread.
        self.task = task
        self._task_success = success
        task.moveToThread(self.thread)
        self.thread.started.connect(task.run)
        task.finished.connect(self.task_result.emit)
        task.failed.connect(self.task_error.emit)
        task.finished.connect(self.thread.quit)
        task.failed.connect(self.thread.quit)
        task.finished.connect(task.deleteLater)
        task.failed.connect(task.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.finished.connect(lambda: setattr(self, "task", None))
        self.thread.start()

    @Slot(object)
    def _deliver_result(self, result):
        callback = self._task_success
        self._task_success = None
        if callback:
            callback(result)

    def _show_error(self, message):
        self._set_loading(False)
        self.open_document_btn.setEnabled(True)
        self.refresh_btn.setEnabled(True)
        self.extract_btn.setEnabled(True)
        self.import_btn.setEnabled(True)
        self.status.setText("Não foi possível concluir a operação")
        self.ollama_status.setText(message if "Ollama" in message or "conectar" in message else self.ollama_status.text())
        QMessageBox.warning(self, "LexGraph", message)

    def refresh_models(self):
        self.refresh_btn.setEnabled(False)
        self._start_task(self.provider.list_models, self._models_loaded, "Buscando modelos disponíveis…")

    def _models_loaded(self, models):
        self.model_combo.clear()
        self.model_combo.addItems(models)
        if models:
            self.ollama_status.setText(f"Ollama conectado · {len(models)} modelo(s) disponível(is)")
            self.status.setText("Pronto para começar")
        else:
            self.ollama_status.setText("Ollama conectado, mas nenhum modelo está instalado.")
            self.status.setText("Instale um modelo pelo Ollama ou importe um arquivo GGUF.")
        self.refresh_btn.setEnabled(True)

    def extract_text(self):
        text, model = self.input.toPlainText().strip(), self.model_combo.currentText()
        if not text:
            QMessageBox.information(self, "Texto necessário", "Digite um texto ou abra um documento para analisar.")
            return
        if not model:
            QMessageBox.information(self, "Modelo necessário", "Instale ou importe um modelo e atualize a lista.")
            return
        self.extract_btn.setEnabled(False)
        self._set_loading(True)
        sentences = self._split_sentences(text)
        if not sentences:
            self.extract_btn.setEnabled(True)
            self._set_loading(False)
            QMessageBox.information(self, "Texto sem conteúdo", "Não encontrei texto para analisar.")
            return

        def analyze():
            graph, warnings = Graph(), []
            for sentence in sentences:
                result = extract(sentence, model, self.provider)
                graph.merge(result.graph)
                warnings.extend(result.warnings)
            return graph, list(dict.fromkeys(warnings))

        def done(extraction):
            self.graph, warnings = extraction
            self._render_result()
            self.status.setText(f"Análise concluída · {len(sentences)} trecho(s)" + (f" · {len(warnings)} aviso(s)" if warnings else ""))
            self.extract_btn.setEnabled(True)
            self._set_loading(False)
            if warnings:
                QMessageBox.information(self, "Avisos da extração", "\n".join(warnings))
        self._start_task(analyze, done, f"Analisando texto em {len(sentences)} trecho(s)…")

    @staticmethod
    def _split_sentences(text):
        sentences = []
        for paragraph in re.split(r"\n\s*\n", text):
            paragraph = " ".join(paragraph.split())
            if paragraph:
                sentences.extend(part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÀÂÃÉÊÍÓÔÕÚÜÇ0-9\"“])", paragraph) if part.strip())
        return sentences

    def open_document(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Abrir documento", str(self.root),
            "Documentos suportados (*.docx *.pdf);;Word (*.docx);;PDF (*.pdf)",
        )
        if not filename:
            return
        path = Path(filename)
        self.open_document_btn.setEnabled(False)

        def loaded(result):
            document_text, pages = result
            self.input.setPlainText(document_text)
            self.open_document_btn.setEnabled(True)
            self.status.setText(f"Documento carregado · {path.name}" + (f" · {pages} páginas" if pages else ""))

        self._start_task(lambda: self._read_document(path), loaded, f"Lendo {path.name}…")

    @staticmethod
    def _read_document(path):
        try:
            if path.suffix.lower() == ".pdf":
                reader = PdfReader(str(path))
                pages = len(reader.pages)
                text = "\n\n".join(page.extract_text() or "" for page in reader.pages).strip()
                if not text:
                    raise AppError("Este PDF não contém texto selecionável. PDFs escaneados como imagem precisam de OCR, que ainda não está incluído.")
                return text, pages

            if path.suffix.lower() == ".docx":
                document = Document(str(path))
                blocks = []
                for block in document.iter_inner_content():
                    if isinstance(block, Paragraph):
                        if block.text.strip():
                            blocks.append(block.text.strip())
                    elif isinstance(block, Table):
                        for row in block.rows:
                            row_text = " | ".join(" ".join(cell.text.split()) for cell in row.cells)
                            if row_text.strip(" |"):
                                blocks.append(row_text)
                text = "\n\n".join(blocks).strip()
                if not text:
                    raise AppError("Não encontrei texto no documento Word selecionado.")
                return text, None
            raise AppError("Formato não suportado. Escolha um arquivo .docx ou .pdf.")
        except AppError:
            raise
        except Exception as error:
            raise AppError(f"Não foi possível ler o documento: {error}") from None

    def _set_loading(self, active):
        if active:
            self.loading_dot.show()
            self.loading_timer.start()
        else:
            self.loading_timer.stop()
            self.loading_dot.hide()

    def _animate_loading(self):
        self._loading_step = (self._loading_step + 1) % 4
        self.loading_dot.setText("●" * (1 + self._loading_step % 3))

    def _render_result(self):
        self.graph_view.draw_graph(self.graph)
        self.counts.setText(f"{len(self.graph.entities)} entidades  ·  {len(self.graph.relations)} relações")
        self.entities_box.setPlainText("\n".join(f"●  {e.text}   ·   {ENTITY_TYPES[e.type]}" for e in self.graph.entities))
        self.relations_box.setPlainText("\n".join(f"{self.graph.entity(r.source).text}  →  {RELATION_LABELS[r.label]}  →  {self.graph.entity(r.target).text}" for r in self.graph.relations))

    def _show_relation_source(self, relation):
        source = self.graph.entity(relation.source).text
        target = self.graph.entity(relation.target).text
        self.relation_heading.setText(f"{source} — {RELATION_LABELS[relation.label]} → {target}")
        self.relation_quote.setText(f"“{relation.sentence}”" if relation.sentence else "Esta relação não tem sentença de origem registrada.")
        self.relation_detail.show()

    def save_graph(self):
        filename, _ = QFileDialog.getSaveFileName(self, "Salvar grafo", str(self.root / "grafo.json"), "Grafo LexGraph (*.json)")
        if not filename:
            return
        try:
            self.graph.save(Path(filename))
            self.status.setText(f"Grafo salvo em {filename}")
        except OSError as error:
            self._show_error(f"Não foi possível salvar o grafo: {error}")

    def import_model(self):
        folder = self.root / "Models"
        try:
            candidates = scan(folder)
        except ModelError as error:
            self._show_error(str(error))
            return
        if not candidates:
            QMessageBox.information(self, "Nenhum GGUF encontrado", f"Coloque um arquivo .gguf na pasta:\n{folder}")
            return
        names = list(candidates)
        name, accepted = QInputDialog.getItem(self, "Importar modelo", "Escolha um arquivo GGUF para registrar no Ollama:", names, 0, False)
        if not accepted:
            return
        self.import_btn.setEnabled(False)
        def import_action():
            model = import_gguf(name, candidates[name])
            return model, self.provider.list_models()

        def imported(result):
            model, models = result
            self.import_btn.setEnabled(True)
            self._models_loaded(models)
            if self.model_combo.findText(model) >= 0:
                self.model_combo.setCurrentText(model)
                self._save_selected(model)
            self.status.setText(f"Modelo registrado: {model}. O registro não garante compatibilidade de execução.")
            QMessageBox.information(self, "Importação concluída", f"{model} foi registrado no Ollama.\n\nO registro não garante que o modelo consiga executar.")
        self._start_task(import_action, imported, f"Registrando {name} no Ollama…")

    def _save_selected(self, model):
        config = self.root / ".lexgraph/config.json"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps({"selected_model": model}, indent=2), encoding="utf-8")


def main():
    app = QApplication([])
    window = MainWindow(Path(__file__).resolve().parents[2])
    window.show()
    app.exec()
