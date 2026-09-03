"""Excecoes do dominio."""


class AribaPOError(Exception):
    """Erro base do projeto."""


class DocumentLoadError(AribaPOError):
    """Falha ao ler o arquivo de entrada."""


class ExtractionError(AribaPOError):
    """Falha ao transformar o documento em uma requisicao estruturada."""


class ValidationError(AribaPOError):
    """A requisicao extraida nao passou nas regras de negocio."""


class ConnectorError(AribaPOError):
    """Falha na comunicacao com o Ariba."""


class AuthenticationError(ConnectorError):
    """Falha ao obter ou renovar o token OAuth."""
