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

"""Base class of output filters for instance data encoders.

This module implements the following classes:

* OutputFilter: Baseline output filter that does nothing.
"""
from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from yangson.instance import InstanceNode

class OutputFilter:
    def begin_member(self, parent: "InstanceNode", node: "InstanceNode",
                     attributes: Mapping) -> bool:
        del parent, node, attributes
        return True

    def end_member(self, parent: "InstanceNode", node: "InstanceNode",
                   attributes: Mapping) -> bool:
        del parent, node, attributes
        return True

    def begin_element(self, parent: "InstanceNode", node: "InstanceNode",
                      attributes: Mapping) -> bool:
        del parent, node, attributes
        return True

    def end_element(self, parent: "InstanceNode", node: "InstanceNode",
                    attributes: Mapping) -> bool:
        del parent, node, attributes
        return True
