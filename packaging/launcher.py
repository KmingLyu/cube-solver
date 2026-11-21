"""PyInstaller 的進入點：PyInstaller 需要一個腳本檔，這裡只轉呼叫 `cube-solver` 指令。"""

from cube_solver.__main__ import main

if __name__ == "__main__":
    main()
