# -*- coding: utf-8 -*-

import unicodedata
import xbmc


def log(module, msg):
    """Escribe un mensaje en el log de Kodi."""
    xbmc.log("[### %s] - %s" % (module, msg), level=xbmc.LOGERROR)


def normalizeString(str):
    """Normaliza una cadena de texto eliminando acentos y caracteres especiales."""
    # En Python 3, str ya es unicode, no hace falta unicode()
    return unicodedata.normalize('NFKD', str).encode('ascii', 'ignore').decode('ascii')
    
