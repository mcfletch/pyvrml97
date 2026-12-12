"""Utility module for creating transformation matrices

Basically this gives you the ability to construct
transformation matrices without needing OpenGL
or similar run-time engines.  The result is that
design-time utilities can process files without
trading dependencies on a particular run-time.

This code is originally from the mcf.vrml processing
engine, and has only been cosmetically altered to
fit the new organizational pattern.

Note: to apply these matrices to a particular coordinate,
you would do the following:

    p = ones( 4 )
    p[:3] = coordinate
    return ar.dot( p, matrix)

That is, you use the homogenous coordinate, and
make it the first item in the dot'ing.
"""
from typing import Any
import warnings
# Every free name in this module but these two -- array, dot, identity, pi --
# comes from the array implementation.
from math import cos, sin
from vrml import arrays as ar
try:
    from vrml.vrml97._transformmatrix_accel import (
        rotMatrix,
        scaleMatrix,
        transMatrix,
        perspectiveMatrix,
        orthoMatrix,
    )
except ImportError:
    from vrml.vrml97._transformmatrix import (
        rotMatrix,
        scaleMatrix,
        transMatrix,
        perspectiveMatrix,
        orthoMatrix,
    )

assert perspectiveMatrix
assert orthoMatrix

# used to determine whether angles are non-null
TWOPI = ar.pi * 2.0
RADTODEG = 360./TWOPI
DEGTORAD = TWOPI/360.
# used to determine the center point of a transform
ORIGINPOINT = ar.array([0,0,0,1],'f')
VERY_SMALL = 1e-300

def transformMatrix(
        translation: Any = (0,0,0),
        center: Any = (0,0,0),
        rotation: Any = (0,1,0,0),
        scale: Any = (1,1,1),
        scaleOrientation: Any = (0,1,0,0),
        parentMatrix: Any = None,
    ) -> Any:
    """Convert VRML transform values to an overall matrix

    Returns 4x4 transformation matrix
    Note that this uses VRML standard for rotations
    (angle last, and in radians).

    This should return matrices which, when applied to
    local-space coordinates, give you parent-space
    coordinates.

    parentMatrix if provided, should be the parent's
    transformation matrix, a 4x4 matrix of such as
    returned by this function.
    """
    T,T1 = transMatrix( translation )
    C,C1 = transMatrix( center )
    R,R1 = rotMatrix( rotation )
    SO,SO1 = rotMatrix( scaleOrientation )
    S,S1 = scaleMatrix( scale )
    return compressMatrices( parentMatrix, T,C,R,SO,S,SO1,C1 )

def itransformMatrix(
        translation: Any = (0,0,0),
        center: Any = (0,0,0),
        rotation: Any = (0,1,0,0),
        scale: Any = (1,1,1),
        scaleOrientation: Any = (0,1,0,0),
        parentMatrix: Any = None,
    ) -> Any:
    """Convert VRML transform values to an inverse transform matrix

    Returns 4x4 transformation matrix
    Note that this uses VRML standard for rotations
    (angle last, and in radians).

    This should return matrices which, when applied to
    parent-space coordinates, give you local-space
    coordinates for the corresponding transform.

    Note: this is a substantially un-tested algorithm
    though it seems to be properly constructed as far
    as I can see.  Whether to use dot(x, parentMatrix)
    or the reverse is not immediately clear to me.

    parentMatrix if provided, should be the child's
    transformation matrix, a 4x4 matrix of such as
    returned by this function.
    """
    T,T1 = transMatrix( translation )
    C,C1 = transMatrix( center )
    R,R1 = rotMatrix( rotation )
    SO,SO1 = rotMatrix( scaleOrientation )
    S,S1 = scaleMatrix( scale )
    return compressMatrices( parentMatrix, C,SO, S1, SO1, R1, C1, T1)

def transformMatrices(
        translation: Any = (0,0,0),
        center: Any = (0,0,0),
        rotation: Any = (0,1,0,0),
        scale: Any = (1,1,1),
        scaleOrientation: Any = (0,1,0,0),
        parentMatrix: Any = None,
    ) -> Any:
    """Calculate both forward and backward matrices for these parameters"""
    T,T1 = transMatrix( translation )
    C,C1 = transMatrix( center )
    R,R1 = rotMatrix( rotation )
    SO,SO1 = rotMatrix( scaleOrientation )
    S,S1 = scaleMatrix( scale )
    return (
        compressMatrices( parentMatrix, T,C,R,SO,S,SO1,C1 ),
        compressMatrices( parentMatrix, C,SO, S1, SO1, R1, C1, T1)
    )

