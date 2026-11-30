"""Export a self-contained SVG and its browser controller to a site's source tree."""

import argparse
from copy import deepcopy
from pathlib import Path
from shutil import copyfile
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from keyboard_layout import Keyboard

SVG = 'http://www.w3.org/2000/svg'


def points(vertices):
    return ' '.join(f'{x:.2f},{y:.2f}' for x, y in vertices)


def build_scene():
    source = ET.parse(ROOT / 'assets/cat/miga.svg')
    pieces = {node.get('id'): node for node in source.iter() if node.get('id')}
    scene = ET.Element('svg', xmlns=SVG, viewBox='19 29 175 169',
                       fill='none', attrib={'aria-hidden': 'true', 'focusable': 'false'})

    def layer(parent, *names):
        for name in names:
            element = deepcopy(pieces[name])
            for child in element.iter():
                child.tag = child.tag.removeprefix(f'{{{SVG}}}')
                if 'id' in child.attrib:
                    child.set('data-part', child.attrib.pop('id'))
            parent.append(element)
        return element

    def group(parent, name):
        return ET.SubElement(parent, 'g', {'data-part': name})

    layer(scene, 'tail')
    curled = layer(scene, 'tail-curled')
    curled.set('fill', pieces['tail'].get('fill'))
    curled.set('opacity', '0')
    layer(scene, 'mouse', 'hind-feet')
    torso = group(scene, 'torso')
    layer(torso, 'body', 'hip-left', 'hip-right', 'chest-volume', 'neck-shade')
    keyboard = Keyboard()
    board = group(scene, 'keyboard')
    ET.SubElement(board, 'polygon', points=points(keyboard.board), fill='#647078',
                  transform='translate(0 1.64)')
    ET.SubElement(board, 'polygon', points=points(keyboard.board), fill='#929ea2')
    for key in keyboard.by_id.values():
        code = key.identifier
        if len(code) == 1:
            code = f'Key{code}'
        code = code.replace('Ctrl', 'Control').replace('Menu', 'ContextMenu')
        x, y = key.contact
        ET.SubElement(board, 'polygon', points=points(key.polygon), attrib={
            'data-key': code, 'data-paw': str(key.preferred_paw),
            'data-x': f'{x:.2f}', 'data-y': f'{y:.2f}', 'fill': '#ccd2ce'})

    legends = group(board, 'legends')
    legends.attrib.update({'fill': '#39454b', 'font-family': 'sans-serif', 'font-size': '2.5',
                          'text-anchor': 'middle', 'dominant-baseline': 'central'})
    for key in keyboard.by_id.values():
        label = keyboard.label(key.identifier)
        if label:
            x, y, ux, uy, vx, vy = key.label_basis
            transform = f'matrix({ux:.3f} {uy:.3f} {vx:.3f} {vy:.3f} {x:.2f} {y:.2f})'
            glyph = ET.SubElement(legends, 'text', transform=transform)
            glyph.text = label
            if len(label) > 2:
                glyph.set('textLength', f'{key.width * 4:.1f}')
                glyph.set('lengthAdjust', 'spacingAndGlyphs')

    for index, (x, y) in enumerate(keyboard.rest):
        arm = group(scene, f'arm-{index}')
        shoulder = 91 if index == 0 else 115
        ET.SubElement(arm, 'path', d=f'M{shoulder} 117 Q{shoulder - 3} 139 {x} {y - 3}',
                      stroke='#282b2d', attrib={'stroke-width': '9', 'stroke-linecap': 'round'})
        paw = layer(arm, 'paw')
        paw.set('transform', f'translate({x} {y - 3})')

    head = group(scene, 'head')
    layer(head, 'ear-left', 'ear-right', 'ear-inner-left', 'ear-inner-right', 'head-shape')
    shade = layer(head, 'face-volume')
    shade.set('style', f"clip-path:path('{pieces['head-shape'].get('d')}')")
    ET.SubElement(head, 'path', d='M99.8 87h2.4l-1.2 1.3Z', fill='#111314')
    eyes = group(head, 'open-eyes')
    layer(eyes, 'eyes', 'pupils')
    layer(head, 'closed-eyes').set('opacity', '0')
    layer(head, 'whiskers')
    ET.indent(scene)
    return ET.tostring(scene, encoding='unicode') + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    target = parser.parse_args().destination
    target.mkdir(parents=True, exist_ok=True)
    (target / 'miga.svg').write_text(build_scene(), encoding='utf-8')
    copyfile(ROOT / 'web/miga.ts', target / 'miga.ts')
