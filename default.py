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
from urllib.parse import urljoin, urlencode
from urllib3.util import Timeout

from bs4 import BeautifulSoup

import sys

ADDON_PATH = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(ADDON_PATH, "resources", "lib")

if LIB_PATH not in sys.path:
    sys.path.insert(0, LIB_PATH)

import PTN

from Utilidades import log
# ==================================================
# CLASE SUBTITLE
# ==================================================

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


# ==================================================
# CLASE BUSCADOR
# ==================================================

class Buscador:

    def __init__(self):

        self.urlRoot = "https://www.subtitulamos.tv/"

        self.timeout = Timeout(
            connect=10.0,
            read=30.0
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

        current_url = url
        max_redirects = 5

        for redirect_count in range(max_redirects + 1):

            response = None

            try:
                response = self.http.request(
                    "GET",
                    current_url,
                    timeout=self.timeout,
                    retries=False,
                    redirect=False,
                    preload_content=True
                )

                status = response.status
                data = response.data
                headers = dict(response.headers)

                if status in (301, 302, 303, 307, 308):

                    location = headers.get("Location")

                    if not location or redirect_count >= max_redirects:
                        return status, data, headers

                    next_url = urljoin(
                        current_url,
                        location
                    )

                    log(
                        __name__,
                        "Redireccion HTTP %s: %s"
                        % (status, next_url)
                    )

                    current_url = next_url
                    continue

                headers["X-Final-URL"] = current_url

                return status, data, headers

            finally:

                if response is not None:
                    response.release_conn()

        return 0, b"", {}

    # --------------------------------------------------
    # ANALIZAR NOMBRE DEL ARCHIVO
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
    # BUSCAR SERIES
    # --------------------------------------------------

    def SearchShows(self, tvShowName, season, episode):

        query = "%s %dx%02d" % (
            tvShowName,
            int(season),
            int(episode)
        )

        url = urljoin(
            self.urlRoot,
            "search/query?" + urlencode({"q": query})
        )

        log(
            __name__,
            "Buscando serie: %s" % query
        )

        try:

            status, data, headers = self._request(url)

            if status != 200:

                log(
                    __name__,
                    "Error HTTP búsqueda: %s" % status
                )

                return []

            results = self._parse_search_response(data)

            shows = []

            for item in results:

                if not isinstance(item, dict):
                    continue

                show_id = item.get("show_id")
                show_name = item.get("show_name")

                if not show_id or not show_name:
                    continue

                shows.append({
                    "show_id": str(show_id),
                    "show_name": str(show_name)
                })

                log(
                    __name__,
                    "Serie encontrada: %s (ID %s)"
                    % (show_name, show_id)
                )

            return shows

        except Exception as e:

            log(
                __name__,
                "Error buscando series: %s" % str(e)
            )

            return []

    # --------------------------------------------------
    # OBTENER PAGINA DE UNA SERIE
    # --------------------------------------------------

    def _inspect_show_page(self, show_id):

        url = urljoin(
            self.urlRoot,
            "shows/%s" % show_id
        )

        log(
            __name__,
            "Consultando ficha de serie: %s" % url
        )

        try:

            status, data, headers = self._request(url)

            if status != 200:

                log(
                    __name__,
                    "Error HTTP ficha serie: %s" % status
                )

                return None

            soup = BeautifulSoup(
                data,
                "html.parser"
            )

            final_url = headers.get(
                "X-Final-URL",
                url
            )

            return {
                "soup": soup,
                "url": final_url,
                "status": status
            }

        except Exception as e:

            log(
                __name__,
                "Error consultando serie: %s" % str(e)
            )

            return None

    # --------------------------------------------------
    # EXTRAER ENLACES DE EPISODIOS
    # --------------------------------------------------

    def _extract_episode_links(self, soup):

        episodes = {}

        if soup is None:
            return episodes

        for link in soup.select("a[href*='/episodes/']"):

            href = link.get("href", "")

            match = re.search(
                r"/episodes/(\d+)",
                href
            )

            if not match:
                continue

            episode_id = match.group(1)

            text = link.get_text(
                " ",
                strip=True
            )

            episode_match = re.search(
                r"(\d{1,2})x(\d{1,2})",
                href + " " + text,
                re.I
            )

            if not episode_match:
                continue

            season = int(episode_match.group(1))
            episode = int(episode_match.group(2))

            episodes[(season, episode)] = {
                "id": episode_id,
                "url": urljoin(
                    self.urlRoot,
                    href
                )
            }

        log(
            __name__,
            "Episodios extraídos: %s" % len(episodes)
        )

        return episodes
    # --------------------------------------------------
    # BUSCAR EPISODIO EN LA PAGINA DE LA SERIE
    # --------------------------------------------------

    def _find_episode(self, show_id, season, episode):

        result = self._inspect_show_page(show_id)

        if not result:
            return None

        soup = result["soup"]

        episodes = self._extract_episode_links(soup)

        key = (
            int(season),
            int(episode)
        )

        if key in episodes:

            log(
                __name__,
                "Episodio localizado: %s"
                % episodes[key]["url"]
            )

            return episodes[key]

        final_url = result["url"]

        match = re.search(
            r"/episodes/(\d+)",
            final_url
        )

        if match:

            episode_links = self._extract_episode_links(soup)

            if key in episode_links:
                return episode_links[key]

        log(
            __name__,
            "No se encontró el episodio %sx%02d"
            % key
        )

        return None

    # --------------------------------------------------
    # DESCARGAR HTML DE UN EPISODIO
    # --------------------------------------------------

    def _get_episode_page(self, episode_url):

        url = urljoin(
            self.urlRoot,
            episode_url
        )

        log(
            __name__,
            "Consultando episodio: %s" % url
        )

        try:

            status, data, headers = self._request(url)

            if status != 200:

                log(
                    __name__,
                    "Error HTTP episodio: %s" % status
                )

                return None

            soup = BeautifulSoup(
                data,
                "html.parser"
            )

            return soup

        except Exception as e:

            log(
                __name__,
                "Error obteniendo episodio: %s" % str(e)
            )

            return None

    # --------------------------------------------------
    # EXTRAER VERSIONES Y SUBTITULOS
    # --------------------------------------------------

    def _extract_subtitles(self, soup):

        results = []

        if soup is None:

            log(
                __name__,
                "HTML vacio"
            )

            return results

        languages = soup.find(
            "div",
            id="languages"
        )

        if not languages:

            log(
                __name__,
                "No existe div languages"
            )

            return results

        language_containers = languages.select(
            ".language-container"
        )

        log(
            __name__,
            "Idiomas encontrados: %s"
            % len(language_containers)
        )

        language_codes = {
            "Español (España)": "es-es",
            "Español (Latinoamérica)": "es-lat",
            "English": "en-en",
            "Français": "fr-fr",
            "Català": "ca-es",
            "Galego": "gl-es"
        }

        for language_container in language_containers:

            language_element = language_container.select_one(
                ".language-name"
            )

            if not language_element:
                continue

            language = language_element.get_text(
                " ",
                strip=True
            )

            language_code = language_codes.get(
                language,
                "en-en"
            )

            version_containers = language_container.select(
                ".version-container"
            )

            log(
                __name__,
                "Versiones para %s: %s"
                % (
                    language,
                    len(version_containers)
                )
            )

            for container in version_containers:

                version_element = container.select_one(
                    "p.text.tiny.bold"
                )

                version_name = (
                    version_element.get_text(strip=True)
                    if version_element
                    else ""
                )

                download_link = container.select_one(
                    'a[href*="/subtitles/"][href*="/download"]'
                )

                if not download_link:
                    continue

                href = download_link.get("href", "")

                subtitle_id_match = re.search(
                    r"/subtitles/(\d+)/download",
                    href
                )

                if not subtitle_id_match:
                    continue

                subtitle_id = subtitle_id_match.group(1)

                subtitle_url = urljoin(
                    self.urlRoot,
                    href
                )

                percentage_element = container.select_one(
                    ".percentage-value"
                )

                percentage = (
                    percentage_element.get_text(strip=True)
                    if percentage_element
                    else ""
                )

                comment_element = container.select_one(
                    ".more-info"
                )

                comment = (
                    comment_element.get_text(
                        " ",
                        strip=True
                    )
                    if comment_element
                    else ""
                )

                results.append({
                    "id": subtitle_id,
                    "url": subtitle_url,
                    "language": language,
                    "language_code": language_code,
                    "version": version_name,
                    "percentage": percentage,
                    "comment": comment
                })

                log(
                    __name__,
                    "Subtitulo encontrado: ID %s - %s - %s"
                    % (
                        subtitle_id,
                        language,
                        version_name
                    )
                )

        log(
            __name__,
            "TOTAL VERSIONES EXTRAIDAS: %s"
            % len(results)
        )

        return results

    # --------------------------------------------------
    # FILTRAR IDIOMAS SOLICITADOS
    # --------------------------------------------------

    def _language_matches(self, language_code, languages):

        if not languages:
            return True

        aliases = {
            "Spanish": ["es-es", "es-lat"],
            "Español": ["es-es", "es-lat"],
            "English": ["en-en"],
            "French": ["fr-fr"],
            "Catalan": ["ca-es"],
            "Galician": ["gl-es"]
        }

        accepted = set()

        for language in languages:

            language = str(language).strip()

            accepted.add(language.lower())

            for alias, codes in aliases.items():

                if language.lower() == alias.lower():
                    accepted.update(codes)

        return (
            language_code.lower() in accepted
            or not accepted
        )

    # --------------------------------------------------
    # OBTENER NOMBRE DE IDIOMA PARA KODI
    # --------------------------------------------------

    @staticmethod
    def _language_name(code):

        names = {
            "es-es": "Español (España)",
            "es-lat": "Español (Latinoamérica)",
            "en-en": "English",
            "fr-fr": "Français",
            "ca-es": "Català",
            "gl-es": "Galego"
        }

        return names.get(
            str(code).lower(),
            str(code)
        )

    # --------------------------------------------------
    # BUSQUEDA PRINCIPAL PARA KODI
    # --------------------------------------------------

    def GetMatchingSubtitles(
        self,
        tvShowName,
        season,
        episodeNumber
    ):

        subtitles = []

        log(
            __name__,
            "Buscando: %s %sx%02d"
            % (
                tvShowName,
                int(season),
                int(episodeNumber)
            )
        )

        try:

            # ------------------------------------------
            # BUSCAR SERIES
            # ------------------------------------------

            shows = self.SearchShows(
                tvShowName,
                season,
                episodeNumber
            )

            if not shows:

                log(
                    __name__,
                    "No se encontraron series"
                )

                return subtitles

            # ------------------------------------------
            # RECORRER SERIES
            # ------------------------------------------

            for show in shows:

                show_id = show["show_id"]
                show_name = show["show_name"]

                log(
                    __name__,
                    "Procesando serie: %s"
                    % show_name
                )

                # Buscar episodio solicitado.

                episode = self._find_episode(
                    show_id,
                    season,
                    episodeNumber
                )

                if not episode:
                    continue

                # --------------------------------------
                # DESCARGAR HTML DEL EPISODIO
                # --------------------------------------

                soup = self._get_episode_page(
                    episode["url"]
                )

                if soup is None:
                    continue

                # --------------------------------------
                # EXTRAER VERSIONES
                # --------------------------------------

                versions = self._extract_subtitles(
                    soup
                )

                log(
                    __name__,
                    "Versiones disponibles: %s"
                    % len(versions)
                )

                # --------------------------------------
                # CONVERTIR RESULTADOS
                # --------------------------------------

                for version in versions:

                    language = version["language"]
                    code = version["language_code"]

                    subtitle = Subtitle(
                        tvShowName=show_name,
                        season=int(season),
                        episode=int(episodeNumber),
                        text=(
                            "%s - %s [%s]"
                            % (
                                show_name,
                                version["version"],
                                language
                            )
                        ),
                        language=language,
                        languageIcon=code,
                        link=version["url"],
                        version=version["version"]
                    )

                    # Guardar información adicional.

                    subtitle.subtitle_id = version["id"]
                    subtitle.percentage = version["percentage"]
                    subtitle.comment = version["comment"]
                    subtitle.language_code = code

                    subtitles.append(subtitle)

            log(
                __name__,
                "TOTAL DE SUBTITULOS ENCONTRADOS: %s"
                % len(subtitles)
            )

            return subtitles

        except Exception as e:

            log(
                __name__,
                "Error en GetMatchingSubtitles: %s" % str(e)
            )

            return subtitles
                # --------------------------------------------------
    # DESCARGAR SUBTITULO
    # --------------------------------------------------

    def DownloadSubtitle(self, subtitle, path):

        try:

            # Kodi pasa una cadena URL desde default.py.
            # También admitimos objetos Subtitle.

            if isinstance(subtitle, str):
                url = subtitle
            else:
                url = getattr(subtitle, "link", "")

            if not url:

                log(
                    __name__,
                    "Enlace de descarga vacio"
                )

                return False

            log(
                __name__,
                "Descargando subtitulo: %s" % url
            )

            status, data, headers = self._request(url)

            log(
                __name__,
                "Respuesta descarga HTTP: %s" % status
            )

            if status != 200:

                log(
                    __name__,
                    "Error HTTP descarga: %s" % status
                )

                return False

            if not data:

                log(
                    __name__,
                    "Descarga vacia"
                )

                return False

            # ------------------------------------------
            # COMPROBAR RESPUESTA DEL SERVIDOR
            # ------------------------------------------

            content_type = headers.get(
                "Content-Type",
                ""
            ).lower()

            log(
                __name__,
                "Tipo de contenido: %s" % content_type
            )

            if "text/html" in content_type:

                log(
                    __name__,
                    "La web ha devuelto HTML en vez del subtitulo"
                )

                return False

            # Comprobar también el contenido real.

            beginning = data[:512].lstrip().lower()

            if (
                beginning.startswith(b"<!doctype html")
                or beginning.startswith(b"<html")
                or beginning.startswith(b"<head")
            ):

                log(
                    __name__,
                    "La respuesta contiene una pagina HTML"
                )

                return False

            # ------------------------------------------
            # CREAR DIRECTORIO
            # ------------------------------------------

            directory = os.path.dirname(path)

            if directory and not os.path.exists(directory):

                os.makedirs(directory)

            # ------------------------------------------
            # PROCESAR ZIP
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

                    files = [
                        name for name in archive.namelist()
                        if not name.endswith("/")
                        and name.lower().endswith(
                            (
                                ".srt",
                                ".ass",
                                ".ssa",
                                ".sub",
                                ".txt"
                            )
                        )
                    ]

                    if not files:

                        log(
                            __name__,
                            "El ZIP no contiene subtitulos compatibles"
                        )

                        return False

                    # Elegir el primer subtitulo compatible.

                    content = archive.read(files[0])

                    log(
                        __name__,
                        "Subtitulo extraido del ZIP: %s"
                        % files[0]
                    )

            else:

                content = data

            # ------------------------------------------
            # COMPROBAR CONTENIDO
            # ------------------------------------------

            if not content:

                log(
                    __name__,
                    "El contenido del subtitulo esta vacio"
                )

                return False
                            # ------------------------------------------
            # GUARDAR ARCHIVO
            # ------------------------------------------

            with open(path, "wb") as subtitle_file:

                subtitle_file.write(content)

            log(
                __name__,
                "Subtitulo guardado correctamente: %s"
                % path
            )

            log(
                __name__,
                "Tamano descargado: %s bytes"
                % len(content)
            )

            return True

        except Exception as e:

            log(
                __name__,
                "Error descargando subtitulo: %s" % str(e)
            )

            return False
            
