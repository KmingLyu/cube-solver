"""播放狀態機：目前播到第幾步、是否播放中、速度。

不依賴 Qt：介面按下按鈕時呼叫這裡的方法，拿到「要做動畫的轉動」交給 3D view；
跳段、回到開頭／結尾則直接換成新的狀態，不做動畫。
"""

from typing import Protocol

from cube_solver.gui.cube_model import CubeModel, inverse_token

MIN_SPEED = 0.25
MAX_SPEED = 4.0
BASE_MOVE_SECONDS = 0.3
"""速度 1× 時每一步動畫的秒數。"""


class _StageLike(Protocol):
    name: str
    moves_standard: str


class _SolutionLike(Protocol):
    stages: list
    scramble_standard: str | None


class Player:
    """播放解法：起點狀態 ＋ 依段分好的轉動。"""

    def __init__(self, start: CubeModel, stages: list[tuple[str, list[str]]]) -> None:
        """
        Args:
            start: 播放起點（打亂後的狀態）。
            stages: 各段的名稱與標準記號 token（可含 x/y/z）。
        """
        self._start = start.copy()
        self.stages = stages
        self.tokens: list[str] = [t for _, tokens in stages for t in tokens]
        # 各段在整串 token 中的起點，時間軸點某段時跳到這裡
        self.stage_starts: list[int] = []
        count = 0
        for _, tokens in stages:
            self.stage_starts.append(count)
            count += len(tokens)
        self.index = 0
        self.model = start.copy()
        self.playing = False
        self._speed = 1.0

    @property
    def start(self) -> CubeModel:
        """播放起點（打亂後的狀態）的複本。"""
        return self._start.copy()

    @classmethod
    def from_solution(cls, solution: _SolutionLike, facelets: str | None = None) -> "Player":
        """由 `api.solve()` 的結果建立。

        打亂輸入時起點是 `scramble_standard`（含 x/y/z）套用到復原狀態；
        facelet 輸入時直接以該 facelet 狀態為起點。
        """
        start = CubeModel(facelets) if facelets else CubeModel()
        if facelets is None and solution.scramble_standard:
            start.apply_all(solution.scramble_standard.split())
        stages = [(s.name, s.moves_standard.split()) for s in solution.stages]
        return cls(start, stages)

    # ── 速度 ──────────────────────────────────────────────────────

    @property
    def speed(self) -> float:
        """播放速度倍率，限制在 0.25×～4×。"""
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        self._speed = min(MAX_SPEED, max(MIN_SPEED, float(value)))

    def move_duration(self) -> float:
        """每一步動畫的秒數。"""
        return BASE_MOVE_SECONDS / self._speed

    # ── 位置 ──────────────────────────────────────────────────────

    @property
    def at_end(self) -> bool:
        """是否已播到最後一步之後。"""
        return self.index >= len(self.tokens)

    def current_stage(self) -> int:
        """目前所在的段：下一步屬於的那一段；已在結尾時為最後一個有轉動的段。

        空的段（例如剛好不需要 OLL）沒有任何一步，所以不會是目前段。
        """
        current = 0
        for i, ((_, tokens), start) in enumerate(zip(self.stages, self.stage_starts, strict=True)):
            if not tokens:
                continue
            current = i
            if self.index < start + len(tokens):
                break
        return current

    def seek(self, index: int) -> None:
        """直接跳到第 `index` 步之前的狀態（前 `index` 步已執行）並暫停；超出範圍時夾在兩端。

        從起點重新套用，不做動畫（點選解法面板的某一步時用）。
        """
        self.pause()
        self._seek(index)

    def _seek(self, index: int) -> None:
        """跳到某一步之前的狀態（從起點重新套用，不做動畫），不改變播放狀態。"""
        self.index = max(0, min(index, len(self.tokens)))
        self.model = self._start.copy()
        self.model.apply_all(self.tokens[: self.index])

    def to_start(self) -> None:
        """回到開頭並暫停。"""
        self.pause()
        self._seek(0)

    def to_end(self) -> None:
        """跳到結尾並暫停。"""
        self.pause()
        self._seek(len(self.tokens))

    def jump_to_stage(self, stage: int) -> None:
        """跳到某段的開頭並暫停。"""
        self.pause()
        self._seek(self.stage_starts[stage])

    # ── 一步一步 ──────────────────────────────────────────────────

    def step_forward(self) -> str | None:
        """往後一步，回傳要做動畫的轉動；已在結尾時回傳 None 並停止播放。"""
        if self.at_end:
            self.playing = False
            return None
        token = self.tokens[self.index]
        self.model.apply(token)
        self.index += 1
        return token

    def step_back(self) -> str | None:
        """往前一步，回傳要做動畫的（反向）轉動；已在開頭時回傳 None。"""
        if self.index == 0:
            return None
        self.index -= 1
        token = inverse_token(self.tokens[self.index])
        self.model.apply(token)
        return token

    # ── 播放 ──────────────────────────────────────────────────────

    def play(self) -> None:
        """開始播放；已在結尾時從頭播。"""
        if self.at_end:
            self._seek(0)
        self.playing = True

    def pause(self) -> None:
        """暫停。"""
        self.playing = False
