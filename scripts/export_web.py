"""Render Miga's web assets with the same CatArt painter as the desktop window."""

import argparse
import base64
from copy import deepcopy
from dataclasses import replace
import os
from pathlib import Path
from shutil import copyfile
import sys
import xml.etree.ElementTree as ET

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QPointF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anatomy import BodyGeometry
from animations import Pose
from character import CatArt
from personality import CONTENT, DROWSY, FOCUSED

SCALE = 2
# All tiles use desktop scene coordinates, including the ears at maximum pitch.
FACE_BOX = (51, 24, 104, 92)
GAZE_X, GAZE_Y = 9, 5


def paint(box, draw):
    x, y, w, h = box
    image = QImage(w * SCALE, h * SCALE, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        painter.scale(SCALE, SCALE)
        painter.translate(-x, -y)
        draw(painter)
    return image


def bitmap(parent, box, image):
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, 'PNG'):
        raise RuntimeError('Could not encode native layer')
    x, y, w, h = box
    return ET.SubElement(parent, 'image', x=str(x), y=str(y), width=str(w), height=str(h),
                         href='data:image/png;base64,' + base64.b64encode(data.data()).decode())


def group(parent, name):
    return ET.SubElement(parent, 'g', {'data-part': name})


def arm_path(art, pose, side):
    # _arm records the same closed outline used for native painting and hit testing.
    art.hits.clear()
    paint((0, 0, 1, 1), lambda p: art._arm(p, pose, side, BodyGeometry(pose)))
    path = art.hits[-1][1]
    return 'M' + ' C'.join([
        f'{path.elementAt(0).x:.2f},{path.elementAt(0).y:.2f}',
        *[' '.join(f'{path.elementAt(i+j).x:.2f},{path.elementAt(i+j).y:.2f}' for j in range(3))
          for i in range(1, path.elementCount() - 2, 3)]
    ]) + ' Z'


def head_atlas(art, target, neutral):
    x, y, w, h = FACE_BOX
    # Rows 0..4 are gaze elevations. Each expression has five rows.
    # The last row samples native pet and sleep transitions.
    modes = ('awake', 'blink', 'closed', 'typing')
    rows = len(modes) * GAZE_Y + 2
    sheet = QImage(w * SCALE * GAZE_X, h * SCALE * rows, QImage.Format.Format_ARGB32_Premultiplied)
    sheet.fill(Qt.GlobalColor.transparent)
    with QPainter(sheet) as sheet_painter:
        def tile(col, row, pose):
            face = paint(FACE_BOX, lambda p: art._head(p, pose, BodyGeometry(pose)))
            sheet_painter.drawImage(col * w * SCALE, row * h * SCALE, face)
        for mode_index, mode in enumerate(modes):
            for row in range(GAZE_Y):
                for col in range(GAZE_X):
                    gx, gy = 2 * col / (GAZE_X - 1) - 1, 2 * row / (GAZE_Y - 1) - 1
                    pose = replace(neutral, gaze_x=gx, gaze_y=gy, head_x=gx, head_y=gy,
                                   expression=FOCUSED if mode == 'typing' else neutral.expression,
                                   blink={'blink': .52, 'closed': 1}.get(mode, 0))
                    tile(col, mode_index * GAZE_Y + row, pose)
        for col in range(GAZE_X):
            t = col / (GAZE_X - 1)
            tile(col, rows - 2, replace(neutral, pet=t, blink=t, head_tilt=-7*t,
                                        expression=neutral.expression.blend(CONTENT, t)))
            tile(col, rows - 1, replace(neutral, sleep=t, relax=t, blink=t,
                                        expression=neutral.expression.blend(DROWSY, t)))
    if not sheet.save(str(target / 'miga-head.webp'), 'WEBP', 100):
        raise RuntimeError('Could not save the head atlas')


