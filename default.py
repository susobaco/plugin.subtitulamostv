
# -*- coding: utf-8 -*-

"""
Subtitulamos.tv
Integracion con Kodi 21
Compatible con Python 3.12
"""

import os
import sys
import uuid
from urllib.parse import urlencode, parse_qs

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

# ==================================================
# CONFIGURACION
# ==================================================

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo("id")

ADDON_PATH = xbmcvfs.translatePath(
    ADDON.getAddonInfo("path")
)

LIB_PATH = os.path.join(
    ADDON_PATH,
    "resources",
    "lib"
)

if LIB_PATH not in sys.path:
    sys.path.insert(0, LIB_PATH)

from Utilidades import log
from buscadorsubtitulamos import Buscador

HANDLE = int(sys.argv[1])

PROFILE_PATH = xbmcvfs.translatePath(
    ADDON.getAddonInfo("profile")
)

TEMP_PATH = os.path.join(
    PROFILE_PATH,
    "temp"
)

if not xbmcvfs.exists(TEMP_PATH):
    xbmcvfs.mkdirs(TEMP_PATH)


# ==================================================
# PARAMETROS
# ==================================================

def get_params():

    params = {}

    if len(sys.argv) < 3:
        return params

    try:
        query = sys.argv[2].lstrip("?")

        parsed = parse_qs(
            query,
            keep_blank_values=True
        )

        for key, value in parsed.items():
            if value:
                params[key] = value[0]

    except Exception as e:

        log(
            __name__,
            "Error leyendo parametros: %s" % str(e)
        )

    return params


# ==================================================
# OBTENER INFORMACION DEL VIDEO
# ==================================================

def get_video_info():

    item = {}

    item["title"] = xbmc.getInfoLabel(
        "VideoPlayer.OriginalTitle"
    )

    if not item["title"]:
        item["title"] = xbmc.getInfoLabel(
            "VideoPlayer.Title"
        )

    item["tvshow"] = xbmc.getInfoLabel(
        "VideoPlayer.TVshowtitle"
    )

    item["season"] = xbmc.getInfoLabel(
        "VideoPlayer.Season"
    )

    item["episode"] = xbmc.getInfoLabel(
        "VideoPlayer.Episode"
    )

    item["year"] = xbmc.getInfoLabel(
        "VideoPlayer.Year"
    )

    item["file_original_path"] = (
        xbmc.Player().getPlayingFile()
    )

    item["3let_language"] = []

    return item


# ==================================================
# BUSCAR SUBTITULOS
# ==================================================

def Search(item):

    subtitles = []

    try:

        buscador = Buscador()

        title = item.get("title", "")

        if not title:
            title = item.get("tvshow", "")

        file_info = buscador.ParseFile(title)

        tvshow = (
            file_info.get("title")
            or item.get("tvshow")
            or title
        )

        season = (
            file_info.get("season")
            or item.get("season")
            or "0"
        )

        episode = (
            file_info.get("episode")
            or item.get("episode")
            or "0"
        )

        season = int(season)
        episode = int(episode)

        if not tvshow or season <= 0 or episode <= 0:

            log(
                __name__,
                "Datos insuficientes para buscar: "
                "%s S%sE%s"
                % (tvshow, season, episode)
            )

            return

        log(
            __name__,
            "Iniciando busqueda: %s S%02dE%02d"
            % (tvshow, season, episode)
        )

        if item.get("mansearch"):

            tvshow = item.get(
                "mansearchstr",
                tvshow
            )

        subtitles = buscador.GetMatchingSubtitles(
            tvshow,
            season,
            episode
        )

        log(
            __name__,
            "Resultados recibidos: %s"
            % len(subtitles)
        )

        for subtitle in subtitles:

            params = urlencode({
                "action": "download",
                "link": subtitle.link
            })

            url = "plugin://%s/?%s" % (
                ADDON_ID,
                params
            )

            label = subtitle.language or "Subtitulo"

            label2 = "%s - %s %sx%02d - %s" % (
                subtitle.tvShowName,
                subtitle.version,
                int(subtitle.season),
                int(subtitle.episode),
                subtitle.text
            )

            listitem = xbmcgui.ListItem(
                label=label,
                label2=label2
            )

            listitem.setArt({
                "thumb": subtitle.languageIcon,
                "icon": subtitle.languageIcon
            })

            listitem.setProperty(
                "sync",
                "false"
            )

            listitem.setProperty(
                "hearing_imp",
                "false"
            )

            xbmcplugin.addDirectoryItem(
                handle=HANDLE,
                url=url,
                listitem=listitem,
                isFolder=False
            )

        log(
            __name__,
            "Resultados enviados a Kodi: %s"
            % len(subtitles)
        )

    except Exception as e:

        log(
            __name__,
            "Error en Search: %s" % str(e)
        )


# ==================================================
# DESCARGAR SUBTITULO
# ==================================================

def Download(params):

    try:

        link = params.get("link", "")

        if not link:
            log(
                __name__,
                "No se recibio enlace de descarga"
            )
            return

        buscador = Buscador()

        filename = "%s.srt" % uuid.uuid4().hex

        path = os.path.join(
            TEMP_PATH,
            filename
        )

        log(
            __name__,
            "Iniciando descarga: %s" % link
        )

        success = buscador.DownloadSubtitle(
            link,
            path
        )

        if not success:

            log(
                __name__,
                "La descarga del subtitulo ha fallado"
            )

            return

        if not xbmcvfs.exists(path):

            log(
                __name__,
                "El archivo descargado no existe: %s"
                % path
            )

            return

        log(
            __name__,
            "Subtitulo preparado para Kodi: %s"
            % path
        )

        listitem = xbmcgui.ListItem(
            label=path
        )

        xbmcplugin.addDirectoryItem(
            handle=HANDLE,
            url=path,
            listitem=listitem,
            isFolder=False
        )

    except Exception as e:

        log(
            __name__,
            "Error en Download: %s" % str(e)
        )


# ==================================================
# EJECUCION PRINCIPAL
# ==================================================

def main():

    params = get_params()

    action = params.get(
        "action",
        ""
    )

    log(
        __name__,
        "Accion recibida: %s" % action
    )

    if action in ("search", "manualsearch"):

        item = get_video_info()

        if action == "manualsearch":

            item["mansearch"] = True

            item["mansearchstr"] = params.get(
                "searchstring",
                item.get("tvshow", "")
            )

        else:

            item["mansearch"] = False

        Search(item)

    elif action == "download":

        Download(params)

    else:

        log(
            __name__,
            "Accion desconocida: %s" % action
        )

    xbmcplugin.endOfDirectory(
        HANDLE,
        succeeded=True,
        updateListing=False,
        cacheToDisc=False
    )


# ==================================================
# INICIO
# ==================================================

try:

    main()

except Exception as e:

    log(
        __name__,
        "ERROR GENERAL DEFAULT.PY: %s" % str(e)
    )

    try:
        xbmcplugin.endOfDirectory(
            HANDLE,
            succeeded=False
        )
    except Exception:
        pass

