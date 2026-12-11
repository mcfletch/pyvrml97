"""X3D's interpolation arithmetic -- NumPy only

The interpolator nodes of :mod:`vrml.x3d.runtime` call these with their keys
and values (ISO/IEC 19775-1, 19.2):

- :func:`segment` finds the keys a fraction lies between;
- :func:`linear` interpolates straight between them, one value or a run of
  values per key;
- :func:`orientation` turns between rotations along the shorter arc,
  :func:`colour` runs between colours in HSV, the hue the shorter way round
  its circle, and :func:`directions` moves each of a run of directions along
  the great circle between them;
- :func:`spline` follows X3D's Hermite spline through the values, with
  tangents from :func:`tangents`;
- :func:`ease` reshapes a fraction as `EaseInEaseOut` does;
- :func:`squad` interpolates rotations by spherical cubic interpolation.

Rotations are X3D's (axis x, y, z, angle in radians); quaternions are
(x, y, z, w).

A scene calls :func:`linear` and :func:`orientation` once a frame for each
interpolator that is running, with a value of two to four numbers, so for one
such value they work on Python floats: an array operation on three numbers
costs more than the three it does.
"""

from __future__ import annotations

import colorsys
import math
from collections.abc import Sequence
from typing import Any, NamedTuple, Optional

import numpy as np
from numpy.typing import ArrayLike

__all__ = ['SplineCurve', 'SquadCurve', 'colour', 'compose', 'directions', 'ease', 'inverse',
           'linear', 'orientation', 'quaternion_of', 'rotation_of', 'segment', 'slerp', 'spline',
           'spline_at', 'spline_curve', 'squad', 'squad_at', 'squad_curve', 'tangents']


def segment(keys: ArrayLike, fraction: float) -> "tuple[int, float]":
    """(i, s): the fraction lies `s` of the way from key i to key i+1

    Before the first key is (0, 0); after the last is the last segment's
    end. One key is (0, 0).
    """
    found = np.asarray(keys, dtype=np.float64).ravel()
    if len(found) < 2:
        return 0, 0.0
    fraction = float(fraction)
    if fraction <= found[0]:
        return 0, 0.0
    if fraction >= found[-1]:
        return len(found) - 2, 1.0
    index = int(found.searchsorted(fraction, side='right')) - 1
    index = min(max(index, 0), len(found) - 2)
    low, high = found[index:index + 2].tolist()
    span = high - low
    return index, (fraction - low) / span if span > 0 else 0.0


def _per_key(values: ArrayLike, count: int, per_key: int) -> np.ndarray:
    found = np.asarray(values, dtype=np.float64)
    width = found.shape[-1] if found.ndim > 1 else 1
    return found.reshape(count, per_key, width)


def linear(keys: ArrayLike, values: ArrayLike, fraction: float, per_key: int = 1) -> np.ndarray:
    """The value (or run of `per_key` values) a fraction names, straight between keys"""
    given = np.asarray(values, dtype=np.float64)
    count = np.asarray(keys).size
    if per_key == 1 and given.ndim == 2 and len(given) == count > 1:
        index, s = segment(keys, fraction)
        a, b = given[index:index + 2].tolist()
        rest = 1.0 - s
        return np.array([x * rest + y * s for x, y in zip(a, b)])
    runs = _per_key(given, count, per_key)
    index, s = segment(keys, fraction)
    if count < 2:
        found = runs[0]
    else:
        found = runs[index] * (1.0 - s) + runs[index + 1] * s
    shape: Any = given.shape[1:] if per_key == 1 else (per_key,) + given.shape[1:]
    return np.asarray(found).reshape(shape)


def orientation(keys: ArrayLike, rotations: ArrayLike, fraction: float) -> np.ndarray:
    """The rotation `OrientationInterpolator` sends: the shorter arc between keys"""
    found = np.asarray(rotations, dtype=np.float64).reshape(-1, 4)
    index, s = segment(keys, fraction)
    if len(found) < 2:
        return found[0].copy()
    a, b = found[index:index + 2].tolist()
    return np.array(_rotation(*_between(_quaternion(*a), _quaternion(*b), s)))


