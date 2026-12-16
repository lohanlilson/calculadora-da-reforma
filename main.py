"""Calculadora da Reforma — ponto de entrada."""
import os
import sys


def main():
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        saida = sys.argv[i + 1] if len(sys.argv) > i + 1 else None
        if not os.environ.get("QT_QPA_PLATFORM") and os.name != "nt":
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from reforma.selftest import executar
        sys.exit(executar(saida))

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from reforma import APP_NAME, motores, resource, tema

    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LohanLilson.CalculadoraDaReforma")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    ic = resource("assets", "reforma.ico")
    if os.path.exists(ic):
        app.setWindowIcon(QIcon(ic))
    from reforma.janela import tema_escuro_salvo
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)  # não segue o modo escuro do Windows
    except AttributeError:
        pass
    tema.aplicar(app, tema_escuro_salvo())  # claro por padrão; escuro só se escolhido em Exibir
    app.aboutToQuit.connect(motores.parar_todos)

    from reforma.janela import Janela
    j = Janela()
    j.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
