
#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
PTN - Parse Torrent Name
Patterns optimizados para Subtitulamos.tv.

Basado en PTN 1.1.1.
Compatible con Python 3.12 y Kodi 21.
"""

patterns = [

    # --------------------------------------------------
    # TEMPORADA Y EPISODIO
    # --------------------------------------------------

    ('season',
     r'(s?([0-9]{1,2}))[ex]'),

    ('episode',
     r'([ex]([0-9]{1,3})(?:[^0-9]|$))'),

    # --------------------------------------------------
    # AÑO
    # --------------------------------------------------

    ('year',
     r'([\[\(]?((?:19|20)[0-9]{2})[\]\)]?)'),

    # --------------------------------------------------
    # RESOLUCION
    # --------------------------------------------------

    ('resolution',
     r'([0-9]{3,4}p)'),

    # --------------------------------------------------
    # CALIDAD DE VIDEO
    # Mantener en posición original: índice 4
    # --------------------------------------------------

    ('quality',
     r'((?:PPV\.)?[HP]DTV|'
     r'(?:HD)?CAM|'
     r'B[DR]Rip|'
     r'BRRip|'
     r'BDRip|'
     r'WEB-?DL(?:[ ._-]?DVDRip)?|'
     r'WEBRip|'
     r'WEBrip|'
     r'HDRip|'
     r'DVDRip|'
     r'DVDScr|'
     r'DVDR|'
     r'CamRip|'
     r'W[EB]BRip|'
     r'BluRay|'
     r'Blu-Ray|'
     r'BluRayRip|'
     r'HDTV|'
     r'PDTV|'
     r'HDTS|'
     r'HDTC|'
     r'WEB|'
     r'VHSRip|'
     r'R5|'
     r'R6|'
     r'LaserDisc)'),

    # --------------------------------------------------
    # CODEC
    # Mantener en posición original: índice 5
    # --------------------------------------------------

    ('codec',
     r'(xvid|'
     r'x264|'
     r'x265|'
     r'[hx]\.?26[45]|'
     r'AVC|'
     r'HEVC|'
     r'AV1|'
     r'DivX|'
     r'MPEG[ ._-]?2|'
     r'MPEG[ ._-]?4)'),

    # --------------------------------------------------
    # AUDIO
    # --------------------------------------------------

    ('audio',
     r'(MP3|'
     r'DD5\.?1|'
     r'DD2\.?0|'
     r'DD\+5\.?1|'
     r'DD\+7\.?1|'
     r'DDPlus|'
     r'Dolby[ ._-]?Digital|'
     r'Dolby[ ._-]?Atmos|'
     r'TrueHD|'
     r'DTS(?:[ ._-]?HD(?:[ ._-]?MA)?)?|'
     r'Dual[\- ]Audio|'
     r'LiNE|'
     r'AAC(?:\.?2\.0)?|'
     r'AC3(?:\.5\.1)?|'
     r'EAC3|'
     r'FLAC|'
     r'Opus|'
     r'Atmos|'
     r'10bit|'
     r'8bit)'),

    # --------------------------------------------------
    # GRUPO DE PUBLICACION
    # Mantener la estructura de dos grupos
    # --------------------------------------------------

    ('group',
     r'(- ?([^-]+(?:-={[^-]+-?$)?))$'),

    # --------------------------------------------------
    # REGION
    # --------------------------------------------------

    ('region',
     r'R[0-9]'),

    # --------------------------------------------------
    # VERSIONES Y ETIQUETAS
    # --------------------------------------------------

    ('extended',
     r'(EXTENDED(?:(?:[ ._-]?CUT))?)'),

    ('hardcoded',
     r'HC'),

    ('proper',
     r'PROPER'),

    ('repack',
     r'REPACK'),

    # --------------------------------------------------
    # CONTENEDORES
    # --------------------------------------------------

    ('container',
     r'(MKV|AVI|MP4|M4V|MOV|WMV|TS|M2TS|WEBM|MPG|MPEG)'),

    # --------------------------------------------------
    # FORMATO DE IMAGEN
    # --------------------------------------------------

    ('widescreen',
     r'WS'),

    # --------------------------------------------------
    # SITIOS WEB
    # --------------------------------------------------

    ('website',
     r'^(\[ ?([^\]]+?) ?\])'),

    # --------------------------------------------------
    # IDIOMAS
    # --------------------------------------------------

    ('language',
     r'(rus\.eng|'
     r'eng\.spa|'
     r'esp\.eng|'
     r'multi(?:[ ._-]?audio)?|'
     r'multisub|'
     r'dual[ ._-]?audio)'),

    # --------------------------------------------------
    # FORMATO 3D
    # --------------------------------------------------

    ('sbs',
     r'((?:Half-)?SBS|'
     r'TAB|'
     r'OU|'
     r'3D)'),

]


# --------------------------------------------------
# TIPOS DE DATOS
# --------------------------------------------------

types = {

    'season': 'integer',

    'episode': 'integer',

    'year': 'integer',

    'extended': 'boolean',

    'hardcoded': 'boolean',

    'proper': 'boolean',

    'repack': 'boolean',

    'widescreen': 'boolean'

}
