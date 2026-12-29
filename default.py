
# -*- coding: utf-8 -*-

"""
Subtitulamos.tv
Kodi 21.3 - Python 3.12.3

Gestión de búsquedas y descargas de subtítulos.
"""

import os
import re
import sys
import uuid

from urllib.parse import parse_qs, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs


# ==================================================
# CONFIGURACIÓN
# ==================================================

ADDON = xbmcaddon.Addon()

ADDON_ID = ADDON.getAddonInfo('id')
ADDON_NAME = 'Subtitulamos.tv'

ADDON_PATH = xbmcvfs.translatePath(
    ADDON.getAddonInfo('path')
)

PROFILE_PATH = xbmcvfs.translatePath(
    ADDON.getAddonInfo('profile')
)

LIB_PATH = os.path.join(
    ADDON_PATH,
    'resources',
    'lib'
)

TEMP_PATH = os.path.join(
    PROFILE_PATH,
    'temp'
)

if LIB_PATH not in sys.path:
    sys.path.insert(0, LIB_PATH)

from Utilidades import log
from buscadorsubtitulamos import Buscador

os.makedirs(TEMP_PATH, exist_ok=True)


# ==================================================
# UTILIDADES
# ==================================================

def notification(message, error=False):

    try:

        icon = (
            xbmcgui.NOTIFICATION_ERROR
            if error
            else xbmcgui.NOTIFICATION_INFO
        )

        xbmcgui.Dialog().notification(
            ADDON_NAME,
            str(message),
            icon,
            5000
        )

    except Exception as e:

        log(__name__, "Error mostrando notificación: %s" % e)


def get_handle():

    try:
        return int(sys.argv[1])

    except (IndexError, ValueError, TypeError):

        log(__name__, "No se pudo obtener el identificador")
        return None


def get_params(string=''):

    if not string and len(sys.argv) > 2:
        string = sys.argv[2]

    if not string:
        return {}

    try:

        parsed = parse_qs(
            string.lstrip('?'),
            keep_blank_values=True
        )

        return {
            key: values[0]
            for key, values in parsed.items()
            if values
        }

    except (ValueError, TypeError) as e:

        log(__name__, "Error leyendo parámetros: %s" % e)
        return {}


def get_info_label(label):

    try:
        return xbmc.getInfoLabel(label).strip()

    except Exception:
        return ''


def get_number(value):

    if value is None or isinstance(value, bool):
        return None

    match = re.search(r'\d+', str(value))

    if not match:
        return None

    try:
        return int(match.group(0))

    except ValueError:
        return None


def get_video_filename(path):

    if not path:
        return ''

    path = str(path).replace('\\', '/')

    return path.rsplit('/', 1)[-1]


# ==================================================
# BÚSQUEDA DE SUBTÍTULOS
# ==================================================

