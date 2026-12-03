"""Gera as capturas de tela do programa de computador para a página do projeto.

Roda sem monitor (Qt offscreen) e com uma pasta de dados temporária e vazia,
para que nenhum histórico, arquivo ou configuração pessoal apareça nas imagens.

Uso, a partir da raiz do repositório:
    congo-grey-parrot-desktop/.venv/bin/python scripts/capturar_telas.py
As imagens vão para site/telas/.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "site" / "telas"

# Exemplo fictício, o mesmo das capturas do Flathub.
REUNIAO = (
    "Ana: Bom dia a todos. Hoje vamos revisar o cronograma do projeto do aplicativo.\n"
    "Bruno: O cronograma do aplicativo atrasou duas semanas por causa da integração com o servidor.\n"
    "Ana: Ficou decidido que a integração com o servidor terá prioridade nesta semana.\n"
    "Carla: Eu vou preparar o relatório de testes do aplicativo até sexta.\n"
    "Bruno: Quem vai falar com o cliente sobre o novo cronograma?\n"
    "Ana: Combinamos de apresentar o cronograma novo ao cliente na segunda.\n"
)
FALA = (
    "Bom dia a todos. Hoje vamos revisar o cronograma do projeto do aplicativo. "
    "O cronograma atrasou duas semanas por causa da integração com o servidor."
)

PAGINAS = (
    "home", "transcribe", "speech", "translate", "subtitles", "summary", "convert",
    "documents", "library", "models", "history", "settings", "ai",
)


PROIBIDOS = tuple(
    texto
    for texto in (str(Path.home()), os.environ.get("USER", ""), os.environ.get("LOGNAME", ""))
    if len(texto) > 2
)


def dados_pessoais(janela, tipos) -> str:
    """Devolve o primeiro texto da janela que contém a pasta pessoal ou o usuário."""
    for tipo in tipos:
        for widget in janela.findChildren(tipo):
            texto = widget.toPlainText() if hasattr(widget, "toPlainText") else widget.text()
            for proibido in PROIBIDOS:
                if proibido in texto:
                    return f"{type(widget).__name__}: ...{proibido}..."
    return ""


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    with tempfile.TemporaryDirectory(prefix="congo-telas-") as pasta:
        # Isola tudo o que o programa possa ler ou gravar na pasta pessoal.
        os.environ["HOME"] = pasta
        for var in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            os.environ[var] = str(Path(pasta) / var.lower())

        from PySide6.QtWidgets import QApplication

        from congo_grey_parrot.ui.session import Session
        from congo_grey_parrot.ui.theme import apply_theme
        from congo_grey_parrot.ui.window import MainWindow

        from PySide6.QtWidgets import QLabel, QLineEdit, QPlainTextEdit

        app = QApplication(sys.argv)
        app.setStyle("Fusion")
        SAIDA.mkdir(parents=True, exist_ok=True)
        for tema in ("light", "dark"):
            apply_theme(app, tema, 1.0)
            sessao = Session(Path(pasta) / f"dados-{tema}")
            sessao.db.set_setting("theme", tema)
            janela = MainWindow(sessao)
            janela.resize(1280, 800)
            janela.transcribe.result.setPlainText(FALA)
            janela.speech.text.setPlainText(FALA)
            janela.translate.source.setPlainText(FALA)
            janela.translate.result.setPlainText(
                "Good morning, everyone. Today we will review the app project schedule. "
                "The schedule slipped two weeks because of the server integration."
            )
            janela.summary.source.setPlainText(REUNIAO)
            janela.summary._run()
            # O AI Conector mostra o caminho real do programa: troca por um genérico.
            detalhes = janela.pages["ai"].details
            detalhes.setPlainText(detalhes.toPlainText().replace(str(RAIZ), "~/CongoGreyParrot"))
            vazamento = dados_pessoais(janela, (QLabel, QLineEdit, QPlainTextEdit))
            if vazamento:
                print(f"dado pessoal na tela, captura cancelada: {vazamento}", file=sys.stderr)
                return 1
            janela.show()
            for nome in PAGINAS:
                janela.show_page(nome)
                app.processEvents()
                sufixo = "" if tema == "light" else "-escuro"
                destino = SAIDA / f"{nome}{sufixo}.png"
                if not janela.grab().save(str(destino), "PNG"):
                    print(f"falhou: {destino}", file=sys.stderr)
                    return 1
                print(destino.relative_to(RAIZ))
            janela.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
