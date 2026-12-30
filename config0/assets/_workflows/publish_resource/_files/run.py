"""
# Copyright (C) 2025 Gary Leong <gary@config0.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

from config0_publisher.resource.tf_configure import flatten_labels


def run(wf):
    """Publish selected resource fields after renaming and then prefixing them."""

    import copy

    resource_type = wf.required("resource_type", default="null")
    name = wf.optional("name", default="null")
    ref_schedule_id = wf.optional("ref_schedule_id", default="null")
    labels_hash = wf.optional("labels_hash", default="null")

    # keys in the resource to publish in base64
    publish_keys_hash = wf.optional("publish_keys_hash", default="null")

    # map keys b64 (dict) is use to change the key name that shows up on the UI
    map_keys_hash = wf.optional("map_keys_hash", default="null")

    # prefix is prefix for each key
    prefix_key = wf.optional("prefix_key", default="null")

    match = {"resource_type": resource_type}

    if wf.get_attr("name"):
        match["name"] = name

    if wf.get_attr("ref_schedule_id"):
        match["ref_schedule_id"] = ref_schedule_id

    # an attached label is a flat labels_<name> field on the row, its name in
    # snake_case: the writer's own flatten_labels builds the same field
    if wf.get_attr("labels_hash"):
        match["match"] = flatten_labels(wf.deserialize(labels_hash, json=True))

    match["must_be_one"] = True
    data = list(wf.get_resource(**match))[0]

    if wf.get_attr("publish_keys_hash"):
        resource = wf.keys_to_dict(wf.deserialize(publish_keys_hash, json=True), data)
    else:
        resource = data

    if not resource:
        wf.logger.warn("resource to publish is empty")
        return

    copied_dict = copy.deepcopy(resource)

    if wf.get_attr("map_keys_hash"):
        for _key, _map_key in wf.deserialize(map_keys_hash, json=True).items():
            if _key not in resource:
                continue

            resource[_map_key] = copied_dict[_key]
            del resource[_key]

    if wf.get_attr("prefix_key"):
        for _key, _value in resource.copy().items():
            resource[f"{prefix_key}/{_key}"] = _value
            del resource[_key]

    wf.output_to_ui(resource)
