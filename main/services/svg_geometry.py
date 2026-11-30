"""Measure layout elements after text has been converted to paths."""
import math
import re
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.misc.transform import Identity, Transform


def transform(value):
    result = Identity
    for name, raw in re.findall(r'(\w+)\(([^)]*)\)', value or ''):
        args = [float(x) for x in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?', raw)]
        if name == 'translate':
            result = result.translate(args[0], args[1] if len(args)>1 else 0)
        elif name == 'scale':
            result = result.scale(args[0], args[1] if len(args)>1 else args[0])
        elif name == 'matrix':
            result = result.transform(Transform(*args))
        elif name == 'rotate':
            if len(args)>1: result = result.translate(args[1], args[2])
            result = result.rotate(math.radians(args[0]))
            if len(args)>1: result = result.translate(-args[1], -args[2])
    return result


def bounds(element):
    pen = BoundsPen(None)
    def visit(node, matrix):
        name = node.tag.rsplit('}',1)[-1]
        if name in {'defs','clipPath','mask','filter','title','desc'}:
            return
        matrix = matrix.transform(transform(node.get('transform')))
        target = TransformPen(pen, matrix)
        get = lambda key, default=0: float(node.get(key,default))
        if name == 'path' and node.get('d'):
            parse_path(node.get('d'), target)
        elif name in {'rect','image'}:
            x,y,w,h = get('x'),get('y'),get('width'),get('height')
            for point in [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]:
                target.moveTo(point);target.endPath()
        elif name in {'circle','ellipse'}:
            x,y = get('cx'),get('cy')
            rx,ry = (get('r'),get('r')) if name=='circle' else (get('rx'),get('ry'))
            for point in [(x-rx,y-ry),(x+rx,y+ry)]:
                target.moveTo(point);target.endPath()
        elif name == 'line':
            target.moveTo((get('x1'),get('y1')));target.lineTo((get('x2'),get('y2')));target.endPath()
        elif name in {'polygon','polyline'}:
            numbers = [float(v) for v in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)',node.get('points',''))]
            for point in zip(numbers[::2], numbers[1::2]):
                target.moveTo(point);target.endPath()
        for child in node:
            visit(child, matrix)
    # Offsets belong to the layout, not the base geometry.
    for child in element:
        visit(child, Identity)
    return pen.bounds


def layout_boxes(root, labels=None):
    result = []
    for node in root.iter():
        key = node.get('data-layout-element')
        if not key:
            continue
        box = bounds(node)
        if box is None:
            continue
        x,y,right,bottom = box
        if right-x<.01 and bottom-y<.01:
            continue
        result.append({'id':key, 'label':(labels or {}).get(key,key), 'x':x, 'y':y,
                       'width':max(1,right-x), 'height':max(1,bottom-y)})
    return result
