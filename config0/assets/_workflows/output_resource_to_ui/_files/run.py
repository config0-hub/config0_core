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


def run(workflowargs):

    import json

    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="resource_type",
                                types="str",
                                default="null")

    workflow.parse.add_optional(key="name",
                                types="str",
                                default="null")

    workflow.parse.add_optional(key="match_hash",
                                types="str",
                                default="null")  # match hash in base64

    workflow.parse.add_optional(key="ref_schedule_id",
                                types="str",
                                default="null")

    workflow.parse.add_optional(key="labels_hash",
                                types="str",
                                default="null")

    workflow.parse.add_optional(key="publish_keys_hash",
                                types="str",
                                default="null")  # keys in the resource to publish in base64

    workflow.parse.add_optional(key="map_keys_hash",
                                types="str",
                                default="null")  # map keys b64 (dict) is use to change the key name that shows up on the UI

    workflow.parse.add_optional(key="prefix_key",
                                types="str",
                                default="null")  # prefix is prefix for each key

    # Initialize Variables in workflow
    workflow.init_variables()

    if workflow.get_attr("match_hash"):
        match = workflow.deserialize(workflow.match_hash, json=True)
    else:
        match = {"resource_type": workflow.resource_type}

        if workflow.get_attr("name"):
            match["name"] = workflow.name

        if workflow.get_attr("ref_schedule_id"):
            match["schedule_id"] = workflow.ref_schedule_id

    # an attached label is a flat labels_<name> field on the row, its name in
    # snake_case: the writer's own flatten_labels builds the same field
    if workflow.get_attr("labels_hash"):
        match.update(flatten_labels(workflow.deserialize(workflow.labels_hash, json=True)))

    data = list(workflow.get_resource(match=match,
                                      must_be_one=True))[0]

    resource = data

    if workflow.get_attr("publish_keys_hash"):
        keys2pass = workflow.deserialize(workflow.publish_keys_hash, json=True)
        resource = {}

        for _key in keys2pass:
            if not data.get(_key):
                continue

            if isinstance(data[_key], list):
                # join takes only strings; a list of numbers or objects
                # is published as is.
                try:
                    _value = ",".join(data[_key])
                except TypeError:
                    _value = data[_key]
            elif isinstance(data[_key], dict):
                # the row came back as JSON, so its dicts always dump
                _value = json.dumps(data[_key])
            else:
                _value = data[_key]

            resource[_key] = _value

    if not resource:
        workflow.logger.warn("resource to publish is empty")
        return workflow.get_results()

    if workflow.get_attr("map_keys_hash"):
        for _key, _map_key in workflow.deserialize(workflow.map_keys_hash, json=True).items():
            if _key not in resource:
                continue

            value = resource[_key]
            del resource[_key]
            resource[_map_key] = value

    # add prefix if necessary
    if workflow.get_attr("prefix_key"):
        _changes = []

        for _key, _value in resource.items():
            _changes.append({"new_key": f"{workflow.prefix_key}/{_key}",
                            "old_key": _key,
                            "value": _value})

        for _change in _changes:
            del resource[_change["old_key"]]
            resource[_change["new_key"]] = _change["value"]

    workflow.output_to_ui(resource)

    return workflow.get_results()
