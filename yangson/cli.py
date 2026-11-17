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

"""This module defines the parser and entry point for the yangson CLI tool."""
import argparse
import importlib.metadata
import json
import os
import pickle
import sys

from yangson import DataModel
from yangson.enumerations import ContentType, ValidationScope
from yangson.exceptions import (
    BadSchemaNodeType,
    BadYangLibraryData,
    FeaturePrerequisiteError,
    InvalidSchemaPath,
    ModuleNotFound,
    ModuleNotRegistered,
    MultipleImplementedRevisions,
    NonexistentSchemaNode,
    RawMemberError,
    RawTypeError,
    SchemaError,
    SemanticError,
    YangTypeError,
)
from yangson.schemanode import NotificationNode, RpcActionNode
from yangson.typealiases import SchemaPath


def get_parser() -> argparse.ArgumentParser:
    """Return argument parser for the yangson CLI tool."""
    parser = argparse.ArgumentParser(
        prog="yangson",
        description="Inspect and validate YANG data models"
        " and JSON instances")
    parser.add_argument(
        "-V", "--version", action="version",
        help="show the Yangson library version number and exit",
        version=f"%(prog)s {importlib.metadata.version('yangson')}")
    parser.add_argument(
        "model", metavar="MODEL",
        help=("file name with JSON-encoded YANG library [RFC 7895]"
              " or pickled data model"))
    igrp = parser.add_mutually_exclusive_group()
    igrp.add_argument(
        "-p", "--path",
        help=("colon-separated list of directories to search"
              " for YANG modules"))
    igrp.add_argument(
        "-P", "--pickled", action="store_true",
        help="interpret MODEL as pickled data model")
    parser.add_argument(
        "-S", "--subschema",
        help="Schema path to the root of an action, RPC or notification")
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser(
        "schema-id", help="print unique module set id")
    subparsers.add_parser(
        "subschemas", help="print all actions, RPCs and notifications")
    subparsers.add_parser(
        "digest", help="print schema digest in JSON format")
    dump_parser = subparsers.add_parser(
        "dump", help="write pickled data model to FILE")
    dump_parser.add_argument("dumpfile", metavar="FILE")
    tree_parser = subparsers.add_parser(
        "tree", help="print the schema tree diagram")
    tree_parser.add_argument(
        "-n", "--no-types", action="store_true",
        help="suppress type info")
    validate_parser = subparsers.add_parser(
        "validate", help="validate instance data")
    validate_parser.add_argument(
        "instance", metavar="INSTANCE", help="JSON instance file")
    validate_parser.add_argument(
        "-s", "--scope", choices=["syntax", "semantics", "all"],
        help="validation scope (default: all)")
    validate_parser.add_argument(
        "-c", "--ctype",
        choices=["config", "state", "input", "output", "notification",
                 "rpc_action", "nonconfig", "all"],
        help="content type of the data instance")
    return parser

def errmsg(text: str) -> None:
    """Print error message to stderr."""
    print(text, file=sys.stderr)

