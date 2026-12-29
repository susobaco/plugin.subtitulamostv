
# -*- coding: utf-8 -*-

import unicodedata

import xbmc


# --------------------------------------------------
# REGISTRO DE LOGS
# --------------------------------------------------

def log(module, msg, level=xbmc.LOGINFO):
    """
    Escribe mensajes en el registro de Kodi.

    Niveles disponibles:
        LOGDEBUG
        LOGINFO
        LOGWARNING
        LOGERROR
    """

    try:
        message = "[Subtitulamos.tv] [%s] - %s" % (
            str(module),
            str(msg)
        )

        xbmc.log(
            message,
            level=level
        )

    except Exception:
        pass


# --------------------------------------------------
# NORMALIZACION DE CADENAS
# --------------------------------------------------

def normalizeString(value):
    """
    Normaliza una cadena eliminando acentos
    y caracteres incompatibles con ASCII.

    Compatible con Python 3.12.
    """

    if value is None:
        return ""

    try:
        value = str(value)

        normalized = unicodedata.normalize(
            'NFKD',
            value
        )

        return ''.join(
            character
            for character in normalized
            if not unicodedata.combining(character)
        ).encode(
            'ascii',
            'ignore'
        ).decode('ascii')

    except (TypeError, ValueError, UnicodeError) as e:

        log(
            __name__,
            "Error normalizando texto: %s" % str(e),
            xbmc.LOGWARNING
        )

        return str(value)


# --------------------------------------------------
# COMPARACION DE CADENAS
# --------------------------------------------------

def normalizeForSearch(value):
    """
    Normaliza texto para facilitar comparaciones
    y búsquedas sin distinguir mayúsculas.
    """

    return normalizeString(value).casefold().strip()
