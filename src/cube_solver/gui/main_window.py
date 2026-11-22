"""主視窗：輸入、求解設定、背景求解、解法列表、3D 播放與記號切換。

演算法一律透過 `cube_solver.api`；記號轉換用 `cube_solver.notation.mapping`（與求解同一套規則）。
3D view 由外部注入：正式執行時是 `CubeView`（OpenGL），測試時換成不需要 OpenGL 的假 view。
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from cube_solver import api
from cube_solver.colors import scheme
from cube_solver.errors import CubeSolverError
from cube_solver.gui.cube_model import CubeModel
from cube_solver.gui.player import MAX_SPEED, MIN_SPEED, Player
from cube_solver.gui.settings import DISPLAY_MODES, UiSettings
from cube_solver.gui.solve_worker import FunctionThread
from cube_solver.notation import mapping

FACES = "URFDLB"
SPEED_STEP = 0.25
"""速度滑桿的刻度：0.25× 一格。"""
DISPLAY_LABELS = {"custom": "自訂代號", "standard": "標準記號", "both": "兩者並列"}
STRATEGIES = [("ida", "IDA*（保證最佳，較慢）"), ("kociemba", "Kociemba（快速，不保證最佳）")]


@dataclass(frozen=True)
class SolveRequest:
    """一次求解的輸入（送到背景執行緒）。"""

    state: str
    method: str
    notation: str
    allowed_moves: str | None
    allow_rotations: bool
    strategy: str
    facelets: str | None
    """facelet 輸入時為該字串，播放起點直接用它。"""
    use_hold: bool = True
    """是否套用解法的 hold；選自訂顏色配置時為 False（以使用者的拿法求解）。"""

    def run(self) -> api.Solution:
        """呼叫核心求解（在背景執行緒執行）。"""
        return api.solve(
            self.state,
            self.method,
            notation=self.notation,
            allowed_moves=self.allowed_moves,
            allow_rotations=self.allow_rotations,
            strategy=self.strategy,
            use_hold=self.use_hold,
        )


class CubeViewLike(Protocol):
    """主視窗需要的 3D view 介面（`CubeView` 與測試用的假 view 都符合）。"""

    def set_model(self, model: CubeModel) -> None: ...

    def animate(
        self, token: str, duration: float, after: CubeModel, done: Callable[[], None]
    ) -> None: ...

    def is_animating(self) -> bool: ...

    def set_colors(self, color_scheme: scheme.ColorScheme) -> None: ...

    def reset_camera(self) -> None: ...


class MainWindow(QMainWindow):
    """魔術方塊求解器的主視窗。"""

    def __init__(self, view: QWidget, settings: UiSettings, tables_ready: bool = True) -> None:
        """
        Args:
            view: 3D view（需符合 `CubeViewLike`）。
            settings: 使用者設定（記號、顯示方式）。
            tables_ready: 表是否已就緒；未就緒時不能求解。
        """
        super().__init__()
        self.setWindowTitle("魔術方塊求解器")
        self.view = view
        self._view: CubeViewLike = view  # type: ignore[assignment]
        self._settings = settings
        self._tables_ready = tables_ready
        self._thread: FunctionThread | None = None
        self.solution: api.Solution | None = None
        self.player: Player | None = None
        self._request: SolveRequest | None = None
        self.message_is_error = False

        self._build_widgets()
        self._load_choices()
        self._connect()
        self._update_solve_enabled()
        self._update_playback_enabled()

    # ── 版面 ──────────────────────────────────────────────────────

    def _build_widgets(self) -> None:
        # 拿法：顏色配置決定每個方向是什麼顏色；自訂配置時解法以這個拿法求解
        self.color_combo = QComboBox()
        self.color_message = QLabel()
        self.color_message.setStyleSheet("color: #c62828")
        self.color_message.setWordWrap(True)
        self.color_message.hide()
        color_box = QGroupBox("拿法與顏色")
        color_layout = QVBoxLayout(color_box)
        row = QHBoxLayout()
        row.addWidget(QLabel("顏色配置"))
        row.addWidget(self.color_combo, 1)
        color_layout.addLayout(row)
        color_hint = QLabel(
            "「標準」為白上綠前，解法照常套用預設拿法；自訂配置時打亂與解法都用你的拿法。"
        )
        color_hint.setWordWrap(True)
        color_hint.setStyleSheet("color: gray")
        color_layout.addWidget(color_hint)
        color_layout.addWidget(self.color_message)

        # 記號設定：轉動記號與解法顯示方式放在一起（同屬「記號」）
        self.notation_combo = QComboBox()
        self.display_buttons = QButtonGroup(self)
        display_row = QHBoxLayout()
        for mode in DISPLAY_MODES:
            radio = QRadioButton(DISPLAY_LABELS[mode])
            radio.setProperty("mode", mode)
            self.display_buttons.addButton(radio)
            display_row.addWidget(radio)
        self.notation_message = QLabel()
        self.notation_message.setStyleSheet("color: #c62828")
        self.notation_message.setWordWrap(True)
        self.notation_message.hide()
        notation_box = QGroupBox("記號")
        notation_layout = QVBoxLayout(notation_box)
        row = QHBoxLayout()
        row.addWidget(QLabel("轉動記號"))
        row.addWidget(self.notation_combo, 1)
        notation_layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("解法顯示"))
        row.addLayout(display_row, 1)
        notation_layout.addLayout(row)
        hint = QLabel("套用至打亂輸入、隨機打亂與解法顯示；沒有對應代號的轉法保留標準記號。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        notation_layout.addWidget(hint)
        notation_layout.addWidget(self.notation_message)

        # 輸入：打亂序列 / facelet 字串
        self.scramble_edit = QPlainTextEdit()
        self.scramble_edit.setPlaceholderText("例如 R U R' F2 D（可用自訂代號，也可含 x/y/z）")
        self.scramble_edit.setFixedHeight(60)
        self.random_button = QPushButton("隨機打亂")
        scramble_page = QWidget()
        page = QVBoxLayout(scramble_page)
        page.addWidget(self.scramble_edit)
        page.addWidget(self.random_button, 0, Qt.AlignmentFlag.AlignRight)
        self.facelet_edit = QPlainTextEdit()
        self.facelet_edit.setPlaceholderText("54 字元，依 URFDLB 順序，例如 UUUUUUUUURRRRRRRRR…")
        self.facelet_edit.setFixedHeight(60)
        facelet_page = QWidget()
        QVBoxLayout(facelet_page).addWidget(self.facelet_edit)
        self.input_tabs = QTabWidget()
        self.input_tabs.addTab(scramble_page, "打亂序列")
        self.input_tabs.addTab(facelet_page, "Facelet 字串")

        # 求解設定
        self.method_combo = QComboBox()
        self.strategy_combo = QComboBox()
        for value, label in STRATEGIES:
            self.strategy_combo.addItem(label, value)
        self.face_checks: dict[str, QCheckBox] = {}
        faces_row = QHBoxLayout()
        for face in FACES:
            check = QCheckBox(face)
            check.setChecked(True)
            self.face_checks[face] = check
            faces_row.addWidget(check)
        self.allowed_edit = QLineEdit()
        self.allowed_edit.setPlaceholderText("或直接輸入，例如 <R,U> 或 R U2 F")
        self.rotations_check = QCheckBox("允許整顆轉動（x/y/z）")
        restrict_box = QGroupBox("限定轉法")
        restrict = QVBoxLayout(restrict_box)
        restrict.addLayout(faces_row)
        restrict.addWidget(self.allowed_edit)
        restrict.addWidget(self.rotations_check)

        self.solve_button = QPushButton("求解")
        self.solve_button.setDefault(True)
        self.message_label = QLabel()
        self.message_label.setWordWrap(True)

        controls = QVBoxLayout()
        controls.addWidget(color_box)
        controls.addWidget(notation_box)
        controls.addWidget(self.input_tabs)
        settings_row = QHBoxLayout()
        settings_row.addWidget(QLabel("解法"))
        settings_row.addWidget(self.method_combo, 1)
        # Kociemba 只能用在「只有一段、且是整顆復原」的解法（例如最佳解）；其他解法只能選 IDA*
        self.strategy_label = QLabel("策略")
        settings_row.addWidget(self.strategy_label)
        settings_row.addWidget(self.strategy_combo, 1)
        controls.addLayout(settings_row)
        controls.addWidget(restrict_box)
        controls.addWidget(self.solve_button)
        controls.addWidget(self.message_label)
        controls.addStretch(1)

        # 3D 與播放控制
        self.start_button = QPushButton("⏮")
        self.prev_button = QPushButton("◀")
        self.play_button = QPushButton("▶ 播放")
        self.next_button = QPushButton("▶")
        self.end_button = QPushButton("⏭")
        for button, tip in (
            (self.start_button, "回到開頭"),
            (self.prev_button, "上一步"),
            (self.next_button, "下一步"),
            (self.end_button, "跳到結尾"),
        ):
            button.setToolTip(tip)
        buttons = QHBoxLayout()
        for button in (
            self.start_button,
            self.prev_button,
            self.play_button,
            self.next_button,
            self.end_button,
        ):
            buttons.addWidget(button)
        self.step_label = QLabel()
        buttons.addWidget(self.step_label, 1, Qt.AlignmentFlag.AlignRight)
        # 重設視角與方塊狀態無關，放在播放按鈕之外
        self.reset_view_button = QPushButton("重設視角")
        self.reset_view_button.setToolTip("把滑鼠旋轉過的視角回到預設方位")
        buttons.addWidget(self.reset_view_button)
        # 分段時間軸：每段一個按鈕，寬度依步數
        self.timeline = QHBoxLayout()
        self.timeline.setSpacing(2)
        self.timeline_buttons: list[QPushButton] = []
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(round(MIN_SPEED / SPEED_STEP), round(MAX_SPEED / SPEED_STEP))
        self.speed_slider.setValue(round(1 / SPEED_STEP))
        self.speed_label = QLabel("1×")
        speed_row = QHBoxLayout()
        speed_row.addWidget(QLabel("速度"))
        speed_row.addWidget(self.speed_slider, 1)
        speed_row.addWidget(self.speed_label)
        viewer = QVBoxLayout()
        viewer.addWidget(self.view, 1)
        viewer.addLayout(self.timeline)
        viewer.addLayout(buttons)
        viewer.addLayout(speed_row)

        # 解法
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        self.optimality_label = QLabel()
        self.optimality_label.setWordWrap(True)
        self.stage_list = QListWidget()
        result = QVBoxLayout()
        title = QLabel("解法")
        title.setStyleSheet("font-weight: bold")
        result.addWidget(title)
        result.addWidget(self.summary_label)
        result.addWidget(self.optimality_label)
        result.addWidget(self.stage_list, 1)

        root = QHBoxLayout()
        root.addLayout(controls, 3)
        root.addLayout(viewer, 4)
        root.addLayout(result, 3)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)
        self.resize(1280, 720)

    def _load_choices(self) -> None:
        for info in api.method_infos():
            self.method_combo.addItem(str(info["name"]), info["id"])
        self._method_names = {info["id"]: str(info["name"]) for info in api.method_infos()}
        self._optimal_methods = set(api.optimal_method_ids())
        names = api.notation_names()
        for name in names:
            label = "標準記號" if name == mapping.STANDARD else name
            self.notation_combo.addItem(label, name)
        saved = self._settings.notation
        self._notation = saved if saved in names else mapping.STANDARD
        self.notation_combo.setCurrentIndex(names.index(self._notation))
        display = self._settings.display
        for button in self.display_buttons.buttons():
            button.setChecked(button.property("mode") == display)
        self._load_color_schemes()

    def _load_color_schemes(self) -> None:
        """顏色配置選單：標準 ＋ 各 preset；還原上次的選擇（不存在或不合法時用標準）。"""
        self.color_combo.addItem(scheme.STANDARD.name, scheme.STANDARD_ID)
        for scheme_id in scheme.list_schemes():
            try:
                label = scheme.load(scheme_id).name
            except CubeSolverError:
                label = scheme_id  # 內容有誤仍列出，選取時再說明原因
            self.color_combo.addItem(label, scheme_id)
        saved = self._settings.color_scheme
        try:
            current = scheme.get(saved)
        except CubeSolverError:
            current = scheme.STANDARD
        self._color_scheme = current.id
        self.color_combo.setCurrentIndex(self.color_combo.findData(current.id))
        self._view.set_colors(current)

    def _connect(self) -> None:
        self._kept_strategy = str(self.strategy_combo.currentData())
        self.method_combo.currentIndexChanged.connect(self._update_strategy_choices)
        self._update_strategy_choices()
        self.notation_combo.currentIndexChanged.connect(self._on_notation_changed)
        self.display_buttons.buttonClicked.connect(self._on_display_changed)
        self.random_button.clicked.connect(self.random_scramble)
        self.solve_button.clicked.connect(self.solve)
        self.start_button.clicked.connect(self.to_start)
        self.prev_button.clicked.connect(self.step_back)
        self.play_button.clicked.connect(self.toggle_play)
        self.next_button.clicked.connect(self.step_forward)
        self.end_button.clicked.connect(self.to_end)
        self.speed_slider.valueChanged.connect(self._on_speed_changed)
        self.color_combo.currentIndexChanged.connect(self._on_color_scheme_changed)
        self.reset_view_button.clicked.connect(self.reset_view)

    # ── 狀態 ──────────────────────────────────────────────────────

    def set_tables_ready(self, ready: bool) -> None:
        """表就緒後才允許求解與隨機打亂（隨機打亂需要 Kociemba 的表）。"""
        self._tables_ready = ready
        self._update_solve_enabled()

    def _update_solve_enabled(self) -> None:
        busy = self._thread is not None
        self.solve_button.setEnabled(self._tables_ready and not busy)
        # 求解中不能換配置：結果的拿法要與畫面一致
        self.color_combo.setEnabled(not busy)
        self.random_button.setEnabled(self._tables_ready)
        if not self._tables_ready:
            self._show_message("表尚未就緒，完成前無法求解。")

    def _show_message(self, text: str, error: bool = False) -> None:
        self.message_label.setText(text)
        self.message_is_error = error
        self.message_label.setStyleSheet("color: #c62828" if error else "")

    def _notes(self, name: str | None = None) -> mapping.Notation | None:
        """記號名稱 → 對照表；標準記號為 None。每次重新讀檔，修改 YAML 後即時生效。"""
        name = self._notation if name is None else name
        return None if name == mapping.STANDARD else mapping.load(name)

    @property
    def notation(self) -> str:
        """目前選的轉動記號。"""
        return self._notation

    def display_mode(self) -> str:
        """目前的解法顯示方式。"""
        button = self.display_buttons.checkedButton()
        return str(button.property("mode")) if button else "both"

    def _update_strategy_choices(self) -> None:
        """依解法調整策略選單：單一段、整顆復原的解法可選 Kociemba，其他只能選 IDA*。

        切到只能選 IDA* 的解法時記住原本的選擇，切回來時還原。
        """
        allowed = self.method_combo.currentData() in self._optimal_methods
        item = self.strategy_combo.model().item(self.strategy_combo.findData("kociemba"))
        if allowed:
            item.setEnabled(True)
            self.strategy_combo.setCurrentIndex(self.strategy_combo.findData(self._kept_strategy))
            return
        if item.isEnabled():
            self._kept_strategy = str(self.strategy_combo.currentData())
        item.setEnabled(False)
        self.strategy_combo.setCurrentIndex(self.strategy_combo.findData("ida"))

    def strategy(self) -> str:
        """求解用的策略：多段解法只能選 IDA*，完整指定的段固定用 IDA*（保證最短）。"""
        if self.method_combo.currentData() in self._optimal_methods:
            return str(self.strategy_combo.currentData())
        return "ida"

    def input_mode(self) -> str:
        """`scramble` 或 `facelets`（目前的輸入分頁）。"""
        return "scramble" if self.input_tabs.currentIndex() == 0 else "facelets"

    def allowed_moves(self) -> str | None:
        """限定轉法：文字優先；沒填文字時用勾選的面；全部勾選代表不限定。"""
        text = self.allowed_edit.text().strip()
        if text:
            return text
        faces = [f for f, check in self.face_checks.items() if check.isChecked()]
        if len(faces) == len(FACES):
            return None
        return f"<{','.join(faces)}>"

    # ── 記號 ──────────────────────────────────────────────────────

    def _on_notation_changed(self, index: int) -> None:
        new = str(self.notation_combo.itemData(index))
        if new == self._notation:
            return
        text = self.scramble_edit.toPlainText().strip()
        try:
            converted = mapping.translate(text, self._notes(), self._notes(new)) if text else ""
        except CubeSolverError as e:
            # 轉不過去：保留原文字與原設定，並說明原因
            self.notation_message.setText(self._format_error(e))
            self.notation_message.show()
            self.notation_combo.blockSignals(True)
            self.notation_combo.setCurrentIndex(self.notation_combo.findData(self._notation))
            self.notation_combo.blockSignals(False)
            return
        self.notation_message.hide()
        self._notation = new
        self._settings.notation = new
        if text:
            self.scramble_edit.setPlainText(converted)
        self._render_stages()

    # ── 顏色配置與視角 ────────────────────────────────────────────

    @property
    def color_scheme(self) -> str:
        """目前的顏色配置 id（`standard` 為標準配置）。"""
        return self._color_scheme

    def _on_color_scheme_changed(self, index: int) -> None:
        new_id = str(self.color_combo.itemData(index))
        if new_id == self._color_scheme:
            return
        try:
            new = scheme.get(new_id)  # 每次重新讀檔，修改 YAML 後即時生效
        except CubeSolverError as e:
            # 不合法：說明原因，保留原本的選擇
            self.color_message.setText(self._format_error(e))
            self.color_message.show()
            self.color_combo.blockSignals(True)
            self.color_combo.setCurrentIndex(self.color_combo.findData(self._color_scheme))
            self.color_combo.blockSignals(False)
            return
        self.color_message.hide()
        # 「標準」照常套用解法的 hold、自訂配置不套用；兩者互換代表拿法改變
        hold_changed = (self._color_scheme == scheme.STANDARD_ID) != (new_id == scheme.STANDARD_ID)
        self._color_scheme = new_id
        self._settings.color_scheme = new_id
        if hold_changed and self.solution is not None and api.method_has_hold(self.solution.method):
            self._clear_solution("顏色配置改變了拿法，請重新求解。")
        self._view.set_colors(new)

    def _clear_solution(self, message: str) -> None:
        """清除解法、播放器與時間軸，畫面回到復原狀態。"""
        self.solution = None
        self.player = None
        self._render_stages()
        self._build_timeline()
        self._view.set_model(CubeModel())
        self._update_playback_enabled()
        self._show_message(message)

    def reset_view(self) -> None:
        """視角回到預設方位；方塊狀態與播放位置不變。"""
        self._view.reset_camera()

    def _on_display_changed(self) -> None:
        self._settings.display = self.display_mode()
        self._render_stages()

    def random_scramble(self) -> None:
        """產生隨機狀態打亂，以目前的轉動記號顯示。"""
        try:
            scramble = api.random_scramble()
            text = mapping.translate(scramble, None, self._notes())
        except CubeSolverError as e:
            self._show_message(f"無法產生打亂：{self._format_error(e)}", error=True)
            return
        self.input_tabs.setCurrentIndex(0)
        self.scramble_edit.setPlainText(text)
        self.notation_message.hide()

    # ── 求解 ──────────────────────────────────────────────────────

    def solve(self) -> None:
        """在背景執行緒求解；完成後顯示解法並載入播放器。"""
        if self._thread is not None or not self._tables_ready:
            return
        facelets = None
        if self.input_mode() == "facelets":
            facelets = self.facelet_edit.toPlainText().strip()
        request = SolveRequest(
            state=facelets if facelets is not None else self.scramble_edit.toPlainText(),
            method=str(self.method_combo.currentData()),
            notation=self._notation,
            allowed_moves=self.allowed_moves(),
            allow_rotations=self.rotations_check.isChecked(),
            strategy=self.strategy(),
            facelets=facelets,
            use_hold=self._color_scheme == scheme.STANDARD_ID,
        )
        self._request = request
        thread = FunctionThread(lambda _t: request.run())
        thread.succeeded.connect(self._on_solved)
        thread.failed.connect(self._on_solve_failed)
        thread.finished.connect(self._on_thread_finished)
        self._thread = thread
        self._update_solve_enabled()
        self._show_message("求解中…")
        thread.start()

    def is_solving(self) -> bool:
        """是否有求解正在進行。"""
        return self._thread is not None

    def _on_thread_finished(self) -> None:
        if self._thread is not None:
            self._thread.deleteLater()
        self._thread = None
        self._update_solve_enabled()

    def _on_solved(self, solution: api.Solution) -> None:
        self.show_solution(solution, facelets=self._request.facelets if self._request else None)

    def _on_solve_failed(self, error: Exception) -> None:
        self._show_message(f"錯誤：{self._format_error(error)}", error=True)

    @staticmethod
    def _format_error(error: Exception) -> str:
        token = getattr(error, "token", None)
        text = str(error)
        if token and token not in text:
            text += f"（代號：{token}）"
        return text

    def show_solution(self, solution: api.Solution, facelets: str | None = None) -> None:
        """顯示解法並載入播放器（求解完成時呼叫；測試也可直接呼叫）。"""
        self.solution = solution
        note = "" if solution.complete else "（超時，只完成部分階段）"
        self._show_message(f"完成：{solution.total_length} 步{note}", error=not solution.complete)
        self._render_stages()
        self.player = Player.from_solution(solution, facelets=facelets)
        self.player.speed = self.speed_slider.value() * SPEED_STEP
        self._view.set_model(self.player.model)
        self._build_timeline()
        self._update_playback_enabled()

    # ── 解法列表 ──────────────────────────────────────────────────

    def stage_texts(self) -> list[list[str]]:
        """解法列表的內容：每段一個清單，第一行是段名與步數，其後是轉法。"""
        return [self.stage_list.item(i).text().split("\n") for i in range(self.stage_list.count())]

    def _render_stages(self) -> None:
        sol = self.solution
        self.stage_list.clear()
        if sol is None:
            self.summary_label.clear()
            self.optimality_label.clear()
            return
        rot = f"，整顆轉動 {sol.rotations} 次" if sol.rotations else ""
        name = self._method_names.get(sol.method, sol.method)
        seconds = sol.elapsed_ms / 1000
        digits = 2 if sol.elapsed_ms < 10000 else 1
        self.summary_label.setText(
            f"{name}：共 {sol.total_length} 步（HTM{rot}），耗時 {seconds:.{digits}f} 秒"
        )
        self.optimality_label.setText(self._optimality_note(sol))
        mode = self.display_mode()
        try:
            notes = self._notes()
        except CubeSolverError:
            notes = None
        for stage in sol.stages:
            custom = " ".join(mapping.collapse(stage.moves_standard.split(), notes))
            if mode == "custom":
                lines = [custom]
            elif mode == "standard":
                lines = [stage.moves_standard]
            else:
                lines = [custom, stage.moves_standard]
            # 兩者相同時只顯示一行
            lines = list(dict.fromkeys(line or "（不需要轉動）" for line in lines))
            self.stage_list.addItem("\n".join([f"{stage.name}（{stage.length} 步）", *lines]))

    def _optimality_note(self, sol: api.Solution) -> str:
        """說明這個解是否保證最短；只對可證明最短的解法顯示。"""
        if sol.method not in self._optimal_methods:
            return ""
        if sol.optimal:
            return "已證明是最短解。"
        if self._request is not None and self._request.strategy == "kociemba":
            return "Kociemba 求的是快速的短解，不保證最短。"
        return "時限內沒能證明這是最短解：回傳的是 Kociemba 找到的解（≤ 20 步），最短解可能更短。"

    # ── 播放 ──────────────────────────────────────────────────────

    def _build_timeline(self) -> None:
        for button in self.timeline_buttons:
            self.timeline.removeWidget(button)
            button.deleteLater()
        self.timeline_buttons = []
        if self.player is None:
            return
        for i, (name, tokens) in enumerate(self.player.stages):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setToolTip(f"{name}：{len(tokens)} 步")
            button.clicked.connect(lambda _checked=False, i=i: self.jump_to_stage(i))
            self.timeline.addWidget(button, max(1, len(tokens)))
            self.timeline_buttons.append(button)

    def _update_playback_enabled(self) -> None:
        has = self.player is not None and bool(self.player.tokens)
        for button in (
            self.start_button,
            self.prev_button,
            self.play_button,
            self.next_button,
            self.end_button,
        ):
            button.setEnabled(has)
        playing = self.player is not None and self.player.playing
        self.play_button.setText("⏸ 暫停" if playing else "▶ 播放")
        if self.player is None:
            self.step_label.clear()
            return
        self.step_label.setText(f"{self.player.index} / {len(self.player.tokens)}")
        current = self.player.current_stage()
        for i, button in enumerate(self.timeline_buttons):
            button.setChecked(i == current)

    def _animate(self, token: str) -> None:
        assert self.player is not None
        self._view.animate(
            token, self.player.move_duration(), self.player.model.copy(), self._on_animation_done
        )
        self._update_playback_enabled()

    def _on_animation_done(self) -> None:
        if self.player is not None and self.player.playing:
            token = self.player.step_forward()
            if token is not None:
                self._animate(token)
                return
        self._update_playback_enabled()

    def step_forward(self) -> None:
        """下一步（有動畫）。"""
        if self.player is None or self._view.is_animating():
            return
        self.player.pause()
        token = self.player.step_forward()
        if token is not None:
            self._animate(token)
        self._update_playback_enabled()

    def step_back(self) -> None:
        """上一步（有動畫）。"""
        if self.player is None or self._view.is_animating():
            return
        self.player.pause()
        token = self.player.step_back()
        if token is not None:
            self._animate(token)
        self._update_playback_enabled()

    def toggle_play(self) -> None:
        """播放／暫停。暫停時目前這一步的動畫會播完。"""
        if self.player is None:
            return
        if self.player.playing:
            self.player.pause()
            self._update_playback_enabled()
            return
        restarting = self.player.at_end
        self.player.play()
        if restarting:
            self._view.set_model(self.player.model)
        if not self._view.is_animating():
            self._on_animation_done()

    def _seek(self, action: Callable[[Player], None]) -> None:
        if self.player is None:
            return
        action(self.player)
        self._view.set_model(self.player.model)
        self._update_playback_enabled()

    def to_start(self) -> None:
        """回到開頭（打亂後的狀態）。"""
        self._seek(Player.to_start)

    def to_end(self) -> None:
        """跳到結尾。"""
        self._seek(Player.to_end)

    def jump_to_stage(self, stage: int) -> None:
        """跳到某段的開頭並暫停。"""
        self._seek(lambda p: p.jump_to_stage(stage))

    def _on_speed_changed(self, value: int) -> None:
        speed = value * SPEED_STEP
        self.speed_label.setText(f"{speed:g}×")
        if self.player is not None:
            self.player.speed = speed
