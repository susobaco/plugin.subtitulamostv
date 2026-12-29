
#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
PTN - Parse Torrent Name
Adaptación para Subtitulamos.tv.

Compatible con Python 3.12 y Kodi 21.
Mantiene la estructura de resultados de PTN 1.1.1.
"""

import re

from .patterns import patterns, types


class PTN(object):

    def _escape_regex(self, string):
        """
        Escapa caracteres especiales para expresiones regulares.
        """
        return re.escape(str(string))

    def __init__(self):
        self.torrent = None
        self.excess_raw = None
        self.group_raw = None
        self.start = None
        self.end = None
        self.title_raw = None
        self.parts = None

    def _part(self, name, match, raw, clean):
        """
        Procesa y almacena una parte identificada del nombre.
        """

        self.parts[name] = clean

        if len(match) != 0:
            index = self.torrent['name'].find(match[0])

            if index == 0:
                self.start = len(match[0])

            elif self.end is None or index < self.end:
                self.end = index

        if name != 'excess':

            if name == 'group':
                self.group_raw = raw

            if raw is not None and self.excess_raw is not None:
                self.excess_raw = self.excess_raw.replace(
                    raw,
                    '',
                    1
                )

    def _late(self, name, clean):
        """
        Procesa elementos identificados al final del análisis.
        """

        if name == 'group':

            self._part(
                name,
                [],
                None,
                clean
            )

        elif name == 'episodeName':

            clean = re.sub(
                r'[\._]',
                ' ',
                clean
            )

            clean = re.sub(
                r'_+$',
                '',
                clean
            )

            self._part(
                name,
                [],
                None,
                clean.strip()
            )

    def parse(self, name):
        """
        Analiza un nombre de archivo multimedia.

        Devuelve un diccionario con los datos reconocidos.
        """

        # Validar entrada
        if not isinstance(name, str) or not name.strip():
            return {}

        name = name.strip()

        # Reinicializar estado para cada análisis
        self.parts = {}
        self.torrent = {
            'name': name
        }

        self.excess_raw = name
        self.group_raw = ''
        self.start = 0
        self.end = None
        self.title_raw = None

        # Normalizar nombre para las búsquedas
        clean_name = re.sub(
            '_',
            ' ',
            name
        )

        # --------------------------------------------------
        # IDENTIFICACION DE ELEMENTOS
        # --------------------------------------------------

        for key, pattern in patterns:

            if key not in (
                'season',
                'episode',
                'website'
            ):
                pattern = r'\b%s\b' % pattern

            try:
                match = re.findall(
                    pattern,
                    clean_name,
                    re.I
                )

            except re.error:
                continue

            if len(match) == 0:
                continue

            # Determinar los grupos de captura
            index = {}

            if isinstance(match[0], tuple):
                match = list(match[0])

            if len(match) > 1:
                index['raw'] = 0
                index['clean'] = 1

            else:
                index['raw'] = 0
                index['clean'] = 0

            raw_value = match[index['raw']]

            # Identificar el tipo de dato
            if key in types and types[key] == 'boolean':

                clean = True

            else:

                clean = match[index['clean']]

                if key in types and types[key] == 'integer':

                    try:
                        clean = int(clean)

                    except (TypeError, ValueError):
                        continue

            # --------------------------------------------------
            # IDENTIFICACION DEL GRUPO
            # --------------------------------------------------

            if key == 'group':

                try:

                    if (
                        re.search(
                            patterns[5][1],
                            clean,
                            re.I
                        )
                        or re.search(
                            patterns[4][1],
                            clean
                        )
                    ):
                        continue

                except (IndexError, re.error):
                    pass

                if re.match(
                    r'[^ ]+ [^ ]+ .+',
                    clean
                ):
                    key = 'episodeName'

            # --------------------------------------------------
            # MAPA DEL EPISODIO
            # --------------------------------------------------

            if key == 'episode':

                sub_pattern = self._escape_regex(
                    raw_value
                )

                self.torrent['map'] = re.sub(
                    sub_pattern,
                    '{episode}',
                    self.torrent['name'],
                    count=1
                )

            self._part(
                key,
                [raw_value],
                raw_value,
                clean
            )

        # --------------------------------------------------
        # PROCESAMIENTO DEL TITULO
        # --------------------------------------------------

        raw = self.torrent['name']

        if self.end is not None:

            raw = raw[
                self.start:self.end
            ].split('(')[0]

        clean = re.sub(
            r'^ -',
            '',
            raw
        )

        if (
            clean.find(' ') == -1
            and clean.find('.') != -1
        ):

            clean = re.sub(
                r'\.',
                ' ',
                clean
            )

        clean = re.sub(
            r'_',
            ' ',
            clean
        )

        clean = re.sub(
            r'([\[\(_]|- )$',
            '',
            clean
        ).strip()

        self._part(
            'title',
            [],
            raw,
            clean
        )

        # --------------------------------------------------
        # PROCESAMIENTO DEL EXCESO
        # --------------------------------------------------

        clean = re.sub(
            r'(^[-\. ()]+)|([-\. ]+$)',
            '',
            self.excess_raw
        )

        clean = re.sub(
            r'[\(\)\/]',
            ' ',
            clean
        )

        match = re.split(
            r'\.\.+| +',
            clean
        )

        clean = [
            item
            for item in match
            if item and item != '-'
        ]

        if len(clean) != 0:

            group_pattern = (
                clean[-1] + self.group_raw
            )

            if (
                self.torrent['name'].find(group_pattern)
                ==
                len(self.torrent['name']) - len(group_pattern)
            ):

                self._late(
                    'group',
                    clean.pop() + self.group_raw
                )

            # --------------------------------------------------
            # NOMBRE DEL EPISODIO
            # --------------------------------------------------

            if (
                'map' in self.torrent
                and len(clean) != 0
            ):

                episode_name_pattern = (
                    '{episode}'
                    +
                    re.sub(
                        r'_+$',
                        '',
                        clean[0]
                    )
                )

                if (
                    self.torrent['map'].find(
                        episode_name_pattern
                    ) != -1
                ):

                    self._late(
                        'episodeName',
                        clean.pop(0)
                    )

        # --------------------------------------------------
        # ALMACENAR EXCESO RESTANTE
        # --------------------------------------------------

        if len(clean) != 0:

            if len(clean) == 1:
                clean = clean[0]

            self._part(
                'excess',
                [],
                self.excess_raw,
                clean
            )

        return self.parts
