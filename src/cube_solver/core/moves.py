"""核心認得的 18 種面轉名稱。

核心只處理這 18 種轉法（HTM）；自訂代號、整顆轉動等記號都在 notation 層換算。
"""

FACES: str = "URFDLB"
"""六個面，順序與 facelet 字串一致。"""

SUFFIXES: tuple[str, ...] = ("", "2", "'")
"""轉 90°、180°、270°（逆時針 90°）的後綴。"""

MOVE_NAMES: list[str] = [face + suffix for face in FACES for suffix in SUFFIXES]
"""18 種面轉：U U2 U' R R2 R' … B B2 B'。"""
