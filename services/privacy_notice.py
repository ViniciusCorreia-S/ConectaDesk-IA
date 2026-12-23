"""Carregamento e versionamento do Aviso de Privacidade do ConectaDesk IA."""

from pathlib import Path

PRIVACY_NOTICE_VERSION = "1.0"
PRIVACY_NOTICE_PATH = (
    Path(__file__).resolve().parents[1] / "docs" / "AVISO_DE_PRIVACIDADE.md"
)


def load_privacy_notice() -> str:
    """Carrega o aviso exibido na tela de cadastro.

    O arquivo Markdown é a fonte única do texto apresentado ao usuário e da
    documentação mantida no repositório.
    """
    try:
        content = PRIVACY_NOTICE_PATH.read_text(encoding="utf-8").strip()
    except OSError as error:
        raise RuntimeError(
            "Não foi possível carregar o Aviso de Privacidade. "
            "Verifique se docs/AVISO_DE_PRIVACIDADE.md está presente."
        ) from error

    if not content:
        raise RuntimeError("O Aviso de Privacidade está vazio.")

    return content
