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
    """Publish selected resource fields after renaming and then prefixing them."""

    import copy

    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="resource_type",
                                default="null")

    workflow.parse.add_optional(key="name",
                                default="null")

    workflow.parse.add_optional(key="ref_schedule_id",
                                default="null")

    workflow.parse.add_optional(key="labels_hash",
                                default="null")

    # keys in the resource to publish in base64
    workflow.parse.add_optional(key="publish_keys_hash",
                                default="null")

    # map keys b64 (dict) is use to change the key name that shows up on the UI
    workflow.parse.add_optional(key="map_keys_hash",
                                default="null")

    # prefix is prefix for each key
    workflow.parse.add_optional(key="prefix_key",
                                default="null")

    # Initialize Variables in workflow
    workflow.init_variables()

    match = {"resource_type": workflow.resource_type}

    if workflow.get_attr("name"):
        match["name"] = workflow.name

    if workflow.get_attr("ref_schedule_id"):
        match["ref_schedule_id"] = workflow.ref_schedule_id

    # an attached label is a flat labels_<name> field on the row, its name in
    # snake_case: the writer's own flatten_labels builds the same field
    if workflow.get_attr("labels_hash"):
        match["match"] = flatten_labels(workflow.deserialize(workflow.labels_hash, json=True))

    match["must_be_one"] = True
    data = list(workflow.get_resource(**match))[0]

    if workflow.get_attr("publish_keys_hash"):
        resource = workflow.keys_to_dict(workflow.deserialize(workflow.publish_keys_hash, json=True),
                                         data)
    else:
        resource = data

    if not resource:
        workflow.logger.warn("resource to publish is empty")
        return workflow.get_results()

    copied_dict = copy.deepcopy(resource)

    if workflow.get_attr("map_keys_hash"):
        for _key, _map_key in workflow.deserialize(workflow.map_keys_hash, json=True).items():
            if _key not in resource:
                continue

            resource[_map_key] = copied_dict[_key]
            del resource[_key]

    if workflow.get_attr("prefix_key"):
        for _key, _value in resource.copy().items():
            resource[f"{workflow.prefix_key}/{_key}"] = _value
            del resource[_key]

    workflow.output_to_ui(resource)

    return workflow.get_results()
