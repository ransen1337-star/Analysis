"""Portable glyph outlines for standalone SVG cards and both PNG renderers."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from threading import RLock
import xml.etree.ElementTree as ET
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

FONT_PATH = Path(__file__).resolve().parents[1] / 'assets/fonts/NotoSansSC.ttf'
LOCK = RLock()
NS = '{http://www.w3.org/2000/svg}'

@lru_cache(maxsize=12)
def load_font(path: str, index: int = 0):
    font = TTFont(path, fontNumber=index, lazy=False)
    return font

@lru_cache(maxsize=32)
def glyph_set(path: str, index: int, weight: int):
    font = load_font(path,index)
    location = {'wght':weight} if 'fvar' in font and any(axis.axisTag == 'wght' for axis in font['fvar'].axes) else None
    return font.getGlyphSet(location=location)

@lru_cache(maxsize=16384)
def glyph_outline(path: str, index: int, character: str, weight: int):
    font = load_font(path,index)
    name = font.getBestCmap().get(ord(character))
    if name is None:
        return None
    glyphs = glyph_set(path,index,weight)
    glyph = glyphs[name]
    pen = SVGPathPen(glyphs)
    glyph.draw(pen)
    return pen.getCommands(), glyph.width, font['head'].unitsPerEm


def font_candidates(family: str):
    from main.core.fonts import system_font_faces
    faces = system_font_faces()
    result = []
    for name in family.split(','):
        normalized = name.strip().strip("\"'")
        if normalized in {'Noto Sans SC','Noto Sans SC Variable'}:
            result.append((str(FONT_PATH),0))
            continue
        face = faces.get(normalized)
        if face:
            result.append(face)
    result.append((str(FONT_PATH),0))
    return result


def outline_card_text(svg: str) -> str:
    root = ET.fromstring(svg)
    # Outline text once at the output boundary; image SVGs cannot inherit WebUI fonts.
    with LOCK:
        for parent in list(root.iter()):
            for element in list(parent):
                if element.tag != NS+'text' or not element.text:
                    continue
                attributes = element.attrib
                family = attributes.get('font-family','')
                candidates = font_candidates(family)
                size = float(attributes.get('font-size','16'))
                weight = int(attributes.get('font-weight','400'))
                x,y = float(attributes.get('x','0')),float(attributes.get('y','0'))
                items = []
                width = 0
                for character in element.text:
                    outline = next((item for path,index in candidates if (item := glyph_outline(path,index,character,weight)) is not None),None)
                    if outline is None:
                        outline = glyph_outline(str(FONT_PATH),0,'\ufffd',weight)
                    if outline is None:
                        width += size
                        continue
                    commands,advance,units = outline
                    items.append((commands,width,size/units))
                    width += advance*size/units
                anchor = attributes.get('text-anchor','start')
                if anchor == 'middle':x -= width/2
                elif anchor == 'end':x -= width
                group = ET.Element(NS+'g',{key:value for key,value in attributes.items() if key not in {'x','y','text-anchor'}})
                group.set('aria-label',element.text)
                ET.SubElement(group,NS+'title').text = element.text
                for commands,offset,scale in items:
                    if commands:
                        ET.SubElement(group,NS+'path',{'d':commands,'transform':f'translate({x+offset:.4f} {y:g}) scale({scale:.6f} {-scale:.6f})'})
                parent[list(parent).index(element)] = group
    return ET.tostring(root,encoding='unicode')
