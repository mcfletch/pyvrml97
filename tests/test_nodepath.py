import gc
import unittest
from vrml.vrml97 import nodepath
from vrml.vrml97.basenodes import Group, Transform
from pydispatch import dispatcher
from vrml.arrays import allclose, array, pi,dot
from vrml.cache import CACHE
from vrml.vrml97 import nodetypes

class TestNodePath( unittest.TestCase ):
    def setUp( self ):
        self.empty = nodepath.NodePath()
        self.first_child = self.empty + [ Transform( translation=(1,0,0), DEF='first', ) ]
        self.second_child = self.first_child + [ Transform( translation=(1,0,0), DEF='second') ]
        self.third_child = self.second_child + [ Transform( translation=(3,0,0), scale=(2,1,2), rotation=(0,1,0,pi/2), DEF='third',)]
        self.fourth_child = self.third_child + [ Transform( DEF='fourth',) ]
    def test_empty_matrix( self ):
        m = self.empty.transformMatrix()
        assert allclose(
            m,
            array([[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],'f')
        ), m
    def test_second_child( self ):
        m = self.second_child.transformMatrix()
        assert allclose(
            m,
            array([[1,0,0,0],[0,1,0,0],[0,0,1,0],[2,0,0,1]],'f')
        ), m
    def test_change_translation( self ):
        self.first_child[-1].translation = (-1,0,0)
        m2 = self.second_child.transformMatrix()
        assert allclose(
            m2,
            array([[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],'f')
        ), m2
    def test_change_rotation( self ):
        self.first_child[-1].rotation = (0,1,0,3.14)
        m = self.second_child.transformMatrix( translate=False, scale=False)
        self.first_child[-1].rotation = (0,1,0,0.0)
        m2 = self.second_child.transformMatrix( translate=False, scale=False)
        assert not allclose( m,m2 ), (m,m2)

    def test_iterchildren( self ):
        paths = list( self.first_child.iterchildren())
        assert paths == [ self.second_child ]
    def test_iterdescendents( self ):
        """Every descendent, however deep, not just children and grandchildren.

        `invalidate` is the caller that makes this matter: a path it cannot
        reach stays live, and a renderer that keeps its draw set by pruning
        invalidated paths goes on drawing a subtree that has been detached.
        """
        paths = list( self.empty.iterdescendents())
        assert paths == [
            self.first_child, self.second_child,
            self.third_child, self.fourth_child,
        ], paths

    def test_iterdescendents_yields_each_path_once( self ):
        paths = list( self.empty.iterdescendents())
        assert len( paths ) == len( set( id(x) for x in paths ) ), paths

    def test_invalidate_breaks_the_whole_subtree( self ):
        """A detached subtree is broken all the way down, not two levels down."""
        self.first_child.invalidate()
        for path in (self.first_child, self.second_child,
                     self.third_child, self.fourth_child):
            assert path.broken, path

    def test_invalidate_leaves_paths_outside_the_subtree_alone( self ):
        other = self.empty + [ Transform( DEF='other' ) ]
        self.first_child.invalidate()
        assert not other.broken
        assert not self.empty.broken

    def test_forward_back( self ):
        for child in (self.second_child,self.third_child,self.fourth_child):
            matrix = child.transformMatrix( )
            inverse = child.transformMatrix( inverse=True )
            test = array( [10,20,30,1], 'f')
            projected = dot( matrix, test )
            back = dot( inverse, projected )
            assert allclose( test, back ), (test,back, child[-1], matrix, inverse)
    def test_complex_transform( self ):
        test = array( [0,0,10,1], 'f' )
        matrix = self.fourth_child.transformMatrix( )
        #inverse = self.fourth_child.transformMatrix( inverse=True )
        projected = dot( test, matrix )
        # projecting out of the screen, then rotated
        # counter-clockwise 90deg (to go right), then scaled up 2x (to 20)
        # then translated 5 to the right...
        target = array([25,0,0,1],'f')
        assert allclose( projected, target, atol=0.0001), projected

    def test_nest_simple( self ):
        path = self.empty + [
            Transform( translation=(0,0,1), DEF='translate', ),
            Transform( scale=(1,1,.5),DEF='scale'),
        ]
        matrix = path.transformMatrix()
        projected = dot( array([0,0,10,1],'f'), matrix )
        assert allclose( projected, array([0,0,6,1]),atol=.0001), projected

    def test_rotation_array( self ):
        path = self.empty + [
            Transform( rotation = (0,1,0,pi/2 )),
        ]
        matrix = path.transformMatrix()
        projected = dot( array([ 0,0,1,1],'f'),matrix )
        assert allclose( projected, array([1,0,0,1],'f'),atol=.0001), projected


class TestTheMatrixHolderArgument(unittest.TestCase):
    """`transformMatrix` answers the matrix whatever `matrixHolder` says,
    so passing it warns."""

    def test_passing_it_is_deprecated(self):
        path = nodepath.NodePath() + [Transform(translation=(1, 0, 0))]
        with self.assertWarns(DeprecationWarning):
            found = path.transformMatrix(matrixHolder=True)
        self.assertTrue(allclose(found, path.transformMatrix()))


class TestSlicingAPath(unittest.TestCase):
    """A slice of a path is a path.

    The event system takes the tail of one -- the part of the new path a
    pointer has entered that the old one did not cover -- and hands it on as
    the path a handler is called with. A plain list there has no
    ``transformMatrix``, so a handler asking where it is in the world fails.
    """

    def setUp(self):
        self.path = nodepath.NodePath() + [
            Transform(translation=(1, 0, 0), DEF='first'),
            Transform(translation=(0, 2, 0), DEF='second'),
            Transform(translation=(0, 0, 3), DEF='third'),
        ]

    def test_a_tail_is_still_a_path(self):
        self.assertIsInstance(self.path[1:], nodepath.NodePath)

    def test_a_head_is_still_a_path(self):
        self.assertIsInstance(self.path[:-1], nodepath.NodePath)

    def test_a_slice_keeps_the_nodes_it_was_given(self):
        self.assertEqual([node.DEF for node in self.path[1:]], ['second', 'third'])

    def test_a_tail_can_answer_its_own_transform(self):
        """What the event system does with one."""
        matrix = self.path[1:].transformMatrix()
        self.assertEqual(matrix.shape, (4, 4))

    def test_one_element_is_still_the_node(self):
        self.assertIs(self.path[0], self.path[0])
        self.assertEqual(self.path[0].DEF, 'first')

    def test_the_last_node_is_the_one_a_renderer_draws(self):
        """What a render pass asks of a path more than anything else."""
        self.assertEqual(self.path[-1].DEF, 'third')

    def test_an_index_off_the_end_says_so(self):
        with self.assertRaises(IndexError):
            self.path[3]
        with self.assertRaises(IndexError):
            self.path[-4]

    def test_a_slice_with_a_step_is_still_a_path(self):
        every_other = self.path[::2]
        self.assertIsInstance(every_other, nodepath.NodePath)
        self.assertEqual([node.DEF for node in every_other], ['first', 'third'])

    def test_a_slice_past_the_ends_is_an_empty_path(self):
        self.assertIsInstance(self.path[9:], nodepath.NodePath)
        self.assertEqual(len(self.path[9:]), 0)

    def test_a_subclass_slices_to_its_own_kind(self):
        """`__class__`, not NodePath: OpenGLContext's own path is a subclass."""
        class Longer(nodepath.NodePath):
            pass
        self.assertIsInstance(Longer(self.path)[1:], Longer)


class TestKeepingTheMatrixItWorkedOut(unittest.TestCase):
    """A path's transform is cached beside it, so a renderer asking for it
    once per node per frame does the multiplication once."""

    def setUp(self):
        self.path = nodepath.NodePath() + [
            Transform(translation=(1, 0, 0), DEF='first'),
        ]

    def test_asking_twice_answers_the_same_matrix(self):
        self.assertIs(self.path.transformMatrix(),
                      self.path.transformMatrix())

    def test_the_inverse_is_kept_separately(self):
        forward = self.path.transformMatrix()
        backward = self.path.transformMatrix(inverse=True)
        self.assertIsNot(forward, backward)
        self.assertIs(backward, self.path.transformMatrix(inverse=True))

    def test_a_change_to_the_node_is_worked_out_again(self):
        first = self.path.transformMatrix()
        self.path[0].translation = (2, 0, 0)
        self.assertIsNot(self.path.transformMatrix(), first)


class TestAMatrixBuiltOnItsParents(unittest.TestCase):
    """A path's matrix is its parent path's with its own nodes' applied.

    A renderer asks every path for its matrix every frame. Moving one
    transform clears the paths below it and no others, and each of those is
    worked out again from its parent's matrix rather than from the root.
    """

    def setUp(self):
        self.root = nodepath.NodePath() + [Transform(translation=(1, 0, 0), DEF='root')]
        self.car = self.root + [Transform(translation=(0, 0, 5), DEF='car')]
        self.wheel = self.car + [Transform(rotation=(1, 0, 0, pi / 2), DEF='wheel')]
        self.hub = self.wheel + [Group(DEF='hub')]
        self.tree = self.root + [Transform(translation=(9, 0, 0), DEF='tree')]
        self.everything = (self.root, self.car, self.wheel, self.hub, self.tree)
        for path in self.everything:
            path.transformMatrix()
            path.transformMatrix(inverse=True)

    def test_moving_a_transform_moves_everything_below_it(self):
        self.car[-1].translation = (0, 0, 7)
        point = dot(array([0, 0, 0, 1], 'f'), self.hub.transformMatrix())
        assert allclose(point, [1, 0, 7, 1]), point

    def test_the_inverse_follows_too(self):
        self.car[-1].translation = (0, 0, 7)
        point = dot(array([1, 0, 7, 1], 'f'), self.hub.transformMatrix(inverse=True))
        assert allclose(point, [0, 0, 0, 1], atol=1e-5), point

    def test_moving_a_transform_leaves_the_paths_beside_it_alone(self):
        before = {id(path): path.transformMatrix() for path in self.everything}
        self.car[-1].translation = (0, 0, 7)
        self.assertIs(self.tree.transformMatrix(), before[id(self.tree)])
        self.assertIs(self.root.transformMatrix(), before[id(self.root)])

    def test_moving_the_root_moves_a_path_three_levels_down(self):
        self.root[-1].translation = (4, 0, 0)
        point = dot(array([0, 0, 0, 1], 'f'), self.hub.transformMatrix())
        assert allclose(point, [4, 0, 5, 1]), point

    def test_a_node_that_does_not_transform_has_its_parents_matrix(self):
        self.assertIs(self.hub.transformMatrix(), self.wheel.transformMatrix())

    def test_a_path_extended_by_several_nodes_at_once(self):
        path = self.root + [Transform(translation=(0, 2, 0)),
                            Transform(scale=(3, 3, 3))]
        point = dot(array([1, 0, 0, 1], 'f'), path.transformMatrix())
        assert allclose(point, [4, 2, 0, 1]), point

    def test_the_same_answer_as_working_it_out_from_the_root(self):
        self.car[-1].rotation = (0, 1, 0, 0.3)
        self.wheel[-1].scale = (1, 2, 1)
        whole = nodepath.NodePath(list(self.hub))
        assert allclose(self.hub.transformMatrix(), whole.transformMatrix(), atol=1e-6)
        assert allclose(self.hub.transformMatrix(inverse=True),
                        whole.transformMatrix(inverse=True), atol=1e-6)

    def test_a_path_subscribes_to_no_field_of_its_own(self):
        """Only a transform's own local matrices watch its fields, so a scene's
        subscriptions grow with its transforms and not with its paths."""
        def receivers():
            return sum(len(found) for signals in dispatcher.connections.values()
                       for found in signals.values())
        watched = receivers()
        more = [self.wheel + [Group()] for _ in range(20)]
        for path in more:
            path.transformMatrix()
        self.assertEqual(receivers(), watched)


class TestWhichChildPathsAreStillThere(unittest.TestCase):
    """The paths extending one are held weakly, so a subtree a program has
    let go of does not keep the path alive."""

    def setUp(self):
        self.root = nodepath.NodePath()
        self.child = self.root + [Transform(DEF='first')]

    def test_a_live_child_is_yielded(self):
        self.assertEqual(list(self.root.iterchildren()), [self.child])

    def test_one_that_has_gone_is_dropped_rather_than_yielded(self):
        going = self.root + [Transform(DEF='second')]
        del going
        gc.collect()
        self.assertEqual(list(self.root.iterchildren()), [self.child])
        self.assertEqual(len(self.root.children), 1)


class TestWhatATransformingNodeHasToAnswer(unittest.TestCase):
    """`localMatrices` is the one thing the path asks of a node it walks
    through, so the base says so rather than answering something wrong."""

    def test_a_type_that_has_not_said_is_asked_and_says_so(self):
        class Untransformed(nodetypes.Transforming):
            pass

        with self.assertRaises(NotImplementedError):
            Untransformed().localMatrices()


class TestTransientPaths(unittest.TestCase):
    """A path made for one frame and dropped leaves nothing behind on the
    paths and transforms it was built from."""

    def test_their_weak_references_do_not_pile_up(self):
        base = nodepath.NodePath() + [Transform(translation=(1, 0, 0))]
        base.transformMatrix()
        leaf = Transform(translation=(0, 2, 0))
        for _ in range(10000):
            path = base + [leaf]
            path.transformMatrix()
            del path
        gc.collect()
        key = (nodepath._MATRIX_NAMES[0], True, True, True)  # noqa: SLF001 the cache key transformMatrix stores under, to read its holder
        source = CACHE.getHolder(base, key=key)
        self.assertLess(len(source.builtOn), 1000)
        self.assertLess(len(leaf.localMatrices().builtOn), 1000)
        self.assertLess(len(base.children), 1000)


class TestClearingWhatWasBuiltOn(unittest.TestCase):
    """Moving a transform clears the holders built on its own; the list of them is pruned when one has gone."""

    def built(self):
        base = nodepath.NodePath() + [Transform(translation=(1, 0, 0))]
        base.transformMatrix()
        leaf = Transform(translation=(0, 2, 0))
        paths = [base + [leaf] for _ in range(3)]
        for path in paths:
            path.transformMatrix()
        key = (nodepath._MATRIX_NAMES[0], True, True, True)  # noqa: SLF001 the cache key transformMatrix stores under, to read its holder
        return base, paths, CACHE.getHolder(base, key=key)

    def test_a_clear_with_every_holder_alive_prunes_nothing(self):
        from unittest import mock
        _base, paths, source = self.built()
        with mock.patch.object(type(source.builtOn), 'prune', side_effect=AssertionError('pruned')):
            source.clear()
        self.assertTrue(all(CACHE.getHolder(path, key=source.key).data is None for path in paths))

    def test_a_clear_after_a_path_has_gone_prunes_it(self):
        _base, paths, source = self.built()
        before = len(source.builtOn)
        del paths[0]
        gc.collect()
        source.clear()
        self.assertLess(len(source.builtOn), before)
