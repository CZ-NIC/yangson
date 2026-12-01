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

"""Decoders for raw data loaded from JSON or YAML objects."""

from typing import TypeGuard, overload

from yangson.exceptions import (
    AnnotationTypeError,
    MalformedAnnotation,
    MissingAnnotationTarget,
    RawMemberError,
    RawTypeError,
    UndefinedAnnotation,
)
from yangson.instvalue import (
    ArrayValue,
    EntryValue,
    MetadataList,
    MetadataObject,
    ObjectValue,
    Value,
)
from yangson.schemanode import (
    AnyContentNode,
    InternalNode,
    LeafListNode,
    ListNode,
    SchemaNode,
    SchemaTreeNode,
    SequenceNode,
    TerminalNode,
)
from yangson.typealiases import (
    InstanceName,
    JSONPointer,
    RawEntry,
    RawObject,
    RawScalar,
    RawValue,
    ScalarValue,
)


def decode_raw(schema_node: SchemaTreeNode,
               raw_object: RawObject) -> ObjectValue:
    """Decode an instance value from a raw data tree.

    Args:
        schema_node: Root of the entire schema or a subschema
        raw_object: Dictionary representing a raw data tree

    Returns:
        Cooked value of the corresponding instance
    """
    return decode_value(schema_node, raw_object, "")

@overload
def decode_value(schema_node: SchemaTreeNode, raw_value: RawObject,
                 jptr: JSONPointer) -> ObjectValue:
    ...

@overload
def decode_value(schema_node: SchemaNode, raw_value: RawValue,
                 jptr: JSONPointer) -> ObjectValue:
    ...

def decode_value(schema_node: SchemaNode, raw_value: RawValue,
                 jptr: JSONPointer) -> Value:
    match schema_node:
        case SequenceNode():
            return _decode_sequence(schema_node, raw_value, jptr)
        case InternalNode():
            return _decode_object(schema_node, raw_value, jptr)
        case TerminalNode():
            return _decode_scalar(schema_node, raw_value, jptr)
        case AnyContentNode():
            return _decode_opaque(raw_value)
        case _:
            raise NotImplementedError

def decode_entry(schema_node: SequenceNode, raw_entry: RawEntry,
                 jptr: JSONPointer = "") -> EntryValue:
    match schema_node:
        case ListNode():
            return _decode_object(schema_node, raw_entry, jptr)
        case LeafListNode():
            return _decode_scalar(schema_node, raw_entry, jptr)
        case _:
            raise NotImplementedError

def _decode_sequence(sn: SequenceNode, rval: RawValue,
                     jptr: JSONPointer) -> ArrayValue:
    if not isinstance(rval, list):
        raise RawTypeError(jptr, "array")
    match sn:
        case ListNode():
            res = ArrayValue()
            for i, entry in enumerate(rval):
                if not isinstance(entry, dict):
                    raise RawTypeError(f"{jptr}/{i}", "object")
                keys = [str(entry.get(k[0], '<missing>')) for k in sn.keys]
                res.append(_decode_object(
                    sn, entry, f"{jptr}=" + ",".join(keys)))
            return res
        case LeafListNode():
            return ArrayValue([_decode_scalar(sn, entry, f"{jptr}/{i}")
                               for i, entry in enumerate(rval)])
        case _:
            raise NotImplementedError(
                f"Unsupported sequence node: {type(sn).__name__}"
            )

def _decode_object(sn: InternalNode, rval: RawValue,
                   jptr: JSONPointer) -> ObjectValue:
    if not isinstance(rval, dict):
        raise RawTypeError(jptr, "object")
    res = ObjectValue()
    for qn in rval:
        if qn.startswith("@"):
            res[qn] = _decode_metadata(sn, rval, qn, jptr)
        else:
            cn = sn._iname2qname(qn)
            ch = sn.get_data_child(*cn)
            if jptr == "" and ch is None:
                ch = sn.get_child(*cn)
                if not isinstance(ch, SchemaTreeNode):
                    ch = None
            npath = jptr + "/" + qn
            if ch is None:
                raise RawMemberError(npath)
            if jptr == "" or sn.ns != ch.ns:
                iname = '{1}:{0}'.format(*ch.qual_name)
            else:
                iname = ch.name
                assert iname is not None # A resolved child has a name
            res[iname] = decode_value(ch, rval[qn], npath)
    return res

def _decode_metadata(
        sn: InternalNode, rval: RawValue,
        qn: InstanceName, jptr: JSONPointer) -> MetadataObject | MetadataList:
    assert isinstance(rval, dict)
    mptr = jptr + "/@"
    tgt = None
    if qn != "@":
        tgt = qn[1:]
        if tgt not in rval:
            raise MissingAnnotationTarget(mptr, tgt)
        mptr = f"{jptr}/{qn}"
    rmol = rval[qn]
    match rmol:
        case dict():
            if (tgt is not None and isinstance(rval[tgt], list)
                and rval[tgt] != [None]):
                raise MalformedAnnotation(
                    mptr, qn, "cannot be used to annotate\n"
                    "an entire list or leaf-list, see RFC 7952")
            return _decode_metadata_object(sn, rmol, mptr)
        case list():
            target = rval.get(tgt, None)
            if not isinstance(target, list):
                raise MalformedAnnotation(
                    mptr, qn, "can be used only for a leaf-list")
            if len(target) < len(rmol):
                raise MalformedAnnotation(
                    mptr, qn, "has too many entries")
            return [None if m is None else
                _decode_metadata_object(sn, m, mptr) for m in rmol]
        case _:
            raise NotImplementedError

def _decode_metadata_object(sn: InternalNode, rmo: RawValue,
                            jptr: JSONPointer) -> MetadataObject:
    if not isinstance(rmo, dict):
        raise RawTypeError(jptr, "object")
    res = {}
    ans = sn.schema_root().annotations
    for mem, mval in rmo.items():
        try:
            an = ans[sn._iname2qname(mem)]
        except KeyError:
            raise UndefinedAnnotation(jptr, mem)
        if not _is_raw_scalar(mval):
            raise AnnotationTypeError(jptr, mem, "expected a raw scalar value")
        value = an.type.from_raw(mval)
        if value is None:
            raise AnnotationTypeError(
                jptr, mem, f"expected {an.type.yang_type()} value")
        if value not in an.type:
            raise AnnotationTypeError(jptr, mem, an.type.error_message)
        res[mem] = value
    return res

def _decode_scalar(sn: TerminalNode, rval: object,
                   jptr: JSONPointer) -> ScalarValue:
    if not _is_raw_scalar(rval):
        raise RawTypeError(jptr, sn.type.yang_type() + " value")
    if (res := sn.type.from_raw(rval)) is None:
        raise RawTypeError(jptr, sn.type.yang_type() + " value")
    return res

def _is_raw_scalar(value: object) -> TypeGuard[RawScalar]:
    return isinstance(value, (int, str)) or (
        isinstance(value, list) and len(value) == 1 and value[0] is None)

def _decode_opaque(rval: RawValue) -> Value:
    def convert(val):
        match val:
            case list():
                return ArrayValue([convert(x) for x in val])
            case dict():
                return ObjectValue({x: convert(val[x]) for x in val})
            case _:
                return val
    return convert(rval)