def colour(keys: ArrayLike, colours: ArrayLike, fraction: float) -> np.ndarray:
    """The colour `ColorInterpolator` sends: straight between keys in HSV (19.4.2),
    the hue the shorter way round its circle"""
    found = np.asarray(colours, dtype=np.float64).reshape(-1, 3)
    index, s = segment(keys, fraction)
    if len(found) < 2 or s == 0.0:
        return found[min(index, len(found) - 1)].copy()
    h0, s0, v0 = colorsys.rgb_to_hsv(*found[index])
    h1, s1, v1 = colorsys.rgb_to_hsv(*found[index + 1])
    # A grey has no hue of its own: it takes the other end's.
    if s0 == 0.0:
        h0 = h1
    if s1 == 0.0:
        h1 = h0
    turn = (h1 - h0 + 0.5) % 1.0 - 0.5
    return np.array(colorsys.hsv_to_rgb((h0 + turn * s) % 1.0, s0 + (s1 - s0) * s,
                                        v0 + (v1 - v0) * s))


def directions(keys: ArrayLike, values: ArrayLike, fraction: float, per_key: int = 1) -> np.ndarray:
    """The directions `NormalInterpolator` sends: each along the great circle
    between its keys' directions (19.4.8), `per_key` of them per key"""
    count = len(np.asarray(keys).ravel())
    runs = np.asarray(values, dtype=np.float64).reshape(count, per_key, 3)
    index, s = segment(keys, fraction)
    if count < 2:
        return runs[0].copy()
    a, b = runs[index], runs[index + 1]
    a = a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
    b = b / np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-12)
    cosine = np.clip(np.einsum('ij,ij->i', a, b), -1.0, 1.0)[:, None]
    angle = np.arccos(cosine)
    sine = np.sin(angle)
    near = sine < 1e-9
    safe = np.where(near, 1.0, sine)
    found = np.where(near, a + (b - a) * s,
                     (np.sin((1 - s) * angle) * a + np.sin(s * angle) * b) / safe)
    result: np.ndarray = found / np.maximum(np.linalg.norm(found, axis=1, keepdims=True), 1e-12)
    return result


def tangents(values: ArrayLike, closed: bool = False,
             velocities: Optional[ArrayLike] = None, normalize: bool = False) -> np.ndarray:
    """The tangent at each value of X3D's spline, before the keys' spacing scales it

    Given velocities, one per key or (on an open curve) one for each end, are
    used; the others are half the difference of the neighbouring values, with
    the neighbours of the ends found round the join on a closed curve and the
    ends' tangents zero on an open one. `normalize` scales each given
    velocity to the length of the whole curve through the values (19.2.3).
    """
    found = np.asarray(values, dtype=np.float64)
    points = found.reshape(len(found), -1)
    count = len(points)
    result = np.zeros_like(points)
    for index in range(count):
        if index == 0 or index == count - 1:
            if closed and count > 2:
                before, after = points[-2], points[1]
                result[index] = (after - before) / 2.0
        else:
            result[index] = (points[index + 1] - points[index - 1]) / 2.0
    given = np.asarray(velocities if velocities is not None else (), dtype=np.float64)
    rows: "list[int]" = []
    if given.size:
        given = given.reshape(-1, points.shape[1])
        if len(given) == count:
            rows = list(range(count))
        elif len(given) == 2 and not closed:
            rows = [0, count - 1]
        if normalize and rows:
            total = float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())
            lengths = np.linalg.norm(given, axis=1, keepdims=True)
            lengths[lengths == 0] = 1.0
            given = given / lengths * total
        for row, velocity in zip(rows, given):
            result[row] = velocity
    return result.reshape(found.shape)


class SplineCurve(NamedTuple):
    """X3D's Hermite spline worked out for its keys: what each fraction reads"""

    keys: np.ndarray
    points: np.ndarray
    #: Each key's tangent scaled for the segment leaving it, and for the one
    #: arriving at it.
    leaving: np.ndarray
    arriving: np.ndarray
    #: The shape of one value.
    shape: "tuple[int, ...]"


