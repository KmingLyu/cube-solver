"""核心的具名例外。

server 只要依例外類別對應 HTTP 狀態碼（422 / 408 / 503），不需要知道細節；
`str(例外)` 就是給使用者看的原因說明。
"""


class CubeSolverError(Exception):
    """所有求解器例外的基底類別。"""


# ── 輸入不合法（HTTP 422）──────────────────────────────────────────


class InvalidInputError(CubeSolverError):
    """使用者輸入有誤，對應 HTTP 422。"""


class InvalidCubeError(InvalidInputError):
    """方塊狀態不合法的基底類別。"""


class ColorCountError(InvalidCubeError):
    """facelet 字串長度、顏色種類或每色數量不對。"""


class InvalidPieceError(InvalidCubeError):
    """出現不存在的塊（顏色組合錯誤）或同一塊出現兩次。"""


class ParityError(InvalidCubeError):
    """角塊與邊塊的排列奇偶不一致（例如只交換了兩個邊塊）。"""


class TwistError(InvalidCubeError):
    """角塊方向總和不是 3 的倍數（單獨扭了一個角）。"""


class FlipError(InvalidCubeError):
    """邊塊方向總和不是偶數（單獨翻了一個邊）。"""


class NotationError(InvalidInputError):
    """記號錯誤的基底類別；`token` 指出是哪一個代號。"""

    def __init__(self, message: str, token: str) -> None:
        super().__init__(message)
        self.token = token


class UnknownTokenError(NotationError):
    """未定義的代號。"""


class UnsupportedMoveError(NotationError):
    """本版不支援的轉法（寬層轉、M/E/S）。"""


class MoveSetError(InvalidInputError):
    """限定轉法的格式錯誤，或與階段轉法的交集為空。"""


class UnsolvableError(InvalidInputError):
    """在限定轉法下不可解。"""


class MethodError(InvalidInputError):
    """解法 preset 不存在或格式錯誤。"""


# ── 其他 ───────────────────────────────────────────────────────────


class SolveTimeoutError(CubeSolverError):
    """超時且沒有任何解，對應 HTTP 408。"""


class TablesNotReadyError(CubeSolverError):
    """需要的表還沒建立，對應 HTTP 503。request 中不建表。"""