def main(model: str | None = None, pickled: bool = False,
         path: str | None = None, subschema: SchemaPath = "/",
         command: str | None = None, no_types: bool = False,
         dumpfile: str | None = None, ctype: ContentType | None = None,
         scope: ValidationScope = ValidationScope.all,
         instance: str | None = None) -> int:
    """Entry-point for the yangson CLI tool.

    Args:
        model: name of the input file with YANG library or pickled data model
        pickled: interpret the input file as a pickled data model object
        path: colon-separated list of directories to search for YANG modules
        subschema: schema path to the root of a subschema
        command: requested operation (schema-id, digest, dump, tree, validate)
        no_types: if `True`, don't print types in the tree diagram
        dumpfile: name of a file to which the pickled model is to be dumped
        ctype: content type of the data instance
        scope: validation scope
        instance: name of instance file to validate against the schema.

    Returns:
        Numeric return code (0 = no error, 1 = wrong argument,
            2 = YANG library error, 3 = instance validation failed)
    """
    if model is None:
        args = get_parser().parse_args()
        model = args.model
        path = args.path if args.path else path
        pickled = args.pickled if args.pickled else pickled
        subschema = args.subschema if args.subschema else subschema
        if subschema and subschema[0] != "/":
            subschema = "/" + subschema
        command = args.command if args.command else command
        match command:
            case "dump":
                dumpfile = args.dumpfile
            case "tree":
                no_types = args.no_types if args.no_types else no_types
            case "validate":
                instance = args.instance if args.instance else instance
                scope = ValidationScope[args.scope] if args.scope else scope
                ctype = ContentType[args.ctype] if args.ctype else None
    if pickled:
        try:
            with open(model, "rb") as pif:
                dm = pickle.load(pif)
        except (FileNotFoundError, pickle.UnpicklingError) as e:
            errmsg("Pickle file: " + str(e))
            return 1
    else:
        try:
            with open(model, encoding="utf-8") as ylf:
                yl = ylf.read()
        except (FileNotFoundError, PermissionError, UnicodeDecodeError,
                json.decoder.JSONDecodeError) as e:
            errmsg("YANG library: " + str(e))
            return 1
        sp = path if path else os.environ.get("YANG_MODPATH", ".")
        try:
            dm = DataModel(yl, tuple(sp.split(":")))
        except BadYangLibraryData as e:
            errmsg("Invalid YANG library: " + str(e))
            return 2
        except FeaturePrerequisiteError as e:
            errmsg("Unsupported pre-requisite feature: " + str(e))
            return 2
        except MultipleImplementedRevisions as e:
            errmsg("Multiple implemented revisions: " + str(e))
            return 2
        except ModuleNotFound as e:
            errmsg("Module not found: " + str(e))
            return 2
        except ModuleNotRegistered as e:
            errmsg("Module not registered: " + str(e))
            return 2
    if command is None:
        return 0
    if command == "schema-id":
        print(dm.module_set_id())
        return 0
    if command == "tree":
        try:
            print(dm.ascii_tree(no_types, subschema=subschema))
        except InvalidSchemaPath:
            errmsg("Invalid schema path: " + subschema)
            return 1
        except BadSchemaNodeType:
            errmsg("Not an RPC/action or notification: " + subschema)
            return 1
        except NonexistentSchemaNode:
            errmsg("Subschema not found: " + subschema)
            return 1
        return 0
    if command == "digest":
        print(dm.schema_digest())
        return 0
    if command == "subschemas":
        actions = []
        rpcs = []
        notifs = []
        for sub in dm.subschemas():
            path = sub.schema_path()
            match sub:
                case NotificationNode():
                    notifs.append(path)
                case RpcActionNode() if sub.parent is dm.schema:
                    rpcs.append(path)
                case _:
                    actions.append(path)
        if actions:
            print("Actions:")
            for path in sorted(actions):
                print("   ", path)
        if rpcs:
            print("RPC operations:")
            for path in sorted(rpcs):
                print("   ", path)
        if notifs:
            print("Notifications:")
            for path in sorted(notifs):
                print("   ", path)
        return 0
    if command == "dump":
        if dumpfile is None:
            dumpfile = dm.module_set_id() +".pickle"
        with open(dumpfile, "wb") as pif:
            try:
                pickle.dump(dm, pif, pickle.HIGHEST_PROTOCOL)
                return 0
            except pickle.PicklingError as e:
                errmsg("Pickling failed: " + str(e))
    # command: validate
    if not instance:
        errmsg("Instance data: no file specified")
        return 1
    try:
        with open(instance, encoding="utf-8") as instf:
            itxt = json.load(instf)
    except (FileNotFoundError, PermissionError, UnicodeDecodeError,
            json.decoder.JSONDecodeError) as e:
        errmsg("Instance data: " + str(e))
        return 1
    try:
        i = dm.from_raw(itxt, subschema)
    except RawMemberError as e:
        errmsg("Illegal object member: " + str(e))
        return 3
    except RawTypeError as e:
        errmsg("Invalid type: " + str(e))
        return 3
    except InvalidSchemaPath:
        errmsg("Invalid schema path: " + subschema)
        return 1
    except BadSchemaNodeType:
        errmsg("Not an RPC/action or notification: " + subschema)
        return 1
    except NonexistentSchemaNode:
        errmsg("Subschema not found: " + subschema)
        return 1
    try:
        i.validate(scope, ctype)
    except SchemaError as e:
        errmsg("Schema error: " + str(e))
        return 3
    except SemanticError as e:
        errmsg("Semantic error: " + str(e))
        return 3
    except YangTypeError as e:
        errmsg("Invalid type: " + str(e))
        return 3
    return 0
