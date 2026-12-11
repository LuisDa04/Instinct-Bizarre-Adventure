"""Errores de compilación que siempre conservan la línea donde se detectaron."""

from __future__ import annotations


class CompileError(Exception):
    """Error base de compilación que guarda línea y mensaje del fallo.

    Attributes:
        line: Línea (1-based) donde se detectó el error.
        message: Descripción del fallo sin prefijo de línea.
        code: Categoría estable del error para la UI y herramientas.
    """

    code = "UNKNOWN"

    def __init__(self, line: int, message: str) -> None:
        """Crea el error componiendo el mensaje con su línea.

        Args:
            line: Línea (1-based) donde se detectó el error.
            message: Descripción del fallo sin prefijo de línea.
        """
        super().__init__(f"línea {line}: {message}")
        self.line = line
        self.message = message


class LexError(CompileError):
    """Error léxico detectado al convertir el texto en tokens."""

    code = "LEXICAL"


class ParseError(CompileError):
    """Error sintáctico detectado al construir el programa desde los tokens."""

    code = "SYNTAX"


class SemanticError(CompileError):
    """Error semántico detectado al validar cabecera, etiquetas y llamadas."""

    code = "SEMANTIC"


class ExecutionError(CompileError):
    """Error de ejecución: etiqueta inaccesible, ictus, etc."""

    code = "RUNTIME"
