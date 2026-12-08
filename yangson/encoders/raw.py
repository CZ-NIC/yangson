# Copyright © 2026 CZ.NIC, z. s. p. o.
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

"""Encoders of instance data to the raw form that can be dumped to JSON/YAML.
"""
from yangson.exceptions import AnnotationTypeError, UndefinedAnnotation, YangTypeError
from yangson.instance import InstanceNode
from yangson.instroute import InstanceRoute
from yangson.instvalue import (
    ArrayValue,
    MetadataList,
    MetadataObject,
    ObjectValue,
    Value,
)
from yangson.schemanode import (
    Annotation,
    AnyContentNode,
    LeafListNode,
    ListNode,
    TerminalNode,
)
from yangson.typealiases import (
    PrefName,
    QualName,
    RawLeafList,
    RawList,
    RawMetadataList,
    RawMetadataObject,
    RawObject,
    RawScalar,
    RawValue,
)


def encode_raw(
        node: InstanceNode, no_metadata: bool = False) -> RawValue:
    """Encode the value of an instance node to a raw value.

    Args:
        node: Instance node whose value is to be converted
        no_metadata: If True, suppress output of metadata annotations

    Returns:
        Raw value ready to be dumped as JSON or YAML data
    """
    if isinstance(node.schema_node, AnyContentNode):
        return _encode_opaque(node.value)
    match node.value:
        case ObjectValue():
            return _encode_object(node, no_metadata)
        case ArrayValue():
            return _encode_sequence(node, no_metadata)
        case _:
            return _encode_terminal(node)

def _encode_object(node: InstanceNode, no_metadata: bool) -> RawObject:
    assert isinstance(node.value, ObjectValue)
    res = {}
    for m, mval in node.value.items():
        if m[0] == "@":
            if no_metadata:
                continue
            res[m] = _encode_metadata(
                mval, node.instance_route(),
                node.schema_node.schema_root().annotations)
        else:
            res[m] = encode_raw(node[m])
    return res

def _encode_metadata(mol: MetadataObject | MetadataList,
                     path: InstanceRoute, annots: dict[QualName, Annotation]
                     ) -> RawMetadataObject | RawMetadataList:
    if isinstance(mol, dict):
        return _encode_metadata_object(mol, path, annots)
    else:
        return [None if m is None else
                _encode_metadata_object(m, path, annots) for m in mol]

def _encode_metadata_object(
        mo: MetadataObject, path: InstanceRoute,
        annots: dict[QualName, Annotation]) -> RawMetadataObject:
    res = {}
    for mem, mval in mo.items():
        aqn = _qual_name(mem)
        if aqn is None:
            raise UndefinedAnnotation(path, mem)
        try:
            an = annots[aqn]
        except KeyError:
            raise UndefinedAnnotation(path, mem)
        if (rval := an.type.to_raw(mval)) is None:
            an.type._set_error_info()
            raise AnnotationTypeError(path, mem, an.type.error_message)
        res[mem] = rval
    return res

def _encode_sequence(node: InstanceNode,
                     no_metadata: bool) -> RawList | RawLeafList:
    match node.schema_node:
        case ListNode():
            return [_encode_object(en, no_metadata) for en in node]
        case LeafListNode():
            return [_encode_terminal(en) for en in node]
        case _:
            raise NotImplementedError

def _encode_opaque(value: Value) -> RawValue:
    def convert(val):
        match val:
            case ArrayValue():
                return [convert(x) for x in val]
            case ObjectValue():
                return {x: convert(val[x]) for x in val}
            case _:
                return val
    return convert(value)

def _encode_terminal(node: InstanceNode) -> RawScalar:
    schema = node.schema_node
    assert isinstance(schema, TerminalNode)
    if (res := schema.type.to_raw(node.value)) is None:
        schema.type._set_error_info()
        raise YangTypeError(node, schema.type.error_tag,
                            schema.type.error_message)
    return res
    
def _qual_name(pn: PrefName) -> QualName | None:
    """Convert prefixed name to qualified name (prefix must be present)."""
    pair = pn.split(":")
    if len(pair) != 2:
        return None
    prefix, name = pair
    return name, prefix
