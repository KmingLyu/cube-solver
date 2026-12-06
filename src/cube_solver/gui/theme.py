"""介面主題：設計 token（間距、字級、顏色、圓角）、QPalette 與 QSS。

所有元件只設定 `role` 這類 dynamic property，樣式全部在這裡由 token 產生——
這是設計原則「重複」在程式上的保證：同樣的東西永遠長一樣，改一處就全部一致。
分組不用框線，而是靠留白（`SPACE`）、底色深淺（`canvas`／`sidebar`）與字級（`FONT`）。
"""

import tempfile
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

SPACE_XS = 4
SPACE_SM = 8
"""同一組內的間距。"""
SPACE_MD = 16
SPACE_LG = 24
"""組與組之間的間距。"""
SPACE_XL = 32
"""大區塊之間的間距。"""

FONT_CAPTION = 11
FONT_BODY = 13
FONT_TITLE = 15
FONT_HERO = 28
"""總步數這類最重要的數字。"""

RADIUS_CONTROL = 6
RADIUS_CARD = 10


@dataclass(frozen=True)
class Tokens:
    """一組（淺色或深色）的顏色 token，值為 `#rrggbb`。"""

    dark: bool
    canvas: str
    """內容區的底色。"""
    sidebar: str
    """側欄與頂部列：比畫布深一階，用底色取代分隔線。"""
    raised: str
    """浮在控制項上的東西（分段按鈕選中的那段、彈出面板）。"""
    text: str
    text_secondary: str
    text_muted: str
    """只用於提示文字（placeholder、停用狀態）。"""
    accent: str
    on_accent: str
    danger: str
    warning: str
    control: str
    """按鈕與輸入框的底色（取代外框）。"""
    control_hover: str
    primary: str
    """主要按鈕的底色：每頁只有一個，要最醒目。"""
    on_primary: str
    view: str
    """3D 方塊的背景。"""


LIGHT = Tokens(
    dark=False,
    canvas="#ffffff",
    sidebar="#f4f4f6",
    raised="#ffffff",
    text="#1d1d1f",
    text_secondary="#5c5c63",
    text_muted="#8e8e94",
    accent="#0a64d8",
    on_accent="#ffffff",
    danger="#c62828",
    warning="#a35f00",
    control="#e8e8ec",
    control_hover="#dcdce1",
    primary="#1d1d1f",
    on_primary="#ffffff",
    view="#ececf0",
)

DARK = Tokens(
    dark=True,
    canvas="#1e1e20",
    sidebar="#262629",
    raised="#4a4a4f",
    text="#f2f2f4",
    text_secondary="#a9a9b0",
    text_muted="#76767d",
    accent="#3d8bfd",
    on_accent="#ffffff",
    danger="#ff6b6b",
    warning="#e0a030",
    control="#36363a",
    control_hover="#424247",
    primary="#f2f2f4",
    on_primary="#1e1e20",
    view="#161618",
)

_current = LIGHT


def current() -> Tokens:
    """目前套用中的 token（圖示著色、3D 背景用）。"""
    return _current


def reset_current() -> None:
    """回到淺色（測試還原用）。"""
    global _current
    _current = LIGHT


def tokens_for(scheme: Qt.ColorScheme) -> Tokens:
    """系統深淺色 → token；系統沒有表明時用淺色。"""
    return DARK if scheme == Qt.ColorScheme.Dark else LIGHT


def _luminance(color: str) -> float:
    """WCAG 的相對亮度：先把 sRGB 轉回線性，再依人眼對 R、G、B 的敏感度加權。"""

    def linear(c: int) -> float:
        v = c / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    q = QColor(color)
    return 0.2126 * linear(q.red()) + 0.7152 * linear(q.green()) + 0.0722 * linear(q.blue())


