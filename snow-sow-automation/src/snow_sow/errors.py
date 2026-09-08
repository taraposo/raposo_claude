"""Excecoes do dominio."""


class SowError(Exception):
    """Erro base do projeto."""


class DocumentError(SowError):
    """Falha ao ler o documento Word."""


class ExtractionError(SowError):
    """Falha ao transformar o documento em um SOW estruturado."""


class FieldMapError(SowError):
    """Mapa de campos ausente, incompleto ou invalido."""


class MissingRequiredField(SowError):
    """Campo obrigatorio do formulario nao foi encontrado no documento."""


class AutomationError(SowError):
    """Falha ao dirigir o navegador contra o ServiceNow."""
