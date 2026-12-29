
# -*- coding: utf-8 -*-

"""
Subtitulamos.tv
Buscador de subtitulos para Kodi 21.3
Compatible con Python 3.12.3
"""

import os
import re
import json
import urllib3
import zipfile

from io import BytesIO
from urllib.parse import urljoin, urlencode, quote
from urllib3.util import Timeout

from bs4 import BeautifulSoup

import PTN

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
            % (
                self.season,
                self.episode,
                self.text
            )
        )


# --------------------------------------------------
# CLASE BUSCADOR
# --------------------------------------------------

class Buscador:

    
    # --------------------------------------------------
    # INSPECCIONAR FICHA DE SERIE
    # --------------------------------------------------

    def _inspect_show_page(self, show):

        show_id = show.get("show_id") or show.get("id")
        show_name = show.get("show_name") or show.get("name")

        if not show_id:
            log(__name__, "La búsqueda no devuelve show_id")
            return

        show_url = urljoin(
            self.urlRoot,
            "shows/%s" % quote(str(show_id), safe="")
        )

        log(
            __name__,
            "Consultando ficha: %s (%s)" % (show_name, show_id)
        )

        try:

            status, data, headers = self._request(show_url)

            log(__name__, "Ficha HTTP: %s" % status)
            log(__name__, "Ficha recibida: %d bytes" % len(data))

            if status != 200:
                return

            soup = BeautifulSoup(data, "html.parser")

            log(
                __name__,
                "Titulo HTML: %s" % soup.title
            )

            log(
                __name__,
                "Contenido: %s"
                % soup.get_text(" ", strip=True)[:1500]
            )

            for link in soup.find_all("a", href=True):

                href = link.get("href", "")
                label = link.get_text(" ", strip=True)

                log(
                    __name__,
                    "ENLACE WEB: %s | TEXTO: %s"
                    % (href, label[:100])
                )

        except Exception as e:

            log(
                __name__,
                "Error inspeccionando ficha: %s" % str(e)
            )
    
    def __init__(self):

        self.urlRoot = "https://www.subtitulamos.tv/"

        self.timeout = Timeout(
            connect=8.0,
            read=25.0
        )

        headers = urllib3.make_headers(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/120.0 Safari/537.36"
            )
        )

        headers.update({
            "Accept": "application/json, text/html, */*",
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            "Referer": self.urlRoot
        })

        self.http = urllib3.PoolManager(
            headers=headers,
            timeout=self.timeout,
            num_pools=4,
            maxsize=4
        )

        log(
            __name__,
            "Buscador inicializado correctamente"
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
                redirect=True,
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

            info = PTN.parse(str(fichero))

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
    # PROCESAR RESPUESTA JSON
    # --------------------------------------------------

    def _parse_search_response(self, data):

        try:

            result = json.loads(
                data.decode("utf-8-sig")
            )

            if isinstance(result, list):
                return result

            if isinstance(result, dict):

                log(
                    __name__,
                    "Claves JSON: %s"
                    % list(result.keys())
                )

                for key in (
                    "results",
                    "data",
                    "tvShows",
                    "shows"
                ):

                    value = result.get(key)

                    if isinstance(value, list):
                        return value

                if isinstance(result.get("episodes"), list):
                    return [result]

            log(
                __name__,
                "Formato JSON no reconocido"
            )

            return []

        except Exception as e:

            log(
                __name__,
                "Error interpretando JSON: %s" % str(e)
            )

            return []

    # --------------------------------------------------
    # EXTRAER IDIOMA Y VERSION
    # --------------------------------------------------

    def _get_subtitle_metadata(self, subtitle):

        language = ""
        version = ""

        try:

            parent = subtitle.parent

            if parent is None:
                return language, version

            current = parent

            for unused in range(6):

                if current is None:
                    break

                if not language:

                    element = current.find(
                        class_="subtitle_language"
                    )

                    if element:

                        language = element.get_text(
                            " ",
                            strip=True
                        )

                if not version:

                    element = current.find(
                        class_="version_name"
                    )

                    if element:

                        version = element.get_text(
                            " ",
                            strip=True
                        )

                if language and version:
                    break

                current = current.parent

            # Intento alternativo de localizar
            # la información en elementos hermanos.

            if not language:

                element = parent.find_previous_sibling(
                    class_="subtitle_language"
                )

                if element:

                    language = element.get_text(
                        " ",
                        strip=True
                    )

            if not version:

                element = parent.find_previous_sibling(
                    class_="version_name"
                )

                if element:

                    version = element.get_text(
                        " ",
                        strip=True
                    )

        except Exception as e:

            log(
                __name__,
                "Error extrayendo metadatos: %s" % str(e)
            )

        return language, version

    # --------------------------------------------------
    # COMPROBAR TEMPORADA Y EPISODIO
    # --------------------------------------------------

    def _episode_matches(self, episode, season, episodeNumber):

        if not isinstance(episode, dict):
            return False

        requestedSeason = self._get_number(season)
        requestedEpisode = self._get_number(episodeNumber)

        if requestedSeason is None or requestedEpisode is None:
            return False

        episodeSeason = self._get_number(
            episode.get(
                "season",
                episode.get("season_number")
            )
        )

        episodeNumberValue = self._get_number(
            episode.get(
                "episode",
                episode.get(
                    "episode_number",
                    episode.get("number")
                )
            )
        )

        # Si la API no proporciona estos campos,
        # no descartamos el episodio.
        if episodeSeason is None or episodeNumberValue is None:
            return True

        return (
            episodeSeason == requestedSeason
            and episodeNumberValue == requestedEpisode
        )

    # --------------------------------------------------
    # CONVERTIR VALOR A NUMERO
    # --------------------------------------------------

    @staticmethod
    def _get_number(value):

        if value is None or isinstance(value, bool):
            return None

        match = re.search(
            r"\d+",
            str(value)
        )

        if not match:
            return None

        try:
            return int(match.group(0))

        except ValueError:
            return None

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
            log(__name__, "Falta temporada o episodio")
            return foundSubtitles

        query = "%s %sx%s" % (
            tvShowName,
            season,
            episodeNumber
        )

        searchUrl = urljoin(
            self.urlRoot,
            "search/query"
        )

        searchUrl += "?" + urlencode({
            "q": query
        })

        log(__name__, "Buscando: %s" % query)
        log(__name__, "URL: %s" % searchUrl)

        # ----------------------------------------------
        # CONSULTAR BUSQUEDA
        # ----------------------------------------------

        try:

            status, data, headers = self._request(
                searchUrl
            )

            log(
                __name__,
                "HTTP búsqueda: %s" % status
            )

            log(
                __name__,
                "Content-Type: %s"
                % headers.get("Content-Type", "")
            )

            log(
                __name__,
                "Bytes recibidos: %d" % len(data)
            )

            if status != 200:
                return foundSubtitles

            if not data:
                return foundSubtitles

            log(
                __name__,
                "Respuesta inicial: %s"
                % repr(data[:500])
            )

            tvShows = self._parse_search_response(
                data
            )

            log(
                __name__,
                "Series encontradas: %d"
                % len(tvShows)
            )

        except Exception as e:

            log(
                __name__,
                "Error en búsqueda: %s" % str(e)
            )

            for show in tvShows:

                if isinstance(show, dict):
                    self._inspect_show_page(show)
                    
            return foundSubtitles

        # ----------------------------------------------
        # PROCESAR SERIES
        # ----------------------------------------------

        for tvShow in tvShows:

            if not isinstance(tvShow, dict):
                continue

            showName = tvShow.get(
                "name",
                "Desconocido"
            )

            episodes = tvShow.get(
                "episodes",
                []
            )

            if not isinstance(episodes, list):
                continue

            log(
                __name__,
                "Serie: %s | Episodios: %d"
                % (showName, len(episodes))
            )

            # ------------------------------------------
            # PROCESAR EPISODIOS
            # ------------------------------------------

            for episode in episodes:

                if not isinstance(episode, dict):
                    continue

                # Si hay datos explícitos de temporada
                # y episodio, comprobarlos.
                if not self._episode_matches(
                    episode,
                    season,
                    episodeNumber
                ):
                    log(
                        __name__,
                        "Episodio descartado: %s"
                        % episode
                    )
                    continue

                episodeId = episode.get("id")

                if not episodeId:
                    continue

                episodeName = episode.get(
                    "name",
                    ""
                )

                episodeUrl = urljoin(
                    self.urlRoot,
                    "episodes/" + quote(
                        str(episodeId),
                        safe=""
                    )
                )

                try:

                    status, data, headers = self._request(
                        episodeUrl
                    )

                    log(
                        __name__,
                        "Episodio %s | HTTP %s | Bytes: %d"
                        % (
                            episodeId,
                            status,
                            len(data)
                        )
                    )

                    if status != 200 or not data:
                        continue

                    soup = BeautifulSoup(
                        data,
                        "html.parser"
                    )

                    # ----------------------------------
                    # LOCALIZAR ENLACES DE SUBTITULOS
                    # ----------------------------------

                    subtitles = soup.find_all(
                        "a",
                        href=re.compile(
                            r"/subtitles.*/download",
                            re.IGNORECASE
                        )
                    )

                    log(
                        __name__,
                        "Episodio %s | Enlaces encontrados: %d"
                        % (
                            episodeId,
                            len(subtitles)
                        )
                    )

                    # ----------------------------------
                    # EXTRAER RESULTADOS
                    # ----------------------------------

                    for subtitle in subtitles:

                        href = subtitle.get("href")

                        if not href:
                            continue

                        downloadUrl = urljoin(
                            self.urlRoot,
                            href
                        )

                        language, version = (
                            self._get_subtitle_metadata(
                                subtitle
                            )
                        )

                        result = Subtitle(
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

                        foundSubtitles.append(result)

                except Exception as e:

                    log(
                        __name__,
                        "Error procesando episodio %s: %s"
                        % (episodeId, str(e))
                    )

                    continue

        # ----------------------------------------------
        # RESULTADO FINAL
        # ----------------------------------------------

        log(
            __name__,
            "TOTAL DE SUBTITULOS ENCONTRADOS: %d"
            % len(foundSubtitles)
        )

        return foundSubtitles

    # --------------------------------------------------
    # DESCARGAR SUBTITULO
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

            log(
                __name__,
                "Descargando: %s" % downloadUrl
            )

            status, data, headers = self._request(
                downloadUrl
            )

            log(
                __name__,
                "HTTP descarga: %s" % status
            )

            if status != 200:
                raise IOError(
                    "Error HTTP %s descargando subtítulo"
                    % status
                )

            if not data:
                raise IOError(
                    "Archivo descargado vacío"
                )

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
                    "El servidor ha devuelto HTML "
                    "en lugar de un subtítulo"
                )

            # Crear directorio si no existe.
            directory = os.path.dirname(path)

            if directory:
                os.makedirs(
                    directory,
                    exist_ok=True
                )

            subtitleData = data

            # ------------------------------------------
            # COMPROBAR SI ES UN ZIP
            # ------------------------------------------

            if zipfile.is_zipfile(BytesIO(data)):

                log(
                    __name__,
                    "Archivo ZIP detectado"
                )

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
                            in (
                                ".srt",
                                ".ass",
                                ".ssa",
                                ".sub"
                            )
                        )
                    ]

                    if not candidates:
                        raise IOError(
                            "El ZIP no contiene subtítulos compatibles"
                        )

                    # Preferir SRT.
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
                            "Subtítulo demasiado grande"
                        )

                    subtitleData = archive.read(selected)

                    extension = os.path.splitext(
                        selected.filename
                    )[1].lower()

                    path = (
                        os.path.splitext(path)[0]
                        + extension
                    )

                    tempPath = path + ".part"

            if not subtitleData:
                raise IOError("Subtítulo vacío")

            # ------------------------------------------
            # GUARDAR ARCHIVO
            # ------------------------------------------

            with open(tempPath, "wb") as output:

                output.write(subtitleData)
                output.flush()
                os.fsync(output.fileno())

            if not os.path.isfile(tempPath):
                raise IOError(
                    "No se pudo crear el archivo temporal"
                )

            if os.path.getsize(tempPath) == 0:
                raise IOError(
                    "El archivo temporal está vacío"
                )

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
    # TRADUCIR IDIOMA A ICONO
    # --------------------------------------------------

    def TranslateLanguageToIcon(self, language):

        if not language:
            return "en"

        language = language.strip().lower()

        languages = {

            "english": "en",

            "español": "es",
            "spanish": "es",

            "français": "fr",
            "francés": "fr",
            "french": "fr",

            "galego": "gl",
            "gallego": "gl",

            "català": "ca",
            "catalán": "ca",

            "português": "pt",
            "portugués": "pt",

            "italiano": "it",

            "deutsch": "de",
            "alemán": "de",
            "german": "de",

            "русский": "ru",
            "russian": "ru"
        }

        for name, icon in languages.items():

            if name in language:
                return icon

        return "en"
