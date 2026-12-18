"""「準備方塊」頁的左欄，由上到下就是操作順序：

選輸入方式 → 輸入（打亂序列或顏色編輯）→ 下一步：求解。

只放控制項；解析、預覽與記號轉換在 `MainWindow`。
"""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from cube_solver.gui import theme
from cube_solver.gui.facelet_editor import FaceletEditor
from cube_solver.gui.widgets import SegmentedControl, SelectAllLabel, role_label, section_label

INPUT_LABELS = ["打亂序列", "顏色編輯"]

QWIDGETSIZE_MAX = (1 << 24) - 1
"""Qt 的「沒有上限」高度（C++ 的 QWIDGETSIZE_MAX；PySide6 沒有匯出這個常數）。"""


def _message_label(role: str, label: QLabel | None = None) -> QLabel:
    """打亂欄位下方的訊息行：會換行，可以用滑鼠或鍵盤選取並複製（唯讀）。

    `label` 省略時建立一般的 QLabel；也可以傳入子類別（例如點一下就全選的 SelectAllLabel）。

    焦點用 ClickFocus：點了才取得焦點（之後 ⌘A／⌘C 才有作用），
    但不加入 Tab 順序，免得 Tab 在訊息之間跳來跳去。
    """
    if label is None:
        label = QLabel()
    label.setProperty("role", role)
    label.setWordWrap(True)
    label.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse
        | Qt.TextInteractionFlag.TextSelectableByKeyboard
    )
    label.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
    return label


def _column() -> tuple[QWidget, QVBoxLayout]:
    widget = QWidget()
    col = QVBoxLayout(widget)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(theme.SPACE_SM)
    return widget, col