def spline_curve(keys: ArrayLike, values: ArrayLike, closed: bool = False,
                 velocities: Optional[ArrayLike] = None,
                 normalize: bool = False) -> SplineCurve:
    """The spline through `values` at `keys`, for :func:`spline_at`

    `closed` joins the last value to the first where they are the same. Each
    key's tangent is scaled for the spacing of its neighbouring keys.
    """
    key = np.asarray(keys, dtype=np.float64).ravel()
    found = np.asarray(values, dtype=np.float64)
    points = found.reshape(len(found), -1) if len(found) else found.reshape(0, 1)
    count = len(key)
    if count < 2:
        return SplineCurve(key, points, points, points, found.shape[1:])
    closed = bool(closed) and np.allclose(points[0], points[-1])
    tangent = tangents(points, closed, velocities, normalize).reshape(points.shape)
    before = np.empty(count)
    after = np.empty(count)
    before[1:] = np.diff(key)
    after[:-1] = np.diff(key)
    before[0] = after[-1] = 0.0
    if closed:
        before[0] = before[-1] = key[-1] - key[-2]
        after[0] = after[-1] = key[1] - key[0]
    total = before + after
    scaled = total > 0
    if not closed:
        scaled[0] = scaled[-1] = False
    out_scale = np.ones(count)
    in_scale = np.ones(count)
    out_scale[scaled] = 2.0 * after[scaled] / total[scaled]
    in_scale[scaled] = 2.0 * before[scaled] / total[scaled]
    return SplineCurve(key, points, tangent * out_scale[:, None], tangent * in_scale[:, None],
                       found.shape[1:])


def spline_at(curve: SplineCurve, fraction: float) -> np.ndarray:
    """The spline's value at a fraction"""
    if len(curve.keys) < 2:
        return curve.points[0].reshape(curve.shape) if len(curve.points) else curve.points
    index, s = segment(curve.keys, fraction)
    h00 = 2 * s ** 3 - 3 * s ** 2 + 1
    h10 = s ** 3 - 2 * s ** 2 + s
    h01 = -2 * s ** 3 + 3 * s ** 2
    h11 = s ** 3 - s ** 2
    value = (h00 * curve.points[index] + h10 * curve.leaving[index]
             + h01 * curve.points[index + 1] + h11 * curve.arriving[index + 1])
    return np.asarray(value).reshape(curve.shape)


def spline(keys: ArrayLike, values: ArrayLike, fraction: float, closed: bool = False,
           velocities: Optional[ArrayLike] = None, normalize: bool = False) -> np.ndarray:
    """The value of X3D's Hermite spline through `values` at a fraction"""
    return spline_at(spline_curve(keys, values, closed, velocities, normalize), fraction)


def ease(keys: ArrayLike, pairs: ArrayLike, fraction: float) -> float:
    """`EaseInEaseOut`'s modified fraction

    Between keys i and i+1 the motion eases out of key i over pair i's
    second value and into key i+1 over pair i+1's first; the two are scaled
    down together where they add up to more than 1.
    """
    key = np.asarray(keys, dtype=np.float64).ravel()
    ease_pairs = np.asarray(pairs, dtype=np.float64).reshape(-1, 2)
    if len(key) < 2 or len(ease_pairs) < len(key):
        return float(fraction)
    index, u = segment(key, fraction)
    out_of, into = float(ease_pairs[index][1]), float(ease_pairs[index + 1][0])
    if out_of + into > 1.0:
        out_of, into = out_of / (out_of + into), into / (out_of + into)
    k = 1.0 / (2.0 - out_of - into)
    if u < out_of:
        modified = (k / out_of) * u * u
    elif u <= 1.0 - into:
        modified = k * (2.0 * u - out_of)
    else:
        modified = 1.0 - (k * (1.0 - u) ** 2) / into
    return float(key[index] + (key[index + 1] - key[index]) * modified)


def quaternion_of(rotation: ArrayLike) -> np.ndarray:
    """A rotation (axis, angle) as a unit quaternion (x, y, z, w)"""
    found = np.asarray(rotation, dtype=np.float64).ravel()
    return np.array(_quaternion(*found[:4].tolist()))


def _quaternion(x: float, y: float, z: float, angle: float) -> "tuple[float, float, float, float]":
    length = math.sqrt(x * x + y * y + z * z)
    if length > 0:
        x, y, z = x / length, y / length, z / length
    else:
        x, y, z = 0.0, 0.0, 1.0
    half = angle / 2.0
    sine = math.sin(half)
    return x * sine, y * sine, z * sine, math.cos(half)


def rotation_of(quaternion: ArrayLike) -> np.ndarray:
    """A unit quaternion (x, y, z, w) as a rotation (axis, angle), the angle in [0, pi]"""
    return np.array(_rotation(*np.asarray(quaternion, dtype=np.float64).tolist()))