def Search(item):

    try:

        buscador = Buscador()

        # ------------------------------------------
        # ANALIZAR NOMBRE DEL ARCHIVO
        # ------------------------------------------

        filename = get_video_filename(
            item.get('file_original_path', '')
        )

        fileInfo = {}

        if filename:

            fileInfo = buscador.ParseFile(
                filename
            ) or {}

        # Recuperar información del título de Kodi.

        if (
            not fileInfo.get('season')
            or not fileInfo.get('episode')
        ):

            title_info = buscador.ParseFile(
                item.get('title', '')
            ) or {}

            for key, value in title_info.items():

                if key not in fileInfo or not fileInfo[key]:
                    fileInfo[key] = value

        # ------------------------------------------
        # TEMPORADA Y EPISODIO
        # ------------------------------------------

        season = get_number(
            fileInfo.get('season')
        )

        episode = get_number(
            fileInfo.get('episode')
        )

        if season is None:

            season = get_number(
                item.get('season')
            )

        if episode is None:

            episode = get_number(
                item.get('episode')
            )

        # ------------------------------------------
        # NOMBRE DE LA SERIE
        # ------------------------------------------

        if item.get('mansearch'):

            search_title = item.get(
                'mansearchstr',
                ''
            ).strip()

        else:

            search_title = (
                item.get('tvshow', '').strip()
                or fileInfo.get('title', '').strip()
                or item.get('title', '').strip()
            )

        if not search_title:

            notification(
                "No se pudo identificar la serie",
                True
            )

            return

        # ------------------------------------------
        # VALIDAR INFORMACIÓN
        # ------------------------------------------

        if season is None or episode is None:

            log(
                __name__,
                "Datos insuficientes: temporada=%s, episodio=%s"
                % (season, episode)
            )

            notification(
                "No se pudo identificar temporada y episodio",
                True
            )

            return

        # ------------------------------------------
        # BUSCAR
        # ------------------------------------------

        log(
            __name__,
            "Buscando: %s S%02dE%02d"
            % (search_title, season, episode)
        )

        subtitles = buscador.GetMatchingSubtitles(
            search_title,
            str(season),
            '{:02d}'.format(episode)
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

    # ==================================================
    # MOSTRAR RESULTADOS
    # ==================================================

    if not subtitles:

        notification("No se encontraron subtítulos")
        return

    handle = get_handle()

    if handle is None:
        return

    added = 0

    for subtitle in subtitles:

        try:

            if not subtitle.link:
                continue

            query = urlencode({
                'action': 'download',
                'link': subtitle.link
            })

            url = 'plugin://%s/?%s' % (
                ADDON_ID,
                query
            )

            subtitle_season = (
                subtitle.season
                if subtitle.season is not None
                else '?'
            )

            subtitle_episode = (
                subtitle.episode
                if subtitle.episode is not None
                else '?'
            )

            label = subtitle.language or 'Desconocido'

            label2 = '%s - %s %sx%s - %s' % (
                subtitle.tvShowName or search_title,
                subtitle.text or '',
                subtitle_season,
                subtitle_episode,
                subtitle.version or ''
            )

            listitem = xbmcgui.ListItem(
                label=label,
                label2=label2
            )

            xbmcplugin.addDirectoryItem(
                handle=handle,
                url=url,
                listitem=listitem,
                isFolder=False
            )

            added += 1

        except Exception as e:

            log(
                __name__,
                "Error mostrando resultado: %s" % str(e)
            )

    log(
        __name__,
        "Resultados añadidos a Kodi: %d" % added
    )

# ==================================================
# DESCARGA DE SUBTÍTULOS
# ==================================================

def Download(link):

    if not link:

        notification(
            "Enlace de descarga vacío",
            True
        )

        return

    # Nombre temporal único.
    path = os.path.join(
        TEMP_PATH,
        '%s.srt' % uuid.uuid4().hex
    )

    actual_path = path

    try:

        buscador = Buscador()

        result = buscador.DownloadSubtitle(
            link,
            path
        )

        # El buscador puede devolver otra extensión
        # si ha extraído un archivo ZIP.

        if isinstance(result, str) and result:
            actual_path = result

        # Comprobar archivo.

        if not os.path.isfile(actual_path):

            raise IOError(
                "No se ha generado el archivo de subtítulos"
            )

        if os.path.getsize(actual_path) == 0:

            raise IOError(
                "El archivo descargado está vacío"
            )

        log(
            __name__,
            "Archivo descargado: %s" % actual_path
        )

        handle = get_handle()

        if handle is None:
            return

        # Entregar el archivo a Kodi.

        listitem = xbmcgui.ListItem(
            label=os.path.basename(actual_path)
        )

        xbmcplugin.addDirectoryItem(
            handle=handle,
            url=actual_path,
            listitem=listitem,
            isFolder=False
        )

        log(
            __name__,
            "Descarga finalizada correctamente"
        )

    except Exception as e:

        # Limpiar archivos incompletos.

        for candidate in (
            actual_path,
            path,
            path + '.part'
        ):

            if os.path.isfile(candidate):

                try:
                    os.remove(candidate)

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


# ==================================================
# EJECUCIÓN PRINCIPAL
# ==================================================

def main():

    handle = get_handle()

    if handle is None:
        return

    try:

        params = get_params()

        action = params.get('action')

        # ------------------------------------------
        # BÚSQUEDA
        # ------------------------------------------

        if action in ('search', 'manualsearch'):

            log(
                __name__,
                "Iniciando búsqueda de subtítulos"
            )

            try:

                playing_file = (
                    xbmc.Player().getPlayingFile()
                )

            except Exception:
                playing_file = ''

            item = {

                'temp': False,
                'rar': False,

                'mansearch': action == 'manualsearch',

                'year': get_info_label(
                    'VideoPlayer.Year'
                ),

                'season': get_info_label(
                    'VideoPlayer.Season'
                ),

                'episode': get_info_label(
                    'VideoPlayer.Episode'
                ),

                'tvshow': get_info_label(
                    'VideoPlayer.TVshowtitle'
                ),

                'title': (
                    get_info_label(
                        'VideoPlayer.OriginalTitle'
                    )
                    or get_info_label(
                        'VideoPlayer.Title'
                    )
                ),

                'file_original_path': playing_file
            }

            # Compatibilidad con búsqueda manual.

            if 'searchstring' in params:

                item['mansearch'] = True

                item['mansearchstr'] = params[
                    'searchstring'
                ]

            Search(item)

        # ------------------------------------------
        # DESCARGA
        # ------------------------------------------

        elif action == 'download':

            log(
                __name__,
                "Iniciando descarga de subtítulo"
            )

            Download(
                params.get('link', '')
            )

        else:

            log(
                __name__,
                "Acción desconocida: %s" % str(action)
            )

    except Exception as e:

        log(
            __name__,
            "Error en ejecución principal: %s" % str(e)
        )

        notification(
            "Error ejecutando Subtitulamos.tv",
            True
        )

    finally:

        try:

            xbmcplugin.endOfDirectory(handle)

        except Exception as e:

            log(
                __name__,
                "Error cerrando directorio Kodi: %s" % str(e)
            )


# ==================================================
# INICIO
# ==================================================

if __name__ == '__main__':
    main()
