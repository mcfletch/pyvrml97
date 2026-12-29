X3D in PyVRML97
===============

``vrml.x3d`` is the X3D 4.1 vocabulary as PyVRML97 nodes. VRML97 and the
earlier X3D versions are dialects of that one vocabulary, so a node class
serves every version: ``isinstance(node, x3d.Transform)`` is true whatever
file the node came from.

The vocabulary
--------------

``vrml.x3d.nodes`` declares the 266 concrete X3D 4.1 nodes and the abstract
types they are built from::

    from vrml.x3d import nodes as x3d

    shape = x3d.Shape(
        appearance=x3d.Appearance(material=x3d.PhysicalMaterial(
            baseColor=(1.0, 0.766, 0.336), metallic=1.0, roughness=0.25,
        )),
        geometry=x3d.Sphere(radius=1.0),
    )
    gold = x3d.Transform(DEF='Gold', translation=(-2.2, 0, 0), children=[shape])

Each class says where it sits in the specification:

``PROTO``
    The node's X3D name.
``COMPONENT``
    The component and level that introduce it, for example
    ``('Grouping', 1)``.
``CONTAINER_FIELD``
    The parent field the XML encoding puts it in when the file does not say.

Abstract types (``X3DChildNode``, ``X3DGeometryNode``, ...) are classes, and
each also inherits the matching ``vrml.vrml97.nodetypes`` marker
(``Children``, ``Geometry``, ``Light``, ...), so code that tests for a marker
accepts every X3D node of that kind, and a node that is not an X3D node but
carries the marker is accepted where X3D accepts the abstract type.

A field's declaration carries its X3D interface:

``accessType``
    ``initializeOnly``, ``inputOutput``, ``inputOnly`` or ``outputOnly``.
``minimum``, ``maximum``, ``minimumExclusive``, ``maximumExclusive``
    The range the specification gives, or ``None``.
``choices``, ``choicesOpen``
    An enumerated string field's values, and whether others are allowed.
``requiredTypes``
    On node fields, the node types the field holds. Setting any other type
    raises ``ValueError``.

The declarations and their defaults are generated from the X3D Unified
Object Model 4.1. Where the 4.1 draft's text gives another default, the
declaration keeps the object model's: ``GaussianSplats`` has ``castShadow``
and ``pointerEvents`` true, as the 4.1 XML Schema does, where the text of
clause 43 gives FALSE for both.

