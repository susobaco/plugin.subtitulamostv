import os
import sys
import uuid
import shutil

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

__addon__ = xbmcaddon.Addon()
__scriptid__ = __addon__.getAddonInfo('id')
__name__ = "subtitulamostv"

# translatePath ya devuelve str en Python 3 (Kodi 19+)
__cwd__ = xbmc.translatePath(__addon__.getAddonInfo('path'))
__resource__ = os.path.join(__cwd__, 'resources', 'lib')
__profile__ = xbmc.translatePath(__addon__.getAddonInfo('profile'))
__temp__ = os.path.join(__profile__, 'temp')

sys.path.append(__resource__)

from Utilidades import log
from buscadorsubtitulamos import Buscador

if xbmcvfs.exists(__temp__):
    shutil.rmtree(__temp__)
xbmcvfs.mkdirs(__temp__)


def get_params(string=""):
    """Extrae los parámetros de la URL del plugin."""
    param = {}
    paramstring = string if string else (sys.argv[2] if len(sys.argv) > 2 else "")
    if len(paramstring) >= 2:
        cleanedparams = paramstring.replace('?', '')
        if cleanedparams.endswith('/'):
            cleanedparams = cleanedparams[:-1]
        for pair in cleanedparams.split('&'):
            if '=' in pair:
                key, value = pair.split('=', 1)
                param[key] = value
    return param


def Search(item):
    """Busca y lista subtítulos."""
    buscador = Buscador()
    fileInfo = buscador.ParseFile(item['title'])
    try:
        if not item['mansearch']:
            subtitles = buscador.GetMatchingSubtitles(
                fileInfo['title'],
                str(fileInfo["season"]),
                '{:02d}'.format(fileInfo['episode'])
            )
        else:
            subtitles = buscador.GetMatchingSubtitles(
                item['mansearchstr'],
                str(fileInfo["season"]),
                '{:02d}'.format(fileInfo['episode'])
            )
    except Exception as e:
        log(__name__, "Error buscando subtítulos: %s" % str(e))
        xbmcgui.Dialog().notification(
            __name__,
            "Error al buscar subtítulos",
            xbmcgui.NOTIFICATION_ERROR,
            5000
        )
        return

    if not subtitles:
        xbmcgui.Dialog().notification(
            __name__,
            "No se encontraron subtítulos",
            xbmcgui.NOTIFICATION_INFO,
            5000
        )
        return

    for subtitle in subtitles:
        url = "plugin://%s/?action=download&link=%s" % (__scriptid__, subtitle.link)
        season = subtitle.season if subtitle.season is not None else "?"
        episode = subtitle.episode if subtitle.episode is not None else "?"
        version = subtitle.version if subtitle.version is not None else ""
        text = subtitle.text if subtitle.text is not None else ""

        listitem = xbmcgui.ListItem(
            label=subtitle.language,
            label2="%s - %s %sx%s - %s" % (subtitle.tvShowName, text, season, episode, version),
            thumbnailImage=subtitle.languageIcon
        )
        xbmcplugin.addDirectoryItem(
            handle=int(sys.argv[1]),
            url=url,
            listitem=listitem,
            isFolder=False
        )


def Download(link):
    """Descarga el subtítulo seleccionado."""
    try:
        path = os.path.join(__temp__, "%s.srt" % str(uuid.uuid4()))
        Buscador().DownloadSubtitle(link, path)
        listitem = xbmcgui.ListItem(label=path)
        xbmcplugin.addDirectoryItem(
            handle=int(sys.argv[1]),
            url=path,
            listitem=listitem,
            isFolder=False
        )
    except Exception as e:
        log(__name__, "Error descargando subtítulo: %s" % str(e))
        xbmcgui.Dialog().notification(
            __name__,
            "Error al descargar el subtítulo",
            xbmcgui.NOTIFICATION_ERROR,
            5000
        )


params = get_params()

if params.get('action') == 'search' or params.get('action') == 'manualsearch':
    log(__name__, "Buscar")

    item = {}
    item['temp'] = False
    item['rar'] = False
    item['mansearch'] = False
    item['year'] = xbmc.getInfoLabel("VideoPlayer.Year")
    item['season'] = xbmc.getInfoLabel("VideoPlayer.Season")
    item['episode'] = xbmc.getInfoLabel("VideoPlayer.Episode")
    item['tvshow'] = xbmc.getInfoLabel("VideoPlayer.TVshowtitle")
    item['title'] = xbmc.getInfoLabel("VideoPlayer.OriginalTitle")

    # En Python 3 getPlayingFile ya devuelve str
    item['file_original_path'] = xbmc.Player().getPlayingFile()

    if item['title'] == "":
        item['title'] = xbmc.getInfoLabel("VideoPlayer.Title")

    if 'searchstring' in params:
        item['mansearch'] = True
        item['mansearchstr'] = params['searchstring']

    Search(item)

elif params.get('action') == 'download':
    Download(params.get('link', ''))

xbmcplugin.endOfDirectory(int(sys.argv[1]))