class PreparePage(QWidget):
    """輸入方塊狀態。輸入方式的開關放在輸入欄位正上方（親密性），主要按鈕緊接在輸入之後。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.input_switch = SegmentedControl(INPUT_LABELS)

        # 打亂序列
        self.scramble_edit = QPlainTextEdit()
        self.scramble_edit.setPlaceholderText("R U R' F2 D")
        self.scramble_edit.setFixedHeight(96)
        self.scramble_message = _message_label("error")
        self.scramble_message.hide()
        # 含括號群組時顯示展開預覽；和錯誤訊息同一位置，兩者不同時出現。
        # 標題「展開（N 步）」和轉法分成兩行：複製時只拿到轉法，不必再刪前綴。
        # 用次要文字色（caption）而不是更淡的 muted：這是使用者會讀、會複製的內容，對比要夠
        self.scramble_expansion_title = role_label("", "caption")
        self.scramble_expansion_moves = _message_label("caption", SelectAllLabel())
        self.scramble_expansion = QWidget()
        """展開預覽的容器（標題＋轉法）；顯示與隱藏都對它操作。"""
        expansion_col = QVBoxLayout(self.scramble_expansion)
        expansion_col.setContentsMargins(0, 0, 0, 0)
        expansion_col.setSpacing(theme.SPACE_XS)  # 兩行貼近，看得出是同一組
        expansion_col.addWidget(self.scramble_expansion_title)
        expansion_col.addWidget(self.scramble_expansion_moves)
        self.scramble_expansion.hide()
        # 這些訊息會依輸入出現／消失、高度跟著變：要讓堆疊重新取高度，
        # 否則多出的空間會被攤進元件之間。轉法換行時是轉法標籤在變大小，所以也要監看
        for watched in (
            self.scramble_message,
            self.scramble_expansion,
            self.scramble_expansion_moves,
        ):
            watched.installEventFilter(self)
        self.random_button = QPushButton("隨機打亂")
        scramble_page, col = _column()
        col.addWidget(section_label("打亂序列"))
        col.addWidget(self.scramble_edit)
        col.addWidget(self.scramble_message)
        col.addWidget(self.scramble_expansion)
        col.addSpacing(theme.SPACE_SM)
        row = QHBoxLayout()
        row.addWidget(self.random_button)
        row.addStretch(1)
        col.addLayout(row)
        # 頁面比內容高時，多出來的空間放在最下面，元件之間維持固定間距
        col.addStretch(1)

        # 顏色編輯：用展開圖與色票填入實體方塊的樣子（取代手打 facelet 字串）
        self.facelet_editor = FaceletEditor()
        editor_page, col = _column()
        col.addWidget(self.facelet_editor)

        self.input_tabs = QStackedWidget()
        """輸入方式：0 打亂序列、1 顏色編輯（與 `input_switch` 雙向同步）。"""
        self.input_tabs.addWidget(scramble_page)
        self.input_tabs.addWidget(editor_page)
        self.input_tabs.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.input_tabs.currentChanged.connect(self.input_switch.setCurrentIndex)
        self.input_switch.currentChanged.connect(self.input_tabs.setCurrentIndex)
        self.input_tabs.currentChanged.connect(self._fit_current_page)
        self._fit_current_page(0)

        # 這一頁唯一的主要按鈕：放在流程的最後、緊接著輸入（不放到視窗另一角）
        self.next_page_button = QPushButton("下一步：求解")
        self.next_page_button.setProperty("role", "primary")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.SPACE_SM)
        layout.addWidget(section_label("輸入方式"))
        switch_row = QHBoxLayout()
        switch_row.addWidget(self.input_switch)
        switch_row.addStretch(1)
        layout.addLayout(switch_row)
        layout.addSpacing(theme.SPACE_LG)
        layout.addWidget(self.input_tabs)
        layout.addSpacing(theme.SPACE_XL)
        layout.addWidget(self.next_page_button)
        layout.addStretch(1)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        """訊息行顯示、隱藏或改變大小時，重新讓堆疊貼合目前這一頁的高度。"""
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Resize):
            self._fit_current_page(self.input_tabs.currentIndex())
        return super().eventFilter(watched, event)

    def _fit_current_page(self, index: int) -> None:
        """頁面堆疊只取目前這一頁的高度。

        QStackedWidget 預設用最高那一頁的大小：顏色編輯比打亂序列高很多，切回打亂序列時
        多出來的高度會被攤到元件之間，「下一步」也會被推得離輸入很遠。
        把沒顯示的頁設成 Ignored，它就不再參與大小計算。

        這裡只通知版面「大小提示變了」（updateGeometry），不呼叫 adjustSize()：
        adjustSize() 會把頁面縮成建議寬度（約 256px），而堆疊本身大小沒變、不會重新排版，
        頁面就一直停在窄的寬度，換行的訊息還會因此和輸入框重疊。
        """
        for i in range(self.input_tabs.count()):
            page = self.input_tabs.widget(i)
            if page is None:
                continue
            policy = QSizePolicy.Policy.Preferred if i == index else QSizePolicy.Policy.Ignored
            page.setSizePolicy(policy, policy)
            page.updateGeometry()
        self._cap_height()
        self.input_tabs.updateGeometry()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        """寬度變了，換行文字的高度也跟著變，要重新算堆疊的高度上限。"""
        super().resizeEvent(event)
        self._cap_height()

    def _cap_height(self) -> None:
        """把堆疊的高度上限設成目前這一頁「在目前寬度下」真正需要的高度。

        會換行的訊息文字，大小提示是用很窄的寬度估的（行數多、很高）；QStackedWidget
        又不會依寬度換算高度，於是整頁被撐高。這裡用實際寬度算出高度，當成上限。
        寬度取整個左欄（堆疊左右沒有邊距，和左欄一樣寬）；堆疊自己的寬度在第一次排版前
        還不是實際寬度。
        """
        page = self.input_tabs.currentWidget()
        layout = page.layout() if page is not None else None
        if layout is None:
            self.input_tabs.setMaximumHeight(QWIDGETSIZE_MAX)
            return
        # 訊息行剛顯示或隱藏時，版面還留著舊的快取：先讓它失效再判斷與計算，
        # 否則從展開預覽換成錯誤訊息後，算出的高度會多出一行、把間距撐開。
        # 兩行訊息都隱藏時版面不再依寬度換算高度，這時不設上限。
        layout.invalidate()
        if not layout.hasHeightForWidth():
            self.input_tabs.setMaximumHeight(QWIDGETSIZE_MAX)
            return
        self.input_tabs.setMaximumHeight(layout.totalHeightForWidth(self.width()))