Fields named by a Python keyword (the lights' ``global``) are read with
``getattr(light, 'global')`` and set with ``Light(**{'global': True})``.

A method on a node is camelCase, as the rest of pyvrml97's node methods are
(``keyDown``, ``pointerPress``, ``x3dEquivalent``); a module's functions are
snake_case (``bind_imports``, ``first_difference``).

``vrml/x3d/nodes.pyi`` types every constructor and field, so a type checker
reports ``x3d.Shape(geometry=x3d.Appearance())``. Constructors also take
``**fields``, for the fields an engine's implementation of a node adds, so
a misspelt field name passes the type checker; a name the class does not
have raises ``AttributeError`` when the node is made. Reading a node field is typed ``Any``; it returns the node or ``NULL``.

Field types
-----------

X3D's field types are all registered: VRML97's, plus ``SFDouble`` and
``MFDouble`` (float64), ``SFColorRGBA`` and ``MFColorRGBA`` (float32, clamped
to 0..1), ``MFBool`` (a NumPy bool array), ``MFImage`` (a list of ``SFImage``
arrays), and ``SFQuaternion``/``MFQuaternion``. Single-precision vectors are
float32 arrays and double-precision ones (``SFVec3d``, ``MFVec2d``, ...)
float64.

``vrml.x3d.codecs`` reads and writes field values as X3D XML attribute text:
``decode('MFVec3f', '0 0 0, 1 1 1')`` and ``encode('MFString', ['A', 'B'])``.

Dialects
--------

A ``Dialect`` node lists what one version says differently from X3D 4.1: the
node types it has (``nodeTypes``), the fields it names differently
(``FieldRename`` nodes in ``renamed``), the defaults it gives differently
(``FieldDefault`` nodes in ``defaults``, each value written as XML attribute
text), the fields of its node types it does not have (``AbsentFields``
nodes in ``absent``) and the node types it puts in another field where no
``containerField`` names one (``ContainerDefault`` nodes in ``containers``). ``vrml.x3d.dialects.DIALECTS`` holds one per version, keyed by the
version a document's header gives: ``'2.0'`` (VRML97), ``'3.0'`` to
``'3.3'``, ``'4.0'`` and ``'4.1'``.

============  ===========================================  ==================================
From          Renamed fields                               Different defaults
============  ===========================================  ==================================
VRML97        ``Collision.collide``, ``LOD.level``,        ``SpotLight.beamWidth`` and
              ``Switch.choice``                            ``cutOffAngle``,
                                                           ``NavigationInfo.type``,
                                                           ``CylinderSensor.diskAngle``
X3D 3.x       ``ComposedCubeMapTexture.back`` and its      ``SpotLight.beamWidth``; the axes
              five sides, ``ParticleSystem.colorRamp``     of four RigidBodyPhysics joints
              and ``texCoordRamp``,
              ``Layer.isPickable``, ``LoadSensor.watchList``,
              ``DISEntityManager.mapping``
X3D 4.0       none                                         none (4.1 adds seven node types)
============  ===========================================  ==================================

The old names are aliases on the X3D classes: ``lod.level`` reads and writes
``lod.children``. An alias is not a field and ``getFields`` does not list it.
A version's renames apply to its X3D nodes; a prototype that shares an X3D
node's name keeps the field names it declares.

X3D 3.x gives the metadata nodes ``metadata`` as their default container,
where 4.0 gives ``value``. Read from a 3.x document, a ``MetadataSet``'s
child with no ``containerField`` is the set's own ``metadata``; from a 4.x
document, it is one of the set's ``value`` nodes. Written as a 3.x
document, a metadata node in a ``value`` field is given
``containerField="value"``.

``Dialect.tables()`` gives the lookups a reader or writer uses for one
document: ``current_name(nodeType, name)``, ``dialect_name(nodeType, name)``,
``defaults(nodeType)``, ``container(nodeType)``, ``has_node(nodeType)`` and
``has_field(nodeType, name)``. A dialect is a node, so an
application can build its own.

``vrml.vrml97.basenodes`` exports the 53 VRML97 node classes, which are the
X3D classes of the same names; a VRML97 document is read with VRML97's
defaults where they differ, and a node built in code has X3D 4.1's.
``RELEASE-NOTES-2.4.0.md`` lists the fields whose defaults differ.

Reading
-------

``vrml.x3d.load(path)`` and ``loads(data)`` read any encoding and return an
``X3DScene``::

    from vrml import x3d

    scene = x3d.load('world.x3d')      # .x3dv, .wrl, .json, .x3db, .x3dz, .x3dvz, .wrz
    scene.profile, scene.version       # ('Immersive', '3.3')
    scene.getDEF('Gold').translation
    for problem in scene.problems:
        print(problem)                 # error line 12 column 5: ...

The encoding is recognised from the content, then from the file suffix; a
gzip-compressed document is decompressed first. A document of more than
2 GiB, compressed or not, is refused. ``loads`` reads a ``str`` as the
characters it is, whatever an XML declaration in it names.

``vrml.x3d.readers.read(data, encoding=None, name='', charset=None)`` reads
bytes already in hand: ``encoding`` (``'xml'``, ``'classic'``, ``'json'`` or
``'fastinfoset'``) names the encoding rather than recognising it, ``name``
is the base for relative URLs, and ``charset`` is the bytes' character
encoding where it is known outside the document, such as an HTTP
``charset``. ``load``, ``loads`` and ``read`` take ``prototypes=``,
``strict=`` and ``extern_resolver=`` as keywords.

``X3DScene`` is a ``SceneGraph`` with the document's ``profile``,
``version``, ``components``, ``units``, ``meta``, ``imports``, ``exports``
and ``problems``. Reading does not stop at an error: each problem is a
``LoadProblem`` node with ``severity`` (``error``, ``warning`` or ``info``),
``line``, ``column`` (0 where the encoding gives none), ``path`` (in a JSON
document, the members and indexes leading to the problem, such as
``Scene/-children[1]/Transform/@translation``), ``message`` and the ``node``
concerned. ``load(path, strict=True)`` raises ``X3DLoadError`` at
the first error instead. ``X3DScene``, ``LoadProblem``, ``X3DLoadError``
and ``X3DWriteError`` are all in ``vrml.x3d``.

What reading does:

- A version's old field names and defaults are applied, so the scene holds
  X3D 4.1 names and values. A node type or field the document's version does
  not have is read, with a warning. A node type that X3D does not declare
  is read without a warning where ``prototypes=`` supplies a class for it
  (an engine's own).
- An MFString attribute without quotes is read as one string, with a
  warning. An element of another XML namespace (``ds:Signature``, an
  application's own data) is skipped with what it contains, with an ``info``
  problem.
- A ``DEF`` name in an XML or JSON document that is not an XML name (an
  NCName: a letter or underscore, then letters, digits, ``_``, ``-`` and
  ``.``) is kept, with a warning; writing the scene to an encoding that
  cannot hold the name raises ``X3DWriteError``.
- ``UNIT`` statements (X3D 3.3 and later) scale each field in the unit's
  category, and its derived categories, into base units (metres, radians,
  kilograms, newtons). ``scene.units`` records them.
- ``PROTO``/``ProtoDeclare`` makes a prototype class registered on the
  scene. An ``EXTERNPROTO`` whose URL is a relative path to a file under the
  document's folder is read from that file (any encoding, eight levels deep
  at most, 64 MiB at most): the prototype its ``#name`` names, or, with none,
  the file's first ``PROTO`` (not counting its ``EXTERNPROTO`` statements).
  An absolute path, a ``file:`` URL, a path that leaves the folder (through
  ``..`` or a symbolic link) and a network URL are not read, so a document
  reads no file its author could not have put beside it.
  ``extern_resolver=files.LocalPrototypes(prototypes, strict, root=folder)``
  lets every document under ``folder`` name any file under it, for worlds
  beside a shared prototype library. An application that reads prototypes
  from anywhere else subclasses ``vrml.x3d.files.ExternPrototypes``, giving
  ``locate(reference, base)`` (the name the file is known by, or ``None``
  to refuse it) and ``read(reference, base)`` (its bytes); the class chooses
  the prototype, reads each file once per load and holds the depth limit.
  A document read by ``loads`` with no ``name`` has no folder and reads no
  prototype files.
- An ``EXTERNPROTO`` whose URLs include a known reference is built from the
  vocabulary's own class for the node the reference names, and no file is
  read for it. ``vrml.x3d.knownprotos.KNOWN`` holds the references: the
  blaxxun and Bitmanagement forms for the VRML97 NURBS nodes
  (``urn:inet:blaxxun.com:node:NurbsSurface``,
  ``urn:inet:bitmanagement.de:node:NurbsSurface`` and
  ``http://www.blaxxun.com/vrml/protos/nurbs.wrl#NurbsSurface``, and the same
  for the other nine nodes). A reference is matched as text, without regard
  to case or to ``http`` against ``https`` in everything but the node's name.
  A known reference anywhere in the URL list is used ahead of a file listed
  before it. The entry is used when the load's ``prototypes`` has the node
  and the node has each field the ``EXTERNPROTO`` declares, with the declared
  type; the load then records an ``info`` problem naming the reference and
  the node. Where the node lacks a declared field, or holds it as another
  type, the load records a warning and resolves the declaration from its
  URLs. An application adds a reference with
  ``KNOWN.add(KnownPrototype(references=['urn:example:node:Ball'],
  readAs='Sphere'))``; a node declared under one name and read as another is
  written under the vocabulary's name.
- An unresolved
  ``EXTERNPROTO`` has its declared interface and no body, and is completed
  when ``builder.complete_extern_proto(extern, definition)`` is given the
  prototype class that defines it; it returns a message for each field the
  two declare differently.
- A prototype instance is used where the first node of its body would be
  (``protofunctions.stands_for``): a field or method its interface lacks is
  read from that node, and a cache depending on such a field
  (``CacheHolder.depend``) watches that node's.
- A ``Script`` keeps its declared fields, ``url`` and ``sourceCode`` and is
  not run. A declaration of a field the node type has in the document's
  version (``url``, or ``description`` from X3D 4.0) is an error and is not
  read. Writing to a version whose node type has a declared field's name
  raises ``X3DWriteError``.
- A node its parent has no field for is an error and is not in the scene. A
  ``ROUTE`` to or from it is an error too and is left out, unless a ``USE``
  puts the node elsewhere in the scene.
- An ``IMPORT`` names a node an ``Inline``'s scene exports; routes to it
  wait in ``scene.pendingRoutes`` until
  ``builder.bind_imports(scene, inline, inlined)`` is called with the
  ``Inline`` node and the scene it loaded. It binds each import that scene
  exports, makes the routes whose ends are all known, and returns the local
  names bound::

      from vrml.x3d import builder

      inlined = x3d.load(inline_path)
      builder.bind_imports(scene, scene.getDEF('House'), inlined)

``prototypes=`` gives the node classes to build by X3D name, laid over
pyvrml97's own, so an engine reads documents into its own implementations of
the nodes, and its ``X3DScene`` subclass under ``'X3DScene'``. A node type it
does not supply is built from pyvrml97's class, and one with no behaviour
there either is reported once in ``scene.problems`` (``info``). A field the
document leaves out has the X3D declaration's default, also where the engine's class defaults it
otherwise for a node made in code, and so does a field the document's
version does not have: a light in an X3D 3 document casts no shadows. The
VRML97 reader does the same, and then sets VRML97's own defaults where they
differ from X3D's.

The readers are ``vrml.x3d.readers.xml`` (expat; external entities are not
read), ``json``, ``classic`` (a SimpleParse grammar for ClassicVRML and
VRML97) and ``fastinfoset``. Each turns its syntax into calls on one
``SceneBuilder``. The ClassicVRML reader takes a node name with a full stop
(``DEF brick.jpg``), which Web3D's converter writes, with a warning; in a
``ROUTE``, the last full stop ends the node's name.

The compressed binary encoding (``.x3db``, ISO/IEC 19776-3) is the XML
encoding written as Fast Infoset (ITU-T X.891). ``vrml.x3d.fastinfoset``
decodes a Fast Infoset document into XML events, and
``vrml.x3d.fivocabulary`` holds the X3D vocabulary the document's indexes
refer to (``urn:web3d:x3d:fi-vocabulary-3.2``, ``-3.3`` and ``-4.0``). A value
given by an encoding algorithm reaches its field as numbers or booleans, not
as text. Its limits:

- The vocabulary numbers attribute names as Web3D's own ``.x3db`` files do:
  as table A.3 up to 53 and one past it from 57. The name at 54, 55 or 56
  that no edition publishes is unknown; an attribute given by that index is
  skipped with a warning.
- Of the X3D encoding algorithms, delta-zlib integers are read, as Web3D's
  files write them (index 34). A value in any other (the quantized and zlib
  float encoders, the range integer encoder) is reported as an error naming
  the algorithm, and its field is left unset.
- Web3D's files write some values a second time under a name their node
  does not take (an Anchor's url as ``load`` and ``visible``, an Inline's
  bboxSize as ``visible``); those are reported as errors and not set.

``specs/x3d/fast-infoset.md`` records the bit layouts, the tables and what
the sample files showed.

Behaviour
---------

The declarations carry fields; ``vrml.x3d.runtime`` gives some nodes their
behaviour. Setting an ``inputOnly`` event on a node calls its handler, and the
outputs the handler sets are forwarded along routes as any field change is.
A change and everything its routes set going, through handlers and on along
their outputs' routes, is one cascade (``vrml.event``), in which each field
is reached at most once, so routes that loop end:

- ``BooleanFilter``, ``BooleanToggle``, ``BooleanTrigger``, ``IntegerTrigger``
  and ``TimeTrigger``, which sends the time of its scene.
- ``BooleanSequencer`` and ``IntegerSequencer``: the value of the last key a
  ``set_fraction`` has reached, sent when that key changes; ``next`` and
  ``previous`` step through the keys, wrapping at the ends.
- ``KeySensor``: ``keyDown(name)`` and ``keyUp(name)`` send ``keyPress``,
  ``actionKeyPress`` (``runtime.ACTION_KEYS``), the modifiers' booleans and
  ``isActive``. Whoever has the keyboard calls them.
- ``StringSensor``: ``typed(character)`` adds to ``enteredText``; a return
  sends ``finalText``, and a backspace deletes where ``deletionAllowed``.
- ``PositionInterpolator``, ``ScalarInterpolator``, ``CoordinateInterpolator``,
  ``PositionInterpolator2D`` and ``CoordinateInterpolator2D`` straight between
  keys; ``OrientationInterpolator`` along the shorter arc;
  ``ColorInterpolator`` straight between keys in HSV, the hue the shorter way
  round its circle; ``NormalInterpolator`` along each direction's great
  circle. Each interpolator's ``on_set_fraction`` also returns the value it
  sends. ``SplinePositionInterpolator``, ``SplinePositionInterpolator2D`` and
  ``SplineScalarInterpolator`` on X3D's Hermite spline, with ``keyVelocity``,
  ``normalizeVelocity`` and ``closed``; ``SquadOrientationInterpolator`` by
  spherical cubic interpolation; and ``EaseInEaseOut``. The arithmetic is
  ``vrml.x3d.interpolation``.
- ``TimeSensor``, ``vrml.x3d.timesensor``: whoever keeps time calls
  ``advance(now)``, which sends ``isActive`` as the sensor starts and stops,
  ``cycleTime`` (the time the cycle began) at the start of each cycle,
  ``fraction_changed``, ``time`` and ``elapsedTime`` while it runs, and
  ``isPaused`` at ``pauseTime`` and ``resumeTime``. It runs from
  ``startTime`` for one ``cycleInterval``, or cycle after cycle where
  ``loop`` is true, until a ``stopTime`` later than ``startTime``; a single
  cycle that ended before the first ``advance`` does not run. While it runs a
  ``startTime`` set is dropped, ``loop`` set false stops it at the end of the
  cycle under way, and a new ``cycleInterval`` carries the cycle on from the
  time it has run. ``TimeSensor.rate``, which is not an X3D field, is how fast its cycles run
  against the clock (2 twice as fast, 0 held, negative backwards); a change
  carries on from where the cycle is.
  ``timesensor.Clocked`` is the same behaviour for any time-dependent node,
  given its cycle, its rate and what it sends.
- ``MovieTexture``, ``vrml.x3d.media``: runs as a ``TimeSensor`` does, its
  cycle the movie's duration (given by whoever decodes it, with
  ``setDuration``) and its rate ``speed``, sending ``isActive``,
  ``isPaused``, ``elapsedTime`` and ``duration_changed``. ``position()`` is
  the time into the movie that is shown: the start before it first plays
  (the end for a negative ``speed``), and where it stopped once stopped.
- The Sound component's sources and processing nodes, ``vrml.x3d.sound``:
  each runs as a ``TimeSensor`` does from ``startTime`` to a later
  ``stopTime``, pausing and resuming, sending ``isActive``, ``isPaused`` and
  ``elapsedTime``, and stopping when not ``enabled``. An ``AudioClip``'s cycle
  is its duration (given by whoever decodes it, with ``setDuration``, which
  sends ``duration_changed``, -1 for a clip that cannot be read) over the
  ``pitch`` it had when it started. A ``BufferAudioSource``'s is its buffer's
  duration over ``playbackRate`` times ``2 ** (detune / 1200)``;
  ``samples()`` is ``buffer`` as ``(channels, frames)``, each channel's
  samples after the last's, and ``setBuffer`` sends ``length``,
  ``bufferlength``, ``channelCount`` and ``bufferDuration``. The other sources
  and the processing nodes have no cycle and run until stopped.
  ``position()`` is the time into the clip or buffer that is playing.
- ``LoadSensor``, ``vrml.x3d.loadsensor``: a node reading a url records its
  state with ``loadsensor.set_load_state`` (``LOADING``, ``LOADED`` or
  ``FAILED``), and ``observe()`` reads the sensor's children's states,
  sending ``isActive`` and ``progress`` while they load, ``isLoaded TRUE``
  and ``loadTime`` when all have, and ``isLoaded FALSE`` when one fails or
  ``timeOut`` passes. A child that records no state is not waited for.
- The environmental sensors, ``vrml.x3d.sensors``: ``ProximitySensor``,
  ``TransformSensor`` and ``VisibilitySensor``. Whoever draws the scene calls
  ``observe`` each frame with what the sensor senses in its own coordinates
  (the viewer's position and orientation, the target's, or whether the box
  is in view); entering the box of ``size`` about ``center`` sends
  ``isActive TRUE`` and ``enterTime``, leaving it ``isActive FALSE`` and
  ``exitTime``, and moving within it ``position_changed`` and
  ``orientation_changed``. A box with a side of zero senses nothing. A
  ``GeoProximitySensor``'s box is about its ``geoCenter``, and it sends the
  viewer's position in its ``geoSystem`` as ``geoCoord_changed``.
- The pointing-device sensors, ``vrml.x3d.pointing``: ``TouchSensor``,
  ``PlaneSensor``, ``CylinderSensor`` and ``SphereSensor``. Whoever has the
  pointer calls ``pointerOver(hit)`` as it moves, ``pointerPress(hit, ray)``
  when the primary button goes down over the sensor's geometry,
  ``pointerDrag(hit, ray)`` while it is held and ``pointerRelease(over)``
  when it comes up, each in the sensor's coordinates (``pointing.Hit``,
  ``pointing.Ray``). A ``TouchSensor`` sends ``isOver``, the hit's point,
  normal and texture coordinate, and ``touchTime`` for a release over it; a
  ``GeoTouchSensor`` sends the hit's point in its ``geoSystem`` as
  ``hitGeoCoord_changed`` too. The drag sensors map the drag onto the plane,
  cylinder or sphere through the first hit and send ``trackPoint_changed`` and their translation or
  rotation, clamped to their limits, carrying on from the last drag where
  ``autoOffset`` is true.