def contrast_ratio(fg: str, bg: str) -> float:
    """兩個顏色的對比度（1～21）；一般文字至少要 4.5 才好讀。"""
    a, b = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def palette(t: Tokens) -> QPalette:
    """由 token 產生 QPalette：QSS 沒涵蓋的地方（選單、捲軸、tooltip）也一致。"""
    p = QPalette()
    roles = {
        QPalette.ColorRole.Window: t.canvas,
        QPalette.ColorRole.WindowText: t.text,
        QPalette.ColorRole.Base: t.canvas,
        QPalette.ColorRole.AlternateBase: t.sidebar,
        QPalette.ColorRole.Text: t.text,
        QPalette.ColorRole.Button: t.control,
        QPalette.ColorRole.ButtonText: t.text,
        QPalette.ColorRole.Highlight: t.accent,
        QPalette.ColorRole.HighlightedText: t.on_accent,
        QPalette.ColorRole.PlaceholderText: t.text_muted,
        QPalette.ColorRole.ToolTipBase: t.raised,
        QPalette.ColorRole.ToolTipText: t.text,
        QPalette.ColorRole.Link: t.accent,
        QPalette.ColorRole.Mid: t.control_hover,
    }
    for role, color in roles.items():
        p.setColor(role, QColor(color))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor(t.text_muted))
    return p


def arrow_image(color: str) -> str:
    """下拉箭頭的圖檔路徑（依顏色產生並快取在暫存資料夾）。

    QSS 的 `image:` 只能指向檔案，沒辦法直接指定顏色，所以每種顏色畫一張 PNG。
    """
    folder = Path(tempfile.gettempdir()) / "cube-solver-ui"
    folder.mkdir(exist_ok=True)
    path = folder / f"arrow-{color.lstrip('#')}.png"
    if not path.exists():
        pixmap = QPixmap(QSize(20, 20))
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color), 2.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline([QPointF(5, 8), QPointF(10, 13), QPointF(15, 8)])
        painter.end()
        pixmap.save(str(path))
    return path.as_posix()


