
# -*- coding: utf-8 -*-

"""
Subtitulamos.tv - Buscador de subtitulos
Kodi 21.3 / Python 3.12.3
"""

import os
import re
import json
import zipfile

from io import BytesIO
from urllib.parse import urljoin, urlencode, quote

import urllib3
from urllib3.util import Timeout
from bs4 import BeautifulSoup

import PTN

from Utilidades import log


class Subtitle:

    def __init__(
        self,
        tvShowName,
        season,
        episode,
        text,
        language,
        languageIcon,
        link,
        version
    ):
        self.tvShowName = tvShowName or "Desconocido"
        self.season = season
        self.episode = episode
        self.text = text or ""
        self.language = language or "Desconocido"
        self.languageIcon = languageIcon or "en"
        self.link = link
        self.version = version or ""

    def __str__(self):
        return (
            "Temporada: %s, Episodio: %s, Texto: '%s'"
            % (self.season, self.episode, self.text)
        )


class Buscador:

    def __init__(self):

        self.urlRoot = "https://www.subtitulamos.tv/"

        self.timeout = Timeout(
            connect=5.0,
            read=20.0
        )

        headers = {
            "User-Agent": "Mozilla/5.0 (Kodi SubtitulamosTV)",
            "Accept": "text/html,application/json,*/*",
            "Accept-Language": "es,en;q=0.8"
        }

        self.http = urllib3.PoolManager(
            headers=headers,
            timeout=self.timeout,
            num_pools=4,
            maxsize=4
        )

    # --------------------------------------------------
    # PETICIONES HTTP
    # --------------------------------------------------

    def _request(self, url):

        response = None

        try:
            response = self.http.request(
                "GET",
                url,
                timeout=self.timeout,
                retries=False,
                preload_content=True,
                redirect=True
            )

            return (
                response.status,
                response.data,
                response.headers
            )

        finally:
            if response is not None:
                response.release_conn()

    # --------------------------------------------------
    # UTILIDADES
    # --------------------------------------------------

    @staticmethod
    def _number(value):

        if value is None or isinstance(value, bool):
            return None

        match = re.search(r'\d+', str(value))

        if not match:
            return None

        try:
            return int(match.group(0))
        except ValueError:
            return None

    @staticmethod
    def _get_text(element):

        if element is None:
            return ""

        return element.get_text(" ", strip=True)

    # --------------------------------------------------
    # ANALISIS DE ARCHIVOS
    # --------------------------------------------------

    def ParseFile(self, fichero):

        if not fichero:
            return {}

        try:
            info = PTN.parse(str(fichero))

            if not isinstance(info, dict):
                return {}

            return info

        except Exception as e:
            log(
                __name__,
                "Error analizando archivo: %s" % str(e)
            )
            return {}

    # --------------------------------------------------
    # COMPROBAR EPISODIO
    # --------------------------------------------------

    def _episode_matches(
        self,
        episode,
        season,
        episodeNumber
    ):

        requested_season = self._number(season)
        requested_episode = self._number(episodeNumber)

        episode_season = self._number(
            episode.get(
                "season",
                episode.get("season_number")
            )
        )

        episode_number = self._number(
            episode.get(
                "episode",
                episode.get(
                    "episode_number",
                    episode.get("number")
                )
            )
        )

        if (
            episode_season is not None
            and requested_season is not None
            and episode_season != requested_season
        ):
            return False

        if (
            episode_number is not None
            and requested_episode is not None
            and episode_number != requested_episode
        ):
            return False

        return True

    # --------------------------------------------------
    # EXTRAER INFORMACION DEL SUBTITULO
    # --------------------------------------------------

    def _get_subtitle_metadata(self, subtitle):

        version = ""
        language = ""

        parent = subtitle.parent

        if parent:

            version_div = parent.find_previous_sibling(
                "div",
                class_="version_name"
            )

            if version_div:

                version = self._get_text(version_div)

                language_div = version_div.find_previous_sibling(
                    "div",
                    class_="subtitle_language"
                )

                if language_div:
                    language = self._get_text(language_div)

        current = parent

        for unused in range(4):

            if current is None:
                break

            if not language:
                element = current.find(
                    class_="subtitle_language"
                )

                if element:
                    language = self._get_text(element)

            if not version:
                element = current.find(
                    class_="version_name"
                )

                if element:
                    version = self._get_text(element)

            if language and version:
                break

            current = current.parent

        if not language:
            language = self._get_text(subtitle)

        return language, version

    # --------------------------------------------------
    # BUSQUEDA DE SUBTITULOS
    # --------------------------------------------------

    def GetMatchingSubtitles(
        self,
        tvShowName,
        season,
        episodeNumber
    ):

        foundSubtitles = []

        if not tvShowName:
            log(__name__, "Nombre de serie vacío")
            return foundSubtitles

        if season is None or episodeNumber is None:
            log(__name__, "Temporada o episodio no especificado")
            return foundSubtitles

        query = "%s %sx%s" % (
            tvShowName,
            season,
            episodeNumber
        )

        searchUrl = urljoin(
            self.urlRoot,
            "search/query?" + urlencode({
                "q": query
            })
        )

        log(__name__, "Buscando: %s" % query)

        try:

            status, data, headers = self._request(searchUrl)

            if status != 200:
                log(
                    __name__,
                    "Error HTTP en búsqueda: %s" % status
                )
                return foundSubtitles

            tvShows = json.loads(
                data.decode("utf-8-sig")
            )

            if isinstance(tvShows, dict):
                tvShows = tvShows.get("results", [])

            if not isinstance(tvShows, list):
                log(__name__, "Formato JSON incorrecto")
                return foundSubtitles

        except Exception as e:

            log(
                __name__,
                "Error consultando búsqueda: %s" % str(e)
            )
            return foundSubtitles

        for tvShow in tvShows:

            if not isinstance(tvShow, dict):
                continue

            showName = tvShow.get(
                "name",
                "Desconocido"
            )

            episodes = tvShow.get("episodes", [])

            if not isinstance(episodes, list):
                continue

            for episode in episodes:

                if not isinstance(episode, dict):
                    continue

                if not self._episode_matches(
                    episode,
                    season,
                    episodeNumber
                ):
                    continue

                episodeId = episode.get("id")

                if not episodeId:
                    continue

                episodeUrl = urljoin(
                    self.urlRoot,
                    "episodes/" + quote(
                        str(episodeId),
                        safe=""
                    )
                )

                episodeName = episode.get("name", "")

                try:

                    status, data, headers = self._request(
                        episodeUrl
                    )

                    if status != 200:
                        continue

                    soup = BeautifulSoup(
                        data,
                        "html.parser"
                    )

                    subtitles = soup.find_all(
                        "a",
                        href=re.compile(
                            r"/subtitles.*/download",
                            re.IGNORECASE
                        )
                    )

                    for subtitle in subtitles:

                        href = subtitle.get("href")

                        if not href:
                            continue

                        downloadUrl = urljoin(
                            episodeUrl,
                            href
                        )

                        language, version = (
                            self._get_subtitle_metadata(subtitle)
                        )

                        foundSubtitles.append(
                            Subtitle(
                                showName,
                                season,
                                episodeNumber,
                                episodeName,
                                language,
                                self.TranslateLanguageToIcon(
                                    language
                                ),
                                downloadUrl,
                                version
                            )
                        )

                except Exception as e:

                    log(
                        __name__,
                        "Error procesando episodio %s: %s"
                        % (episodeId, str(e))
                    )
                    continue

        log(
            __name__,
            "Subtítulos encontrados: %d"
            % len(foundSubtitles)
        )

        return foundSubtitles

    # --------------------------------------------------
    # DESCARGA DE SUBTITULOS
    # --------------------------------------------------

    def DownloadSubtitle(self, url, path):

        if not url:
            raise ValueError("Enlace de descarga vacío")

        if not path:
            raise ValueError("Ruta de destino vacía")

        downloadUrl = urljoin(self.urlRoot, url)

        tempPath = path + ".part"

        try:

            status, data, headers = self._request(downloadUrl)

            if status != 200:
                raise IOError(
                    "Error HTTP %s descargando subtítulo" % status
                )

            if not data:
                raise IOError("Archivo descargado vacío")

            contentType = headers.get(
                "Content-Type",
                ""
            ).lower()

            if (
                "text/html" in contentType
                or data.lstrip().lower().startswith(
                    (b"<!doctype html", b"<html")
                )
            ):
                raise IOError(
                    "El servidor ha devuelto HTML en lugar de un subtítulo"
                )

            directory = os.path.dirname(path)

            if directory:
                os.makedirs(directory, exist_ok=True)

            # Detectar archivos ZIP.
            if zipfile.is_zipfile(BytesIO(data)):

                with zipfile.ZipFile(
                    BytesIO(data),
                    "r"
                ) as archive:

                    candidates = [
                        item
                        for item in archive.infolist()
                        if (
                            not item.is_dir()
                            and os.path.splitext(
                                item.filename
                            )[1].lower()
                            in (".srt", ".ass", ".ssa", ".sub")
                        )
                    ]

                    if not candidates:
                        raise IOError(
                            "El ZIP no contiene subtítulos compatibles"
                        )

                    candidates.sort(
                        key=lambda item: (
                            os.path.splitext(
                                item.filename
                            )[1].lower() != ".srt",
                            item.file_size
                        )
                    )

                    selected = candidates[0]

                    if selected.file_size > 20 * 1024 * 1024:
                        raise IOError(
                            "El subtítulo supera el tamaño permitido"
                        )

                    subtitleData = archive.read(selected)

                    extension = os.path.splitext(
                        selected.filename
                    )[1].lower()

                    path = os.path.splitext(path)[0] + extension

            else:
                subtitleData = data

            if not subtitleData:
                raise IOError("El subtítulo está vacío")

            tempPath = path + ".part"

            with open(tempPath, "wb") as output:
                output.write(subtitleData)
                output.flush()
                os.fsync(output.fileno())

            if not os.path.isfile(tempPath):
                raise IOError("No se pudo crear el archivo")

            if os.path.getsize(tempPath) == 0:
                raise IOError("El archivo descargado está vacío")

            os.replace(tempPath, path)

            log(
                __name__,
                "Subtítulo descargado: %s" % path
            )

            return path

        except Exception as e:

            if os.path.isfile(tempPath):
                try:
                    os.remove(tempPath)
                except OSError:
                    pass

            log(
                __name__,
                "Error descargando subtítulo: %s" % str(e)
            )

            raise

    # --------------------------------------------------
    # IDIOMAS
    # --------------------------------------------------

    def TranslateLanguageToIcon(self, language):

        if not language:
            return "en"

        language = language.strip().lower()

        languages = {
            "english": "en",
            "inglés": "en",
            "español": "es",
            "spanish": "es",
            "français": "fr",
            "francés": "fr",
            "galego": "gl",
            "gallego": "gl",
            "català": "ca",
            "catalán": "ca",
            "português": "pt",
            "portugués": "pt",
            "italiano": "it",
            "deutsch": "de",
            "alemán": "de",
            "русский": "ru"
        }

        for name, icon in languages.items():
            if name in language:
                return icon

        return "en"
