
# -*- coding: utf-8 -*-

import os
import re
import json
import urllib3
import PTN

from urllib.parse import urljoin, urlencode, quote
from urllib3.util import Timeout
from bs4 import BeautifulSoup

from Utilidades import log


# --------------------------------------------------
# CLASE SUBTITLE
# --------------------------------------------------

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
        self.season = season
        self.episode = episode
        self.text = text or ""
        self.language = language or "Desconocido"
        self.languageIcon = languageIcon or "en"
        self.tvShowName = tvShowName or "Desconocido"
        self.link = link
        self.version = version or ""

    def __str__(self):
        return (
            "Temporada: %s, Episodio: %s, Texto: '%s'"
            % (self.season, self.episode, self.text)
        )


# --------------------------------------------------
# CLASE BUSCADOR
# --------------------------------------------------

class Buscador:

    def __init__(self):

        self.urlRoot = "https://www.subtitulamos.tv/"

        self.timeout = Timeout(
            connect=5.0,
            read=20.0
        )

        headers = urllib3.make_headers(
            user_agent="Kodi/21.3 SubtitulamosTV"
        )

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
                preload_content=True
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
    # ANALISIS DEL NOMBRE DEL ARCHIVO
    # --------------------------------------------------

    def ParseFile(self, fichero):

        try:

            info = PTN.parse(fichero)

            if not isinstance(info, dict):
                info = {}

            return info

        except Exception as e:

            log(
                __name__,
                "Error parseando fichero: %s" % str(e)
            )

            return {
                "title": "",
                "season": "0",
                "episode": "0"
            }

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

        query = "%s %sx%s" % (
            tvShowName,
            season,
            episodeNumber
        )

        url = urljoin(
            self.urlRoot,
            "search/query?" + urlencode({"q": query})
        )

        try:

            status, data, headers = self._request(url)

            if status != 200:

                log(
                    __name__,
                    "Error HTTP %s al buscar subtítulos" % status
                )

                return foundSubtitles

            tvShows = json.loads(
                data.decode("utf-8-sig")
            )

            if isinstance(tvShows, dict):
                tvShows = tvShows.get("results", [])

            if not isinstance(tvShows, list):
                log(__name__, "Respuesta JSON de búsqueda inesperada")
                return foundSubtitles

        except Exception as e:

            log(
                __name__,
                "Error en búsqueda: %s" % str(e)
            )

            return foundSubtitles

        # --------------------------------------------------
        # PROCESAR SERIES Y EPISODIOS
        # --------------------------------------------------

        for tvShow in tvShows:

            if not isinstance(tvShow, dict):
                continue

            episodes = tvShow.get("episodes", [])

            if not isinstance(episodes, list):
                continue

            for episode in episodes:

                if not isinstance(episode, dict):
                    continue

                episodeId = episode.get("id")

                if not episodeId:
                    continue

                episodeUrl = urljoin(
                    self.urlRoot,
                    "episodes/" + quote(str(episodeId), safe="")
                )

                episodeName = episode.get("name") or ""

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

                        # Resolver enlaces relativos y absolutos
                        downloadUrl = urljoin(
                            self.urlRoot,
                            href
                        )

                        # Obtener información de versión
                        version_div = (
                            subtitle.parent.find_previous_sibling(
                                "div",
                                class_="version_name"
                            )
                            if subtitle.parent
                            else None
                        )

                        language_div = (
                            version_div.find_previous_sibling(
                                "div",
                                class_="subtitle_language"
                            )
                            if version_div
                            else None
                        )

                        version = (
                            version_div.get_text(
                                " ",
                                strip=True
                            )
                            if version_div
                            else ""
                        )

                        language = (
                            language_div.get_text(
                                " ",
                                strip=True
                            )
                            if language_div
                            else ""
                        )

                        foundSubtitles.append(
                            Subtitle(
                                tvShow.get(
                                    "name",
                                    "Desconocido"
                                ),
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
            "Búsqueda finalizada. Subtítulos encontrados: %d"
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

        downloadUrl = urljoin(
            self.urlRoot,
            url
        )

        tempPath = path + ".part"

        try:

            status, data, headers = self._request(
                downloadUrl
            )

            if status != 200:

                raise IOError(
                    "Error HTTP %s descargando subtítulo"
                    % status
                )

            if not data:
                raise IOError(
                    "El servidor ha devuelto un archivo vacío"
                )

            contentType = headers.get(
                "Content-Type",
                ""
            ).lower()

            if "text/html" in contentType:
                raise IOError(
                    "El servidor ha devuelto una página HTML "
                    "en lugar del subtítulo"
                )

            # Crear directorio si no existe
            directory = os.path.dirname(path)

            if directory:
                os.makedirs(
                    directory,
                    exist_ok=True
                )

            # Descargar primero a un archivo provisional
            with open(tempPath, "wb") as output:

                output.write(data)
                output.flush()
                os.fsync(output.fileno())

            if not os.path.isfile(tempPath):
                raise IOError(
                    "No se ha podido crear el archivo temporal"
                )

            if os.path.getsize(tempPath) == 0:
                raise IOError(
                    "El archivo descargado está vacío"
                )

            # Sustitución atómica del archivo definitivo
            os.replace(
                tempPath,
                path
            )

            log(
                __name__,
                "Subtítulo descargado correctamente: %s"
                % path
            )

            return path

        except Exception as e:

            # Eliminar archivo provisional si ha fallado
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
    # TRADUCCION DE IDIOMAS A ICONOS
    # --------------------------------------------------

    def TranslateLanguageToIcon(self, language):

        if not language:
            return "en"

        language = language.strip().lower()

        languages = {
            "english": "en",
            "español (españa)": "es",
            "español (latinoamérica)": "es",
            "français": "fr",
            "galego": "gl",
            "català": "ca"
        }

        for name, icon in languages.items():

            if name in language:
                return icon

        return "en"
