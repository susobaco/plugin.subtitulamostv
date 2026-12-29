# -*- coding: utf-8 -*-

import urllib3
import re
import PTN
import xbmc
import json
from bs4 import BeautifulSoup

from Utilidades import log, normalizeString


class Subtitle:
    def __init__(self, tvShowName, season, episode, text, language, languageIcon, link, version):
        self.season = season
        self.episode = episode
        self.text = text if text is not None else ""
        self.language = language if language is not None else "Desconocido"
        self.languageIcon = languageIcon if languageIcon is not None else "en"
        self.tvShowName = tvShowName if tvShowName is not None else "Desconocido"
        self.link = link
        self.version = version if version is not None else ""

    def __str__(self):
        return "Temporada: %s, Episodio: %s, Texto: '%s'" % (
            self.season, self.episode, self.text)


class Buscador:
    def __init__(self):
        self.urlRoot = "https://www.subtitulamos.tv/"
        headers = urllib3.make_headers(user_agent="Kodi/19 (Subtitle Addon)")
        self.http = urllib3.PoolManager(headers=headers)

    def ParseFile(self, fichero):
        try:
            info = PTN.parse(fichero)
            # PTN puede devolver None para algunos campos, normalizar
            if info is None:
                info = {}
            return info
        except Exception as e:
            log(__name__, "Error parseando fichero: %s" % str(e))
            return {"title": "", "season": "0", "episode": "0"}

    def GetMatchingSubtitles(self, tvShowName, season, episodeNumber):
        foundSubtitles = []
        query = "%s %sx%s" % (tvShowName, season, episodeNumber)
        url = self.urlRoot + "search/query?q=" + urllib3.util.escape(query, safe='')

        try:
            response = self.http.request('GET', url)
            if response.status != 200:
                log(__name__, "Error HTTP %s al buscar subtítulos" % response.status)
                return foundSubtitles

            tvShows = json.loads(response.data)
        except json.JSONDecodeError as e:
            log(__name__, "Error parseando JSON de búsqueda: %s" % str(e))
            return foundSubtitles
        except Exception as e:
            log(__name__, "Error en búsqueda: %s" % str(e))
            return foundSubtitles

        for tvShow in tvShows:
            episodes = tvShow.get('episodes', [])
            for episode in episodes:
                episodeId = episode.get('id')
                if not episodeId:
                    continue

                episodeUrl = self.urlRoot + "episodes/" + str(episodeId)
                episodeName = episode.get('name') or ""

                try:
                    response = self.http.request('GET', episodeUrl)
                    if response.status != 200:
                        continue

                    soup = BeautifulSoup(response.data, 'html.parser')
                    subtitles = soup.find_all('a', href=re.compile(r"/subtitles.*/download"))

                    for subtitle in subtitles:
                        href = subtitle.get('href')
                        if not href:
                            continue

                        version_div = subtitle.parent.find_previous_sibling("div", class_="version_name")
                        language_div = version_div.find_previous_sibling("div", class_="subtitle_language") if version_div else None

                        version = version_div.string if version_div else ""
                        language = language_div.string if language_div else ""

                        foundSubtitles.append(Subtitle(
                            tvShow.get('name', 'Desconocido'),
                            season,
                            episodeNumber,
                            episodeName,
                            language,
                            self.TranslateLanguageToIcon(language),
                            href,
                            version
                        ))
                except Exception as e:
                    log(__name__, "Error parseando episodio %s: %s" % (episodeId, str(e)))
                    continue

        return foundSubtitles

    def DownloadSubtitle(self, url, path):
        try:
            response = self.http.request('GET', self.urlRoot + url)
            if response.status != 200:
                log(__name__, "Error HTTP %s descargando subtítulo" % response.status)
                return

            with open(path, 'wb') as output:
                output.write(response.data)
        except Exception as e:
            log(__name__, "Error descargando subtítulo: %s" % str(e))

    def TranslateLanguageToIcon(self, language):
        if not language:
            return "en"
        if language == 'English':
            return 'en'
        if 'Español (España)' in language:
            return 'es'
        if 'Español (Latinoamérica)' in language:
            return 'es'
        if 'Français' in language:
            return 'fr'
        if 'Galego' in language:
            return 'gl'
        if 'Català' in language:
            return 'ca'
        return 'en'