class TurnedAndMoved:
    """The (forward, inverse) pair of a rotation about a centre followed by a translation, indexed as a pair is.

    The inverse is made from the forward matrix when it is first asked for: most frames ask a moving node for its forward matrix alone.
    """

    __slots__ = ('_forward', '_inverse')

    def __init__(self, forward: Any) -> None:
        self._forward = forward
        self._inverse: Any = None

    def inverse(self) -> Any:
        """The matrix that undoes the forward one: its rotation transposed, the translation turned back by it."""
        found = self._inverse
        if found is None:
            forward = self._forward
            found = ar.zeros((4, 4))
            found[:3, :3] = forward[:3, :3].T
            found[3, 3] = 1.0
            found[3, :3] = -ar.dot(forward[3, :3], found[:3, :3])
            self._inverse = found
        return found

    def __getitem__(self, index: Any) -> Any:
        if index == 0:
            return self._forward
        if index == 1:
            return self.inverse()
        return (self._forward, self.inverse())[index]

    def __iter__(self) -> Any:
        yield self._forward
        yield self.inverse()

    def __len__(self) -> int:
        return 2


def _turned_and_moved(translation: Any, center: Any, rotation: Any, scale: Any, scaleOrientation: Any) -> Any:
    """:class:`TurnedAndMoved` of the fields where they declare a rotation, about a centre or not, and a translation and no more; None otherwise."""
    if (rotation is None
            or (scale is not None and not scale[0] == scale[1] == scale[2] == 1.0)
            or (scaleOrientation is not None and scaleOrientation[3] % TWOPI)):
        return None
    x, y, z, angle = rotation
    if not angle % TWOPI:
        return None
    if x == y == z == 0.0:
        y = 1.0
    squared = x*x + y*y + z*z
    if squared != 1.0:
        length = squared ** .5
        x, y, z = x/length, y/length, z/length
    c, s = cos(angle), sin(angle)
    t = 1-c
    xs, ys, zs = x*s, y*s, z*s
    xy, xz, yz = x*y*t, x*z*t, y*z*t
    r00, r01, r02 = x*x*t+c, xy+zs, xz-ys
    r10, r11, r12 = xy-zs, y*y*t+c, yz+xs
    r20, r21, r22 = xz+ys, yz-xs, z*z*t+c
    ax, ay, az = (0.0, 0.0, 0.0) if translation is None else (translation[0], translation[1], translation[2])
    if center is not None:
        cx, cy, cz = center[0], center[1], center[2]
        ax += cx - (cx*r00 + cy*r10 + cz*r20)
        ay += cy - (cx*r01 + cy*r11 + cz*r21)
        az += cz - (cx*r02 + cy*r12 + cz*r22)
    return TurnedAndMoved(ar.array([
        r00, r01, r02, 0.0,
        r10, r11, r12, 0.0,
        r20, r21, r22, 0.0,
        ax, ay, az, 1.0,
    ], dtype='d').reshape(4, 4))


def localMatrices(
        translation: Any = (0,0,0),
        center: Any = (0,0,0),
        rotation: Any = (0,1,0,0),
        scale: Any = (1,1,1),
        scaleOrientation: Any = (0,1,0,0),
        parentMatrix: Any = None,
    ) -> Any:
    """Calculate (forward,inverse) matrices for this transform element

    parentMatrix -- deprecated and ignored: the pair is the element's own,
        with no parent composed in, and passing one raises a
        DeprecationWarning. `transformMatrix` composes with a parent.
    """
    if parentMatrix is not None:
        warnings.warn(
            'localMatrices ignores parentMatrix; the pair is the local one',
            DeprecationWarning, stacklevel=2,
        )
    found = _turned_and_moved(translation, center, rotation, scale, scaleOrientation)
    if found is not None:
        return found
    T,T1 = transMatrix( translation )
    C,C1 = transMatrix( center )
    R,R1 = rotMatrix( rotation )
    SO,SO1 = rotMatrix( scaleOrientation )
    S,S1 = scaleMatrix( scale )
    return (
        compressMatrices( T,C,R,SO,S,SO1,C1 ),
        compressMatrices( C,SO, S1, SO1, R1, C1, T1)
    )

def compressMatrices( *matrices: Any ) -> Any:
    """Compress a set of matrices

    Any (or all) of the matrices may be None,
    if *all* are None, then the result will be None,
    otherwise will be the dot product of all of the
    matrices...
    """
    if not matrices:
        return None
    else:
        first = matrices[0]
        matrices = matrices[1:]
    for item in matrices:
        if item is not None:
            if first is None:
                first = item
            else:
                first = ar.dot( item, first )
    return first


def center(
    translation: Any = (0,0,0),
    center: Any = (0,0,0),
    parentMatrix: Any = None,
) -> Any:
    """Determine the center of rotation for a transform node

    Returns the parent-space coordinate of the
    node's center of rotation.
    """
    if parentMatrix is None:
        parentMatrix = ar.identity(4)
    T,T1 = transMatrix( translation )
    C,C1 = transMatrix( center )
    for x in (T,C):
        # `is not None`, as compressMatrices above tests it: `transMatrix`
        # answers None for a zero vector and a matrix otherwise, and asking a
        # matrix for its truth value raises rather than answering -- so this
        # raised for every Transform that had a translation or a centre, which
        # is every one anybody asks this about.
        if x is not None:
            parentMatrix = ar.dot( x, parentMatrix)
    return ar.dot( ORIGINPOINT, parentMatrix )