- The pick sensors, ``vrml.x3d.picking``: ``LinePickSensor``,
  ``PointPickSensor``, ``PrimitivePickSensor`` and ``VolumePickSensor``.
  Whoever draws the scene tests the sensor's ``pickingGeometry`` against the
  shapes under its ``pickTarget`` nodes and calls ``observe`` each frame with
  a ``picking.Pick`` (the shape, a distance, and for line and point sensors
  the points, normals and texture coordinates in the sensor's coordinates)
  for each shape touched. ``sortOrder`` keeps the first found (``ANY``), the
  nearest (``CLOSEST``), all of them (``ALL``) or all nearest first
  (``ALL_SORTED``); the sensor sends ``isActive``, ``pickedGeometry`` and the
  point events as they change. ``sensor.accepts(labels)`` is the
  ``objectType`` test under ``matchCriterion`` (``picking.matches``).
- ``GeoPositionInterpolator``, ``vrml.x3d.runtime``: interpolates along the
  globe between its ``keyValue`` coordinates, sending ``geovalue_changed`` in
  its ``geoSystem`` and ``value_changed`` in the scene's coordinates.
- The followers, ``vrml.x3d.followers``: each chaser reaches a destination
  ``duration`` seconds after it is set, along a smooth step, and each damper
  approaches it through ``order`` first-order filters of time constant
  ``tau``, resting within ``tolerance``. ``advance(now)`` moves one and sends
  its value; it answers whether the follower is still moving, and ``isActive``
  says the same. ``wake()`` is called when one starts moving, for whoever
  calls ``advance`` each frame.

The Geospatial component's coordinates are ``vrml.x3d.geospatial``'s, in
double precision. ``system(geoSystem)`` reads a ``geoSystem`` field: ``"GD"``
latitude, longitude and height (``"longitude_first"`` for the other order),
``"UTM"`` northing, easting and height in a zone ``"Zn"`` (``"S"`` south,
``"easting_first"``), or ``"GC"`` geocentric metres, on any of the
ellipsoids in ``ELLIPSOIDS`` (``"WE"``, WGS84, by default).
``to_geocentric`` and ``from_geocentric`` convert between them; UTM is the
Krüger series to sixth order. ``frame`` is the frame on the ellipsoid at a
point, +Y up along its normal, +X east and -Z north. A geospatial node's
coordinates come into the scene through its ``geoOrigin``:
``scene_points``, ``scene_matrix``, ``geo_coordinates`` and ``elevations``
take the node and do the conversion its ``geoSystem`` and ``GeoOrigin``
ask for, and ``grid_coordinates`` gives a ``GeoElevationGrid``'s points.

Every bindable node (``vrml.x3d.binding.Bindable``) is on its scene's bind
stack of its kind: viewpoints of every sort share one, backgrounds another,
and fogs and navigation infos have one each. ``set_bind TRUE`` puts a node on
top, sending ``isBound TRUE`` and ``bindTime`` from it and ``isBound FALSE``
from the node it covers; ``set_bind FALSE`` on the top node takes it off and
binds the one beneath again, and on any other node takes it off and sends
nothing. ``binding.bound(node)`` is the node on top of ``node``'s stack, and
``binding.current(nodes)`` the bound one of a scene's nodes of one kind,
binding the first where none is. ``binding.current_path(paths)`` is the path,
among the paths a scene draws, to the topmost node of the stack those paths
reach, bound again where it was beneath; with none reached, the first path's
node is bound. A node in no scene is a stack of its own.

Each layer of a ``LayerSet`` has stacks of its own (19775-1, 7.2.2), kept on
the ``Layer`` or ``LayoutLayer`` node; layer 0, the scene's own children, uses
the scene's. A node is on its layer's stacks once ``binding.place(node,
layer)`` has put it there: a document read through ``vrml.x3d`` places every
bindable inside its layers as it is built (``binding.place_layers(scene)``),
and ``binding.current_path`` places each node whose path passes through a
layer. ``binding.stack_owner(node)`` is the layer or scene that keeps a
node's stacks, and ``binding.bound(layer, kind)`` the node on top of one of a
layer's.

The time a node is at is its scene's. Each node that stamps time is a
``vrml.x3d.timing.Timed``, whose ``now()`` calls the ``clock()`` of the scene
the node is rooted in, and ``timing.clock`` (``time.time``) for a node in no
scene with one. An engine gives its scene class a ``clock`` method returning
the time its frames run on, and may override ``now`` on its node classes for
nodes in no scene, so a ``TimeTrigger``, a follower's change of destination
and a frame's ``advance`` agree.

A document read with no ``prototypes=`` is built from these classes where they
exist; ``runtime.PROTOTYPES`` maps them by name for merging with an engine's.

Writing
-------

``vrml.x3d.dump(scene, path)`` writes a file in the encoding its suffix
names; ``dumps(scene, encoding='xml')`` returns the text::

    x3d.dump(scene, 'world.json')
    x3d.dump(scene, 'world.wrl')                  # VRML97
    x3d.dump(scene, 'world.x3dz')                 # gzip-compressed XML
    text = x3d.dumps(scene, encoding='classic', version='3.3')
    text = x3d.dumps(scene, canonical=True)

``encoding`` is ``xml``, ``classic`` or ``json``. ``version`` is the VRML or
X3D version to write: ``'2.0'`` (VRML97, the ``classic`` encoding only) or
``'3.0'`` to ``'4.1'``; the scene's own version where not given, and 4.1 for
a VRML97 scene written as XML or JSON. A ``.wrl`` or ``.wrz`` file is
written as VRML97.

What is written:

- Only fields whose values differ from the target version's defaults, under
  the version's field names. ``DEF``/``USE`` follow the graph: a node used
  more than once, or named by a route, is given a ``DEF`` name if it has
  none, and two nodes with one name are told apart with a suffix (``_2``).
- Prototypes, prototype bodies with their ``IS`` connections, ``EXTERNPROTO``
  interfaces and URLs, routes, ``IMPORT``/``EXPORT`` and the header
  statements. A version with ``UNIT`` statements has them written and its
  values written in those units; an earlier one has values in base units.
- A program's source as CDATA (XML), ``#sourceCode`` (JSON), the
  ``sourceCode`` field (ClassicVRML) or, for VRML97, a ``javascript:`` entry
  first in ``url`` (ISO/IEC 14772-1, Annex C).
- ``META`` statements; ClassicVRML's hold a name and content only, so a
  meta's ``lang``, ``dir``, ``scheme`` and ``http-equiv`` are written in the
  XML and JSON encodings alone. VRML97 has no ``META`` statement, and each is
  written as a ``# META`` comment.
- Numbers in their shortest form at the field's precision, with no exponent
  below 10\ :sup:`16`.

A node type, field or field type the target version does not have raises
``X3DWriteError``, whose ``problems`` lists every one found; a field the
version lacks is written only if its value differs from the default.
Nothing is written to a file then. ``scene.problems`` is not written. The
same error is raised for a DEF name the encoding cannot hold, a number that
is not finite, a character XML 1.0 cannot carry, and nodes nested past what
the writer reaches: about 300 levels in ClassicVRML and JSON, more in XML.

Classes of an engine's own
~~~~~~~~~~~~~~~~~~~~~~~~~~

A node class that subclasses an X3D node and adds fields names a metadata set
for them with a class attribute::

    from vrml import field
    from vrml.x3d import load
    from vrml.x3d import nodes as x3d

    class Glossy(x3d.Material):
        x3dExtension = 'Glossy'
        sheen = field.newField('sheen', 'SFFloat', 1, 0.0)

    scene = load('shop.x3d', prototypes={'Material': Glossy})

The writers put each added field whose value differs from its default in a
``MetadataSet`` of that name on the node's ``metadata``, one metadata node per
field, named after it: ``MetadataBoolean``, ``MetadataInteger``,
``MetadataDouble``, ``MetadataString``, or ``MetadataFloat`` with a vector's
components in order. A node value is a ``MetadataSet`` whose ``reference`` is
the node's type and whose entries are its own fields, and a list of nodes is a
``MetadataSet`` holding one such set for each. The node's own metadata becomes
the set's ``metadata``. A class that
adds fields and names no set raises ``X3DWriteError``.

Read with the class among ``prototypes=``, under the name of the X3D node it
extends (``'Material'``), the builder sets the fields back
from the set and gives the node its own metadata again; an entry naming no
field is a warning in ``scene.problems``. Read without it, the set is the
node's metadata. ``vrml.x3d.extension`` holds the encoding.

A node with no X3D type of its own gives ``x3dEquivalent()``, which returns
the X3D node to write in its place: an image held in memory as an
``ImageTexture`` with a ``data:`` URL, say. A node reached more than once has
one equivalent, written once and used thereafter.

A node type of an application's own
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A node X3D has no node for goes in a component of the application's own.
The class names the node, its component and level, and the first X3D version
a document may hold it in; ``vrml.x3d.components.register`` adds it to the
vocabulary::

    from vrml import field
    from vrml.x3d import components, loads, dumps
    from vrml.x3d import nodes as x3d

    class Marker(x3d.X3DChildNode):
        PROTO = 'ShopMarker'
        COMPONENT = ('Shop', 1)
        SINCE = '3.3'             # '3.0' where the class names none
        CONTAINER_FIELD = 'children'
        size = field.newField('size', 'SFFloat', 1, 1.0)

    components.register(Marker)
    scene = loads('#X3D V4.0 utf8\nPROFILE Interchange\nCOMPONENT Shop:1\n'
                  'ShopMarker { size 3 }')
    text = dumps(scene, encoding='xml')

A registered node is read from every encoding, and written with the
``COMPONENT`` statement for its component where the scene does not already
name it. ``validate`` holds a scene to that statement as it does to X3D's
own components. A version before the node's ``SINCE``, and VRML97, have no
such node, and writing a scene holding one to either raises
``X3DWriteError``. ``register`` raises ``ValueError`` for a node name or a
component name that X3D or X_ITE has. A browser without the component does
not read the document.

X_ITE's nodes
~~~~~~~~~~~~~

X_ITE, a browser for X3D in a web page, declares nodes beyond X3D 4.1, and
``vrml.x3d.xite`` declares them as X_ITE 16.4.3 gives them:

- The ``X_ITE`` component, level 1: the material extension nodes
  (``AnisotropyMaterialExtension``, ``ClearcoatMaterialExtension``,
  ``DiffuseTransmissionMaterialExtension``, ``DispersionMaterialExtension``,
  ``EmissiveStrengthMaterialExtension``, ``IORMaterialExtension``,
  ``IridescenceMaterialExtension``, ``RetroreflectionMaterialExtension``,
  ``SheenMaterialExtension``, ``SpecularMaterialExtension``,
  ``TransmissionMaterialExtension``, ``VolumeMaterialExtension``,
  ``VolumeScatterMaterialExtension``), ``BlendMode``, ``DepthMode``,
  ``InstancedShape`` and ``SpecularGlossinessMaterial``.
- ``ImageTextureAtlas``, in Texturing3D at level 1.
- ``extensions`` on ``PhysicalMaterial``, which holds the material extension
  nodes, and ``blendMode`` and ``depthMode`` on ``Appearance``.

``xite.VOCABULARY`` is X3D's node types with these laid over them, and is
what the readers build from: every encoding reads them, a ``COMPONENT
X_ITE:1`` statement draws no warning, and an engine given no class for one
is told so once, as for an X3D node. The writers write them in X3D 4.0 and
later (``BlendMode`` from 3.3), refuse them in VRML97, and add the component
statement a written node needs where neither the scene's statements nor its
profile give it, since X_ITE loads the component from that statement. No
profile includes the ``X_ITE`` component, so ``validate`` reports a node of
it in a scene that does not name the component.

The XML writer orders attributes as X3D canonical form does (``DEF``,
``USE``, a ``containerField`` the reader would not infer, then
alphabetically) and delimits MFString attributes with single quotes.
``canonical=True`` adds the DTD and the schema attributes. Written XML
validates against the X3D 4.1 XML Schema. A JSON document names its XML and
JSON schemas whether or not ``canonical`` is given, as Web3D's X3D JSON
documents do; ClassicVRML has no canonical form, and ``canonical`` changes
nothing there.

Comparing
---------

``vrml.x3d.compare.first_difference(a, b, ignore=(), header=True)`` returns
where two scenes first differ, as a path such as
``children[0].geometry.radius: 1.0 != 2.0``, or None where their graphs are
equal: node types, field values (to float32 precision for the
single-precision types, float64 for the double ones), which nodes are
shared, routes by the nodes they join, prototypes by interface, body and IS
connections, and the header statements. ``ignore`` names ``(node type,
field)`` pairs not to compare; ``header=False`` leaves out the profile,
version, components and units, which a VRML97 file has none of. A program
compares as one text, whether written inline or as a ``url``.

Validating
----------

``vrml.x3d.validate(scene, profile=None)`` returns a list of
``LoadProblem`` nodes for the problems of the scene, and of its prototypes'
bodies, against the X3D model:

- a value outside its field's range, a number that is not finite, and a
  value outside a closed enumeration;
- a node or field the scene's version does not have (fields a class adds,
  carried as metadata, are not held to it);