def stylesheet(t: Tokens) -> str:
    """由 token 產生整個 App 的 QSS。元件只設 `role` property，不自己寫樣式。"""
    r, rc = RADIUS_CONTROL, RADIUS_CARD
    arrow = arrow_image(t.text_secondary)
    return f"""
QWidget {{ font-size: {FONT_BODY}px; color: {t.text}; }}
QMainWindow, QDialog {{ background: {t.canvas}; }}
QWidget[role="sidebar"] {{ background: {t.sidebar}; }}
QWidget[role="topbar"] {{ background: {t.sidebar}; }}
QWidget[role="card"] {{ background: {t.sidebar}; border-radius: {rc}px; }}
QLabel[role="section"] {{ color: {t.text_secondary}; font-weight: 600; }}
QLabel[role="caption"] {{ color: {t.text_secondary}; font-size: {FONT_CAPTION + 1}px; }}
QLabel[role="muted"] {{ color: {t.text_muted}; font-size: {FONT_CAPTION + 1}px; }}
QLabel[role="hero"] {{ font-size: {FONT_HERO}px; font-weight: 600; }}
QLabel[role="title"] {{ font-size: {FONT_TITLE}px; font-weight: 600; }}
QLabel[role="error"] {{ color: {t.danger}; font-size: {FONT_CAPTION + 1}px; }}
QLabel[role="warning"] {{ color: {t.warning}; font-size: {FONT_CAPTION + 1}px; }}

QPushButton, QToolButton {{
    background: {t.control}; color: {t.text}; border: none;
    border-radius: {r}px; padding: 5px 12px;
}}
QPushButton:hover, QToolButton:hover {{ background: {t.control_hover}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {t.text_muted}; }}
QToolButton::menu-indicator {{ image: none; width: 0; }}
QPushButton[role="primary"] {{
    background: {t.primary}; color: {t.on_primary}; font-weight: 600; padding: 6px 16px;
}}
QPushButton[role="primary"]:hover {{ background: {t.text_secondary}; }}
QPushButton[role="primary"]:disabled {{ background: {t.control}; color: {t.text_muted}; }}
QPushButton[role="ghost"], QToolButton[role="ghost"], QToolButton[role="icon"] {{
    background: transparent; color: {t.text_secondary};
}}
QToolButton[role="icon"] {{ padding: 4px; }}
QPushButton[role="ghost"]:hover, QToolButton[role="ghost"]:hover,
QToolButton[role="icon"]:hover {{ background: {t.control}; color: {t.text}; }}

QToolButton[role="swatch"] {{
    background: transparent; color: {t.text_secondary}; padding: 4px 8px; border-radius: {r}px;
}}
QToolButton[role="swatch"]:checked {{ background: {t.control}; color: {t.text}; font-weight: 600; }}
QPushButton[role="summary"] {{ text-align: left; padding: 6px 10px; }}
QToolButton[role="steptab"] {{
    background: transparent; color: {t.text_secondary}; border: none; border-radius: 0;
    border-bottom: 2px solid transparent; padding: 10px 2px 8px 2px; font-size: {FONT_TITLE - 1}px;
}}
QToolButton[role="steptab"]:hover {{ background: transparent; color: {t.text}; }}
QToolButton[role="steptab"]:checked {{
    color: {t.text}; border-bottom: 2px solid {t.accent}; font-weight: 600;
}}

QWidget[role="segmented"] {{ background: {t.control}; border-radius: {r + 1}px; }}
QToolButton[role="segment"] {{
    background: transparent; color: {t.text_secondary}; border-radius: {r - 1}px;
    padding: 4px 14px;
}}
QToolButton[role="segment"]:hover {{ color: {t.text}; }}
QToolButton[role="segment"]:checked {{ background: {t.raised}; color: {t.text}; }}

QToolButton[role="step"] {{
    background: {t.control}; border-radius: 4px; padding: 2px 7px;
}}
QToolButton[role="step"][secondary="true"] {{
    background: transparent; color: {t.text_secondary}; font-size: {FONT_CAPTION + 1}px;
    padding: 1px 4px;
}}
QToolButton[role="step"]:checked {{ background: {t.accent}; color: {t.on_accent}; }}

QPushButton[role="stagebar"] {{
    background: {t.control}; color: {t.text_secondary}; border-radius: 3px;
    padding: 2px 6px; font-size: {FONT_CAPTION}px; text-align: left;
}}
QPushButton[role="stagebar"]:checked {{ background: {t.accent}; color: {t.on_accent}; }}

QLineEdit, QPlainTextEdit, QComboBox {{
    background: {t.control}; color: {t.text}; border: 1px solid transparent;
    border-radius: {r}px; padding: 5px 8px;
    selection-background-color: {t.accent}; selection-color: {t.on_accent};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 1px solid {t.accent}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ image: url({arrow}); width: 10px; height: 10px; }}
QComboBox QAbstractItemView {{
    background: {t.canvas}; border: none; outline: none;
    selection-background-color: {t.accent}; selection-color: {t.on_accent};
}}

QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QSplitter::handle {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:vertical {{
    background: {t.control_hover}; border-radius: 3px; min-height: 32px; margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {t.control_hover}; border-radius: 3px; min-width: 32px; margin: 2px;
}}
QScrollBar::handle:hover {{ background: {t.text_muted}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QSlider::groove:horizontal {{ height: 4px; background: {t.control}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {t.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {t.accent}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
}}
QToolTip {{ background: {t.raised}; color: {t.text}; border: none; padding: 4px 6px; }}
QMenu {{ background: {t.canvas}; padding: 4px; }}
QMenu::item {{ padding: 5px 20px; border-radius: 4px; }}
QMenu::item:selected {{ background: {t.accent}; color: {t.on_accent}; }}
"""


def set_role(widget: QWidget, role: str) -> None:
    """設定元件的 `role`（QSS 依它套樣式）；已顯示的元件要重新 polish 才會更新。"""
    widget.setProperty("role", role)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)


def apply(app: QApplication, scheme: Qt.ColorScheme | None = None) -> Tokens:
    """把主題套用到整個 App；`scheme` 省略時跟隨系統目前的深淺色。"""
    global _current
    if scheme is None:
        scheme = QGuiApplication.styleHints().colorScheme()
    tokens = tokens_for(scheme)
    _current = tokens
    app.setPalette(palette(tokens))
    app.setStyleSheet(stylesheet(tokens))
    return tokens
