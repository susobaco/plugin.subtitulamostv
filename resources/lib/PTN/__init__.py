
#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
PTN - Parse Torrent Name
Versión adaptada para Subtitulamos.tv
Compatible con Python 3.12
"""

from .parse import PTN

__author__ = 'Divij Bindlish y fork de susobaco'
__email__ = 'dvjbndlsh93@gmail.com, susocomesanha@lavabit.com'
__version__ = '2.0.0'
__license__ = 'MIT'

# Instancia única del analizador
_ptn = PTN()


def parse(name):
    """
    Analiza un nombre de archivo multimedia.

    Args:
        name: Nombre del archivo.

    Returns:
        Diccionario con la información identificada.
    """

    if not name:
        return {}

    try:
        return _ptn.parse(str(name))

    except (TypeError, ValueError, AttributeError):
        return {}