def build_scene(art):
    pose = Pose()
    source = ET.parse(ROOT / 'assets/cat/miga.svg')
    pieces = {node.get('id'): node for node in source.iter() if node.get('id')}
    scene = ET.Element('svg', xmlns='http://www.w3.org/2000/svg', viewBox='19 29 175 169',
                       fill='none', attrib={'aria-hidden': 'true', 'focusable': 'false'})

    def layer(parent, name):
        element = deepcopy(pieces[name])
        for child in element.iter():
            child.tag = child.tag.rsplit('}', 1)[-1]
            if 'id' in child.attrib:
                child.set('data-part', child.attrib.pop('id'))
        parent.append(element)
        return element

    layer(scene, 'tail')
    layer(scene, 'mouse')
    layer(scene, 'hind-feet')
    box = (55, 77, 98, 83)
    bitmap(group(scene, 'torso'), box, paint(box, lambda p: art._body(p, BodyGeometry(pose))))
    keyboard = art.model
    board = group(scene, 'keyboard')
    box = (50, 149, 138, 51)
    bitmap(board, box, paint(box, lambda p: p.drawPixmap(art.keyboard_origin, art.keyboard)))
    for key in keyboard.by_id.values():
        code = key.identifier if len(key.identifier) != 1 else 'Key' + key.identifier
        x, y = key.contact
        ET.SubElement(board, 'polygon', {
            'points': ' '.join(f'{u:.2f},{v:.2f}' for u, v in key.polygon),
            'data-key': code.replace('Ctrl', 'Control').replace('Menu', 'ContextMenu'),
            'data-x': f'{x:.2f}', 'data-y': f'{y:.2f}', 'data-paw': str(key.preferred_paw),
            'fill': 'none', 'fill-opacity': '.65'})

    for index, (x, y) in enumerate(keyboard.rest):
        arm = group(scene, f'arm-{index}')
        ET.SubElement(arm, 'path', d=arm_path(art, pose, 2*index-1), fill=art.foreleg.name())
        layer(arm, 'paw').set('transform', f'translate({x} {y-3.5})')

    head = group(scene, 'head')
    bitmap(head, FACE_BOX, paint(FACE_BOX, lambda p: art._head(p, pose, BodyGeometry(pose))))
    x, y, w, h = FACE_BOX
    viewport = ET.SubElement(head, 'svg', x=str(x), y=str(y), width=str(w), height=str(h),
                             overflow='hidden', visibility='hidden',
                             viewBox=f'{GAZE_X//2*w} {GAZE_Y//2*h} {w} {h}',
                             attrib={'data-part': 'face-tiles', 'data-columns': str(GAZE_X),
                                     'data-gaze-rows': str(GAZE_Y)})
    ET.SubElement(viewport, 'image', width=str(w*GAZE_X), height=str(h*(GAZE_Y*4+2)))
    # The native sleep marks use the same font, outline and placement as the desktop renderer.
    sleep_box = (134, 24, 54, 48)
    sleep = group(scene, 'sleep-marks')
    sleep.set('opacity', '0')
    art.head_position = QPointF(107, 82)
    bitmap(sleep, sleep_box, paint(sleep_box, lambda p: art._zzz(p, replace(pose, time=1, zzz=1))))
    ET.indent(scene)
    return ET.tostring(scene, encoding='unicode') + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--reference-dir', type=Path, help='Write desktop-rendered browser test references')
    args = parser.parse_args()
    target = args.destination
    target.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    art = CatArt()
    art.cache(200, SCALE)
    (target / 'miga.svg').write_text(build_scene(art), encoding='utf-8')
    head_atlas(art, target, Pose())
    for filename in ('miga.ts', 'miga-arm.ts'):
        copyfile(ROOT / 'web' / filename, target / filename)

    if args.reference_dir:
        args.reference_dir.mkdir(parents=True, exist_ok=True)
        for name, pose in [('rest', Pose()), ('look', Pose(head_x=1, gaze_x=1, head_y=-1, gaze_y=-1))]:
            frame = paint((19, 29, 175, 169), lambda p: art.draw(p, pose))
            background = QImage(frame.size(), QImage.Format.Format_RGB32)
            background.fill(Qt.GlobalColor.white)
            with QPainter(background) as p:
                p.drawImage(0, 0, frame)
            if not background.save(str(args.reference_dir / f'miga-native-{name}.png')):
                raise RuntimeError('Could not write desktop reference frame')
