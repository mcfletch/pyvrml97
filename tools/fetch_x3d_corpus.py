#!/usr/bin/env python3
"""Fetch Web3D's X3D example archives, the corpus the readers are tested on

    tools/fetch_x3d_corpus.py                 ConformanceNist and Vrml2Sourcebook
    tools/fetch_x3d_corpus.py Basic Savage    others by name
    tools/fetch_x3d_corpus.py --resources     with the images and Web3D's renders
    tools/fetch_x3d_corpus.py --published     which archives Web3D has now; fetches nothing

The archives are downloaded into the corpus directory and their scene files
and licence extracted (`vrml.x3d.corpus`, which says where and what).
`tests/test_x3d_corpus.py` reads them from there and skips where they are not.
The exit status is 1 where an archive held no scenes.
"""

import argparse
import sys
from collections.abc import Sequence

from vrml.x3d import corpus


def main(arguments: "Sequence[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('archives', nargs='*', choices=corpus.ARCHIVES)
    parser.add_argument('--resources', action='store_true',
                        help='also extract the images the scenes name and Web3D\'s renders')
    parser.add_argument('--published', action='store_true',
                        help='print an identifier of each archive as Web3D has it now')
    options = parser.parse_args(arguments)
    names = options.archives or corpus.DEFAULT_ARCHIVES
    if options.published:
        for name in names:
            print(name, corpus.published(name))
        return 0
    where = corpus.directory()
    counts = corpus.fetch(names, where, options.resources)
    for name, count in counts.items():
        print('%s: %d scenes in %s/%s' % (name, count, where, name))
    return 0 if all(counts.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