def _rotation(x: float, y: float, z: float, w: float) -> "tuple[float, float, float, float]":
    size = math.sqrt(x * x + y * y + z * z + w * w)
    x, y, z, w = x / size, y / size, z / size, w / size
    if w < 0:
        x, y, z, w = -x, -y, -z, -w
    angle = 2.0 * math.acos(min(1.0, max(-1.0, w)))
    length = math.sqrt(x * x + y * y + z * z)
    if length < 1e-12:
        return 0.0, 0.0, 1.0, 0.0
    return x / length, y / length, z / length, angle


def compose(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The quaternion turning by `b` and then by `a`"""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz])


def inverse(q: np.ndarray) -> np.ndarray:
    """The quaternion turning back what unit quaternion `q` turns"""
    return np.array([-q[0], -q[1], -q[2], q[3]])


def _log(q: np.ndarray) -> np.ndarray:
    length = np.linalg.norm(q[:3])
    if length < 1e-12:
        return np.zeros(4)
    angle = math.atan2(length, q[3])
    return np.concatenate([q[:3] / length * angle, [0.0]])


def _exp(v: np.ndarray) -> np.ndarray:
    angle = np.linalg.norm(v[:3])
    if angle < 1e-12:
        return np.array([0.0, 0.0, 0.0, 1.0])
    return np.concatenate([v[:3] / angle * math.sin(angle), [math.cos(angle)]])


def slerp(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    """The unit quaternion `t` of the way from `a` to `b` along the shorter arc"""
    return np.array(_between(np.asarray(a, dtype=np.float64).tolist(),
                             np.asarray(b, dtype=np.float64).tolist(), t))


def _between(a: Sequence[float], b: Sequence[float], t: float) -> "tuple[float, float, float, float]":
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    cosine = ax * bx + ay * by + az * bz + aw * bw
    if cosine < 0:
        bx, by, bz, bw, cosine = -bx, -by, -bz, -bw, -cosine
    if cosine > 1.0 - 1e-9:
        x, y, z, w = ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t, aw + (bw - aw) * t
        length = math.sqrt(x * x + y * y + z * z + w * w)
        return x / length, y / length, z / length, w / length
    angle = math.acos(cosine)
    sine = math.sin(angle)
    first, second = math.sin((1 - t) * angle) / sine, math.sin(t * angle) / sine
    return first * ax + second * bx, first * ay + second * by, first * az + second * bz, first * aw + second * bw


class SquadCurve(NamedTuple):
    """Spherical cubic interpolation worked out for its keys"""

    keys: np.ndarray
    #: Each key's rotation as a quaternion, each on the side of the one before.
    quaternions: np.ndarray
    #: Each key's inner control quaternion, from its neighbours.
    inner: np.ndarray


def squad_curve(keys: ArrayLike, rotations: ArrayLike) -> SquadCurve:
    """The squad curve through the key rotations, for :func:`squad_at`"""
    key = np.asarray(keys, dtype=np.float64).ravel()
    quaternions = [quaternion_of(rotation) for rotation in np.asarray(rotations, np.float64)]
    for index in range(1, len(quaternions)):
        if np.dot(quaternions[index - 1], quaternions[index]) < 0:
            quaternions[index] = -quaternions[index]
    inner = []
    for index, q in enumerate(quaternions):
        if index == 0 or index == len(quaternions) - 1:
            inner.append(q)
            continue
        back = inverse(q)
        tangent = (_log(compose(back, quaternions[index + 1]))
                   + _log(compose(back, quaternions[index - 1]))) / -4.0
        inner.append(compose(q, _exp(tangent)))
    return SquadCurve(key, np.array(quaternions), np.array(inner))


def squad_at(curve: SquadCurve, fraction: float) -> np.ndarray:
    """The rotation (axis, angle) on the squad curve at a fraction"""
    if len(curve.keys) < 2:
        return rotation_of(curve.quaternions[0])
    index, h = segment(curve.keys, fraction)
    outer = slerp(curve.quaternions[index], curve.quaternions[index + 1], h)
    middle = slerp(curve.inner[index], curve.inner[index + 1], h)
    return rotation_of(slerp(outer, middle, 2.0 * h * (1.0 - h)))


def squad(keys: ArrayLike, rotations: ArrayLike, fraction: float) -> np.ndarray:
    """The rotation `SquadOrientationInterpolator` sends at a fraction:
    spherical cubic interpolation of the rotations as quaternions, each key
    given an inner control quaternion from its neighbours"""
    return squad_at(squad_curve(keys, rotations), fraction)
