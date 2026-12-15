# Copyright © 2016–2026 CZ.NIC, z. s. p. o.
#
# This file is part of Yangson.
#
# Yangson is free software: you can redistribute it and/or modify it under the
# terms of the GNU Lesser General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option) any
# later version.
#
# Yangson is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR
# A PARTICULAR PURPOSE.  See the GNU Lesser General Public License for more
# details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Yangson.  If not, see <http://www.gnu.org/licenses/>.

"""Type aliases and variables for use with type hints [PEP484]_."""

from collections.abc import MutableMapping
from decimal import Decimal
from typing import Any, ClassVar

from .instroute import InstanceRoute

RevisionDate = str
"""RevisionDate in the format ``YYYY-MM-DD``, or empty string."""

YangIdentifier = str
"""YANG identifier, see sec. `6.2`_ of [RFC7950]_."""

InstanceName = str
"""Object member name (simple or qualified), see sec. `4`_ of [RFC7951]_."""

PrefName = str
"""Name with optional prefix – [YangIdentifier ":"] YangIdentifier."""

InstanceIdentifier = str
"""YANG instance identifier, see sec. `6.11`_ of [RFC7951]_."""

JSONPointer = str
"""JSON Pointer [RFC6901]_."""

XPath = str
"""XPath 1.0 string [XPath]_."""

ResourceIdentifier = str
"""RESTCONF resource identifier, see sec. `3.5.3`_ of [RFC8040]_."""

ScalarValue = (bool | bytes | Decimal | int | InstanceRoute | str |
               tuple[None] | tuple[str, ...])
"""Cooked scalar value of an InstanceNode."""

QualName = tuple[YangIdentifier, YangIdentifier]
"""Qualified name, tuple of name and module name."""

SchemaNodeId = str
"""Schema node identifier, see. sec. `6.5`_ in [RFC7950]_."""

SchemaRoute = list[QualName]
"""Schema route, a list of qualified names of schema nodes."""

SchemaPath = str
"""Schema path similar to instance identifier containing names of schema nodes.
"""

DataPath = str  # same syntax as SchemaPath but containing only data nodes
"""SchemaPath containing only names of data nodes."""

ModuleId = tuple[YangIdentifier, RevisionDate]
"""Module identifier: (YangIdentifier, RevisionDate)."""

RawScalar = bool | int | str | list[None]
"""Raw scalar value as produced by JSON parser."""

RawObject = MutableMapping[InstanceName, "RawValue"]
"""Raw object as returned by JSON parser."""

RawMetadataObject = MutableMapping[PrefName, RawScalar]
"""Raw metadata object as returned by JSON parser."""

RawMetadataList = list[RawMetadataObject | None]

RawEntry = RawScalar | RawObject
"""Raw entry of a leaf-list or list."""

RawList = list[RawObject]
"""List of raw objects."""

RawLeafList = list[RawScalar]
"""List of raw scalars."""

RawValue = (RawScalar | RawObject | RawList | RawLeafList |
            RawMetadataObject | RawMetadataList)
"""Raw value of any type."""


class _Singleton(type):
    _instances: ClassVar[MutableMapping["_Singleton", Any]] = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(
                *args, **kwargs)
        return cls._instances[cls]
