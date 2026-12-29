
# -*- coding: utf-8 -*-

"""
Subtitulamos.tv
Kodi 21.3 - Python 3.12.3

Buscador y descargador de subtitulos.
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
# CONFIGURACION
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

        log(__name__, "Error mostrando notificacion: %s" % e)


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

        log(__name__, "Error leyendo parametros: %s" % e)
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
# OBTENER INFORMACION DEL VIDEO
# ==================================================

def get_video_info(item, buscador):

    filename = get_video_filename(
        item.get('file_original_path', '')
    )

    file_info = {}

    # Analizar nombre del archivo.

    if filename:

        file_info = buscador.ParseFile(
            filename
        ) or {}

    # Complementar con el titulo de Kodi.

    if (
        not file_info.get('season')
        or not file_info.get('episode')
    ):

        title_info = buscador.ParseFile(
            item.get('title', '')
        ) or {}

        for key, value in title_info.items():

            if key not in file_info or not file_info[key]:
                file_info[key] = value

    # Temporada.

    season = get_number(
        file_info.get('season')
    )

    if season is None:

        season = get_number(
            item.get('season')
        )

    # Episodio.

    episode = get_number(
        file_info.get('episode')
    )

    if episode is None:

        episode = get_number(
            item.get('episode')
        )

    # Nombre de la serie.

    if item.get('mansearch'):

        search_title = item.get(
            'mansearchstr',
            ''
        ).strip()

    else:

        search_title = (
            item.get('tvshow', '').strip()
            or file_info.get('title', '').strip()
            or item.get('title', '').strip()
        )

    return {
        'title': search_title,
        'season': season,
        'episode': episode,
        'filename': filename,
        'file_info': file_info
    }


# ==================================================
# BUSQUEDA DE SUBTITULOS
# ==================================================

def Search(item):

    try:

        buscador = Buscador()

        # ------------------------------------------
        # INFORMACION DEL VIDEO
        # ------------------------------------------

        video = get_video_info(
            item,
            buscador
        )

        search_title = video['title']
        season = video['season']
        episode = video['episode']

        if not search_title:

            notification(
                "No se pudo identificar la serie",
                True
            )

            return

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
        # BUSQUEDA
        # ------------------------------------------

        log(
            __name__,
            "Buscando: %s S%02dE%02d"
            % (
                search_title,
                season,
                episode
            )
        )

        subtitles = buscador.GetMatchingSubtitles(
            search_title,
            str(season),
            '{:02d}'.format(episode)
        )

        if not subtitles:

            log(
                __name__,
                "No se encontraron subtitulos"
            )

            notification(
                "No se encontraron subtitulos"
            )

            return

        # ------------------------------------------
        # MOSTRAR RESULTADOS
        # ------------------------------------------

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

                # Idioma.

                label = (
                    subtitle.language
                    or 'Desconocido'
                )

                # Informacion adicional.

                version = subtitle.version or ''

                percentage = getattr(
                    subtitle,
                    'percentage',
                    ''
                )

                comment = getattr(
                    subtitle,
                    'comment',
                    ''
                )

                description = '%s - S%02dE%02d - %s' % (
                    subtitle.tvShowName or search_title,
                    int(subtitle_season)
                    if str(subtitle_season).isdigit()
                    else 0,
                    int(subtitle_episode)
                    if str(subtitle_episode).isdigit()
                    else 0,
                    version
                )

                if percentage:
                    description += ' - %s' % percentage

                if comment:
                    description += ' - %s' % comment

                listitem = xbmcgui.ListItem(
                    label=label,
                    label2=description
                )

                xbmcplugin.addDirectoryItem(
                    handle=handle,
                    url=url,
                    listitem=listitem,
                    isFolder=False
                )

                added += 1

                log(
                    __name__,
                    "Resultado: %s | %s | %s"
                    % (
                        label,
                        version,
                        percentage
                    )
                )

            except Exception as e:

                log(
                    __name__,
                    "Error mostrando resultado: %s" % str(e)
                )

        log(
            __name__,
            "Resultados añadidos a Kodi: %d" % added
        )

        if added == 0:

            notification(
                "No hay subtitulos disponibles"
            )

    except Exception as e:

        log(
            __name__,
            "Error buscando subtitulos: %s" % str(e)
        )

        notification(
            "Error al buscar subtitulos",
            True
        )


# ==================================================
# DESCARGA DE SUBTITULOS
# ==================================================

def Download(link):

    if not link:

        notification(
            "Enlace de descarga vacio",
            True
        )

        return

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

        # Recuperar ruta devuelta.

        if isinstance(result, str) and result:
            actual_path = result

        # Comprobar archivo.

        if not os.path.isfile(actual_path):

            raise IOError(
                "No se ha generado el archivo de subtitulos"
            )

        if os.path.getsize(actual_path) == 0:

            raise IOError(
                "El archivo descargado esta vacio"
            )

        log(
            __name__,
            "Archivo descargado: %s" % actual_path
        )

        handle = get_handle()

        if handle is None:
            return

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
            "Error descargando subtitulo: %s" % str(e)
        )

        notification(
            "Error al descargar el subtitulo",
            True
        )


# ==================================================
# EJECUCION PRINCIPAL
# ==================================================

def main():

    handle = get_handle()

    if handle is None:
        return

    try:

        params = get_params()

        action = params.get('action')

        # ------------------------------------------
        # BUSQUEDA
        # ------------------------------------------

        if action in ('search', 'manualsearch'):

            log(
                __name__,
                "Iniciando busqueda de subtitulos"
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

            # Busqueda manual.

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
                "Iniciando descarga de subtitulo"
            )

            Download(
                params.get('link', '')
            )

        else:

            log(
                __name__,
                "Accion desconocida: %s" % str(action)
            )

    except Exception as e:

        log(
            __name__,
            "Error en ejecucion principal: %s" % str(e)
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
