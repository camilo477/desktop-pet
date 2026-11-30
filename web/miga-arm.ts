// Sweep the same tapered cubic used by CatArt._arm, from the shoulder to the wrist.
type Point = [number, number];

export function foreleg(
  side: number,
  x: number,
  y: number,
  reach: number,
  lean: number,
  breath: number,
) {
  const sx = (side < 0 ? 87 : 119) - 4 * reach - lean;
  const sy = 115 + 4 * reach + breath;
  const dx = x - sx,
    dy = y - sy;
  const distance = Math.max(1, Math.hypot(dx, dy));
  const bend = Math.max(4, 12 - distance * 0.09);
  const cx = (sx + x) / 2 + side * bend;
  const cy = (sy + y) / 2 + Math.min(9, Math.abs(dx) * 0.12);
  const mix = (a: number, b: number, t: number) => a + (b - a) * t;
  const t = Math.min(1, Math.max(0, (distance - 32) / 25));
  const bow = mix(7.5, 4.5, t * t * (3 - 2 * t));
  const ax = mix(
    mix(sx, cx, 2 / 3),
    sx + dx * 0.32 + (dy / distance) * bow,
    reach,
  );
  const ay = mix(
    mix(sy, cy, 2 / 3),
    sy + dy * 0.32 - (dx / distance) * bow,
    reach,
  );
  const bx = mix(
    mix(x, cx, 2 / 3),
    sx + dx * 0.7 + (dy / distance) * bow * 0.55,
    reach,
  );
  const by = mix(
    mix(y, cy, 2 / 3),
    sy + dy * 0.7 - (dx / distance) * bow * 0.55,
    reach,
  );

  const left: Point[] = [],
    right: Point[] = [];
  let tx = 0,
    ty = 0;
  for (let i = 0; i < 15; i++) {
    const t = i / 14,
      u = 1 - t;
    const px = u ** 3 * sx + 3 * u * t * (u * ax + t * bx) + t ** 3 * x;
    const py = u ** 3 * sy + 3 * u * t * (u * ay + t * by) + t ** 3 * y;
    tx = u * u * (ax - sx) + 2 * u * t * (bx - ax) + t * t * (x - bx);
    ty = u * u * (ay - sy) + 2 * u * t * (by - ay) + t * t * (y - by);
    const length = Math.max(0.001, Math.hypot(tx, ty));
    tx /= length;
    ty /= length;
    const radius =
      3 + 4.5 * u ** 0.8 + Math.sin(Math.PI * t) ** 2 * 0.6 + reach * u * u;
    left.push([px - ty * radius, py + tx * radius]);
    right.push([px + ty * radius, py - tx * radius]);
  }
  const cap: Point[] = [Math.PI / 4, Math.PI / 2, (3 * Math.PI) / 4].map(
    (a) => [
      x + (tx * Math.sin(a) - ty * Math.cos(a)) * 3,
      y + (ty * Math.sin(a) + tx * Math.cos(a)) * 3,
    ],
  );
  const points: Point[] = [
    ...left,
    ...cap,
    ...right.reverse(),
    [sx - (dx / distance) * 5, sy - (dy / distance) * 5],
  ];
  const midpoint = (a: Point, b: Point) =>
    `${((a[0] + b[0]) / 2).toFixed(2)},${((a[1] + b[1]) / 2).toFixed(2)}`;
  let path = 'M' + midpoint(points[points.length - 1], points[0]);
  points.forEach((p, i) => {
    path += ` Q${p[0].toFixed(2)},${p[1].toFixed(2)} ${midpoint(p, points[(i + 1) % points.length])}`;
  });
  return path + ' Z';
}