- a node whose component level the profile and ``COMPONENT`` statements do
  not give, and a ``COMPONENT`` statement past the component's highest level.

It is separate from reading, which does none of these checks.

Web3D's example corpus
----------------------

``vrml.x3d.corpus`` fetches Web3D's X3D example archives, which publish every
scene in each encoding, into ``directory()`` (``PYVRML97_X3D_CORPUS``, else
``pyvrml97/x3d-corpus`` in the user's cache). ``fetch(names)`` downloads and
extracts the scene files and the licence into one tree laid out as Web3D
publishes them, each archive's in ``examples(name)``, so a scene's Inline of
another archive's file resolves once that archive is fetched;
``with_references(names)`` adds the archives the named ones' scenes reach
into. With ``resources=True`` it also extracts the
images the scenes name and the render Web3D publishes of each scene from each
of its viewpoints, which ``viewpoint_renders(path)`` finds by viewpoint
(``render_name(description)``). ``tools/fetch_x3d_corpus.py`` is the same
from the command line, and ``tests/test_x3d_corpus.py`` reads every scene of
the fetched archives in each encoding. OpenGLContext's ``oglc-x3d-regression``
renders them.

Web3D rebuilds the archives as its examples change. ``corpus.DIGESTS`` holds
the SHA-256 of the archives whose faults
``tests/fixtures/x3d-corpus-faults.json`` records, and ``fetch`` warns where
the archive it has is a different one: the tests may then fail on changes in
the scenes. ``published(name)`` identifies the archive Web3D has now without
downloading it. The ``X3D corpus`` workflow reads each archive with recorded
faults every week, and warns of one that has changed.
The archives of late 2026 hold ClassicVRML translations with no
field values, which the tests compare by node types, nesting, names and routes.

Regenerating the vocabulary
---------------------------

``vrml/x3d/nodes.py``, ``nodes.pyi`` and ``dialects.py`` are generated by
``tools/generate_x3d.py`` from Web3D's X3D Unified Object Model (X3DUOM) for
each version. The X3DUOM files are downloaded from Web3D's x3d Subversion
repository at the revision ``REVISION`` names, cached under the user's cache
directory, and checked against the SHA-256 digests in ``SOURCES``.

To move to a newer X3DUOM: change ``REVISION`` and the digests, run
``tools/generate_x3d.py``, review the diff, and run
``tools/generate_x3d.py --report`` for the version differences a dialect
cannot record (fields removed without a confirmed new name, changed types).
A field the X3DUOM records as removed beside a new field of the same type is
a rename only once it is confirmed against the specification and added to
the generator's ``RENAMES`` table.

``tox -e x3d-generated`` regenerates into a temporary directory and fails if
the checked-in modules differ. It needs the network, so it is a check of its
own rather than part of the unit suite.
