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

"""Basic access to the Yangson library.

This module implements the following class:

* DataModel: Basic entry point to the YANG data model.
"""
import hashlib
import json
import xml.etree.ElementTree as ET
from collections.abc import Sequence

from .exceptions import (
    BadSchemaNodeType,
    BadYangLibraryData,
    NonexistentSchemaNode,
)
from .instance import InstanceIdParser, ResourceIdParser, RootNode
from .instroute import InstanceRoute
from .schemadata import SchemaContext, SchemaData
from .schemanode import (
    ApexNode,
    DataNode,
    InternalNode,
    NotificationNode,
    RawObject,
    RpcActionNode,
    SchemaNode,
    SchemaTreeNode,
)
from .typealiases import DataPath, RawValue, SchemaPath


class DataModel:
    """Basic user-level entry point to Yangson library."""

    schema_data: SchemaData
    schema: SchemaTreeNode
    yang_library: dict[str, RawValue]

    @classmethod
    def from_file(cls, name: str, mod_path: Sequence[str] = (".",),
                  description: str | None = None) -> "DataModel":
        """Initialize the data model from a file with YANG library data.

        Args:
            name: Name of a file with YANG library data.
            mod_path: Tuple of directories where to look for YANG modules.
            description:  Optional description of the data model.

        Returns:
            The data model instance.

        Raises:
            The same exceptions as the class constructor above.
        """
        with open(name, encoding="utf-8") as infile:
            yltxt = infile.read()
        return cls(yltxt, mod_path, description)

    def __init__(self, yltxt: str, mod_path: Sequence[str] = (".",),
                 description: str | None = None) -> None:
        """Initialize the class instance.

        Args:
            yltxt: JSON text with YANG library data.
            mod_path: Tuple of directories where to look for YANG modules.
            description: Optional description of the data model.

        Raises:
            BadYangLibraryData: If YANG library data is invalid.
            FeaturePrerequisiteError: If a pre-requisite feature isn't
                supported.
            MultipleImplementedRevisions: If multiple revisions of an
                implemented module are listed in YANG library.
            ModuleNotFound: If a YANG module wasn't found in any of the
                directories specified in `mod_path`.
        """
        try:
            self.yang_library = json.loads(yltxt)
        except json.JSONDecodeError as e:
            raise BadYangLibraryData(str(e)) from None
        self.schema_data = SchemaData(self.yang_library, mod_path)
        self.schema = SchemaTreeNode(self.schema_data)
        self._build_schema()
        self.schema.description = description if description else (
            "Data model ID: " +
            self.yang_library["ietf-yang-library:modules-state"]
            ["module-set-id"])

    def module_set_id(self) -> str:
        """Compute unique id of YANG modules comprising the data model.

        Returns:
            String consisting of hexadecimal digits.
        """
        fnames = sorted(["@".join(m) for m in self.schema_data.modules])
        return hashlib.sha1("".join(fnames).encode("ascii")).hexdigest()

    def from_raw(self, robj: RawObject,
                 subschema: SchemaPath = "/") -> RootNode:
        """Create an instance node from a raw data tree.

        Args:
            robj: Dictionary representing a raw data tree
            subschema: Schema path of a subschema (schema tree node)

        Returns:
            Root instance node.
        """
        from .decoders.raw import decode_raw

        schema = self.get_subschema(subschema)
        cooked = decode_raw(schema, robj)
        return RootNode(cooked, schema, self.schema_data, cooked.timestamp)

    def from_xml(self, root: ET.Element,
                 subschema: SchemaPath = "/") -> RootNode:
        """Create an instance node from a raw data tree.

        Args:
            root: Root element of an XML tree
            subschema: Schema path of a subschema (schema tree node)

        Returns:
            Root instance node.
        """
        schema = self.get_subschema(subschema)
        cooked = schema.from_xml(root)
        return RootNode(cooked, schema, self.schema_data,
                        cooked.timestamp)

    def get_schema_node(self, path: SchemaPath) -> SchemaNode | None:
        """Return the schema node addressed by a schema path.

        Args:
            path: Schema path.

        Returns:
            Schema node if found in the schema, or ``None``.

        Raises:
            InvalidSchemaPath: If the schema path is invalid.
        """
        return self.schema.get_schema_descendant(
            self.schema_data.path2route(path))

    def get_subschema(
            self, subschema: SchemaPath = "/") -> ApexNode:
        """Return root of a subschema.

        Args:
            subschema: Schema path of a subschema

        Returns:
            Schema node which is the root of a subschema or main schema

        Raises:
            InvalidSchemaPath: subschema argument isn't a valid schema path
            NonexistentSchemaNode: node pointed to by subschema doesn't exist
            BadSchemaNodeType: node pointed to by subschema isn't an ApexNode
        """
        subsn = self.get_schema_node(subschema)
        match subsn:
            case None:
                raise NonexistentSchemaNode(subschema)
            case ApexNode():
                return subsn
            case _:
                raise BadSchemaNodeType(subsn.schema_path(),
                                    "rpc/action or notification")

    def get_data_node(self, path: DataPath) -> DataNode | None:
        """Return the data node addressed by a data path.

        Args:
            path: Data path.

        Returns:
            Data node if found in the schema, or ``None``.

        Raises:
            InvalidSchemaPath: If the schema path is invalid.
        """
        addr = self.schema_data.path2route(path)
        node: InternalNode = self.schema
        child = None
        for p in addr:
            child = node.get_data_child(*p)
            match child:
                case None:
                    return None
                case InternalNode():
                    node = child
        return child

    def subschemas(self) -> list[RpcActionNode | NotificationNode]:
        """Return list of all subschemas (actions/RPCs/notifications)."""
        res = []
        todo: list[InternalNode] = [self.schema]
        while todo:
            node = todo.pop()
            for child in node.children:
                match child:
                    case RpcActionNode() | NotificationNode():
                        res.append(child)
                    case InternalNode():
                        todo.append(child)
        return res

    def ascii_tree(self, no_types: bool = False,
                   val_count: bool = False,
                   subschema: SchemaPath = "/") -> str:
        """Generate tree diagram of a (sub)schema.

        Args:
            no_types: Suppress output of data type info
            val_count: Show accumulated validation counts
            subschema: schema path pointing to a subschema

        Returns:
            String with the tree diagram as ASCII art.
        """
        return self.get_subschema(subschema)._ascii_tree(
            "", no_types, val_count)

    def clear_val_counters(self):
        """Clear validation counters in the entire schema tree."""
        self.schema.clear_val_counters()

    def parse_instance_id(self, text: str) -> InstanceRoute:
        return InstanceIdParser(text).parse()

    def parse_resource_id(self, text: str) -> InstanceRoute:
        return ResourceIdParser(text, self.schema).parse()

    def schema_digest(self, subschema: SchemaPath = "/") -> str:
        """Generate schema digest of the main schema or subschema.

        Args:
            subschema: schema path pointing to a subschema

        Returns:
            Condensed information about the schema in JSON format
        """
        sub = self.get_subschema(subschema)
        res = sub.node_digest()
        if sub == self.schema:
            res["config"] = True
        return json.dumps(res)

    def _build_schema(self) -> None:
        for mid in self.schema_data._module_sequence:
            sctx = SchemaContext(
                self.schema_data, self.schema_data.namespace(mid), mid)
            self.schema._handle_substatements(
                self.schema_data.modules[mid].statement, sctx)
        for mid in self.schema_data._module_sequence:
            sctx = SchemaContext(
                self.schema_data, self.schema_data.namespace(mid), mid)
            mod = self.schema_data.modules[mid].statement
            for aug in mod.find_all("augment"):
                self.schema._augment_stmt(aug, sctx)
        for mid in self.schema_data._module_sequence:
            sctx = SchemaContext(
                self.schema_data, self.schema_data.namespace(mid), mid)
            mod = self.schema_data.modules[mid].statement
            for dev in mod.find_all("deviation"):
                self.schema._deviation_stmt(dev, sctx)
        self.schema._post_process()
