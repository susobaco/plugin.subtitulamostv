
# -*- coding: utf-8 -*-

import os
import sys
import uuid
from urllib.parse import parse_qs, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs


# --------------------------------------------------
# CONFIGURACION DEL ADDON
# --------------------------------------------------

__addon__ = xbmcaddon.Addon()
__scriptid__ = __addon__.getAddonInfo('id')
__name__ = "subtitulamostv"

__cwd__ = xbmcvfs.translatePath(
    __addon__.getAddonInfo('path')
)

__resource__ = os.path.join(
    __cwd__, 'resources', 'lib'
)

__profile__ = xbmcvfs.translatePath(
    __addon__.getAddonInfo('profile')
)

__temp__ = os.path.join(__profile__, 'temp')

# Añadir biblioteca del addon al path de Python
if __resource__ not in sys.path:
    sys.path.insert(0, __resource__)

from Utilidades import log
from buscadorsubtitulamos import Buscador


# Crear carpeta temporal sin borrar archivos existentes
os.makedirs(__temp__, exist_ok=True)


# --------------------------------------------------
# UTILIDADES
# --------------------------------------------------

def notification(message, error=False):
    """Muestra una notificación de Kodi."""

    icon = (
        xbmcgui.NOTIFICATION_ERROR
        if error
        else xbmcgui.NOTIFICATION_INFO
    )

    xbmcgui.Dialog().notification(
        __name__,
        message,
        icon,
        5000
    )


def get_handle():
    """Obtiene el identificador del plugin."""

    try:
        return int(sys.argv[1])
    except (IndexError, ValueError):
        log(__name__, "No se pudo obtener el identificador del plugin")
        return None


def get_params(string=""):
    """Extrae y decodifica los parámetros de la URL."""

    paramstring = string

    if not paramstring and len(sys.argv) > 2:
        paramstring = sys.argv[2]

    if not paramstring:
        return {}

    try:
        paramstring = paramstring.lstrip('?')

        parsed = parse_qs(
            paramstring,
            keep_blank_values=True
        )

        return {
            key: values[0]
            for key, values in parsed.items()
            if values
        }

    except Exception as e:
        log(
            __name__,
            "Error leyendo parámetros: %s" % str(e)
        )
        return {}


# --------------------------------------------------
# BUSQUEDA DE SUBTITULOS
# --------------------------------------------------

def Search(item):
    """Busca y muestra los subtítulos disponibles."""

    try:
        buscador = Buscador()

        fileInfo = buscador.ParseFile(
            item.get('title', '')
        )

        if not fileInfo:
            fileInfo = {}

        season = fileInfo.get('season')
        episode = fileInfo.get('episode')

        if season is None:
            season = item.get('season', '0')

        if episode is None:
            episode = item.get('episode', '0')

        if item.get('mansearch'):
            search_title = item.get('mansearchstr', '')
        else:
            search_title = fileInfo.get(
                'title',
                item.get('title', '')
            )

        if not search_title:
            notification(
                "No se pudo identificar el título del vídeo",
                True
            )
            return

        subtitles = buscador.GetMatchingSubtitles(
            search_title,
            str(season),
            '{:02d}'.format(int(episode))
        )

    except Exception as e:
        log(
            __name__,
            "Error buscando subtítulos: %s" % str(e)
        )

        notification(
            "Error al buscar subtítulos",
            True
        )
        return

    if not subtitles:
        notification("No se encontraron subtítulos")
        return

    handle = get_handle()

    if handle is None:
        return

    for subtitle in subtitles:

        try:
            # Codificar correctamente el enlace
            query = urlencode({
                'action': 'download',
                'link': subtitle.link
            })

            url = "plugin://%s/?%s" % (
                __scriptid__,
                query
            )

            season = (
                subtitle.season
                if subtitle.season is not None
                else "?"
            )

            episode = (
                subtitle.episode
                if subtitle.episode is not None
                else "?"
            )

            version = subtitle.version or ""
            text = subtitle.text or ""

            listitem = xbmcgui.ListItem(
                label=subtitle.language or "Desconocido",
                label2="%s - %s %sx%s - %s" % (
                    subtitle.tvShowName or "Desconocido",
                    text,
                    season,
                    episode,
                    version
                )
            )

            if subtitle.languageIcon:
                listitem.setArt({
                    'thumb': subtitle.languageIcon
                })

            xbmcplugin.addDirectoryItem(
                handle=handle,
                url=url,
                listitem=listitem,
                isFolder=False
            )

        except Exception as e:
            log(
                __name__,
                "Error mostrando subtítulo: %s" % str(e)
            )

    log(
        __name__,
        "Encontrados %d subtítulos" % len(subtitles)
    )


# --------------------------------------------------
# DESCARGA DE SUBTITULOS
# --------------------------------------------------

def Download(link):
    """Descarga el subtítulo seleccionado."""

    handle = get_handle()

    if not link:
        notification("Enlace de descarga vacío", True)
        return

    path = os.path.join(
        __temp__,
        "%s.srt" % uuid.uuid4().hex
    )

    try:
        buscador = Buscador()

        buscador.DownloadSubtitle(
            link,
            path
        )

        # Comprobar que el archivo se haya descargado
        if not os.path.isfile(path):
            raise IOError(
                "No se ha generado el archivo de subtítulos"
            )

        if os.path.getsize(path) == 0:
            os.remove(path)
            raise IOError(
                "El archivo descargado está vacío"
            )

        if handle is None:
            return

        listitem = xbmcgui.ListItem(
            label=os.path.basename(path)
        )

        xbmcplugin.addDirectoryItem(
            handle=handle,
            url=path,
            listitem=listitem,
            isFolder=False
        )

        log(
            __name__,
            "Subtítulo descargado correctamente: %s" % path
        )

    except Exception as e:

        # Eliminar archivo incompleto si existe
        if os.path.isfile(path):
            try:
                os.remove(path)
            except OSError:
                pass

        log(
            __name__,
            "Error descargando subtítulo: %s" % str(e)
        )

        notification(
            "Error al descargar el subtítulo",
            True
        )


# --------------------------------------------------
# EJECUCION PRINCIPAL
# --------------------------------------------------

def main():

    handle = get_handle()

    if handle is None:
        return

    params = get_params()

    action = params.get('action')

    if action in ('search', 'manualsearch'):

        log(__name__, "Iniciando búsqueda de subtítulos")

        item = {
            'temp': False,
            'rar': False,
            'mansearch': action == 'manualsearch',
            'year': xbmc.getInfoLabel(
                "VideoPlayer.Year"
            ),
            'season': xbmc.getInfoLabel(
                "VideoPlayer.Season"
            ),
            'episode': xbmc.getInfoLabel(
                "VideoPlayer.Episode"
            ),
            'tvshow': xbmc.getInfoLabel(
                "VideoPlayer.TVshowtitle"
            ),
            'title': xbmc.getInfoLabel(
                "VideoPlayer.OriginalTitle"
            ),
            'file_original_path': xbmc.Player().getPlayingFile()
        }

        if not item['title']:
            item['title'] = xbmc.getInfoLabel(
                "VideoPlayer.Title"
            )

        if 'searchstring' in params:
            item['mansearch'] = True
            item['mansearchstr'] = params['searchstring']

        Search(item)

    elif action == 'download':

        log(__name__, "Iniciando descarga de subtítulo")

        Download(
            params.get('link', '')
        )

    else:
        log(
            __name__,
            "Acción desconocida: %s" % str(action)
        )

    xbmcplugin.endOfDirectory(handle)


if __name__ == '__main__':
    main()
